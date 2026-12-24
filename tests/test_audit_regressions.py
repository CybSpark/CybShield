"""Small synthetic regressions for the RC2 security audit."""
import csv
import hashlib
import io
import logging
import json
import struct
import unittest
import re
import tempfile
from pathlib import Path
from unittest.mock import patch
import zipfile

from cybshield import inspect_bytes, inspect_document, clean_metadata, make_csv, main, ScanError, MAX_PARTS
from test_cybshield import word, PROP
from pdf_inspector import _scan
from pypdf import PdfWriter, PdfReader


def corrupted_word(*, part="word/document.xml"):
    data = bytearray(word({"docProps/core.xml": f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Synthetic editor</dc:creator></cp:coreProperties>', "word/media/example.bin": b"synthetic"}))
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        offset = archive.getinfo(part).header_offset
    n, e = struct.unpack_from("<HH", data, offset + 26)
    data[offset + 30 + n + e] = 0xff  # Invalid compressed block in a tiny fixture.
    return bytes(data)


def incremental_pdf():
    initial = PdfWriter()
    initial.add_blank_page(width=100, height=100)
    initial.metadata = None
    original = io.BytesIO()
    initial.write(original)
    first = original.getvalue()
    edit = PdfWriter(io.BytesIO(first), incremental=True)
    edit.add_metadata({"/Title": "Synthetic ordinary revision"})
    updated = io.BytesIO()
    edit.write(updated)
    data = updated.getvalue()
    assert data.startswith(first) and len(data) > len(first)
    return data

def classic_incremental_pdf(*, warning=False):
    initial = PdfWriter()
    initial.add_blank_page(width=100, height=100)
    initial.metadata = None
    original = io.BytesIO()
    initial.write(original)
    first = original.getvalue()
    reader = PdfReader(io.BytesIO(first), strict=True)
    obj = int(reader.trailer["/Size"])
    root = reader.trailer.raw_get("/Root")
    prev = int(re.search(rb"startxref\s+(\d+)\s+%%EOF", first).group(1))
    prefix = f"{obj} 0 obj\n<< /Title (Synthetic ordinary revision) >>\nendobj\n".encode()
    xref = len(first) + len(prefix)
    zero = "" if warning else "0 1\n0000000000 65535 f \n"
    trailer = (f"xref\n{zero}{obj} 1\n{len(first):010d} 00000 n \n"
               f"trailer\n<< /Size {obj+1} /Root {root.idnum} {root.generation} R "
               f"/Info {obj} 0 R /Prev {prev} >>\nstartxref\n{xref}\n%%EOF\n").encode()
    return first + prefix + trailer

def hybrid_ambiguous_pdf():
    data = incremental_pdf()
    reader = PdfReader(io.BytesIO(data), strict=True)
    stream_offset = int(re.findall(rb"startxref\s+(\d+)\s+%%EOF",data)[-1])
    match = re.match(rb"(\d+)\s+(\d+)\s+obj",data[stream_offset:])
    assert match
    obj, gen = map(int, match.groups())
    root = reader.trailer.raw_get("/Root")
    size = int(reader.trailer["/Size"])
    # Synthetic supplementary-stream table with no independently verified
    # revision chain in the outer table.
    table = (f"xref\n0 1\n0000000000 65535 f \n{obj} 1\n{stream_offset:010d} {gen:05d} n \n"
             f"trailer\n<< /Size {size} /Root {root.idnum} {root.generation} R "
             f"/XRefStm {stream_offset} >>\nstartxref\n{len(data)}\n%%EOF\n").encode()
    return data + table


class AuditRegressionTest(unittest.TestCase):
    def test_archive_all_entries_and_canonical_names(self):
        for extra in (
            {f"dir{i}/": b"" for i in range(MAX_PARTS+1)},
            {"directory/": b"nonempty"},
            {"docProps/core.xml": "<unknown/>", "docProps/CORE.xml": "<unknown/>"},
            {"word//document2.xml": "<document/>"},
            {"word/./document2.xml": "<document/>"},
            {"word/document%2Exml": "<document/>"},
            {"word": b"overlapping file/directory"},
            {"../outside/": b""},
        ):
            with self.subTest(entries=len(extra)):
                source = word(extra)
                before = hashlib.sha256(source).hexdigest()
                self.assertEqual(inspect_bytes(source, "synthetic.docx")["status"], "incomplete")
                with self.assertRaises(ScanError):
                    clean_metadata(source, "synthetic.docx")
                self.assertEqual(hashlib.sha256(source).hexdigest(), before)

    def test_normal_streaming_zip_descriptor(self):
        class NonSeekable(io.BytesIO):
            def seek(self,*args,**kwargs): raise io.UnsupportedOperation
        out=NonSeekable()
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml","<Types/>")
            z.writestr("word/document.xml","<document/>")
        valid=out.getvalue()
        self.assertEqual(inspect_bytes(valid,"ordinary.docx")["status"],"no_findings")
        damaged=bytearray(valid)
        pos=damaged.index(b"PK\x07\x08")
        damaged[pos+4]^=1
        self.assertEqual(inspect_bytes(bytes(damaged),"ordinary.docx")["status"],"incomplete")

    def test_invalid_deflate_only_fixed_error(self):
        for part in ("word/document.xml", "word/media/example.bin"):
            with self.subTest(part=part):
                data = corrupted_word(part=part)
                r = inspect_bytes(data, "synthetic.docx")
                self.assertEqual(r["status"], "incomplete")
                with self.assertRaises(ScanError):
                    clean_metadata(data, "synthetic.docx")
        self.assertEqual(inspect_bytes(word(), "ordinary.docx")["status"], "no_findings")

    def test_csv_prefixes(self):
        for prefix in ("\t", "\r", "\n", " =", " +", " -", " @"):
            r = {"name": prefix+"synthetic.docx", "status":"review", "findings":[], "limitations":[]}
            value = list(csv.reader(io.StringIO(make_csv([r]))))[1][0]
            self.assertTrue(value.startswith("'"), repr(prefix))

    def test_incremental_xref_stream(self):
        for data in (incremental_pdf(),classic_incremental_pdf()):
            self.assertEqual(len(PdfReader(io.BytesIO(data), strict=True).pages), 1)
            findings, limits, _ = _scan(data)
            self.assertFalse(limits)
            self.assertIn("PDF_PREVIOUS_REVISION", {code for code, _, _ in findings})

    def test_parser_warning_and_hybrid_incomplete(self):
        old = logging.root.manager.disable
        try:
            logging.disable(logging.CRITICAL)
            findings, limits, _ = _scan(classic_incremental_pdf(warning=True))
            self.assertTrue(any("structural warning" in reason for reason in limits),limits)
            self.assertEqual(logging.root.manager.disable,logging.CRITICAL)
        finally:
            logging.disable(old)
        findings, limits, _ = _scan(hybrid_ambiguous_pdf())
        self.assertTrue(any("Hybrid PDF xref" in reason for reason in limits),limits)

    def test_memory_cap_fails_closed_before_parsing(self):
        from cybshield import _office_worker
        from pdf_inspector import _worker as pdf_worker
        from pdf_redact import _worker as redact_worker
        class Pipe:
            def send_bytes(self,message):
                size=struct.unpack_from("!I",message)[0]
                self.meta=json.loads(message[4:4+size])
            def close(self): pass
        for module,parser,worker,args in [
            ("cybshield","inspect_bytes",_office_worker,(b"synthetic","file.docx","inspect",None)),
            ("pdf_inspector","_scan",pdf_worker,(b"synthetic",)),
            ("pdf_redact","preview_page",redact_worker,(b"synthetic","preview",0)),
        ]:
            with patch(f"{module}.apply_memory_cap",return_value=False), patch(f"{module}.{parser}") as parse:
                pipe=Pipe()
                old=logging.root.manager.disable
                try:worker(*args,pipe)
                finally:logging.disable(old)
                parse.assert_not_called()
                self.assertIn("memory limit unavailable",str(pipe.meta))

    def test_worker_deadline_and_cli_continuation(self):
        with patch("cybshield.OFFICE_INSPECT_TIMEOUT",0):
            self.assertEqual(inspect_document(word(),"synthetic.docx")["status"],"incomplete")
        with tempfile.TemporaryDirectory() as tmp:
            good=Path(tmp)/"good.docx"; bad=Path(tmp)/"bad.docx"; report=Path(tmp)/"report.json"
            good.write_bytes(word());bad.write_bytes(corrupted_word())
            self.assertEqual(main(["scan",str(bad),str(good),"--out",str(report)]),2)
            import json
            self.assertEqual([r["status"] for r in json.loads(report.read_text())],["incomplete","no_findings"])

    def test_zip_claimed_size_and_case_inspection(self):
        data=bytearray(word())
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            part=archive.getinfo("word/document.xml")
            central=archive.start_dir
        while data[central:central+4]==b"PK\x01\x02":
            a,b,c=struct.unpack_from("<HHH",data,central+28)
            if data[central+46:central+46+a]==b"word/document.xml":
                struct.pack_into("<I",data,central+24,part.file_size-1)
                struct.pack_into("<I",data,part.header_offset+22,part.file_size-1)
                break
            central+=46+a+b+c
        self.assertEqual(inspect_bytes(bytes(data),"test.docx")["status"],"incomplete")
        # A conventional path's case variant remains visible to the scanner.
        from test_cybshield import W
        data=word({"word/HEADER1.XML":f'<w:hdr xmlns:w="{W}"><w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>Synthetic</w:t></w:r></w:p></w:hdr>'})
        self.assertIn("HIDDEN_TEXT",{f["code"] for f in inspect_bytes(data,"test.docx")["findings"]})
        metadata=f'<cp:coreProperties xmlns:cp="{PROP}" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Synthetic editor</dc:creator></cp:coreProperties>'
        data=word({"docProps/%63ore.xml":metadata})
        self.assertIn("AUTHOR",{f["code"] for f in inspect_bytes(data,"test.docx")["findings"]})
        with self.assertRaises(ScanError):
            clean_metadata(data,"test.docx")

