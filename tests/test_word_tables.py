"""Independently authored ordinary table; no original parts copied."""
import hashlib
import io
import json
from pathlib import Path
import unittest
import zipfile
from xml.etree import ElementTree as ET
from cybshield import inspect_document, redact_docx_document, preview_docx_document, make_csv, ScanError
from docx_privacy import W,q,PARTS
from test_docx_content import MARKER

def independent_table():
    return (Path(__file__).parent/'fixtures'/'independent-table.docx').read_bytes()

def modified(kind):
    with zipfile.ZipFile(io.BytesIO(independent_table())) as z: parts={n:z.read(n) for n in z.namelist()}
    root=ET.fromstring(parts['word/document.xml']);tbl=next(root.iter(q(W,'tbl'))); rows=tbl.findall(q(W,'tr')); cell=rows[1].find(q(W,'tc')); p=cell.find(q(W,'p')); props=cell.find(q(W,'tcPr'))
    if kind=='merge': ET.SubElement(props,q(W,'gridSpan'),{q(W,'val'):'2'})
    elif kind=='vertical': ET.SubElement(props,q(W,'vMerge'))
    elif kind=='nested': ET.SubElement(cell,q(W,'tbl'))
    elif kind=='ragged': rows[1].remove(cell)
    elif kind=='field': ET.SubElement(p,q(W,'fldSimple'))
    elif kind=='revision': ET.SubElement(props,q(W,'tcPrChange'))
    elif kind=='grid': ET.SubElement(tbl.find(q(W,'tblGrid')),q(W,'gridCol'))
    parts['word/document.xml']=ET.tostring(root,encoding='utf-8');out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in parts.items():z.writestr(n,b)
    return out.getvalue()

class WordTableTests(unittest.TestCase):
    def test_exact_location_and_verified_table_copy(self):
        blob=independent_table();sha=hashlib.sha256(blob).hexdigest()
        report=inspect_document(blob,'table.docx');self.assertTrue(report['docx_content']['eligible'],report)
        loc=next(f for f in report['findings'] if f['code']=='PII_EMAIL')['detail_locations']
        self.assertEqual(loc,['paragraph:5/table:1/row:2/cell:2'])
        self.assertNotIn(MARKER,json.dumps(report));self.assertNotIn('keep suffix',make_csv([report]))
        text,meta=preview_docx_document(blob,'table.docx',5);self.assertEqual(text,b'Contact: [REDACTED]; keep suffix.')
        for i in (1,2,3,4,6):
            with self.assertRaises(ScanError):preview_docx_document(blob,'table.docx',i)
        clean,meta=redact_docx_document(blob,'table.docx');self.assertEqual(meta['removed_matches'],1)
        self.assertEqual(meta['original_sha256'],sha);self.assertEqual(hashlib.sha256(blob).hexdigest(),sha)
        with zipfile.ZipFile(io.BytesIO(clean)) as z:
            self.assertEqual({n.lower() for n in z.namelist()},PARTS)
            self.assertNotIn(MARKER.encode(),b''.join(z.read(n) for n in z.namelist()))
            body=ET.fromstring(z.read('word/document.xml')).find(q(W,'body'))
            self.assertEqual([x.tag for x in body],[q(W,'p'),q(W,'tbl'),q(W,'p')])
            self.assertEqual([["".join(c.itertext()) for c in r.findall(q(W,'tc'))] for r in body[1].findall(q(W,'tr'))],[["Reference","Contact"],["Order 123","Contact: [REDACTED]; keep suffix."]])
            self.assertEqual(''.join(body[0].itertext()),'Before table');self.assertEqual(''.join(body[2].itertext()),'After table')
        self.assertEqual(inspect_document(clean,'copy.docx')['docx_content']['reason'],'no_candidates')
    def test_refuse_nonrectangular_and_complex_tables(self):
        for kind in ('merge','vertical','nested','ragged','field','revision','grid'):
            with self.subTest(kind=kind):
                b=modified(kind);r=inspect_document(b,'table.docx');self.assertFalse(r['docx_content']['eligible'])
                with self.assertRaises(ScanError):redact_docx_document(b,'table.docx')
                with self.assertRaises(ScanError):preview_docx_document(b,'table.docx',5)

if __name__=='__main__':unittest.main()
