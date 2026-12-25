import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import urllib.error
from urllib.request import Request, urlopen
import unittest
from unittest.mock import patch

from cybshield import inspect_bytes, inspect_path, clean_metadata, make_csv, ScanError, App, ThreadingHTTPServer, TOKEN
from pdf_fixture import PRIVATE, synthetic_pdf
from pdf_inspector import _scan
from pypdf import get_configuration, overwrite_configuration


class PDFTests(unittest.TestCase):
    def test_synthetic_findings_values_omitted_original_unchanged(self):
        data = synthetic_pdf()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.pdf"
            path.write_bytes(data)
            before = path.read_bytes()
            report = inspect_path(path)
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual(report["status"], "review", report)
        self.assertEqual(report["format"], "PDF")
        self.assertEqual(report["version"], "1.0.0-rc.5")
        self.assertEqual(report["sha256"], hashlib.sha256(data).hexdigest())
        codes = {f["code"] for f in report["findings"]}
        self.assertTrue({"PDF_PROPERTIES","PDF_ATTACHMENT","PDF_JAVASCRIPT","PDF_ANNOTATION",
                         "PDF_EXTERNAL_LINK","PDF_XMP","PDF_FORM","PDF_XFA","PDF_LAYERS"}.issubset(codes), codes)
        self.assertNotIn(PRIVATE, json.dumps(report))
        self.assertNotIn(PRIVATE, make_csv([report]))
        with self.assertRaisesRegex(ScanError, "PDF is read-only"):
            clean_metadata(data, "sample.pdf")

    def test_plain_pdf_and_encrypted(self):
        clean = inspect_bytes(synthetic_pdf(marked=False), "clean.PDF")
        self.assertEqual(clean["status"], "review", clean)
        self.assertIn("PDF_TEXT_UNAVAILABLE", {f["code"] for f in clean["findings"]})
        report = inspect_bytes(synthetic_pdf(encrypted=True), "encrypted.pdf")
        self.assertEqual(report["status"], "incomplete", report)
        self.assertEqual({f["code"] for f in report["findings"]}, {"PDF_ENCRYPTED"})
        self.assertNotIn(PRIVATE, json.dumps(report))

    def test_local_api_read_only(self):
        server=ThreadingHTTPServer(("127.0.0.1",0), App)
        server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        data=synthetic_pdf()
        try:
            headers={"X-CybShield-Token":TOKEN, "X-File-Name":"sample.pdf",
                     "X-CybShield-SHA256":hashlib.sha256(data).hexdigest()}
            url=f"http://127.0.0.1:{server.server_port}"
            with urlopen(Request(url+"/api/inspect", data=data, headers=headers),timeout=20) as r:
                report=json.load(r)
            self.assertEqual(report["status"],"review")
            self.assertNotIn(PRIVATE,json.dumps(report))
            with self.assertRaises(urllib.error.HTTPError) as err:
                urlopen(Request(url+"/api/clean", data=data, headers=headers),timeout=20)
            self.assertEqual(err.exception.code,422)
            self.assertIn(b"PDF is read-only",err.exception.read())
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_malformed_and_limits(self):
        report = inspect_bytes(b"%PDF-1.7\ntruncated " + PRIVATE.encode(), "bad.pdf")
        self.assertEqual(report["status"], "incomplete")
        self.assertNotIn(PRIVATE, json.dumps(report))
        self.assertEqual(inspect_bytes(b"not pdf", "bad.pdf")["status"], "incomplete")
        config = get_configuration()
        try:
            with patch("pdf_inspector.MAX_PDF_NODES", 6):
                findings, limits, n = _scan(synthetic_pdf())
                self.assertTrue(limits)
        finally:
            overwrite_configuration(config)
        with patch("pdf_inspector.PDF_TIMEOUT", 0):
            report = inspect_bytes(synthetic_pdf(), "timeout.pdf")
            self.assertEqual(report["status"], "incomplete")


if __name__ == "__main__":
    unittest.main()
