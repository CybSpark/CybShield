"""Synthetic inputs only; assert reports never contain actual matches."""
import io
import json
import hashlib
import unittest
import zipfile
from unittest.mock import patch
from cybshield import inspect_bytes, clean_metadata, ScanError, make_csv, VERSION
from test_cybshield import word, package, W, X, P, PROP
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject
from pii_patterns import count_patterns

from pdf_fixture import MAIL, text_pdf

class PatternTests(unittest.TestCase):
    def assert_private(self, report):
        self.assertNotIn(MAIL,json.dumps(report))
        self.assertNotIn(MAIL,make_csv([report]))

    def test_patterns(self):
        candidates=count_patterns("synthetic-person@example.invalid +7 (900) 000-00-00 СНИЛС 12345678901 ИНН 123456789012 паспорт 00 00 000000 полис ОМС 0000 0000 0000 0000 4111 1111 1111 1111")
        self.assertTrue({"PII_EMAIL","PII_PHONE","PII_SNILS","PII_INN","PII_PASSPORT","PII_OMS","PII_CARD"}.issubset(candidates))
        self.assertNotIn("PII_CARD",count_patterns("4111 1111 1111 1112"))

    def test_office_text_units(self):
        docs=[
            ("a.docx",word({"word/document.xml":f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>synthetic-person@</w:t></w:r><w:r><w:t>example.invalid</w:t></w:r></w:p></w:body></w:document>'})),
            ("a.xlsx",package({"xl/workbook.xml":f'<workbook xmlns="{X}"><sheets/></workbook>',"xl/sharedStrings.xml":f'<sst xmlns="{X}"><si><r><t>synthetic-person@</t></r><r><t>example.invalid</t></r></si></sst>'})),
            ("a.pptx",package({"ppt/presentation.xml":f'<p:presentation xmlns:p="{P}"/>',"ppt/slides/slide1.xml":f'<p:sld xmlns:p="{P}" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:r><a:t>{MAIL}</a:t></a:r></a:p></p:sld>'})),
        ]
        for name,data in docs:
            with self.subTest(name=name):
                report=inspect_bytes(data,name)
                self.assertIn("PII_EMAIL",{f["code"] for f in report["findings"]})
                self.assert_private(report)

    def test_pdf_text(self):
        data=text_pdf()
        r=inspect_bytes(data,"test.pdf")
        self.assertEqual(r["status"],"review",r)
        self.assertIn("PII_EMAIL",{f["code"] for f in r["findings"]})
        self.assert_private(r)

    def test_selective_cleanup_and_comparison(self):
        data=word({"docProps/core.xml":f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>{MAIL}</dc:creator><dc:title>Demo title</dc:title></cp:coreProperties>'})
        before=inspect_bytes(data,"demo.docx")
        self.assertIn("PII_EMAIL",{f["code"] for f in before["findings"]})
        digest=hashlib.sha256(data).hexdigest()
        out,removed,after=clean_metadata(data,"demo.docx",{"identity"})
        self.assertEqual(removed,1)
        self.assertNotIn("PII_EMAIL",{f["code"] for f in after["findings"]})
        self.assertIn("AUTHOR",{f["code"] for f in after["findings"]})
        with zipfile.ZipFile(io.BytesIO(out)) as z:
            meta=z.read("docProps/core.xml")
            self.assertNotIn(MAIL.encode(),meta);self.assertIn(b"Demo title",meta)
        self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
        self.assert_private(after)
        for groups in [set(),{"invalid"}]:
            with self.assertRaises(ScanError):
                clean_metadata(data,"demo.docx",groups)

    def test_text_cap_marks_incomplete(self):
        data=word({"word/document.xml":f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>{MAIL}</w:t></w:r></w:p></w:body></w:document>'})
        with patch("cybshield.MAX_TEXT_CHARS",5):
            self.assertEqual(inspect_bytes(data,"demo.docx")["status"],"incomplete")


if __name__=="__main__":
    unittest.main()
