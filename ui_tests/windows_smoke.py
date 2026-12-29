"""Exercise the actual frozen Windows executable, not the Python source."""
import io
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
from urllib.request import urlopen, Request
import zipfile


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from pdf_fixture import PRIVATE, synthetic_pdf, MAIL, text_pdf
from test_xlsx_content import fixture as xlsx_fixture
from test_docx_content import source as word_fixture, MARKER as WORD_MARKER
from test_word_location import independent_word
from test_word_tables import independent_table, modified as modified_table
from test_word_context import source as context_source
from test_xlsx_recovery import independent_recovery

exe = Path(sys.argv[1]).resolve()
# Check the *actual* frozen executable's native DLL, not just the build tree.
# The diagnostic runs a fixed synthetic Unicode-offset self-test and emits only
# the backend label. The following smoke tests exercise the real HTTP entry point.
native = subprocess.run([str(exe), "pii-backend"], check=True, capture_output=True, text=True, timeout=60)
assert native.stdout.strip() == "rust-shadow-v2", "Frozen Rust backend unavailable"
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]

base = f"http://127.0.0.1:{port}"
process = subprocess.Popen([str(exe), "serve", "--port", str(port)])
try:
    deadline = time.monotonic() + 60
    while True:
        if process.poll() is not None:
            raise RuntimeError(f"Launcher exited with {process.returncode}")
        try:
            with urlopen(base, timeout=1) as response:
                html = response.read().decode("utf-8")
            break
        except (OSError, TimeoutError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    duplicate=subprocess.Popen([str(exe),"serve","--port",str(port)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        try:
            assert duplicate.wait(timeout=45)!=0, "Second server exited without a bind failure"
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill","/T","/F","/PID",str(duplicate.pid)],check=False,capture_output=True)
            raise AssertionError("Second server unexpectedly bound the same port")
    finally:
        if duplicate.poll() is None:duplicate.kill()
    assert "<title>CybShield" in html
    assert "1.0 RC5" in html
    assert "__TOKEN__" not in html
    for route in ["/style.css", "/app.js"]:
        with urlopen(base + route, timeout=5) as response:
            assert len(response.read()) > 100
    token = re.search(r'name="cybshield-token" content="([^"]+)"', html).group(1)
    sample = io.BytesIO()
    with zipfile.ZipFile(sample, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="DEMO_PRIVATE" state="hidden"/></sheets></workbook>')
        z.writestr("docProps/core.xml", '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>DEMO_AUTHOR</dc:creator></cp:coreProperties>')
    request = Request(base + "/api/inspect", data=sample.getvalue(), headers={"X-CybShield-Token": token, "X-File-Name": "synthetic.xlsx"}, method="POST")
    with urlopen(request, timeout=5) as response:
        result = json.load(response)
    assert result["version"] == "1.0.0-rc.5"
    assert any(f["code"] == "HIDDEN_SHEET" for f in result["findings"])
    assert "DEMO_PRIVATE" not in json.dumps(result)
    req = Request(base + "/api/clean", data=sample.getvalue(), headers={
        "X-CybShield-Token": token, "X-File-Name": "synthetic.xlsx",
        "X-CybShield-SHA256": hashlib.sha256(sample.getvalue()).hexdigest(),
        "X-CybShield-Clean-Groups": "identity"
    }, method="POST")
    with urlopen(req, timeout=5) as response:
        assert response.headers["X-CybShield-Removed"] == "1"
        assert response.headers["X-CybShield-Remaining"] == "1"
        cleaned=response.read()
    with zipfile.ZipFile(io.BytesIO(cleaned)) as z, zipfile.ZipFile(sample) as original:
        assert b"DEMO_AUTHOR" not in z.read("docProps/core.xml")
        assert z.read("xl/workbook.xml") == original.read("xl/workbook.xml")
    import struct
    comparison_request=Request(base + "/api/clean", data=sample.getvalue(), headers={
        "X-CybShield-Token": token, "X-File-Name": "synthetic.xlsx",
        "X-CybShield-SHA256": hashlib.sha256(sample.getvalue()).hexdigest(),
        "X-CybShield-Clean-Groups": "identity", "X-CybShield-Result":"comparison-v1"
    },method="POST")
    with urlopen(comparison_request,timeout=30) as resp:
        assert resp.headers["Content-Type"]=="application/x-cybshield-comparison"
        framed=resp.read()
    size=struct.unpack_from("!I",framed)[0]
    assert 0<size<=65536
    comparison=json.loads(framed[4:4+size]);payload=framed[4+size:]
    assert comparison["copy_sha256"]==hashlib.sha256(payload).hexdigest()
    assert comparison["removed_fields"][0]["field"]=="creator"
    assert comparison["remaining"]==1 and comparison["copy_status"]=="review"
    assert "DEMO_AUTHOR" not in json.dumps(comparison)
    source=xlsx_fixture()
    sheet_headers={"X-CybShield-Token":token,"X-File-Name":"synthetic.xlsx",
                   "X-CybShield-SHA256":hashlib.sha256(source).hexdigest()}
    with urlopen(Request(base+"/api/inspect",data=source,headers=sheet_headers),timeout=30) as resp:
        report=json.load(resp)
    assert report["xlsx_content"]["eligible"] and report["xlsx_content"]["cells"]==15
    assert any("A2:A3" in f.get("detail_locations",[]) for f in report["findings"])
    assert "demo@example.invalid" not in json.dumps(report)
    with urlopen(Request(base+"/api/xlsx/redact",data=source,headers={**sheet_headers,"X-CybShield-Review-Confirmed":"yes"}),timeout=60) as resp:
        xlsx_out=resp.read()
        assert resp.headers["X-CybShield-Removed-Cells"]=="15"
        assert resp.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(xlsx_out).hexdigest()
    with zipfile.ZipFile(io.BytesIO(xlsx_out)) as z:
        assert set(z.namelist())=={"[Content_Types].xml","_rels/.rels","xl/workbook.xml","xl/_rels/workbook.xml.rels","xl/worksheets/sheet1.xml"}
        assert b"demo@example.invalid" not in b"".join(z.read(n) for n in z.namelist())
    recovery=independent_recovery()
    recovery_headers={"X-CybShield-Token":token,"X-File-Name":"recovery.xlsx","X-CybShield-SHA256":hashlib.sha256(recovery).hexdigest(),"X-CybShield-Review-Confirmed":"yes"}
    with urlopen(Request(base+"/api/inspect",data=recovery,headers=recovery_headers),timeout=30) as resp:
        report=json.load(resp)
    assert not report["xlsx_content"]["eligible"] and report["xlsx_content"]["recovery"]["eligible"]
    assert report["xlsx_content"]["recovery"]["omitted_hidden"]==7
    with urlopen(Request(base+"/api/xlsx/redact",data=recovery,headers={**recovery_headers,"X-CybShield-XLSX-Mode":"visible-values"}),timeout=60) as resp:
        recovered=resp.read()
        assert resp.headers["X-CybShield-Omitted-Formula"]=="1" and resp.headers["X-CybShield-Omitted-Hidden"]=="7"
        assert resp.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(recovered).hexdigest()
    with zipfile.ZipFile(io.BytesIO(recovered)) as z:
        assert b"PRIVATE_" not in b"".join(z.read(n) for n in z.namelist())
    word=word_fixture()
    word_headers={"X-CybShield-Token":token,"X-File-Name":"synthetic.docx",
                  "X-CybShield-SHA256":hashlib.sha256(word).hexdigest()}
    with urlopen(Request(base+"/api/inspect",data=word,headers=word_headers),timeout=30) as resp:
        report=json.load(resp)
    assert report["docx_content"]["eligible"] and report["docx_content"]["matches"]==1
    assert any("paragraph:2" in f.get("detail_locations",[]) for f in report["findings"])
    assert WORD_MARKER not in json.dumps(report)
    assert report["pii_backend"]["requested"]=="shadow"
    fast_headers={**word_headers,"X-CybShield-PII-Mode":"rust-fast"}
    with urlopen(Request(base+"/api/inspect",data=word,headers=fast_headers),timeout=30) as resp:
        fast_report=json.load(resp)
    assert fast_report["pii_backend"]["effective"]=="rust-fast" and fast_report["pii_backend"]["reference_calls"]==0
    assert fast_report["pii_backend"]["reused_calls"]>0
    assert {k:v for k,v in fast_report.items() if k!="pii_backend"}=={k:v for k,v in report.items() if k!="pii_backend"}
    # Even explicitly supplying the fast header to a copy route cannot bypass
    # server-side reference matching and verified output reconstruction.
    with urlopen(Request(base+"/api/docx/redact",data=word,headers={**fast_headers,"X-CybShield-Review-Confirmed":"yes"}),timeout=60) as resp:
        word_out=resp.read()
        assert resp.headers["X-CybShield-Removed-Matches"]=="1"
        assert resp.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(word_out).hexdigest()
    from xml.etree import ElementTree as ET
    from docx_privacy import W,q
    with zipfile.ZipFile(io.BytesIO(word_out)) as z:
        assert set(z.namelist())=={"[Content_Types].xml","_rels/.rels","word/document.xml"}
        root=ET.fromstring(z.read("word/document.xml"))
        assert ["".join(p.itertext()) for p in root.iter(q(W,"p"))]==["Intro","Contact: [REDACTED]; keep this.","Ordinary ending"]
        assert WORD_MARKER.encode() not in b"".join(z.read(n) for n in z.namelist())
    complex_word=word_fixture(unsupported="table")
    complex_headers={**word_headers,"X-CybShield-SHA256":hashlib.sha256(complex_word).hexdigest()}
    with urlopen(Request(base+"/api/inspect",data=complex_word,headers=complex_headers),timeout=30) as resp:
        assert not json.load(resp)["docx_content"]["eligible"]
    from urllib.error import HTTPError
    try:
        urlopen(Request(base+"/api/docx/redact",data=complex_word,headers={**complex_headers,"X-CybShield-Review-Confirmed":"yes"}),timeout=60)
    except HTTPError as exc:
        assert exc.code==422
    else:
        raise AssertionError("Unsupported Word table was not refused")
    independent=independent_word()
    loc_headers={"X-CybShield-Token":token,"X-File-Name":"independent.docx",
                 "X-CybShield-SHA256":hashlib.sha256(independent).hexdigest(),
                 "X-CybShield-Paragraph":"4"}
    with urlopen(Request(base+"/api/docx/preview",data=independent,headers=loc_headers),timeout=60) as resp:
        assert resp.headers["Cache-Control"]=="no-store" and resp.headers["X-CybShield-Paragraph"]=="4"
        assert resp.read()==b"Contact: [REDACTED]; keep suffix."
    try:
        urlopen(Request(base+"/api/docx/preview",data=independent,headers={**loc_headers,"X-CybShield-Paragraph":"3"}),timeout=60)
    except HTTPError as exc:
        assert exc.code==422
    else:
        raise AssertionError("Unreported paragraph was previewed")
    table=independent_table()
    table_headers={"X-CybShield-Token":token,"X-File-Name":"independent-table.docx","X-CybShield-SHA256":hashlib.sha256(table).hexdigest(),"X-CybShield-Paragraph":"5"}
    with urlopen(Request(base+"/api/inspect",data=table,headers=table_headers),timeout=30) as resp:
        report=json.load(resp)
    assert report["docx_content"]["eligible"] and any("paragraph:5/table:1/row:2/cell:2" in f.get("detail_locations",[]) for f in report["findings"])
    with urlopen(Request(base+"/api/docx/preview",data=table,headers=table_headers),timeout=60) as resp:
        assert resp.read()==b"Contact: [REDACTED]; keep suffix."
    with urlopen(Request(base+"/api/docx/redact",data=table,headers={**table_headers,"X-CybShield-Review-Confirmed":"yes"}),timeout=60) as resp:
        table_out=resp.read()
        assert resp.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(table_out).hexdigest()
    with zipfile.ZipFile(io.BytesIO(table_out)) as z:
        body=ET.fromstring(z.read("word/document.xml")).find(q(W,"body"))
        assert [x.tag for x in body]==[q(W,"p"),q(W,"tbl"),q(W,"p")]
        assert [["".join(c.itertext()) for c in r.findall(q(W,"tc"))] for r in body[1].findall(q(W,"tr"))]==[["Reference","Contact"],["Order 123","Contact: [REDACTED]; keep suffix."]]
        assert WORD_MARKER.encode() not in b"".join(z.read(n) for n in z.namelist())
    merged=modified_table("merge")
    try:
        urlopen(Request(base+"/api/docx/redact",data=merged,headers={**table_headers,"X-CybShield-SHA256":hashlib.sha256(merged).hexdigest(),"X-CybShield-Review-Confirmed":"yes"}),timeout=60)
    except HTTPError as exc:
        assert exc.code==422
    else:
        raise AssertionError("Merged Word table was not refused")
    context=context_source()
    context_headers={"X-CybShield-Token":token,"X-File-Name":"context.docx","X-CybShield-SHA256":hashlib.sha256(context).hexdigest(),"X-CybShield-Review-Confirmed":"yes"}
    with urlopen(Request(base+"/api/inspect",data=context,headers=context_headers),timeout=30) as resp:
        report=json.load(resp)
    assert report["docx_content"]["matches"]==5 and report["docx_content"]["contextual_paragraphs"]==4
    with urlopen(Request(base+"/api/docx/preview",data=context,headers={**context_headers,"X-CybShield-Paragraph":"4"}),timeout=60) as resp:
        assert resp.read()==b"[REDACTED]"
    with urlopen(Request(base+"/api/docx/redact",data=context,headers={**context_headers,"X-CybShield-Word-Selection":"4,10"}),timeout=60) as resp:
        partial=resp.read()
        assert resp.headers["X-CybShield-Remaining-Matches"]=="3"
        assert resp.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(partial).hexdigest()
    with urlopen(Request(base+"/api/inspect",data=partial,headers={**context_headers,"X-File-Name":"partial.docx"}),timeout=30) as resp:
        assert json.load(resp)["docx_content"]["matches"]==3
    pdf=synthetic_pdf()
    req=Request(base + "/api/inspect", data=pdf, headers={
        "X-CybShield-Token": token, "X-File-Name": "synthetic.pdf"
    }, method="POST")
    with urlopen(req, timeout=30) as resp:
        report=json.load(resp)
    assert report["status"]=="review", report
    assert {"PDF_ATTACHMENT", "PDF_JAVASCRIPT", "PDF_PROPERTIES", "PDF_EXTERNAL_LINK"}.issubset({f["code"] for f in report["findings"]}), report
    assert PRIVATE not in json.dumps(report)
    assert report["sha256"]==hashlib.sha256(pdf).hexdigest()
    pdf_text=text_pdf()
    req=Request(base + "/api/inspect", data=pdf_text, headers={
        "X-CybShield-Token": token, "X-File-Name": "synthetic-text.pdf"
    }, method="POST")
    with urlopen(req, timeout=30) as resp:
        text_report=json.load(resp)
    assert "PII_EMAIL" in {f["code"] for f in text_report["findings"]}
    assert MAIL not in json.dumps(text_report)
    # Render a PDF page and generate a new image-only redacted copy using the actual EXE.
    headers={"X-CybShield-Token":token,"X-File-Name":"synthetic-text.pdf",
             "X-CybShield-SHA256":hashlib.sha256(pdf_text).hexdigest()}
    with urlopen(Request(base+"/api/pdf/preview",data=pdf_text,headers={**headers,"X-CybShield-Page":"0"}),timeout=45) as r:
        assert r.headers["X-CybShield-Width"]=="800"
        assert r.read().startswith(b"\x89PNG")
    with urlopen(Request(base+"/api/pdf/redact",data=pdf_text,headers={
        **headers,"X-CybShield-Rectangles":"[[0,5,155,650,245]]","X-CybShield-Review-Confirmed":"yes"}),timeout=75) as r:
        img_pdf=r.read();assert r.headers["X-CybShield-Cleaned-SHA256"]==hashlib.sha256(img_pdf).hexdigest()
    from pypdf import PdfReader
    verified=PdfReader(io.BytesIO(img_pdf),strict=True)
    assert verified.pages[0].extract_text()=="" and MAIL.encode() not in img_pdf
    assert set(verified.pages[0]["/Resources"].keys())=={"/XObject"}
    print("CybShield: frozen Windows executable served web assets and processed synthetic data successfully.")
finally:
    if process.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], check=False, capture_output=True)
        process.wait(timeout=15)
