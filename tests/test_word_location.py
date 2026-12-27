"""Independent LibreOffice fixture, location and API security."""
import hashlib
import io
import json
from pathlib import Path
import threading
import unittest
from http.client import HTTPConnection
from xml.etree import ElementTree as ET
import zipfile
from cybshield import App,TOKEN,ThreadingHTTPServer,inspect_document,preview_docx_document,ScanError,make_csv
from test_docx_content import source,MARKER
from docx_privacy import W,q

def independent_word():
    return (Path(__file__).parent/"fixtures"/"independent-word.docx").read_bytes()

class WordLocationTests(unittest.TestCase):
    def test_exact_independently_authored_paragraph(self):
        blob=independent_word(); sha=hashlib.sha256(blob).hexdigest()
        report=inspect_document(blob,"independent.docx")
        self.assertTrue(report["docx_content"]["eligible"])
        finding=next(f for f in report["findings"] if f["code"]=="PII_EMAIL")
        self.assertEqual(finding["detail_locations"],["paragraph:4"])
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            p=list(ET.fromstring(z.read("word/document.xml")).iter(q(W,"p")))
            self.assertEqual(len(p),5)
            self.assertEqual(len(list(p[3].iter(q(W,"r")))),3)
        text,meta=preview_docx_document(blob,"independent.docx",4)
        self.assertEqual(text,b"Contact: [REDACTED]; keep suffix.")
        self.assertEqual(meta,{"paragraph":4,"sha256":sha})
        self.assertEqual(hashlib.sha256(blob).hexdigest(),sha)
        self.assertNotIn(MARKER,json.dumps(report));self.assertNotIn("keep suffix",json.dumps(report))
        self.assertNotIn("keep suffix",make_csv([report]));self.assertNotIn(MARKER,make_csv([report]))
        for para in (1,2,3,5,6,0,-1):
            with self.subTest(para=para),self.assertRaises(ScanError):
                preview_docx_document(blob,"independent.docx",para)
    def test_refusal_and_guard(self):
        blob=independent_word()
        server=ThreadingHTTPServer(("127.0.0.1",0),App);server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        conn=HTTPConnection("127.0.0.1",server.server_port,timeout=60)
        headers={"X-CybShield-Token":TOKEN,"X-File-Name":"independent.docx",
                 "X-CybShield-SHA256":hashlib.sha256(blob).hexdigest(),"X-CybShield-Paragraph":"4"}
        try:
            def check(data,head,status):
                conn.request("POST","/api/docx/preview",data,head);r=conn.getresponse();b=r.read()
                self.assertEqual(r.status,status,b[:100] if r.status!=status else "")
                self.assertNotIn(MARKER.encode(),b)
                if status==200:
                    self.assertEqual(r.getheader("Cache-Control"),"no-store")
                    self.assertEqual(r.getheader("Content-Type"),"text/plain; charset=utf-8")
                    self.assertEqual(r.getheader("X-CybShield-Paragraph"),"4")
                    self.assertEqual(b,b"Contact: [REDACTED]; keep suffix.")
            check(blob,headers,200)
            check(blob,{**headers,"X-CybShield-Token":"wrong"},403)
            check(blob,{**headers,"X-CybShield-SHA256":"0"*64},409)
            check(blob,{**headers,"X-CybShield-Paragraph":"3"},422)
            check(blob,{**headers,"X-CybShield-Paragraph":"04"},422)
            bad=source(unsupported="table")
            check(bad,{**headers,"X-CybShield-SHA256":hashlib.sha256(bad).hexdigest()},422)
        finally:
            conn.close();server.shutdown();server.server_close();thread.join()

if __name__=="__main__":unittest.main()
