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

from cybshield import App, TOKEN, ThreadingHTTPServer, inspect_bytes, inspect_path, make_csv, xml, ScanError, clean_metadata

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


class CleanupTest(unittest.TestCase):
    def metadata(self):
        return f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>{MARK}</dc:creator><dc:title>Demo</dc:title><cp:lastModifiedBy>Demo editor</cp:lastModifiedBy><cp:revision>2</cp:revision></cp:coreProperties>'

    def test_metadata_only_and_reinspection_all_formats(self):
        for name, main, doc in [
            ("doc.docx", "word/document.xml", f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{MARK}</w:t></w:r></w:p></w:body></w:document>'),
            ("doc.xlsx", "xl/workbook.xml", f'<workbook xmlns="{X}"><sheets><sheet name="Demo" state="hidden"/></sheets></workbook>'),
            ("doc.pptx", "ppt/presentation.xml", f'<p:presentation xmlns:p="{P}"/>'),
        ]:
            with self.subTest(name=name):
                original = package({main: doc, "docProps/core.xml": self.metadata(), "docProps/app.xml": '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Company>SYNTHETIC</Company><Application>Demo</Application></Properties>', "customXml/item1.xml": "<demo>preserved</demo>"})
                original_hash = hashlib.sha256(original).hexdigest()
                cleaned, removed, after = clean_metadata(original, name)
                self.assertEqual(removed, 4)
                self.assertEqual(hashlib.sha256(original).hexdigest(), original_hash)
                self.assertEqual(inspect_bytes(cleaned, name), after)
                self.assertNotIn("AUTHOR", {f["code"] for f in after["findings"]})
                self.assertIn("CUSTOM_XML", {f["code"] for f in after["findings"]})
                with zipfile.ZipFile(io.BytesIO(original)) as src, zipfile.ZipFile(io.BytesIO(cleaned)) as dst:
                    self.assertEqual(src.namelist(), dst.namelist())
                    for part in src.namelist():
                        if part not in {"docProps/core.xml", "docProps/app.xml"}:
                            self.assertEqual(src.read(part), dst.read(part))
                    self.assertNotIn(MARK.encode(), dst.read("docProps/core.xml"))
                    self.assertIn(b"revision", dst.read("docProps/core.xml"))
                    self.assertIn(b"Application", dst.read("docProps/app.xml"))
                if name.endswith(".xlsx"):
                    self.assertIn("HIDDEN_SHEET", {f["code"] for f in after["findings"]})

    def test_cleanup_refuses_unsafe_or_unnecessary(self):
        for filename, extras in [
            ("demo.docm", {}),
            ("demo.docx", {"_xmlsignatures/sig1.xml": "<signature/>"}),
            ("demo.docx", {"_rels/.rels": f'<Relationships xmlns="{REL}"><Relationship Type="http://schemas.openxmlformats.org/package/2006/relationships/digital-signature/origin" Target="different.bin"/></Relationships>'}),
            ("demo.docx", {"word/vbaProject.bin": b"macro"}),
            ("demo.docx", {"word/document.xml": "<broken>"}),
            ("demo.docx", {"docProps/core.xml": "<!DOCTYPE x><x/>"}),
            ("demo.docx", {"docProps/core.xml": "<fake><creator>not standard</creator></fake>"}),
        ]:
            with self.subTest(filename=filename, parts=list(extras)):
                with self.assertRaises(ScanError):
                    clean_metadata(word({"docProps/core.xml": self.metadata(), **extras}), filename)
        with self.assertRaises(ScanError):
            clean_metadata(word(), "test.docx")

    def test_preserves_prefixes_and_nonstandard_fields(self):
        source = word({"docProps/core.xml": f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:d="http://purl.org/dc/elements/1.1/" xmlns:x="urn:demo"><d:creator>person</d:creator><x:creator>extension preserved</x:creator><cp:revision>9</cp:revision></cp:coreProperties>'})
        out, count, report = clean_metadata(source, "demo.docx")
        self.assertEqual(count, 1)
        self.assertIn("AUTHOR", {f["code"] for f in report["findings"]})
        with zipfile.ZipFile(io.BytesIO(out)) as z:
            p = z.read("docProps/core.xml")
            self.assertIn(b"<x:creator>extension preserved</x:creator>", p)
            self.assertIn(b"xmlns:x=", p)

    def test_directory_size_and_case_collision(self):
        for extras in [{"docProps/CORE.xml": "<unknown/>", "docProps/core.xml": self.metadata()},
                       {"directory/": b"not a real directory", "docProps/core.xml": self.metadata()}]:
            with self.assertRaises(ScanError):
                clean_metadata(word(extras), "demo.docx")


class ApiTest(unittest.TestCase):
    def test_local_api(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),App)
        server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        port=server.server_port
        def req(method,path,body=None,token=TOKEN,host="localhost",sha=None):
            conn=HTTPConnection("127.0.0.1",port,timeout=5)
            conn.request(method,path,body=body,headers={"Host":f"{host}:{port}","X-CybShield-Token":token,"X-File-Name":"test.docx","X-CybShield-SHA256":sha or ""})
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
            doc=word({"docProps/core.xml": CleanupTest().metadata()})
            sha=hashlib.sha256(doc).hexdigest()
            self.assertEqual(req("POST","/api/clean",doc,token="wrong",sha=sha)[0],403)
            self.assertEqual(req("POST","/api/clean",doc,sha="wrong")[0],409)
            code,cleaned=req("POST","/api/clean",doc,sha=sha)
            self.assertEqual(code,200)
            self.assertEqual(inspect_bytes(cleaned,"test.docx")["status"],"no_findings")
            empty=word()
            self.assertEqual(req("POST","/api/clean",empty,sha=hashlib.sha256(empty).hexdigest())[0],422)
        finally:
            server.shutdown();thread.join();server.server_close()

if __name__=="__main__":
    unittest.main()
