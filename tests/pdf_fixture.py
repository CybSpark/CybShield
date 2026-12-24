"""Generated, entirely synthetic PDF fixtures for read-only inspection tests."""
import io
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, TextStringObject
from pypdf.annotations import Link, Text

PRIVATE = "DEMO_PRIVATE_PDF_SENTINEL"
URL = "https://example.invalid/" + PRIVATE


def synthetic_pdf(*, marked=True, encrypted=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    if marked:
        writer.add_metadata({"/Author": PRIVATE, "/Title": PRIVATE, "/Keywords": PRIVATE})
        writer.add_attachment(PRIVATE + ".txt", PRIVATE.encode())
        writer.root_object[NameObject("/OpenAction")] = writer._add_object(DictionaryObject({
            NameObject("/S"): NameObject("/JavaScript"),
            NameObject("/JS"): TextStringObject("/* " + PRIVATE + " - synthetic marker only */"),
        }))
        writer.add_annotation(page, Text(rect=(0, 0, 1, 1), text=PRIVATE))
        writer.add_annotation(page, Link(rect=(0, 0, 1, 1), url=URL))
        xmp = DecodedStreamObject()
        xmp.set_data(("<synthetic>" + PRIVATE + "</synthetic>").encode())
        xmp.update({NameObject("/Type"): NameObject("/Metadata"), NameObject("/Subtype"): NameObject("/XML")})
        writer.root_object[NameObject("/Metadata")] = writer._add_object(xmp)
        field = DictionaryObject({NameObject("/FT"): NameObject("/Tx"), NameObject("/T"): TextStringObject(PRIVATE)})
        writer.root_object[NameObject("/AcroForm")] = writer._add_object(DictionaryObject({
            NameObject("/Fields"): ArrayObject([writer._add_object(field)]),
            NameObject("/XFA"): TextStringObject(PRIVATE),
        }))
        writer.root_object[NameObject("/OCProperties")] = DictionaryObject({NameObject("/OCGs"): ArrayObject()})
    else:
        writer.metadata = None
    if encrypted:
        writer.encrypt("synthetic-test-password")
    b = io.BytesIO()
    writer.write(b)
    return b.getvalue()


MAIL = "synthetic-person@example.invalid"


def text_pdf():
    writer=PdfWriter()
    page=writer.add_blank_page(width=400,height=200)
    font=DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")]=DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
    stream=DecodedStreamObject()
    stream.set_data(f"BT /F1 14 Tf 10 100 Td ({MAIL}) Tj ET".encode())
    page[NameObject("/Contents")]=writer._add_object(stream)
    b=io.BytesIO();writer.write(b);return b.getvalue()

