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
from test_xlsx_content import fixture as content_fixture
from test_docx_content import source as word_content_fixture, MARKER as WORD_MARKER
from test_word_location import independent_word
from test_word_tables import independent_table
from test_word_context import source as context_source
from test_xlsx_recovery import independent_recovery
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
            page.emulate_media(color_scheme="dark")
            page.goto(f"http://127.0.0.1:{server.server_port}")
            root = page.locator("html")
            expect(root).to_have_attribute("data-theme","system")
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="dark"
            page.get_by_role("button",name="Light theme").click()
            expect(root).to_have_attribute("data-theme","light")
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="light"
            page.reload()
            expect(root).to_have_attribute("data-theme","light")
            expect(page.get_by_role("button",name="Light theme")).to_have_attribute("aria-pressed","true")
            page.get_by_role("button",name="Dark theme").click()
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="dark"
            page.emulate_media(color_scheme="light")
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="dark"
            page.get_by_role("button",name="System theme").click()
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="light"
            # Actual user opt-in: fast reports cannot authorize any copy
            # or masked text preview until the same imported file is safely rechecked.
            expect(page.locator("#fast-scan")).not_to_be_checked()
            page.locator("#fast-scan").check()
            word_sample=word_content_fixture()
            page.locator("#files").set_input_files({"name":"fast-synthetic.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":word_sample})
            expect(page.locator("#verify-safe")).to_be_visible(timeout=30000)
            expect(page.locator(".backend-label")).to_have_text(__import__("re").compile(r"Rust fast|Python fallback"))
            expect(page.locator(".backend-label")).to_contain_text("reused")
            expect(page.get_by_text("Fast preview: recheck safely before previewing text or creating copies.",exact=True)).to_be_visible()
            assert page.get_by_role("button",name="Remove personal data in DOCX copy").count()==0
            assert WORD_MARKER not in page.locator("#results").inner_text()
            page.locator("#verify-safe").click()
            expect(page.locator(".backend-label")).to_have_text("Python reference checked",timeout=30000)
            expect(page.locator("#fast-scan")).not_to_be_checked()
            expect(page.get_by_role("button",name="Remove personal data in DOCX copy")).to_be_visible()
            expect(page.locator("#verify-safe")).not_to_be_visible()
            page.reload()
            expect(page.locator("#fast-scan")).not_to_be_checked()
            page.get_by_role("button",name="Try demo").click()
            expect(page.locator("#total")).to_have_text("4")
            expect(page.locator("#shown-count")).to_have_text("Shown 4 / 4")
            expect(page.locator("#shown-count")).to_be_visible()
            assert "1.0 RC5" in page.locator(".brand").inner_text()
            assert "Synthetic demo" in page.locator("#results").inner_text()
            page.screenshot(path=str(screens/"cybshield-desktop.png"),full_page=True)
            page.locator("#lang").click()
            expect(page.locator("#session-tools > summary")).to_contain_text("Сводка, фильтры")
            page.locator("#session-tools > summary").click()
            expect(page.get_by_text("Проверено файлов",exact=True)).to_be_visible()
            page.locator("#session-tools > summary").click()
            page.set_viewport_size({"width":390,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(screens/"cybshield-mobile.png"),full_page=True)
            original_sample=sample()
            page.locator("#files").set_input_files({"name":"synthetic.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":original_sample})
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
            expect(page.locator(".comparison-detail")).to_contain_text("creator")
            expect(page.locator(".comparison-rules")).to_contain_text("HIDDEN_SHEET")
            assert "DEMO_AUTHOR" not in page.locator(".comparison-detail").inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

            page.screenshot(path=str(screens/"cybshield-cleanup-mobile.png"),full_page=True)
            with page.expect_download() as d:
                page.get_by_role("button",name="↓ JSON отчёт").click()
            assert d.value.suggested_filename=="cybshield-report.json"
            exported=json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
            assert exported["version"]=="1.0.0-rc.5"
            assert len(exported["comparisons"])==1
            cmp=exported["comparisons"][0]
            assert cmp["removed_fields"]==[{"part":"docProps/core.xml","field":"creator","group":"identity","count":1}]
            assert cmp["original_sha256"]==hashlib.sha256(original_sample).hexdigest()==exported["reports"][0]["sha256"]
            assert cmp["copy_sha256"]==hashlib.sha256(Path(cleaned.value.path()).read_bytes()).hexdigest()
            assert "DEMO_AUTHOR" not in json.dumps(exported)
            with page.expect_download() as csv_report:
                page.get_by_role("button",name="↓ CSV",exact=True).click()
            import csv
            rows=list(csv.DictReader(Path(csv_report.value.path()).open(encoding="utf-8-sig",newline="")))
            assert any(r["scope"]=="removed_property" and r["code"]=="creator" and r["field_count"]=="1" for r in rows)
            assert any(r["scope"]=="comparison" and r["code"]=="HIDDEN_SHEET" and r["after_occurrences"]=="1" for r in rows)
            # Corrupt only the synthetic response bytes: comparison headers stay unchanged.
            downloads=[]
            page.on("download",lambda d: downloads.append(d))
            def corrupt_response(route):
                response=route.fetch()
                body=bytearray(response.body());body[-1]^=1
                route.fulfill(response=response,body=bytes(body))
            page.route("**/api/clean",corrupt_response)
            page.get_by_role("button",name="Очистить метаданные и скачать").click()
            expect(page.locator(".cleanup-actions .limits")).to_contain_text("Не удалось проверить копию")
            assert not downloads
            page.unroute("**/api/clean",corrupt_response)

            page.get_by_role("button",name="Очистить список",exact=True).click()
            expect(page.locator("#total")).to_have_text("0")
            expect(page.locator("#shown-count")).to_have_text("Показано 0 / 0")
            # Batch cleanup, two original files with colliding base names.
            page.locator("#files").set_input_files([
                {"name":"same.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()},
                {"name":"same.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":sample()},
                {"name":"broken.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":b"synthetic malformed"},
            ])
            expect(page.locator("#total")).to_have_text("3")
            assert "broken.docx" in page.locator("#results article").first.inner_text()
            assert page.locator("#session-tools").evaluate("(el) => !el.open")
            page.locator("#session-tools > summary").click()
            expect(page.locator("#risk-filter")).to_be_visible()
            page.locator("#risk-filter").select_option("high")
            expect(page.locator("#results article")).to_have_count(2)
            expect(page.locator("#document-list .doc-entry")).to_have_count(2)
            page.locator("#document-list .doc-entry").last.click()
            expect(page.locator("#document-list .doc-entry").last).to_have_attribute("aria-current","true")
            assert "same.xlsx" in page.locator("#location-preview").inner_text()
            page.locator("#risk-filter").select_option("no_findings")
            expect(page.locator("#filtered-empty")).to_be_visible()
            expect(page.locator("#document-list .doc-entry")).to_have_count(0)
            assert "same.xlsx" not in page.locator("#location-preview").inner_text()
            # Filtering does not silently change which originals batch handles.
            page.locator("#risk-filter").select_option("high")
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
                assert len(manifest["files"])==3
                assert manifest["version"]=="1.0.0-rc.5"
                for item in manifest["files"]:
                    if item["status"]=="skipped":
                        assert item["name"]=="broken.docx" and item["reason"]=="reasonIncomplete"
                        continue
                    assert item["groups"]==["identity"]
                    assert item["before"]==2 and int(item["remaining"])==1
                    assert item["delivery"]=="packaged" and item["copyStatus"]=="review"
                    assert item["removed_fields"][0]["field"]=="creator"
                    assert hashlib.sha256(z.read(item["copy"])).hexdigest()==item["sha256"]
                assert not z.testzip()
            assert Path(packaged.value.path()).stat().st_size<=128*1024*1024
            expect(page.locator("#batch-details")).to_contain_text("broken.docx")
            page.locator("#risk-filter").select_option("all")
            expect(page.locator("#batch-result")).to_contain_text("Очищенные копии собраны: 2")
            page.screenshot(path=str(screens/"cybshield-batch-mobile.png"),full_page=True)
            page.locator("#session-tools > summary").click()
            page.locator("#clear").click()
            word_data=word_content_fixture()
            page.locator("#files").set_input_files({"name":"synthetic-private.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":word_data})
            expect(page.locator("#results")).to_contain_text("Совпадений для замены: 1",timeout=20000)
            expect(page.locator("#results")).to_contain_text("Абзац 2")
            assert WORD_MARKER not in page.locator("#results").inner_text()
            page.once("dialog",lambda dialog:dialog.accept())
            with page.expect_download() as word_download:
                page.get_by_role("button",name="Удалить ПДн в копии DOCX").click()
            assert word_download.value.suggested_filename=="cybshield-redacted.docx"
            word_copy=Path(word_download.value.path()).read_bytes()
            assert inspect_bytes(word_copy,"copy.docx")["docx_content"]["reason"]=="no_candidates"
            with zipfile.ZipFile(io.BytesIO(word_copy)) as z:
                from xml.etree import ElementTree as ET
                from docx_privacy import W,q
                root=ET.fromstring(z.read("word/document.xml"))
                assert ["".join(p.itertext()) for p in root.iter(q(W,"p"))]==["Intro","Contact: [REDACTED]; keep this.","Ordinary ending"]
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Копия Word проверена")
            page.screenshot(path=str(screens/"cybshield-word-content-mobile.png"),full_page=True)
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"complex.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":word_content_fixture(unsupported="table")})
            expect(page.locator("#results")).to_contain_text("очистка недоступна",timeout=20000)
            expect(page.get_by_role("button",name="Удалить ПДн в копии DOCX")).to_have_count(0)
            expect(page.get_by_role("button",name="Показать место")).to_have_count(0)
            page.locator("#clear").click()
            # Independent Writer-authored input: blank paragraph, repeated text,
            # and email split across three runs. Keyboard opens exact local preview.
            page.locator("#files").set_input_files({"name":"location.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":independent_word()})
            expect(page.locator("#results")).to_contain_text("Абзац 4",timeout=20000)
            page.locator(".exact-locations").first.locator("summary").click()
            button=page.get_by_role("button",name="Показать место")
            expect(button).to_be_visible()
            button.focus();page.keyboard.press("Enter")
            dialog=page.locator("#word-preview-dialog")
            expect(dialog).to_be_visible()
            expect(dialog).to_contain_text("Абзац 4")
            expect(dialog.locator(".word-preview-text")).to_have_text("Contact: [REDACTED]; keep suffix.",timeout=20000)
            assert WORD_MARKER not in page.content()
            assert "Repeat ordinary line" not in dialog.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(screens/"cybshield-word-location-mobile.png"),full_page=True)
            page.keyboard.press("Escape")
            expect(dialog).to_have_count(0)
            expect(button).to_be_focused()
            assert "keep suffix" not in page.content()
            for export_id in ("#export","#csv"):
                with page.expect_download() as exported_location:
                    page.locator(export_id).click()
                raw=Path(exported_location.value.path()).read_bytes()
                assert WORD_MARKER.encode() not in raw and b"keep suffix" not in raw
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"table.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":independent_table()})
            expect(page.locator("#results")).to_contain_text("Таблица 1 · Строка 2 · Ячейка 2 · Абзац 5",timeout=20000)
            page.locator(".exact-locations").filter(has_text="Таблица 1").first.locator("summary").click()
            page.get_by_role("button",name="Показать место").click()
            dialog=page.locator("#word-preview-dialog")
            expect(dialog).to_contain_text("Таблица 1 · Строка 2 · Ячейка 2 · Абзац 5")
            expect(dialog.locator(".word-preview-text")).to_have_text("Contact: [REDACTED]; keep suffix.",timeout=20000)
            page.keyboard.press("Escape")
            expect(dialog).to_have_count(0)
            page.once("dialog",lambda d:d.accept())
            with page.expect_download() as downloaded_table:
                page.get_by_role("button",name="Удалить ПДн в копии DOCX").click()
            table_copy=Path(downloaded_table.value.path()).read_bytes()
            with zipfile.ZipFile(io.BytesIO(table_copy)) as z:
                body=ET.fromstring(z.read("word/document.xml")).find(q(W,"body"))
                assert [x.tag for x in body]==[q(W,"p"),q(W,"tbl"),q(W,"p")]
                assert [["".join(c.itertext()) for c in r.findall(q(W,"tc"))] for r in body[1].findall(q(W,"tr"))]==[["Reference","Contact"],["Order 123","Contact: [REDACTED]; keep suffix."]]
                assert WORD_MARKER.encode() not in b"".join(z.read(n) for n in z.namelist())
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Копия Word проверена")
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"context.docx","mimeType":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","buffer":context_source()})
            expect(page.locator("#results")).to_contain_text("Совпадений для замены: 5",timeout=20000)
            expect(page.locator("#results")).to_contain_text("Ячейки столбцов ФИО")
            assert "Иванов Тест" not in page.content()
            page.locator(".word-selection summary").click()
            page.locator(".word-selection input").first.check()
            page.locator(".word-selection input").last.check()
            page.once("dialog",lambda d:d.accept())
            with page.expect_download() as partial_download:
                page.get_by_role("button",name="Очистить выбранные абзацы").click()
            assert partial_download.value.suggested_filename=="cybshield-partial.docx"
            partial=Path(partial_download.value.path()).read_bytes()
            assert inspect_bytes(partial,"partial.docx")["docx_content"]["matches"]==3
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Частичная копия Word проверена")
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Оставшиеся распознанные совпадения: 3")
            page.locator("#clear").click()
            xlsx_data=content_fixture()
            page.locator("#files").set_input_files({"name":"synthetic-private.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":xlsx_data})
            expect(page.locator("#results")).to_contain_text("A2:A3",timeout=20000)
            expect(page.locator("#results")).to_contain_text("C2:C3")
            expect(page.locator("#results")).to_contain_text("Выявлено ячеек: 15")
            assert "demo@example.invalid" not in page.locator("#results").inner_text()
            assert "000000000000" not in page.locator("#results").inner_text()
            page.locator(".exact-locations").first.locator("summary").click()
            expect(page.locator("#results")).to_contain_text("поле имени Excel")
            page.screenshot(path=str(screens/"cybshield-xlsx-locations.png"),full_page=True)
            page.once("dialog",lambda dialog:dialog.accept())
            with page.expect_download() as pii_download:
                page.get_by_role("button",name="Удалить ПДн в копии XLSX").click()
            assert pii_download.value.suggested_filename=="cybshield-redacted.xlsx"
            copy=Path(pii_download.value.path()).read_bytes()
            checked=inspect_bytes(copy,"copy.xlsx")
            assert checked["xlsx_content"]["reason"]=="no_candidates"
            assert not any(f["code"].startswith("PII_") for f in checked["findings"])
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Удалено ячеек: 15")
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            before_downloads=len(downloads)
            page.route("**/api/xlsx/redact",corrupt_response)
            page.once("dialog",lambda dialog:dialog.accept())
            page.get_by_role("button",name="Удалить ПДн в копии XLSX").click()
            expect(page.locator(".xlsx-content-actions .limits")).to_contain_text("Не удалось создать")
            assert len(downloads)==before_downloads
            page.unroute("**/api/xlsx/redact",corrupt_response)
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"recovery.xlsx","mimeType":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","buffer":independent_recovery()})
            expect(page.locator("#results")).to_contain_text("Ячейки с формулами",timeout=20000)
            expect(page.locator("#results")).to_contain_text("Исключено скрытых обычных ячеек: 7")
            expect(page.locator("#document-list .doc-entry")).to_have_count(1)
            page.locator(".finding").filter(has_text="PII_CELL_INN").get_by_role("button",name="Координаты").click()
            expect(page.locator("#location-preview")).to_contain_text("B2:B3")
            expect(page.locator("#location-preview .coordinate-map td.hit")).to_have_count(2)
            assert "PRIVATE_" not in page.locator("#location-preview").inner_text()
            page.locator(".finding").filter(has_text="PII_CELL_REPEAT").get_by_role("button",name="Координаты").click()
            page.locator("#location-preview select").select_option("D3")
            expect(page.locator("#location-preview .location-address")).to_have_text("D3")
            expect(page.locator("#location-preview .coordinate-map td.hit")).to_have_count(1)
            page.set_viewport_size({"width":1440,"height":920})
            page.get_by_role("button",name="Тёмная тема").click()
            assert page.evaluate("getComputedStyle(document.documentElement).colorScheme")=="dark"
            page.screenshot(path=str(screens/"inspector-dark.png"),full_page=True)
            page.get_by_role("button",name="Светлая тема").click()
            page.screenshot(path=str(screens/"inspector-light.png"),full_page=True)
            for width in (390,768,1024,1440):
                page.set_viewport_size({"width":width,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), width
            page.set_viewport_size({"width":390,"height":844})
            page.get_by_role("button",name="Тёмная тема").click()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(screens/"inspector-dark-mobile.png"),full_page=True)
            expect(page.get_by_role("button",name="Удалить ПДн в копии XLSX")).to_have_count(0)
            page.once("dialog",lambda d:d.accept())
            with page.expect_download() as simplified:
                page.get_by_role("button",name="Создать упрощённую очищенную копию").click()
            assert simplified.value.suggested_filename=="cybshield-simplified.xlsx"
            simplified_bytes=Path(simplified.value.path()).read_bytes()
            assert inspect_bytes(simplified_bytes,"simplified.xlsx")["xlsx_content"]["cells"]==0
            with zipfile.ZipFile(io.BytesIO(simplified_bytes)) as z:
                assert b"PRIVATE_" not in b"".join(z.read(n) for n in z.namelist())
            expect(page.locator(".xlsx-content-actions .cleanup-result")).to_contain_text("Исключено ячеек с формулами: 1")
            page.get_by_role("button",name="Светлая тема").click()
            page.locator("#clear").click()
            page.locator("#files").set_input_files({"name":"text.pdf","mimeType":"application/pdf","buffer":text_pdf()})
            expect(page.locator("#results")).to_contain_text("PII_EMAIL",timeout=20000)
            assert MAIL not in page.locator("#results").inner_text()
            page.screenshot(path=str(screens/"cybshield-pii-mobile.png"),full_page=True)
            page.get_by_role("button",name="Выделить области для удаления").click()
            expect(page.locator("#redact-page")).to_contain_text("1 / 1",timeout=30000)
            canvas=page.locator("#redact-canvas")
            expect(canvas).to_have_attribute("width","800")
            bb=canvas.bounding_box()
            assert bb and bb["width"]>100
            # Mark a broad region covering synthetic text; the preview and output share exact coordinates.
            page.mouse.move(bb["x"]+bb["width"]*0.01,bb["y"]+bb["height"]*0.37)
            page.mouse.down()
            page.mouse.move(bb["x"]+bb["width"]*0.82,bb["y"]+bb["height"]*0.64,steps=8)
            page.mouse.up()
            expect(page.locator("#redact-page")).to_contain_text("1 выделенных областей")
            expect(page.locator("#redact-download")).to_be_disabled()
            page.locator("#redact-confirm").check()
            page.screenshot(path=str(screens/"cybshield-redact-mobile.png"),full_page=True)
            with page.expect_download(timeout=75000) as raster:
                page.locator("#redact-download").click()
            assert raster.value.suggested_filename=="text_redacted_raster.pdf"
            from pypdf import PdfReader
            copy=Path(raster.value.path()).read_bytes()
            assert MAIL.encode() not in copy
            r=PdfReader(io.BytesIO(copy))
            assert r.pages[0].extract_text()==""
            assert set(r.pages[0]["/Resources"].keys())=={"/XObject"}
            expect(page.locator("#redact-status")).to_contain_text("Проверенная растровая копия скачана")
            page.locator("#redact-close").click()
            page.locator("#clear").click()
            local_requests=[]
            page.on("request", lambda r: local_requests.append(r.url))
            original=synthetic_pdf()
            page.locator("#files").set_input_files({"name":"synthetic.pdf","mimeType":"application/pdf","buffer": original})
            expect(page.locator("#total")).to_have_text("1")
            expect(page.locator("#results")).to_contain_text("PDF_JAVASCRIPT",timeout=20000)
            text=page.locator("#results").inner_text()
            assert "PDF_ATTACHMENT" in text and "PDF_EXTERNAL_LINK" in text and PRIVATE not in text
            assert "Проверка PDF не изменяет исходный файл" in text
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
            offline.get_by_role("button",name="Dark theme").click()
            assert offline.evaluate("getComputedStyle(document.documentElement).colorScheme")=="dark"
            assert offline.locator("#choose").is_disabled()
            assert offline.get_by_role("button",name="Clean metadata & download").count()==0
            assert offline.locator("#batch-clean").is_disabled()
            assert offline.get_by_role("button",name="Mark redaction areas in PDF").count()==0
            assert not remote_requests,remote_requests
            b.close()
        print("CybShield: browser interactions and screenshots passed.")
    finally:
        server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    main()
