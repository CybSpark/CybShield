"""RC4 comparison and copy verification on synthetic Office packages."""
import hashlib
import io
import json
import struct
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from cybshield import App, ThreadingHTTPServer, TOKEN, clean_metadata, ScanError, inspect_bytes
from test_cybshield import PROP, word, W

PRIVATE = "SYNTHETIC_PERSON_SECRET"
MAIL = "synthetic-author@example.invalid"


def sample():
    return word({
        "docProps/core.xml":f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>{MAIL}</dc:creator><dc:title>{PRIVATE}</dc:title></cp:coreProperties>',
        "word/document.xml":f'<w:document xmlns:w="{W}"><w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>{PRIVATE}</w:t></w:r></w:p></w:document>',
    })


class ComparisonTest(unittest.TestCase):
    def test_exact_removed_fields_and_residual_rule_counts(self):
        source=sample(); digest=hashlib.sha256(source).hexdigest(); comparison={}
        cleaned, removed, after=clean_metadata(source,"synthetic.docx",{"identity"},comparison=comparison)
        self.assertEqual(hashlib.sha256(source).hexdigest(),digest)
        self.assertEqual(removed,1)
        self.assertEqual(comparison["removed_fields"],[{"part":"docProps/core.xml","field":"creator","group":"identity","count":1}])
        self.assertEqual(comparison["original_sha256"],digest)
        self.assertEqual(comparison["copy_sha256"],hashlib.sha256(cleaned).hexdigest())
        self.assertEqual(comparison["copy_status"],after["status"])
        rules={r["code"]:r for r in comparison["rules"]}
        self.assertEqual((rules["AUTHOR"]["before"],rules["AUTHOR"]["after"]),(2,1))
        self.assertEqual((rules["PII_EMAIL"]["before"],rules["PII_EMAIL"]["after"]),(1,0))
        self.assertEqual((rules["HIDDEN_TEXT"]["before"],rules["HIDDEN_TEXT"]["after"]),(1,1))
        self.assertNotIn(MAIL,json.dumps(comparison))
        self.assertNotIn(PRIVATE,json.dumps(comparison))
        self.assertEqual(inspect_bytes(cleaned,"synthetic.docx"),after)

    def test_no_success_manifest_on_failed_cleanup(self):
        comparison={}
        with self.assertRaises(ScanError):
            clean_metadata(sample(),"synthetic.docx",{"printing"},comparison=comparison)
        self.assertEqual(comparison,{})
        with patch("cybshield.MAX_COMPARISON",1):
            with self.assertRaises(ScanError):
                clean_metadata(sample(),"synthetic.docx",{"identity"},comparison=comparison)
        self.assertEqual(comparison,{})


    def test_versioned_bounded_comparison_api_and_binary_compatibility(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),App);server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        source=sample(); digest=hashlib.sha256(source).hexdigest()
        headers={"X-CybShield-Token":TOKEN,"X-File-Name":"synthetic.docx","X-CybShield-SHA256":digest,"X-CybShield-Clean-Groups":"identity"}
        base=f"http://127.0.0.1:{server.server_port}/api/clean"
        try:
            with urlopen(Request(base,data=source,headers={**headers,"X-CybShield-Result":"comparison-v1"}),timeout=10) as r:
                body=r.read()
                self.assertEqual(r.headers["Content-Type"],"application/x-cybshield-comparison")
                size=struct.unpack_from("!I",body)[0]
                self.assertTrue(0<size<=65536)
                meta=json.loads(body[4:4+size]);copy=body[4+size:]
                self.assertEqual(meta["copy_sha256"],hashlib.sha256(copy).hexdigest())
                self.assertEqual(meta["original_sha256"],digest)
                self.assertEqual(meta["removed_fields"][0]["field"],"creator")
                self.assertNotIn(MAIL.encode(),body[:4+size])
            with urlopen(Request(base,data=source,headers=headers),timeout=10) as r:
                self.assertEqual(r.headers["Content-Type"],"application/octet-stream")
                self.assertTrue(r.read().startswith(b"PK"))
            with self.assertRaises(HTTPError) as err:
                urlopen(Request(base,data=source,headers={**headers,"X-CybShield-Result":"unknown"}),timeout=10)
            self.assertEqual(err.exception.code,422)
            for invalid,code in [({"X-CybShield-Token":"wrong"},403),({"X-CybShield-SHA256":"wrong"},409)]:
                with self.assertRaises(HTTPError) as err:
                    urlopen(Request(base,data=source,headers={**headers,**invalid,"X-CybShield-Result":"comparison-v1"}),timeout=10)
                self.assertEqual(err.exception.code,code)

        finally:
            server.shutdown();thread.join();server.server_close()
