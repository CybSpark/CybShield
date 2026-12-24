import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from http.client import HTTPConnection
import zipfile

from cybshield import App, TOKEN, ThreadingHTTPServer, inspect_bytes, inspect_path, make_csv, xml, ScanError

MARK = "PRIVATE_SYNTHETIC_ABC123"
MANIFEST = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
X = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
PROP = 'http://schemas.openxmlformats.org/package/2006/metadata/core-properties'


def package(parts):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", MANIFEST)
        for name, value in parts.items():
            z.writestr(name, value)
    return b.getvalue()


def word(extra=None):
    parts = {"word/document.xml": f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{MARK}</w:t></w:r></w:p></w:body></w:document>'}
    parts.update(extra or {})
    return package(parts)


class ScannerTest(unittest.TestCase):
    def codes(self, r):
        return {f["code"]: f["count"] for f in r["findings"]}

    def test_clean_and_no_content_copy(self):
        blob = word()
        r = inspect_bytes(blob, "/home/user/test.docx")
        self.assertEqual(r["status"], "no_findings")
        self.assertEqual(r["name"], "test.docx")
        self.assertEqual(r["sha256"], hashlib.sha256(blob).hexdigest())
        self.assertNotIn(MARK, json.dumps(r))

    def test_word_hidden_revisions_and_metadata(self):
        b = word({
            "word/document.xml": f'<w:document xmlns:w="{W}"><w:body><w:p><w:ins><w:r><w:rPr><w:vanish/></w:rPr><w:t>{MARK}</w:t></w:r></w:ins><w:del/><w:rPr><w:vanish w:val="0"/></w:rPr></w:p></w:body></w:document>',
            "word/comments.xml": f'<w:comments xmlns:w="{W}"><w:comment><w:p/></w:comment></w:comments>',
            "docProps/core.xml": f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>{MARK}</dc:creator><dc:title></dc:title></cp:coreProperties>',
        })
        r = inspect_bytes(b, "report.docx")
        self.assertEqual(r["status"], "review")
        self.assertEqual(self.codes(r)["HIDDEN_TEXT"], 1)
        self.assertEqual(self.codes(r)["TRACKED_CHANGES"], 2)
        self.assertEqual(self.codes(r)["AUTHOR"], 1)
        self.assertIn("COMMENT_PART", self.codes(r))
        self.assertNotIn(MARK, json.dumps(r))

    def test_excel_hidden_and_cache(self):
        b = package({
            "xl/workbook.xml": f'<workbook xmlns="{X}"><sheets><sheet name="{MARK}" state="veryHidden"/><sheet name="Hidden" state="hidden"/><sheet name="Visible"/></sheets></workbook>',
            "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{X}"><cols><col min="2" max="3" hidden="1"/></cols><sheetData><row r="1" hidden="true"/><row r="2" hidden="0"/></sheetData></worksheet>',
            "xl/pivotCache/pivotCacheRecords1.xml": "<records/>",
            "xl/externalLinks/externalLink1.xml": "<externalLink/>",
        })
        r = inspect_bytes(b, "test.xlsx")
        codes = self.codes(r)
        self.assertEqual(codes["HIDDEN_SHEET"], 2)
        self.assertEqual(codes["HIDDEN_ROW"], 1)
        self.assertEqual(codes["HIDDEN_COLUMN"], 1)
        self.assertIn("PIVOT_CACHE", codes)
        self.assertIn("EXTERNAL_WORKBOOK", codes)
        self.assertNotIn(MARK, json.dumps(r))

    def test_ppt_hidden_and_notes(self):
        b = package({
            "ppt/presentation.xml": f'<p:presentation xmlns:p="{P}"/>',
            "ppt/slides/slide1.xml": f'<p:sld xmlns:p="{P}" show="0"/>',
            "ppt/slides/slide2.xml": f'<p:sld xmlns:p="{P}" show="1"/>',
            "ppt/notesSlides/notesSlide1.xml": f'<p:notes xmlns:p="{P}">{MARK}</p:notes>',
        })
        r=inspect_bytes(b,"test.pptx")
        self.assertEqual(self.codes(r)["HIDDEN_SLIDE"],1)
        self.assertIn("SPEAKER_NOTES",self.codes(r))
        self.assertNotIn(MARK,json.dumps(r))

    def test_hyperlinks_without_targets_and_embedded(self):
        b=word({"word/_rels/document.xml.rels":f'<Relationships xmlns="{REL}"><Relationship Type="https://example.test/hyperlink" Target="https://example.test/{MARK}" TargetMode="External"/><Relationship Type="https://example.test/attachedTemplate" TargetMode="External" Target="{MARK}"/><Relationship Type="internal" Target="x"/></Relationships>',
                "word/embeddings/object1.bin": b"not opened", "word/media/image1.jpg": b"not opened",
                "word/vbaProject.bin": b"not executed", "customXml/item1.xml": f"<test>{MARK}</test>"})
        r=inspect_bytes(b,"report.docm")
        for code in ["EXTERNAL_HYPERLINK","EXTERNAL_REL","EMBEDDED","MEDIA","VBA","CUSTOM_XML"]:
            self.assertIn(code,self.codes(r))
        self.assertNotIn(MARK,json.dumps(r))

    def test_malformed_and_unsupported(self):
        for data,name in [(b"garbage","test.xlsx"),(word(),"test.pptx"),(word(),"test.pdf"),
                          (word({"word/document.xml":"<broken>"}),"test.docx"),
                          (word({"word/document.xml":"<wrong/>"}),"test.docx")]:
            with self.subTest(name=name):
                self.assertEqual(inspect_bytes(data,name)["status"],"incomplete")

    def test_dtd_and_utf16(self):
        payload='<!DOCTYPE x [<!ENTITY z "secret">]><x>&z;</x>'
        for enc in ["utf-8","utf-16","utf-16-be","utf-16-le"]:
            with self.assertRaises(ScanError):
                xml(payload.encode(enc))
        self.assertEqual(xml("<x/>".encode("utf-16")).tag,"x")

    def test_resource_limits_and_archive_path(self):
        with patch("cybshield.MAX_EXPANDED",10):
            self.assertEqual(inspect_bytes(word(),"test.docx")["status"],"incomplete")
        with patch("cybshield.MAX_XML",5):
            self.assertEqual(inspect_bytes(word(),"test.docx")["status"],"incomplete")
        self.assertEqual(inspect_bytes(word({"../outside.txt":b"bad"}),"test.docx")["status"],"incomplete")

    def test_csv_and_original_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"=test.docx"
            b=word()
            p.write_bytes(b)
            r=inspect_path(p)
            self.assertEqual(p.read_bytes(),b)
            rows=list(csv.reader(io.StringIO(make_csv([r]))))
            self.assertEqual(rows[1][0],"'=test.docx")
            self.assertNotIn(MARK,make_csv([r]))


class ApiTest(unittest.TestCase):
    def test_local_api(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),App)
        server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        port=server.server_port
        def req(method,path,body=None,token=TOKEN,host="localhost"):
            conn=HTTPConnection("127.0.0.1",port,timeout=5)
            conn.request(method,path,body=body,headers={"Host":f"{host}:{port}","X-CybShield-Token":token,"X-File-Name":"test.docx"})
            r=conn.getresponse();data=r.read();status=r.status;conn.close()
            return status,data
        try:
            self.assertEqual(req("GET","/",host="evil.example")[0],403)
            self.assertIn(b"CybShield",req("GET","/")[1])
            self.assertEqual(req("POST","/api/inspect",word(),token="wrong")[0],403)
            code,body=req("POST","/api/inspect",word())
            self.assertEqual(code,200)
            self.assertEqual(json.loads(body)["status"],"no_findings")
            self.assertNotIn(MARK,body.decode())
            self.assertEqual(req("POST","/api/inspect",b"")[0],413)
        finally:
            server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    unittest.main()
