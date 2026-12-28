"""Synthetic header context, partial cleanup and refusal at API boundary."""
import io,json,hashlib,zipfile,unittest,threading
from http.client import HTTPConnection
from xml.etree import ElementTree as ET
from cybshield import App,TOKEN,ThreadingHTTPServer,inspect_document,redact_docx_document,preview_docx_document,ScanError,make_csv
from docx_privacy import export,W,q

VALUES=['ФИО','ИНН','Номер заказа','Иванов Тест Тестович','000000000000','12345678901','Петров Тест Тестович','111111111111','00000042','Contact: a@example.invalid.']
def source():
    return export(VALUES,((((0,),(1,),(2,)),((3,),(4,),(5,)),((6,),(7,),(8,))),9))

def values(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:return [''.join(p.itertext()) for p in ET.fromstring(z.read('word/document.xml')).iter(q(W,'p'))]

class ContextTests(unittest.TestCase):
    def test_context_and_partial(self):
        blob=source();r=inspect_document(blob,'source.docx');cs=r['docx_content'];self.assertEqual(cs['matches'],5);self.assertEqual(cs['contextual_paragraphs'],4)
        self.assertEqual([x['paragraph'] for x in cs['choices']],[4,5,7,8,10]);self.assertEqual(cs['choices'][0]['location'],'paragraph:4/table:1/row:2/cell:1')
        for v in VALUES[3:]:
            if v not in ('12345678901','00000042'): self.assertNotIn(v,json.dumps(r,ensure_ascii=False));self.assertNotIn(v,make_csv([r]))
        self.assertEqual(preview_docx_document(blob,'source.docx',4)[0],b'[REDACTED]')
        partial,m=redact_docx_document(blob,'source.docx',[4,10]);self.assertEqual((m['removed_matches'],m['remaining_matches'],m['paragraphs']),(2,3,2));self.assertEqual(m['original_sha256'],hashlib.sha256(blob).hexdigest())
        self.assertEqual(values(partial),VALUES[:3]+['[REDACTED]']+VALUES[4:9]+['Contact: [REDACTED].'])
        self.assertEqual(inspect_document(partial,'partial.docx')['docx_content']['matches'],3)
        clean,m=redact_docx_document(blob,'source.docx');self.assertEqual(m['remaining_matches'],0);self.assertEqual(values(clean),VALUES[:3]+['[REDACTED]','[REDACTED]',VALUES[5],'[REDACTED]','[REDACTED]',VALUES[8],'Contact: [REDACTED].'])
        for choice in ([],[1],[5,5],[6],[0],[True],['4'],[999999]):
            with self.subTest(choice=choice),self.assertRaises(ScanError):redact_docx_document(blob,'source.docx',choice)
    def test_ambiguous_key_value_form_not_classified(self):
        b=export(['ФИО','Иванов Тест','Адрес','Неизвестно'],((((0,),(1,)),((2,),(3,))),))
        r=inspect_document(b,'key.docx');self.assertEqual(r['docx_content']['contextual_paragraphs'],0)
    def test_http_selection_digest_and_refusal(self):
        b=source();server=ThreadingHTTPServer(('127.0.0.1',0),App);server.slots=threading.BoundedSemaphore(2);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();conn=HTTPConnection('127.0.0.1',server.server_port,timeout=60)
        headers={'X-CybShield-Token':TOKEN,'X-File-Name':'context.docx','X-CybShield-SHA256':hashlib.sha256(b).hexdigest(),'X-CybShield-Review-Confirmed':'yes'}
        try:
            for choice,status in [('4,10',200),('4,4',422),('1',422),('',422),('04',422)]:
                conn.request('POST','/api/docx/redact',b,{**headers,'X-CybShield-Word-Selection':choice});r=conn.getresponse();out=r.read();self.assertEqual(r.status,status)
                if status==200:self.assertEqual(r.getheader('X-CybShield-Remaining-Matches'),'3');self.assertEqual(r.getheader('X-CybShield-Cleaned-SHA256'),hashlib.sha256(out).hexdigest())
        finally:conn.close();server.shutdown();server.server_close();thread.join()
