"""Synthetic Word text-copy cases, including run splits and refusal."""
import hashlib
import io
import json
import threading
import unittest
import zipfile
from http.client import HTTPConnection
from xml.etree import ElementTree as ET
from cybshield import App,TOKEN,ThreadingHTTPServer,inspect_document,redact_docx_document,ScanError
import docx_privacy as d

MARKER="synthetic@example.invalid"

def source(*,unsupported=None):
    raw=d.export(["Intro","Contact: "+MARKER+"; keep this.", "Ordinary ending"])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        parts={n:z.read(n) for n in z.namelist()}
    root=ET.fromstring(parts["word/document.xml"])
    body=root.find(d.q(d.W,"body"))
    para=body[1]; para.clear()
    for value in ("Contact: synthetic@","example.invalid","; keep this."):
        run=ET.SubElement(para,d.q(d.W,"r"))
        ET.SubElement(run,d.q(d.W,"t")).text=value
    if unsupported=="table": ET.SubElement(body,d.q(d.W,"tbl"))
    if unsupported=="field": ET.SubElement(para,d.q(d.W,"fldSimple"))
    if unsupported=="hidden":
        r=para[0]; p=ET.SubElement(r,d.q(d.W,"rPr"));ET.SubElement(p,d.q(d.W,"vanish"))
    if unsupported=="comments": parts["word/comments.xml"]=b"<comments/>"
    parts["word/document.xml"]=ET.tostring(root,encoding="utf-8")
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for n,v in parts.items():z.writestr(n,v)
    return b.getvalue()

class WordCleanupTests(unittest.TestCase):
    def test_worker_and_separate_copy(self):
        blob=source(); before=inspect_document(blob,"test.docx")
        self.assertTrue(before["docx_content"]["eligible"],before)
        self.assertEqual(before["docx_content"]["matches"],1)
        self.assertEqual(next(f for f in before["findings"] if f["code"]=="PII_EMAIL")["detail_locations"],["paragraph:2"])
        self.assertNotIn(MARKER,json.dumps(before))
        clean,meta=redact_docx_document(blob,"test.docx")
        self.assertEqual(meta["removed_matches"],1)
        self.assertEqual(meta["original_sha256"],hashlib.sha256(blob).hexdigest())
        self.assertEqual(meta["copy_sha256"],hashlib.sha256(clean).hexdigest())
        with zipfile.ZipFile(io.BytesIO(clean)) as z:
            self.assertEqual({n.lower() for n in z.namelist()},d.PARTS)
            xmls=[ET.fromstring(z.read(n)) for n in z.namelist()]
            self.assertNotIn(MARKER,"".join("".join(x.itertext()) for x in xmls))
            paragraphs=[ "".join(p.itertext()) for p in xmls[-1].iter(d.q(d.W,"p"))]
            self.assertEqual(paragraphs,["Intro","Contact: [REDACTED]; keep this.","Ordinary ending"])
        self.assertEqual(inspect_document(clean,"clean.docx")["docx_content"]["reason"],"no_candidates")
        self.assertNotIn(MARKER,json.dumps(meta))
    def test_refusals(self):
        for kind in ("table","field","hidden","comments"):
            with self.subTest(kind=kind):
                blob=source(unsupported=kind)
                self.assertFalse(inspect_document(blob,"test.docx")["docx_content"]["eligible"])
                with self.assertRaises(ScanError):redact_docx_document(blob,"test.docx")
    def test_http_and_confirmation(self):
        data=source()
        server=ThreadingHTTPServer(("127.0.0.1",0),App);server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        conn=HTTPConnection("127.0.0.1",server.server_port,timeout=60)
        headers={"X-CybShield-Token":TOKEN,"X-File-Name":"test.docx","X-CybShield-SHA256":hashlib.sha256(data).hexdigest()}
        try:
            conn.request("POST","/api/docx/redact",data,headers);res=conn.getresponse();self.assertEqual(res.status,422);res.read()
            headers["X-CybShield-Review-Confirmed"]="yes"
            conn.request("POST","/api/docx/redact",data,headers);res=conn.getresponse();payload=res.read()
            self.assertEqual(res.status,200,payload[:100] if res.status!=200 else "")
            self.assertEqual(res.getheader("X-CybShield-Removed-Matches"),"1")
            self.assertEqual(res.getheader("X-CybShield-Cleaned-SHA256"),hashlib.sha256(payload).hexdigest())
        finally:
            conn.close();server.shutdown();server.server_close();thread.join()

if __name__=="__main__":unittest.main()
