"""Synthetic independent Excel writer fixture and recovery checks."""
import io,hashlib,zipfile,unittest,threading
from xml.etree import ElementTree as ET
from pathlib import Path
from http.client import HTTPConnection
from cybshield import App,TOKEN,ThreadingHTTPServer,inspect_document,redact_xlsx_document,redact_xlsx_content,ScanError,inspect_bytes
from test_xlsx_content import fixture,model
import xlsx_privacy as xp

FIXTURE=Path(__file__).parent/'fixtures'/'independent-recovery.xlsx'

def independent_recovery():return FIXTURE.read_bytes()

def changed(source,kind):
    with zipfile.ZipFile(io.BytesIO(source)) as z:parts={n:z.read(n) for n in z.namelist()}
    k='xl/worksheets/sheet1.xml';root=ET.fromstring(parts[k]);f=next(root.iter(xp.q(xp.S,'f')))
    if kind=='complex':f.set('t','array');f.set('ref','C2:C3')
    if kind=='protected':ET.SubElement(root,xp.q(xp.S,'sheetProtection'),{'sheet':'1'})
    parts[k]=ET.tostring(root,encoding='utf-8');out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in parts.items():z.writestr(n,b)
    return out.getvalue()

class RecoveryTests(unittest.TestCase):
    def test_exclusive_and_distinct_ports(self):
        first=ThreadingHTTPServer(('127.0.0.1',0),App)
        try:
            with self.assertRaises(OSError):ThreadingHTTPServer(('127.0.0.1',first.server_port),App)
            second=ThreadingHTTPServer(('127.0.0.1',0),App)
            try:self.assertNotEqual(second.server_port,first.server_port)
            finally:second.server_close()
        finally:first.server_close()
    def test_explicit_recovery(self):
        b=independent_recovery();digest=hashlib.sha256(b).hexdigest();r=inspect_document(b,'synthetic.xlsx')['xlsx_content'];self.assertFalse(r['eligible']);self.assertEqual(set(r['blockers']),{'formula','hidden_sheet','hidden_row','hidden_column'})
        plan=r['recovery'];self.assertTrue(plan['eligible']);self.assertEqual(plan['cells'],2);self.assertEqual(plan['omitted_formula'],1);self.assertEqual(plan['omitted_hidden'],7)
        with self.assertRaises(ScanError):redact_xlsx_document(b,'synthetic.xlsx')
        copy,meta=redact_xlsx_document(b,'synthetic.xlsx',True);self.assertEqual(meta['removed_cells'],2);self.assertEqual(meta['omitted_formula'],1);self.assertEqual(meta['omitted_hidden'],7)
        self.assertEqual(hashlib.sha256(b).hexdigest(),digest);m=model(copy);self.assertEqual(len(m.sheets),2);self.assertFalse(m.sheets[1].cells)
        self.assertEqual(m.sheets[0].cells,{(1,1):xp.Cell('text','ФИО'),(1,2):xp.Cell('text','ИНН'),(1,4):xp.Cell('text','Номер заказа'),(2,4):xp.Cell('text','000042')})
        self.assertEqual(inspect_bytes(copy,'copy.xlsx')['xlsx_content']['cells'],0)
        with zipfile.ZipFile(io.BytesIO(copy)) as z:
            all_xml=b''.join(z.read(n) for n in z.namelist());self.assertNotIn(b'PRIVATE_',all_xml);self.assertNotIn(b'<ns0:f',all_xml);self.assertNotIn(b'sharedStrings',all_xml)
    def test_complex_and_protected_fail_closed(self):
        for kind in ('protected','complex'):
            b=changed(independent_recovery(),kind);r=inspect_bytes(b,'test.xlsx')['xlsx_content'];self.assertFalse(r['eligible']);self.assertIsNone(r['recovery']);self.assertIn('protected' if kind=='protected' else 'complex_formula',r['blockers'])
            with self.assertRaises(ScanError):redact_xlsx_content(b,'test.xlsx',True)
    def test_browser_api_and_refusal(self):
        b=independent_recovery();server=ThreadingHTTPServer(('127.0.0.1',0),App);server.slots=threading.BoundedSemaphore(2);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();c=HTTPConnection('127.0.0.1',server.server_port,timeout=60)
        h={'X-CybShield-Token':TOKEN,'X-File-Name':'test.xlsx','X-CybShield-SHA256':hashlib.sha256(b).hexdigest(),'X-CybShield-Review-Confirmed':'yes'}
        try:
            for mode,status in [('strict',422),('visible-values',200),('anything',422)]:
                c.request('POST','/api/xlsx/redact',b,{**h,'X-CybShield-XLSX-Mode':mode});r=c.getresponse();out=r.read();self.assertEqual(r.status,status)
                if status==200:
                    self.assertEqual(r.getheader('X-CybShield-Omitted-Formula'),'1');self.assertEqual(r.getheader('X-CybShield-Omitted-Hidden'),'7');self.assertEqual(r.getheader('X-CybShield-Cleaned-SHA256'),hashlib.sha256(out).hexdigest())
        finally:c.close();server.shutdown();server.server_close();t.join()
