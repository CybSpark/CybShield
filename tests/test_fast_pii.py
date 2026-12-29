"""Fast-mode authority tests: all documents and identifiers are synthetic."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch
import zipfile

from pii_native import backend_name
from pii_patterns import PiiScanner, count_patterns, match_spans
from cybshield import (
    App, TOKEN, ThreadingHTTPServer, inspect_bytes, inspect_document,
    redact_docx_content, redact_xlsx_content, make_csv,
)
from test_docx_content import source as word_fixture,MARKER
from test_xlsx_content import fixture as workbook_fixture
from pdf_fixture import text_pdf

def no_result(text,*,include_spans=False):
    return (0,)*9, [] if include_spans else None

def without_backend(report):
    return {k:v for k,v in report.items() if k!="pii_backend"}

class FastInspection(unittest.TestCase):
    def test_explicit_mode_skips_duplicate_reference_and_falls_back(self):
        text="a@b.c"
        with patch("pii_patterns.backend_name",return_value="rust-shadow-v2"), \
             patch("pii_patterns.scan_native",return_value=((1,0,0,0,0,0,0,0,0),None)), \
             patch("pii_patterns._reference_native",side_effect=AssertionError("duplicate reference call")):
            scanner=PiiScanner("rust-fast")
            self.assertEqual(count_patterns(text,scanner=scanner),{"PII_EMAIL":1})
        self.assertEqual(scanner.report()["effective"],"rust-fast")
        with patch("pii_patterns.scan_native",return_value=None):
            self.assertEqual(match_spans(text,scanner=scanner),[(0,5)])
        self.assertEqual(scanner.report()["effective"],"mixed")
        with patch("pii_patterns.backend_name",return_value="python"):
            absent=PiiScanner("rust-fast")
        self.assertEqual(count_patterns(text,scanner=absent),{"PII_EMAIL":1})
        self.assertEqual(absent.report()["effective"],"python-fallback")
        with self.assertRaises(ValueError):
            PiiScanner("document-controlled")

    def test_worker_report_equivalence(self):
        for name,blob in [("synthetic.docx",word_fixture()),("synthetic.xlsx",workbook_fixture())]:
            with self.subTest(name=name):
                digest=hashlib.sha256(blob).hexdigest()
                safe=inspect_document(blob,name)
                python=inspect_document(blob,name,pii_backend="python")
                fast=inspect_document(blob,name,pii_backend="rust-fast")
                self.assertEqual(safe["status"],"review")
                self.assertEqual(without_backend(python),without_backend(safe))
                self.assertEqual(without_backend(fast),without_backend(safe))
                self.assertEqual(fast["pii_backend"]["requested"],"rust-fast")
                if os.environ.get("CYBSHIELD_TEST_REQUIRE_RUST")=="1":
                    self.assertEqual(fast["pii_backend"]["effective"],"rust-fast")
                    self.assertGreater(fast["pii_backend"]["native_calls"],0)
                    self.assertEqual(fast["pii_backend"]["reference_calls"],0)
                self.assertEqual(hashlib.sha256(blob).hexdigest(),digest)
                self.assertNotIn(MARKER,json.dumps(fast))
                self.assertIn(fast["pii_backend"]["effective"],make_csv([fast]))
        pdf=inspect_bytes(text_pdf(),"synthetic.pdf",pii_backend="rust-fast")
        self.assertEqual(pdf["pii_backend"]["effective"],"reference-checked" if pdf["parts_inspected"] else "not-run")
        self.assertEqual(pdf["pii_backend"]["reason"],"pdf-reference-only")

    def test_semantically_wrong_native_result_never_authorizes_cleanup(self):
        blob=word_fixture()
        digest=hashlib.sha256(blob).hexdigest()
        with patch("pii_patterns.backend_name",return_value="rust-shadow-v2"), \
             patch("pii_patterns.scan_native",side_effect=no_result):
            # A structurally valid but semantically wrong native result can be
            # accepted in fast preview by design; every copy must still use
            # the Python reference, not this deliberately wrong answer.
            preview=inspect_bytes(blob,"synthetic.docx",pii_backend="rust-fast")
            self.assertEqual(preview["docx_content"]["matches"],0)
            self.assertEqual(preview["pii_backend"]["effective"],"rust-fast")
            safe=inspect_bytes(blob,"synthetic.docx")
            self.assertEqual(safe["docx_content"]["matches"],1)
            cleaned,meta=redact_docx_content(blob,"synthetic.docx")
            self.assertEqual(meta["removed_matches"],1)
            with zipfile.ZipFile(io.BytesIO(cleaned)) as z:
                self.assertNotIn(MARKER.encode(),z.read("word/document.xml"))
            workbook=workbook_fixture()
            wb_digest=hashlib.sha256(workbook).hexdigest()
            cleaned_xlsx,meta_xlsx=redact_xlsx_content(workbook,"synthetic.xlsx")
            self.assertEqual(meta_xlsx["removed_cells"],15)
            self.assertEqual(meta_xlsx["remaining_cells"],0)
            self.assertEqual(hashlib.sha256(workbook).hexdigest(),wb_digest)
            self.assertEqual(inspect_bytes(cleaned_xlsx,"copy.xlsx")["xlsx_content"]["cells"],0)
        self.assertEqual(hashlib.sha256(blob).hexdigest(),digest)

    def test_authenticated_http_and_cleanup_ignores_fast_header(self):
        blob=word_fixture()
        srv=ThreadingHTTPServer(("127.0.0.1",0),App);srv.slots=threading.BoundedSemaphore(2)
        th=threading.Thread(target=srv.serve_forever,daemon=True);th.start()
        conn=HTTPConnection("127.0.0.1",srv.server_port,timeout=60)
        headers={"X-CybShield-Token":TOKEN,"X-File-Name":"synthetic.docx"}
        try:
            conn.request("POST","/api/inspect",blob,{**headers,"X-CybShield-PII-Mode":"wrong"})
            res=conn.getresponse();self.assertEqual(res.status,400);res.read()
            h={**headers,"X-CybShield-PII-Mode":"rust-fast"}
            conn.request("POST","/api/inspect",blob,h)
            res=conn.getresponse();self.assertEqual(res.status,200);fast=json.loads(res.read())
            self.assertEqual(fast["pii_backend"]["requested"],"rust-fast")
            # Header is not a mode setter; next request defaults to shadow.
            conn.request("POST","/api/inspect",blob,headers)
            res=conn.getresponse();self.assertEqual(res.status,200);safe=json.loads(res.read())
            self.assertEqual(safe["pii_backend"]["requested"],"shadow")
            self.assertEqual(without_backend(fast),without_backend(safe))
            h.update({"X-CybShield-SHA256":hashlib.sha256(blob).hexdigest(),"X-CybShield-Review-Confirmed":"yes"})
            conn.request("POST","/api/docx/redact",blob,h)
            res=conn.getresponse();self.assertEqual(res.status,200)
            self.assertEqual(res.getheader("X-CybShield-Removed-Matches"),"1")
            copy=res.read()
            self.assertEqual(res.getheader("X-CybShield-Cleaned-SHA256"),hashlib.sha256(copy).hexdigest())
        finally:
            conn.close();srv.shutdown();srv.server_close();th.join()

    def test_real_cli_opt_in_and_default_restart(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"synthetic.docx";blob=word_fixture();file.write_bytes(blob)
            for mode in ("rust-fast",None):
                args=[sys.executable,str(root/"cybshield.py"),"scan",str(file)]
                if mode:args.extend(["--pii-backend",mode])
                proc=subprocess.run(args,capture_output=True,timeout=60,env={**os.environ,"PYTHONUTF8":"1"})
                self.assertEqual(proc.returncode,1)
                report=json.loads(proc.stdout)[0]
                self.assertEqual(report["pii_backend"]["requested"],mode or "shadow")
                self.assertNotIn(MARKER,json.dumps(report))
            self.assertEqual(file.read_bytes(),blob)

if __name__=="__main__":
    unittest.main()
