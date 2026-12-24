"""End-to-end browser checks on generated sample documents only."""
import io
import threading
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cybshield import App, ThreadingHTTPServer
from playwright.sync_api import sync_playwright


def sample():
    b=io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="DEMO_PRIVATE" state="hidden"/></sheets></workbook>')
    return b.getvalue()


def main():
    screens=Path("screenshots"); screens.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),App)
    server.slots=threading.BoundedSemaphore(2)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as p:
            b=p.chromium.launch(headless=True)
            page=b.new_page(viewport={"width":1440,"height":920},device_scale_factor=1)
            errors=[];page.on("pageerror",lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{server.server_port}")
            page.get_by_role("button",name="Try demo").click()
            assert page.locator("#total").inner_text()=="3"
            assert "Synthetic demo" in page.locator("#results").inner_text()
            page.screenshot(path=str(screens/"cybshield-desktop.png"),full_page=True)
            page.locator("#lang").click()
            assert "Проверено файлов" in page.locator("body").inner_text()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(screens/"cybshield-mobile.png"),full_page=True)
            page.locator("#files").set_input_files({"name":"synthetic.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()})
            page.wait_for_function("document.querySelector('#total').textContent==='1'")
            assert "HIDDEN_SHEET" in page.locator("#results").inner_text()
            assert "DEMO_PRIVATE" not in page.locator("#results").inner_text()
            with page.expect_download() as d:
                page.get_by_role("button",name="↓ JSON отчёт").click()
            assert d.value.suggested_filename=="cybshield-report.json"
            page.get_by_role("button",name="Очистить").click()
            assert page.locator("#total").inner_text()=="0"
            assert not errors,errors
            offline=b.new_page(viewport={"width":1440,"height":920})
            remote_requests=[]
            offline.on("request",lambda r:remote_requests.append(r.url) if r.url.startswith(("http:","https:")) else None)
            offline.goto((Path(__file__).resolve().parents[1]/"demo.html").as_uri())
            offline.wait_for_function("document.querySelector('#total').textContent==='3'")
            assert offline.locator("#choose").is_disabled()
            assert not remote_requests,remote_requests
            b.close()
        print("CybShield: browser interactions and screenshots passed.")
    finally:
        server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    main()
