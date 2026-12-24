"""End-to-end browser checks on generated sample documents only."""
import io
import json
import hashlib
import os
import threading
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from pdf_fixture import PRIVATE, synthetic_pdf, MAIL, text_pdf
from cybshield import App, ThreadingHTTPServer, inspect_bytes
from playwright.sync_api import sync_playwright, expect


def sample():
    b=io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="DEMO_PRIVATE" state="hidden"/></sheets></workbook>')
        z.writestr("docProps/core.xml", '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>DEMO_AUTHOR</dc:creator></cp:coreProperties>')
    return b.getvalue()


def main():
    screens=Path("screenshots"); screens.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),App)
    server.slots=threading.BoundedSemaphore(2)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as p:
            b=p.chromium.launch(headless=True, **({"executable_path":os.environ["CYBSHIELD_TEST_CHROMIUM"]} if os.getenv("CYBSHIELD_TEST_CHROMIUM") else {}))
            page=b.new_page(viewport={"width":1440,"height":920},device_scale_factor=1)
            errors=[];page.on("pageerror",lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.get_by_role("button",name="Try demo").click()
            assert page.locator("#total").inner_text()=="4"
            assert "Synthetic demo" in page.locator("#results").inner_text()
            page.screenshot(path=str(screens/"cybshield-desktop.png"),full_page=True)
            page.locator("#lang").click()
            assert "Проверено файлов" in page.locator("body").inner_text()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(screens/"cybshield-mobile.png"),full_page=True)
            page.locator("#files").set_input_files({"name":"synthetic.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()})
            expect(page.locator("#total")).to_have_text("1")
            assert "HIDDEN_SHEET" in page.locator("#results").inner_text()
            assert "DEMO_PRIVATE" not in page.locator("#results").inner_text()
            assert "DEMO_AUTHOR" not in page.locator("#results").inner_text()
            with page.expect_download() as cleaned:
                page.get_by_role("button",name="Очистить метаданные и скачать").click()
            assert cleaned.value.suggested_filename=="synthetic_cleaned.xlsx"
            result=inspect_bytes(Path(cleaned.value.path()).read_bytes(), "synthetic_cleaned.xlsx")
            assert {f["code"] for f in result["findings"]}=={"HIDDEN_SHEET"}
            expect(page.locator(".cleanup-result")).to_contain_text("Удалено свойств: 1")
            expect(page.locator(".comparison")).to_contain_text("Срабатывания в копии: 1")
            page.screenshot(path=str(screens/"cybshield-cleanup-mobile.png"),full_page=True)
            with page.expect_download() as d:
                page.get_by_role("button",name="↓ JSON отчёт").click()
            assert d.value.suggested_filename=="cybshield-report.json"
            page.get_by_role("button",name="Очистить список",exact=True).click()
            assert page.locator("#total").inner_text()=="0"
            # Batch cleanup, two original files with colliding base names.
            page.locator("#files").set_input_files([
                {"name":"same.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()},
                {"name":"same.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()},
            ])
            expect(page.locator("#total")).to_have_text("2")
            expect(page.locator("#batch-clean")).to_be_enabled()
            page.locator(".clean-group[value=description]").uncheck()
            page.locator(".clean-group[value=organization]").uncheck()
            page.locator(".clean-group[value=printing]").uncheck()
            with page.expect_download() as packaged:
                page.locator("#batch-clean").click()
            assert packaged.value.suggested_filename=="cybshield-cleaned.zip"
            with zipfile.ZipFile(packaged.value.path()) as z:
                assert set(z.namelist())=={"001_same_cleaned.xlsx","002_same_cleaned.xlsx","cybshield-comparison.json"}
                manifest=json.loads(z.read("cybshield-comparison.json"))
                assert len(manifest["files"])==2
                for item in manifest["files"]:
                    assert item["groups"]==["identity"]
                    assert item["before"]==2 and int(item["remaining"])==1
                    assert hashlib.sha256(z.read(item["copy"])).hexdigest()==item["sha256"]
            expect(page.locator("#batch-result")).to_contain_text("Очищенные копии собраны: 2")
            page.screenshot(path=str(screens/"cybshield-batch-mobile.png"),full_page=True)
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"text.pdf","mimeType":"application/pdf","buffer":text_pdf()})
            expect(page.locator("#results")).to_contain_text("PII_EMAIL",timeout=20000)
            assert MAIL not in page.locator("#results").inner_text()
            page.screenshot(path=str(screens/"cybshield-pii-mobile.png"),full_page=True)
            page.locator("#clear").click()
            local_requests=[]
            page.on("request", lambda r: local_requests.append(r.url))
            original=synthetic_pdf()
            page.locator("#files").set_input_files({"name":"synthetic.pdf","mimeType":"application/pdf","buffer": original})
            expect(page.locator("#total")).to_have_text("1")
            expect(page.locator("#results")).to_contain_text("PDF_JAVASCRIPT",timeout=20000)
            text=page.locator("#results").inner_text()
            assert "PDF_ATTACHMENT" in text and "PDF_EXTERNAL_LINK" in text and PRIVATE not in text
            assert "PDF проверяется только на чтение" in text
            assert page.get_by_role("button",name="Очистить метаданные и скачать").count()==0
            assert all(url.startswith(f"http://127.0.0.1:{server.server_port}/") for url in local_requests), local_requests
            page.screenshot(path=str(screens/"cybshield-pdf-mobile.png"),full_page=True)
            with page.expect_download() as downloaded:
                page.get_by_role("button",name="↓ JSON отчёт").click()
            assert PRIVATE not in Path(downloaded.value.path()).read_text(encoding="utf-8")
            assert not errors,errors
            offline=b.new_page(viewport={"width":1440,"height":920})
            remote_requests=[]
            offline.on("request",lambda r:remote_requests.append(r.url) if r.url.startswith(("http:","https:")) else None)
            offline.goto((Path(__file__).resolve().parents[1]/"demo.html").as_uri())
            expect(offline.locator("#total")).to_have_text("4")
            assert offline.locator("#choose").is_disabled()
            assert offline.get_by_role("button",name="Clean metadata & download").count()==0
            assert offline.locator("#batch-clean").is_disabled()
            assert not remote_requests,remote_requests
            b.close()
        print("CybShield: browser interactions and screenshots passed.")
    finally:
        server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    main()
