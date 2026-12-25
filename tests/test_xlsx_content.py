"""Synthetic workbook fixtures only; no real personal data."""
import hashlib
import io
import json
import re
import threading
import unittest
from http.client import HTTPConnection
from xml.etree import ElementTree as ET
import zipfile

from cybshield import App, TOKEN, ThreadingHTTPServer, inspect_bytes, inspect_document, redact_xlsx_content, redact_xlsx_document, ScanError, checked_archive, canonical_part, xml, MAX_XML
from test_cybshield import package, word, W
import xlsx_privacy as xp

S,R,P=xp.S,xp.R,xp.P

def fixture(*, formula=False, hidden=False, ambiguous=False, extra=None):
    labels=["ИНН","СНИЛС","Паспорт Серия","Паспорт номер","Дата выдачи","Код подразделения","Количество","Описание","Почта"]
    # Fictitious, deliberately invalid identifiers; context, not checksum.
    values=["000000000000","000-000-000 00","0000","000000","44444","000-000","7","Синтетический ряд","demo@example.invalid"]
    shared=ET.Element(xp.q(S,"sst"))
    for value in labels+values+["unused-private-marker","test-only filename"]:
        si=ET.SubElement(shared,xp.q(S,"si"))
        ET.SubElement(si,xp.q(S,"t")).text=value
    workbook=ET.Element(xp.q(S,"workbook"))
    sheets=ET.SubElement(workbook,xp.q(S,"sheets"))
    ET.SubElement(sheets,xp.q(S,"sheet"),{"name":"synthetic private name","sheetId":"1",xp.q(R,"id"):"rId1",
                                        "state":"hidden" if hidden else "visible"})
    rels=ET.Element(xp.q(P,"Relationships"))
    xp.relationship(rels,"rId1","worksheet","worksheets/sheet1.xml")
    xp.relationship(rels,"rId2","sharedStrings","sharedStrings.xml")
    worksheet=ET.Element(xp.q(S,"worksheet"))
    body=ET.SubElement(worksheet,xp.q(S,"sheetData"))
    row1=ET.SubElement(body,xp.q(S,"row"),{"r":"1"})
    for col,name in enumerate(labels,1):
        cell=ET.SubElement(row1,xp.q(S,"c"),{"r":f"{xp.column_name(col)}1","t":"s"})
        ET.SubElement(cell,xp.q(S,"v")).text=str(col-1)
    for row in (2,3):
        data=ET.SubElement(body,xp.q(S,"row"),{"r":str(row)})
        for col,val in enumerate(values,1):
            # All passport-related numeric cells and counts are actual scalars.
            typ="n" if col in {1,3,4,5,7} else "s"
            cell=ET.SubElement(data,xp.q(S,"c"),{"r":f"{xp.column_name(col)}{row}","t":typ})
            if formula and col==7:
                ET.SubElement(cell,xp.q(S,"f")).text="1+6"
            ET.SubElement(cell,xp.q(S,"v")).text=val if typ=="n" else str(len(labels)+col-1)
        if row==2:
            duplicate=ET.SubElement(data,xp.q(S,"c"),{"r":"J2","t":"s"})
            ET.SubElement(duplicate,xp.q(S,"v")).text=str(len(labels))
            leading=ET.SubElement(data,xp.q(S,"c"),{"r":"K2","t":"inlineStr"})
            ET.SubElement(ET.SubElement(leading,xp.q(S,"is")),xp.q(S,"t")).text="=ordinary text"
    if ambiguous:
        row=ET.SubElement(body,xp.q(S,"row"),{"r":"4"})
        cell=ET.SubElement(row,xp.q(S,"c"),{"r":"H4","t":"inlineStr"})
        ET.SubElement(ET.SubElement(cell,xp.q(S,"is")),xp.q(S,"t")).text="СНИЛС"
    parts={"xl/workbook.xml":xp.xml_bytes(workbook),"xl/_rels/workbook.xml.rels":xp.xml_bytes(rels),
           "xl/sharedStrings.xml":xp.xml_bytes(shared),"xl/worksheets/sheet1.xml":xp.xml_bytes(worksheet)}
    if extra:parts.update(extra)
    return package(parts)

def model(data):
    with checked_archive(data) as archive:
        known={canonical_part(i.filename)[0]:i for i in archive.infolist()}
        return xp.read_model(archive,known,xml,MAX_XML)

class XLSXContentTests(unittest.TestCase):
    def test_screenshot_header_style_and_values_only_copy(self):
        blob=fixture()
        r=inspect_bytes(blob,"synthetic.xlsx")
        s=r["xlsx_content"]
        self.assertTrue(s["eligible"],r)
        self.assertEqual(s["cells"],15) # seven personal-data columns x2, one exact repeat
        self.assertEqual(s["categories"]["PII_CELL_PASSPORT"],8)
        f=next(f for f in r["findings"] if f["code"]=="PII_CELL_INN")
        self.assertEqual(f["location"],"Worksheet 1 / cells")
        self.assertEqual(f["detail_locations"],["A2:A3"])
        f=next(f for f in r["findings"] if f["code"]=="PII_CELL_PASSPORT")
        self.assertEqual(f["detail_locations"],["C2:C3","D2:D3","E2:E3","F2:F3"])
        for sensitive in ("demo@example.invalid","000000000000","000-000-000 00","unused-private-marker","synthetic private name"):
            self.assertNotIn(sensitive,json.dumps(r,ensure_ascii=False))
        digest=hashlib.sha256(blob).hexdigest()
        out,report=redact_xlsx_content(blob,"synthetic.xlsx")
        self.assertEqual(report["removed_cells"],15)
        self.assertEqual(report["remaining_cells"],0)
        self.assertEqual(report["original_sha256"],digest)
        self.assertEqual(report["copy_sha256"],hashlib.sha256(out).hexdigest())
        self.assertEqual(hashlib.sha256(blob).hexdigest(),digest)
        cells=model(out).sheets[0].cells
        self.assertEqual(cells[(1,1)].value,"ИНН")
        self.assertEqual(cells[(2,7)],xp.Cell("n","7"))
        self.assertEqual(cells[(2,8)].value,"Синтетический ряд")
        self.assertEqual(cells[(2,11)],xp.Cell("text","=ordinary text"))
        for row in (2,3):
            for col in (1,2,3,4,5,6,9,10):
                self.assertNotIn((row,col),cells)
        with zipfile.ZipFile(io.BytesIO(out)) as z:
            self.assertEqual(set(z.namelist()),{"[Content_Types].xml","_rels/.rels","xl/workbook.xml","xl/_rels/workbook.xml.rels","xl/worksheets/sheet1.xml"})
            contents=b"".join(z.read(n) for n in z.namelist())
            for value in ("demo@example.invalid","000000000000","000-000-000 00","unused-private-marker","synthetic private name"):
                self.assertNotIn(value.encode(),contents)
        after=inspect_bytes(out,"copy.xlsx")
        self.assertEqual(after["xlsx_content"]["reason"],"no_candidates")
        self.assertFalse(any(f["code"].startswith("PII_") for f in after["findings"]))

    def test_refuse_formula_hidden_ambiguous_signature_and_malformed(self):
        for source in (fixture(formula=True),fixture(hidden=True),fixture(ambiguous=True),
                       fixture(extra={"_xmlsignatures/sig1.xml":"<sig/>"}),
                       fixture(extra={"xl/_rels/workbook.xml.rels":"<invalid/>"})):
            with self.subTest():
                self.assertFalse(inspect_bytes(source,"test.xlsx")["xlsx_content"]["eligible"])
                with self.assertRaises(ScanError):redact_xlsx_content(source,"test.xlsx")

    def test_word_paragraph_location(self):
        blob=word({"word/document.xml":f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Intro</w:t></w:r></w:p><w:p><w:r><w:t>demo@</w:t></w:r><w:r><w:t>example.invalid</w:t></w:r></w:p></w:body></w:document>'})
        r=inspect_bytes(blob,"test.docx")
        f=next(x for x in r["findings"] if x["code"]=="PII_EMAIL")
        self.assertEqual(f["detail_locations"],["paragraph:2"])
        self.assertNotIn("demo@example.invalid",json.dumps(r))

    def test_location_details_are_structural_and_bounded(self):
        blob=word({"word/document.xml":f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Intro</w:t></w:r></w:p><w:p><w:ins><w:r><w:rPr><w:vanish/></w:rPr><w:t>Fictional marker</w:t></w:r></w:ins></w:p></w:body></w:document>'})
        r=inspect_bytes(blob,"test.docx")
        for code in ("TRACKED_CHANGES","HIDDEN_TEXT"):
            f=next(x for x in r["findings"] if x["code"]==code)
            self.assertEqual(f["detail_locations"],["paragraph:2"])
        original=fixture()
        with zipfile.ZipFile(io.BytesIO(original)) as z:
            sheet=z.read("xl/worksheets/sheet1.xml")
        root=ET.fromstring(sheet)
        body=root.find(xp.q(S,"sheetData"))
        body[1].set("hidden","1")
        cols=ET.Element(xp.q(S,"cols"));ET.SubElement(cols,xp.q(S,"col"),{"min":"4","max":"5","hidden":"1"})
        root.insert(0,cols)
        hidden=fixture(extra={"xl/worksheets/sheet1.xml":xp.xml_bytes(root)})
        r=inspect_bytes(hidden,"test.xlsx")
        self.assertFalse(r["xlsx_content"]["eligible"])
        details={f["code"]:f.get("detail_locations") for f in r["findings"]}
        self.assertEqual(details["HIDDEN_ROW"],["sheet:1/row:2"])
        self.assertEqual(details["HIDDEN_COLUMN"],["sheet:1/column:D:E"])
        from unittest.mock import patch
        with patch("cybshield.MAX_DETAILS_PER_FINDING",1):
            report=inspect_bytes(original,"test.xlsx")
        f=next(x for x in report["findings"] if x["code"]=="PII_CELL_PASSPORT")
        self.assertEqual(len(f["detail_locations"]),1)
        self.assertEqual(f["detail_locations_total"],4)
        self.assertTrue(report["xlsx_content"]["eligible"])

    def test_worker_and_http_guard(self):
        source=fixture()
        r=inspect_document(source,"sample.xlsx")
        self.assertEqual(r["xlsx_content"]["cells"],15)
        out,meta=redact_xlsx_document(source,"sample.xlsx")
        self.assertEqual(meta["removed_cells"],15)
        server=ThreadingHTTPServer(("127.0.0.1",0),App)
        server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        conn=HTTPConnection("127.0.0.1",server.server_port,timeout=60)
        headers={"X-CybShield-Token":TOKEN,"X-File-Name":"sample.xlsx","X-CybShield-SHA256":hashlib.sha256(source).hexdigest()}
        try:
            conn.request("POST","/api/xlsx/redact",source,headers)
            res=conn.getresponse();self.assertEqual(res.status,422);res.read()
            headers["X-CybShield-Review-Confirmed"]="yes"
            conn.request("POST","/api/xlsx/redact",source,headers)
            res=conn.getresponse();self.assertEqual(res.status,200,res.read() if res.status!=200 else "")
            result=res.read()
            self.assertEqual(res.getheader("X-CybShield-Removed-Cells"),"15")
            self.assertEqual(res.getheader("X-CybShield-Cleaned-SHA256"),hashlib.sha256(result).hexdigest())
        finally:
            conn.close();server.shutdown();server.server_close();thread.join()

if __name__=="__main__":unittest.main()
