"""Verification of raster output using entirely synthetic PDF data."""
import hashlib
import io
import json
import threading
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

from PIL import Image,ImageDraw
from pypdf import PdfReader
from pdf_fixture import MAIL,text_pdf,synthetic_pdf
from test_audit_regressions import incremental_pdf, classic_incremental_pdf
from pdf_redact import preview_page,raster_redact,RedactError
from cybshield import App,ThreadingHTTPServer,TOKEN

RECT=[0,5,155,650,245]


class RasterRedactionTest(unittest.TestCase):
    def test_lossless_pixel_replacement_and_no_original_objects(self):
        data=text_pdf();before=hashlib.sha256(data).hexdigest()
        preview,meta=preview_page(data,0)
        self.assertEqual((meta["width"],meta["height"]),(800,400))
        image=Image.open(io.BytesIO(preview)).convert("RGB")
        expected=image.copy();ImageDraw.Draw(expected).rectangle((5,155,649,244),fill=(0,0,0))
        out,report=raster_redact(data,[RECT])
        self.assertEqual(hashlib.sha256(data).hexdigest(),before)
        self.assertEqual(hashlib.sha256(out).hexdigest(),report["sha256"])
        self.assertNotIn(MAIL.encode(),out)
        reader=PdfReader(io.BytesIO(out),strict=True)
        self.assertEqual(set(reader.root_object.keys()),{"/Type","/Pages"})
        self.assertNotIn("/Info",reader.trailer)
        self.assertEqual(reader.pages[0].extract_text(),"")
        raw=reader.pages[0]["/Resources"]["/XObject"]["/Im0"].get_data()
        self.assertEqual(raw,expected.tobytes())
        actual=Image.frombytes("RGB",image.size,raw)
        self.assertEqual(actual.crop((5,155,650,245)).getextrema(),((0,0),(0,0),(0,0)))
        self.assertEqual(actual.crop((0,0,800,150)).tobytes(),image.crop((0,0,800,150)).tobytes())

    def test_rotated_and_multi_page_copy(self):
        from pypdf import PdfWriter
        source=PdfReader(io.BytesIO(text_pdf()))
        writer=PdfWriter()
        writer.add_page(source.pages[0]).rotate(90)
        writer.add_blank_page(width=200,height=100)
        writer.metadata=None
        b=io.BytesIO();writer.write(b);data=b.getvalue()
        png,meta=preview_page(data,0)
        self.assertEqual((meta["pages"],meta["width"],meta["height"]),(2,400,800))
        out,report=raster_redact(data,[[0,0,0,200,600],[1,0,0,100,100]])
        r=PdfReader(io.BytesIO(out))
        self.assertEqual(len(r.pages),2)
        for page in r.pages:
            self.assertEqual(page.extract_text(),"")
        im=r.pages[0]["/Resources"]["/XObject"]["/Im0"]
        self.assertEqual((int(im["/Width"]),int(im["/Height"])),(400,800))

    def test_coordinates_fail_closed(self):
        for rects in [[],[[1,0,0,100,100]],[[0,-1,0,100,100]],[[0,0,0,801,400]],[[0,0,0,1,1]],[[0,False,0,10,10]],[[0,0,0,10.5,10]]]:
            with self.subTest(rects=rects), self.assertRaises(RedactError):
                raster_redact(text_pdf(),rects)

    def test_api_authorization_and_refusal(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),App)
        server.slots=threading.BoundedSemaphore(2)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            def request(path,data,extra,token=TOKEN):
                return urlopen(Request(base+path,data=data,headers={
                    "X-CybShield-Token":token,"X-File-Name":"synthetic.pdf",
                    "X-CybShield-SHA256":hashlib.sha256(data).hexdigest(),**extra}),timeout=75)
            data=text_pdf()
            with request("/api/pdf/preview",data,{"X-CybShield-Page":"0"}) as r:
                self.assertEqual(r.headers["Content-Type"],"image/png")
                self.assertEqual(r.headers["X-CybShield-Pages"],"1")
                self.assertTrue(r.read().startswith(b"\x89PNG"))
            with request("/api/pdf/redact",data,{"X-CybShield-Rectangles":json.dumps([RECT]),"X-CybShield-Review-Confirmed":"yes"}) as r:
                out=r.read();self.assertEqual(r.headers["X-CybShield-Cleaned-SHA256"],hashlib.sha256(out).hexdigest())
                self.assertNotIn(MAIL.encode(),out)
            for path,body,extra,token,code in [
                ("/api/pdf/redact",data,{"X-CybShield-Rectangles":json.dumps([RECT])},TOKEN,422),
                ("/api/pdf/preview",synthetic_pdf(),{"X-CybShield-Page":"0"},TOKEN,422),
                ("/api/pdf/preview",synthetic_pdf(encrypted=True),{"X-CybShield-Page":"0"},TOKEN,422),
                ("/api/pdf/preview",incremental_pdf(),{"X-CybShield-Page":"0"},TOKEN,422),
                ("/api/pdf/redact",incremental_pdf(),{"X-CybShield-Rectangles":json.dumps([[0,0,0,5,5]]),"X-CybShield-Review-Confirmed":"yes"},TOKEN,422),
                ("/api/pdf/preview",classic_incremental_pdf(),{"X-CybShield-Page":"0"},TOKEN,422),
                ("/api/pdf/redact",classic_incremental_pdf(),{"X-CybShield-Rectangles":json.dumps([[0,0,0,5,5]]),"X-CybShield-Review-Confirmed":"yes"},TOKEN,422),
                ("/api/pdf/preview",data,{"X-CybShield-Page":"0"},"bad",403),
            ]:
                with self.assertRaises(HTTPError) as err:
                    request(path,body,extra,token)
                self.assertEqual(err.exception.code,code)
        finally:
            server.shutdown();thread.join();server.server_close()
