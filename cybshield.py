"""CybShield — local Office/PDF privacy preflight and optional Office metadata cleanup."""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import contextlib
import csv
import hashlib
import hmac
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import socket
import sys
import threading
import time
import struct
import unicodedata
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as _ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from xml.dom import minidom
from xml.parsers.expat import ExpatError
import zipfile
from multiprocessing import freeze_support
from pdf_inspector import inspect_pdf
from pii_patterns import count_units, count_patterns, MAX_TEXT_CHARS, MAX_TEXT_UNITS, PiiScanner, PII_BACKENDS, validate_backend, backend_report
from pii_native import backend_name
import xlsx_privacy
import docx_privacy
from pdf_redact import run_redaction, RedactError
from worker_limits import apply_memory_cap, call_worker, send_result, WorkerError

VERSION = "1.0.0-rc.5"
WEB = Path(__file__).parent / "web"
MAX_FILE = 32 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_XML = 8 * 1024 * 1024
MAX_PARTS = 4096
MAX_FINDINGS = 5000
MAX_DETAIL_LOCATIONS = 2000
MAX_DETAILS_PER_FINDING = 100
OFFICE_MEMORY = 1024 * 1024 * 1024
OFFICE_INSPECT_TIMEOUT = 30
OFFICE_CLEAN_TIMEOUT = 90
UPLOAD_TIMEOUT = 20
MAX_COMPARISON = 64 * 1024
TOKEN = secrets.token_urlsafe(32)
BOOL_TRUE = {"1", "true", "on"}
BOOL_FALSE = {"0", "false", "off"}
FORMATS = {
    ".docx": ("Word", "word/document.xml"), ".docm": ("Word", "word/document.xml"),
    ".xlsx": ("Excel", "xl/workbook.xml"), ".xlsm": ("Excel", "xl/workbook.xml"),
    ".pptx": ("PowerPoint", "ppt/presentation.xml"), ".pptm": ("PowerPoint", "ppt/presentation.xml"),
    ".pdf": ("PDF", "")
}
RULES = {
    "PII_EMAIL": ("review", "Possible email address (value omitted)", "Возможный адрес электронной почты (значение скрыто)"),
    "PII_PHONE": ("review", "Possible Russian phone number (value omitted)", "Возможный номер телефона РФ (значение скрыто)"),
    "PII_SNILS": ("high", "Possible SNILS (format/label match)", "Возможный СНИЛС (формат/метка)"),
    "PII_INN": ("high", "Possible labeled INN", "Возможный ИНН (по метке)"),
    "PII_FIO": ("review", "Possible labeled full name", "Возможное ФИО (по метке)"),
    "PII_BIRTHDATE": ("review", "Possible labeled date of birth", "Возможная дата рождения (по метке)"),
    "PII_PASSPORT": ("high", "Possible labeled passport number", "Возможный номер паспорта (по метке)"),
    "PII_OMS": ("high", "Possible labeled OMS policy number", "Возможный номер полиса ОМС (по метке)"),
    "PII_CARD": ("high", "Possible payment-card number (Luhn match)", "Возможный номер карты (контрольная сумма)"),
    "PDF_TEXT_UNAVAILABLE": ("review", "No extractable page text (OCR not performed)", "Текст страницы недоступен (OCR не выполнялся)"),
    "AUTHOR": ("review", "Author / document properties", "Автор / свойства документа"),
    "CUSTOM_PROPERTIES": ("review", "Custom document properties", "Пользовательские свойства"),
    "COMMENT_PART": ("high", "Comment data part", "Блок комментариев"),
    "TRACKED_CHANGES": ("high", "Tracked revision markers", "Метки исправлений"),
    "HIDDEN_TEXT": ("high", "Hidden text formatting", "Скрытый текст"),
    "HIDDEN_SHEET": ("high", "Hidden or very hidden worksheet", "Скрытый или очень скрытый лист"),
    "HIDDEN_ROW": ("high", "Hidden spreadsheet row", "Скрытая строка"),
    "HIDDEN_COLUMN": ("high", "Hidden spreadsheet column range", "Диапазон скрытых столбцов"),
    "PIVOT_CACHE": ("high", "Pivot cache data or definition", "Кэш / описание сводной таблицы"),
    "EXTERNAL_WORKBOOK": ("high", "External workbook link or connection", "Внешняя книга или подключение"),
    "HIDDEN_SLIDE": ("high", "Hidden slide", "Скрытый слайд"),
    "SPEAKER_NOTES": ("review", "Speaker notes part", "Заметки докладчика"),
    "EXTERNAL_REL": ("review", "External relationship (target omitted)", "Внешняя связь (адрес не выводится)"),
    "EXTERNAL_HYPERLINK": ("review", "External hyperlink (target omitted)", "Внешняя гиперссылка (адрес не выводится)"),
    "EMBEDDED": ("high", "Embedded file or OLE / ActiveX object", "Встроенный файл или объект OLE / ActiveX"),
    "VBA": ("high", "VBA project or macro-enabled format", "Проект VBA / формат с макросами"),
    "CUSTOM_XML": ("review", "Custom XML data part", "Пользовательский XML"),
    "MEDIA": ("review", "Embedded media (metadata/content not inspected)", "Встроенные медиа (содержимое и EXIF не проверены)"),
    "PDF_PROPERTIES": ("review", "Document information properties (values omitted)", "Свойства документа (значения скрыты)"),
    "PDF_XMP": ("review", "XMP or metadata stream (content not inspected)", "XMP или блок метаданных (содержимое не проверено)"),
    "PDF_ATTACHMENT": ("high", "Embedded or associated file indicator", "Признак встроенного или связанного файла"),
    "PDF_ANNOTATION": ("review", "Annotation entries (comments, links or widgets)", "Аннотации (комментарии, ссылки или виджеты)"),
    "PDF_FORM": ("review", "Interactive form or form field", "Интерактивная форма или поле"),
    "PDF_XFA": ("high", "XFA form data", "Данные формы XFA"),
    "PDF_AUTO_ACTION": ("review", "Open/additional action entry (may be navigation)", "Действие при открытии или событии (возможно переход)"),
    "PDF_JAVASCRIPT": ("high", "JavaScript indicator (not executed)", "Признак JavaScript (не выполнялся)"),
    "PDF_EXTERNAL_LINK": ("review", "URI link (destination omitted)", "Внешняя ссылка (адрес скрыт)"),
    "PDF_EXTERNAL_ACTION": ("high", "External launch, file or form action", "Внешний запуск, файловое или формовое действие"),
    "PDF_ACTIVE_MEDIA": ("high", "Interactive media indicator", "Признак интерактивного медиа"),
    "PDF_LAYERS": ("review", "Optional-content layers (visibility not evaluated)", "Слои с управляемой видимостью (не вычислялась)"),
    "PDF_PRIVATE_DATA": ("review", "Application-private data indicator", "Признак служебных данных приложения"),
    "PDF_SIGNATURE": ("info", "Digital signature indicator (not validated)", "Признак электронной подписи (не проверялась)"),
    "PDF_PREVIOUS_REVISION": ("review", "Prior revision indicator (not reconstructed)", "Признак предыдущей редакции (не восстанавливалась)"),
    "PDF_ENCRYPTED": ("high", "Encrypted PDF (content not inspected)", "Зашифрованный PDF (содержимое не проверено)"),
    "SIGNATURE": ("info", "Digital signature part (not validated)", "Блок электронной подписи (не проверена)")
}

RULES.update({code:("high", en, ru) for code,(en,ru) in xlsx_privacy.CATEGORY_TITLES.items()})
RULES.update({code:("high", en, ru) for code,(en,ru) in docx_privacy.COLUMN_TITLES.items()})


class ScanError(Exception):
    """Unsupported, corrupt, or outside explicit resource limits."""


# OOXML uses ordinary single-disk ZIP records. Validate the central directory
# BEFORE ZipFile allocates a ZipInfo for each entry. ZIP64 and nonstandard
# compression are unnecessary within our explicit limits and are refused.
def canonical_part(name):
    is_dir = name.endswith("/")
    segments = name[:-1].split("/") if is_dir else name.split("/")
    canonical = []
    for segment in segments:
        if not segment or re.search(r"%(?![0-9a-fA-F]{2})", segment):
            raise ScanError("Noncanonical archive path.")
        try:
            decoded = unquote(segment, errors="strict")
        except UnicodeError as exc:
            raise ScanError("Unsupported archive path encoding.") from exc
        if (decoded in {".", ".."} or decoded[-1:] in {".", " "}
                or any(c in decoded for c in "/\\:")
                or any(ord(c) < 32 or ord(c) == 127 for c in decoded)
                or re.search(r"%[0-9a-fA-F]{2}", decoded)):
            raise ScanError("Noncanonical archive path.")
        canonical.append(unicodedata.normalize("NFC", decoded).casefold())
    return "/".join(canonical), is_dir


def preflight_zip(data):
    if len(data) > MAX_FILE:
        raise ScanError("File exceeds the compressed size limit.")
    end = data.rfind(b"PK\x05\x06", max(0, len(data) - 65557))
    if end < 0 or end + 22 > len(data):
        raise ScanError("Invalid archive end record.")
    disk, cd_disk, disk_count, count, size, offset, comment = struct.unpack_from("<4H2IH", data, end + 4)
    if (disk or cd_disk or disk_count != count or count == 0xffff
            or size == 0xffffffff or offset == 0xffffffff
            or end + 22 + comment != len(data) or offset + size != end):
        raise ScanError("Unsupported multidisk, ZIP64 or nonstandard archive structure.")
    if not 1 <= count <= MAX_PARTS:
        raise ScanError("Archive entry count exceeds limit.")
    total = 0
    pos = offset
    records = []
    seen = {}
    ranges = []
    for _ in range(count):
        if pos + 46 > end or data[pos:pos+4] != b"PK\x01\x02":
            raise ScanError("Invalid archive directory record.")
        fields = struct.unpack_from("<4s6H3I5H2I", data, pos)
        _, _, _, flags, method, _, _, crc, packed, expanded, nl, xl, cl, disk, _, _, local_offset = fields
        next_pos = pos + 46 + nl + xl + cl
        if next_pos > end or not nl or disk or 0xffffffff in (packed, expanded, local_offset):
            raise ScanError("Invalid or unsupported archive directory entry.")
        raw_name = data[pos+46:pos+46+nl]
        try:
            name = raw_name.decode("utf-8" if flags & 0x800 else "cp437")
        except UnicodeError as exc:
            raise ScanError("Unsupported archive filename encoding.") from exc
        key, is_dir = canonical_part(name)
        if key in seen:
            raise ScanError("Duplicate or canonically conflicting archive names.")
        seen[key] = is_dir
        if flags & ~(0x800 | 0x8 | 0x6) or method not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ScanError("Encrypted or unsupported archive compression.")
        total += expanded
        if total > MAX_EXPANDED or (is_dir and expanded):
            raise ScanError("Expanded package limit or nonempty directory entry.")
        if local_offset + 30 > offset or data[local_offset:local_offset+4] != b"PK\x03\x04":
            raise ScanError("Invalid local archive header.")
        _, _, local_flags, local_method, _, _, local_crc, local_packed, local_expanded, local_nl, local_xl = struct.unpack_from("<4s5H3I2H", data, local_offset)
        start = local_offset + 30 + local_nl + local_xl
        if (local_flags != flags or local_method != method or local_nl != nl
                or data[local_offset+30:local_offset+30+local_nl] != raw_name
                or start + packed > offset or 0xffffffff in (local_packed, local_expanded)
                or (not flags & 8 and (local_crc, local_packed, local_expanded) != (crc, packed, expanded))):
            raise ScanError("Inconsistent local archive header.")
        end_record = start + packed
        if flags & 8:
            # Sequential ZIP writers use an optional signed data descriptor.
            # Require exactly one size/CRC interpretation before the next record.
            if any(actual not in (0,expected) for actual,expected in
                   zip((local_crc, local_packed, local_expanded),(crc,packed,expanded))):
                raise ScanError("Inconsistent ZIP data descriptor header.")
            matches = []
            for skip in (0,4):
                if skip and data[end_record:end_record+4] != b"PK\x07\x08":
                    continue
                if end_record+skip+12 <= offset and struct.unpack_from("<3I",data,end_record+skip) == (crc,packed,expanded):
                    matches.append(end_record+skip+12)
            if len(matches) != 1:
                raise ScanError("Invalid or ambiguous ZIP data descriptor.")
            end_record = matches[0]
        ranges.append((local_offset, end_record))
        records.append((name, packed, expanded, flags, method, crc, local_offset))
        pos = next_pos
    if pos != end:
        raise ScanError("Archive directory count or size mismatch.")
    ranges.sort()
    if ranges[0][0] != 0 or any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        raise ScanError("Overlapping or prefixed archive entries.")
    for key in seen:
        parents = key.split("/")[:-1]
        if any(seen.get("/".join(parents[:i])) is False for i in range(1, len(parents)+1)):
            raise ScanError("Archive file conflicts with a directory.")
    return records


def verify_zip_payloads(data, records):
    # ZipExtFile may stop at a claimed uncompressed length. Verify raw
    # streams to their real end without allocating the whole expanded part.
    for _, packed, expanded, _, method, expected_crc, offset in records:
        nl, xl = struct.unpack_from("<HH", data, offset + 26)
        start = offset + 30 + nl + xl
        size = 0
        crc = 0
        decoder = zlib.decompressobj(-15) if method == zipfile.ZIP_DEFLATED else None
        def account(chunk):
            nonlocal size, crc
            size += len(chunk)
            if size > expanded:
                raise ScanError("Archive expanded-size claim is inconsistent.")
            crc = zlib.crc32(chunk, crc)
        for i in range(start, start + packed, 65536):
            chunk = data[i:min(i+65536,start+packed)]
            if decoder is None:
                account(chunk)
            else:
                while chunk:
                    before = len(chunk)
                    result = decoder.decompress(chunk, min(1024*1024,expanded-size+1))
                    account(result)
                    if decoder.unused_data or (decoder.eof and min(i+65536,start+packed) < start+packed):
                        raise ScanError("Unexpected trailing compression stream data.")
                    chunk = decoder.unconsumed_tail
                    if len(chunk) == before and not result:
                        raise ScanError("Archive decoder could not make progress.")
        if decoder is not None and not decoder.eof:
            raise ScanError("Truncated compression stream.")
        if size != expanded or crc != expected_crc:
            raise ScanError("Archive payload integrity verification failed.")


ARCHIVE_ERRORS = (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, ValueError, EOFError, zlib.error, struct.error)


@contextlib.contextmanager
def checked_archive(data, *, verify_payload=True):
    try:
        records = preflight_zip(data)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            actual = [(i.orig_filename, i.compress_size, i.file_size, i.flag_bits, i.compress_type, i.CRC, i.header_offset)
                      for i in archive.infolist()]
            if actual != records:
                raise ScanError("Archive directory interpretation mismatch.")
            # Check every payload's CRC/decoder in bounded chunks (not its contents).
            # This also refuses corruption in media or other otherwise uninspected parts.
            if verify_payload:
                verify_zip_payloads(data, records)
            yield archive
    except ARCHIVE_ERRORS as exc:
        raise ScanError("Cannot safely read Office ZIP package (unsupported, corrupted or encrypted).") from exc


def local(name):
    return name.rsplit("}", 1)[-1]


def attr(node, name, default=None):
    return next((v for k, v in node.attrib.items() if local(k) == name), default)


def true(value):
    return str(value).lower() in BOOL_TRUE


def not_false(value):
    return value is None or str(value).lower() not in BOOL_FALSE


def xml_text(data):
    """Decode bounded XML and reject DTDs/entities before parsing."""
    if len(data) > MAX_XML:
        raise ScanError("XML part exceeds the size limit.")
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = data.decode("utf-16")
        elif data.startswith(b"<\x00"):
            text = data.decode("utf-16-le")
        elif data.startswith(b"\x00<"):
            text = data.decode("utf-16-be")
        else:
            text = data.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ScanError("Unsupported XML encoding.") from exc
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, flags=re.I):
        raise ScanError("DTD or entity declarations are not allowed.")
    return text


def xml(data):
    try:
        return ET.fromstring(xml_text(data))
    except ET.ParseError as exc:
        raise ScanError("Invalid XML.") from exc


def file_name(name):
    # No absolute paths appear in reports. Filenames themselves may be sensitive.
    clean = str(name).replace("\\", "/").split("/")[-1][:255]
    return clean or "document"


def classify_part(name):
    lower = name.lower()
    if lower.startswith("_xmlsignatures/"):
        return "SIGNATURE"
    if re.match(r"^(word|xl|ppt)/(?:embeddings|activex)/", lower):
        return "EMBEDDED"
    if re.match(r"^(word|xl|ppt)/media/", lower):
        return "MEDIA"
    if "vbaproject.bin" in lower:
        return "VBA"
    if lower.startswith("customxml/") and not lower.endswith(".rels"):
        return "CUSTOM_XML"
    if re.match(r"^(word/comments[^/]*|xl/(?:comments[^/]*|threadedComments/[^/]+)|ppt/comments/[^/]+)\.xml$", name, flags=re.I):
        return "COMMENT_PART"
    if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", name, flags=re.I):
        return "SPEAKER_NOTES"
    if re.fullmatch(r"xl/pivotCache/[^/]+\.xml", name, flags=re.I):
        return "PIVOT_CACHE"
    if re.fullmatch(r"xl/(?:externalLinks/[^/]+|connections)\.xml", name, flags=re.I):
        return "EXTERNAL_WORKBOOK"
    return None



def text_part(name):
    """Explicit supported text parts; no arbitrary embedded content or links."""
    name = name.lower()
    return bool(name in {"docprops/core.xml", "docprops/app.xml", "docprops/custom.xml", "xl/sharedstrings.xml"}
                or re.fullmatch(r"word/(?:document|header\d+|footer\d+|footnotes|endnotes|comments[^/]*)\.xml", name)
                or re.fullmatch(r"xl/(?:worksheets/sheet\d+|comments[^/]*|threadedcomments/[^/]+)\.xml", name)
                or re.fullmatch(r"ppt/(?:slides/slide\d+|notesslides/notesslide\d+|comments/[^/]+)\.xml", name))


def unit_runs(node, accepted, stop):
    """Skip nested text units, which the outer traversal handles separately."""
    todo=list(reversed(list(node)))
    while todo:
        child=todo.pop()
        tag=local(child.tag)
        if tag in stop:
            continue
        if tag in accepted and child.text:
            yield child.text
        todo.extend(reversed(list(child)))


def text_units(root, name, *, locations=False):
    """Independent paragraphs/cells/properties; join split runs inside one unit."""
    name = name.lower()
    if name.startswith("docprops/"):
        for node in root.iter():
            if len(node)==0 and node.text:
                yield node.text
        return
    if name.startswith("word/") or name.startswith("ppt/"):
        para=comment=0
        for node in root.iter():
            if local(node.tag) == "p":
                # Run splits must not hide an identifier. Deleted text is also reviewed.
                para+=1
                value="".join(unit_runs(node, {"t","delText","instrText"},{"p"}))
                yield (value,f"paragraph:{para}") if locations else value
            elif local(node.tag) in {"comment", "cm"}:
                comment+=1
                for value in unit_runs(node, {"text"},{"comment","cm","p"}):
                    yield (value,f"comment:{comment}") if locations else value
        return
    if name == "xl/sharedstrings.xml":
        for node in root.iter():
            if local(node.tag) == "si":
                yield "".join(unit_runs(node, {"t"},{"si"}))
    elif "/worksheets/" in name:
        for node in root.iter():
            if local(node.tag) == "c":
                inline="".join(unit_runs(node, {"t"},{"c"}))
                if inline:
                    yield inline
                elif node.get("t") != "s":
                    for n in node:
                        if local(n.tag)=="v" and n.text:
                            yield n.text
    else:
        for node in root.iter():
            if local(node.tag) in {"t","text"} and node.text:
                yield node.text


def inspect_bytes(data, name, *, pii_backend="shadow"):
    """Report only rule names, counts and package locations, never document values."""
    mode=validate_backend(pii_backend)
    name = file_name(name)
    ext = Path(name).suffix.lower()
    family, main = FORMATS.get(ext, ("Unknown", ""))
    result = {"name": name, "format": family, "sha256": hashlib.sha256(data).hexdigest(),
              "bytes": len(data), "version": VERSION, "status": "incomplete",
              "findings": [], "limitations": [], "parts_inspected": 0, "pii_backend":backend_report(mode)}
    if ext == ".xlsx":
        result["xlsx_content"] = {"eligible":False,"cells":0,"categories":{},"sheets":0,"reason":"unavailable","blockers":["unsupported_package"],"recovery":None}
    if ext == ".docx":
        result["docx_content"] = {"eligible":False,"matches":0,"paragraphs":0,"reason":"unsupported_structure"}
    findings = Counter()
    detail_locations={}
    detail_totals=Counter()
    detail_stored=0
    limits = set()
    text_chars = 0
    text_limit = False
    scanner=None

    def add(rule, location, count=1):
        if count:
            if len(findings) < MAX_FINDINGS or (rule, location) in findings:
                findings[(rule, location)] += count
            else:
                limits.add("Finding limit reached; results are incomplete.")

    def add_detail(code, location, detail):
        nonlocal detail_stored
        key=(code,location)
        detail_totals[key]+=1
        if detail_stored<MAX_DETAIL_LOCATIONS and len(detail_locations.get(key,()))<MAX_DETAILS_PER_FINDING:
            detail_locations.setdefault(key,[]).append(detail)
            detail_stored+=1

    def finish():
        for (code, location), count in sorted(findings.items(), key=lambda p: ({"high": 0, "review": 1, "info": 2}[RULES[p[0][0]][0]], p[0])):
            severity, en, ru = RULES[code]
            item={"code": code, "severity": severity, "title": en, "title_ru": ru, "location": location, "count": count}
            key=(code,location)
            if detail_totals[key]:
                item["detail_locations"]=detail_locations.get(key,[])
                item["detail_locations_total"]=detail_totals[key]
            result["findings"].append(item)
        result["limitations"] = sorted(limits)
        if scanner is not None:
            result["pii_backend"]=scanner.report()
            scanner.close()
        if limits:
            result["status"] = "incomplete"
        elif any(f["severity"] in {"high", "review"} for f in result["findings"]):
            result["status"] = "review"
        else:
            result["status"] = "no_findings"
        return result

    if ext not in FORMATS:
        limits.add("Unsupported file type. Use DOCX/DOCM, XLSX/XLSM, PPTX/PPTM or PDF.")
        return finish()
    if len(data) > MAX_FILE:
        limits.add("File exceeds the compressed size limit.")
        return finish()
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            limits.add("Invalid PDF header.")
            return finish()
        # PDF has its own disposable parser; it intentionally retains the
        # guarded reference path in this preview, irrespective of requested mode.
        pdf_findings, pdf_limits, parts = inspect_pdf(data)
        result["pii_backend"]=backend_report(mode,"reference-checked" if parts else "not-run",reason="pdf-reference-only")
        for code, loc, count in pdf_findings:
            add(code, loc, count)
        limits.update(pdf_limits)
        result["parts_inspected"] = parts
        return finish()
    scanner=PiiScanner(mode,prefetch_spans=ext==".docx")
    try:
        with checked_archive(data) as archive:
            parts = [i for i in archive.infolist() if not i.is_dir()]
            known = {canonical_part(i.filename)[0]: i for i in parts}
            if "[content_types].xml" not in known or main not in known:
                raise ScanError("Office package is missing expected main parts.")
            if ext in {".docm", ".xlsm", ".pptm"}:
                add("VBA", "File format")
            for part in parts:
                n = canonical_part(part.filename)[0]
                label = classify_part(n)
                # Location is bounded, escaped by the UI and never dereferenced.
                loc = part.filename[:180]
                if label:
                    add(label, loc)
                is_xml = n == "[content_types].xml" or n.endswith((".xml", ".rels"))
                relevant = (n == "[content_types].xml" or n.endswith(".rels") or
                    n in {"docprops/core.xml", "docprops/app.xml", "docprops/custom.xml", "word/styles.xml", main} or
                    re.fullmatch(r"word/(?:header\d+|footer\d+|footnotes|endnotes)\.xml", n) or
                    re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n) or
                    re.fullmatch(r"ppt/slides/slide\d+\.xml", n) or text_part(n))
                if not is_xml or not (relevant or text_part(n)):
                    continue
                if part.file_size > MAX_XML:
                    limits.add("An inspected XML part exceeds the size limit.")
                    continue
                try:
                    with archive.open(part) as f:
                        blob = f.read(MAX_XML + 1)
                    root = xml(blob)
                except (ScanError, *ARCHIVE_ERRORS):
                    limits.add("One or more required XML parts could not be inspected.")
                    continue
                result["parts_inspected"] += 1
                if n == main and local(root.tag) != {"Word":"document","Excel":"workbook","PowerPoint":"presentation"}[family]:
                    limits.add("Unexpected Office main document structure.")
                    continue
                if text_part(n) and not text_limit:
                    if n.startswith(("word/","ppt/")):
                        candidates=Counter()
                        scanned=0
                        capped=False
                        for index,(value,detail) in enumerate(text_units(root,n,locations=True)):
                            if index>=MAX_TEXT_UNITS or text_chars+scanned+len(value)>MAX_TEXT_CHARS:
                                capped=True
                                break
                            scanned+=len(value)
                            for code,count in count_patterns(value,scanner=scanner).items():
                                candidates[code]+=count
                                add_detail(code,loc,detail)
                    else:
                        candidates, scanned, capped = count_units(text_units(root,n), max_chars=MAX_TEXT_CHARS-text_chars,scanner=scanner)
                    text_chars+=scanned
                    for code, count in candidates.items():
                        add(code, loc, count)
                    if capped:
                        text_limit=True
                        limits.add("Pattern inspection text limit reached; remaining text not inspected.")
                nodes = list(root.iter())
                if n == "[content_types].xml":
                    if local(root.tag) != "Types":
                        limits.add("Unexpected package content-type manifest.")
                    for node in nodes:
                        ctype = str(attr(node, "ContentType", "")).lower()
                        if "macroenabled" in ctype or "vbaproject" in ctype:
                            add("VBA", "Content type manifest")
                elif n.endswith(".rels"):
                    for node in nodes:
                        if local(node.tag) == "Relationship" and str(attr(node, "TargetMode", "")).lower() == "external":
                            kind = str(attr(node, "Type", "")).lower()
                            add("EXTERNAL_HYPERLINK" if kind.endswith("/hyperlink") else "EXTERNAL_REL", loc)
                elif n in {"docprops/core.xml", "docprops/app.xml"}:
                    for node in nodes:
                        field = local(node.tag)
                        if field in {"creator", "lastModifiedBy", "company", "Company", "Manager", "title", "subject", "description", "keywords", "lastPrinted", "template", "Template"} and (node.text or "").strip():
                            add("AUTHOR", loc)
                            add_detail("AUTHOR",loc,"property:"+field)
                elif n == "docprops/custom.xml":
                    add("CUSTOM_PROPERTIES", loc, sum(local(node.tag) == "property" for node in nodes))
                elif family == "Word":
                    for node in nodes:
                        key = local(node.tag)
                        if key in {"ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange", "tblPrChange", "tcPrChange", "sectPrChange", "trPrChange"}:
                            add("TRACKED_CHANGES", loc)
                        if key in {"vanish", "webHidden", "specVanish"} and not_false(attr(node, "val")):
                            add("HIDDEN_TEXT", loc)
                    paragraph=0
                    for p in (item for item in nodes if local(item.tag)=="p"):
                        paragraph+=1
                        found=set()
                        todo=list(p)
                        while todo:
                            item=todo.pop()
                            key=local(item.tag)
                            if key=="p":
                                continue
                            if key in {"ins","del","moveFrom","moveTo","rPrChange","pPrChange","tblPrChange","tcPrChange","sectPrChange","trPrChange"}:
                                found.add("TRACKED_CHANGES")
                            if key in {"vanish","webHidden","specVanish"} and not_false(attr(item,"val")):
                                found.add("HIDDEN_TEXT")
                            todo.extend(item)
                        for code in found:
                            add_detail(code,loc,f"paragraph:{paragraph}")
                elif family == "Excel":
                    sheet_index=0
                    for node in nodes:
                        key = local(node.tag)
                        if key=="sheet":
                            sheet_index+=1
                            if str(attr(node, "state", "")).lower() in {"hidden", "veryhidden"}:
                                add("HIDDEN_SHEET", loc)
                                add_detail("HIDDEN_SHEET",loc,f"sheet:{sheet_index}")
                        if key == "row" and true(attr(node, "hidden")):
                            add("HIDDEN_ROW", loc)
                            number=str(attr(node,"r",""))
                            if re.fullmatch(r"[1-9][0-9]{0,6}",number) and int(number)<=xlsx_privacy.MAX_ROW:
                                add_detail("HIDDEN_ROW",loc,"row:"+number)
                        if key == "col" and true(attr(node, "hidden")):
                            add("HIDDEN_COLUMN", loc)
                            first,last=str(attr(node,"min","")),str(attr(node,"max",""))
                            if re.fullmatch(r"[1-9][0-9]{0,4}",first) and re.fullmatch(r"[1-9][0-9]{0,4}",last) and 1<=int(first)<=int(last)<=xlsx_privacy.MAX_COL:
                                add_detail("HIDDEN_COLUMN",loc,"column:"+xlsx_privacy.column_name(int(first))+":"+xlsx_privacy.column_name(int(last)))
                elif family == "PowerPoint" and re.fullmatch(r"ppt/slides/slide\d+\.xml", n):
                    if str(attr(root, "show", "")).lower() in BOOL_FALSE:
                        add("HIDDEN_SLIDE", loc)
            if ext == ".docx":
                try:
                    document=docx_privacy.read(archive,known,xml,MAX_XML)
                    summary=docx_privacy.summary(document,scanner=scanner)
                    table_locations=document.table_locations()
                    for (code,loc),details in detail_locations.items():
                        if code.startswith("PII_") and loc.lower()=="word/document.xml":
                            details[:]=[table_locations.get(d,d) for d in details]
                    for i,code in docx_privacy.contextual(document).items():
                        loc=known["word/document.xml"].filename[:180]
                        add(code,loc);add_detail(code,loc,table_locations[f"paragraph:{i+1}"])
                    if limits or any(code in {"SIGNATURE","VBA","HIDDEN_TEXT","TRACKED_CHANGES","EXTERNAL_REL","EXTERNAL_HYPERLINK","EMBEDDED","CUSTOM_XML"} for code,_ in findings):
                        summary["eligible"]=False
                        summary["reason"]="unsupported_structure"
                    result["docx_content"]=summary
                except (docx_privacy.Unsupported, ScanError, *ARCHIVE_ERRORS):
                    pass
            if ext == ".xlsx":
                try:
                    model=xlsx_privacy.read_model(archive,known,xml,MAX_XML)
                    flags=xlsx_privacy.detect(model,scanner=scanner)
                    summary=xlsx_privacy.summarize(model,flags)
                    if limits or any(code in {"SIGNATURE","VBA","EXTERNAL_WORKBOOK","EMBEDDED","PIVOT_CACHE","CUSTOM_XML"} for code,_ in findings):
                        summary["eligible"]=False
                        summary["reason"]="unsupported_structure"
                        summary["blockers"]=sorted(set(summary["blockers"])|{"unsafe_package"})
                        summary["recovery"]=None
                    result["xlsx_content"]=summary
                    for index, sheet in enumerate(model.sheets,1):
                        part=known[sheet.source_part].filename[:180]
                        for code in ("HIDDEN_ROW","HIDDEN_COLUMN"):
                            key=(code,part)
                            if key in detail_locations:
                                detail_locations[key]=[f"sheet:{index}/{loc}" for loc in detail_locations[key]]
                    for index, cell_flags in enumerate(flags,1):
                        location=f"Worksheet {index} / cells"
                        for code,count in Counter(cell_flags.values()).items():
                            add(code,location,count)
                        for code,address in xlsx_privacy.location_ranges(cell_flags):
                            add_detail(code,location,address)
                except xlsx_privacy.XLSXContentError as exc:
                    result["xlsx_content"]["blockers"]=["analysis_limit" if "limit" in str(exc).lower() else "unsupported_package"]
                except (ScanError, *ARCHIVE_ERRORS):
                    # Keep existing metadata inspection independent: malformed or
                    # unsupported contextual sheets cannot authorize content cleanup.
                    pass
    except (ScanError, *ARCHIVE_ERRORS) as exc:
        limits.add(str(exc) if isinstance(exc, ScanError) else "Cannot read Office ZIP package (unsupported, corrupted or encrypted).")
    # Finding limits can be reached during contextual inspection.
    if ext == ".xlsx" and limits:
        result["xlsx_content"]["eligible"]=False
        result["xlsx_content"]["reason"]="unavailable"
        result["xlsx_content"]["recovery"]=None
        result["xlsx_content"]["blockers"]=sorted(set(result["xlsx_content"].get("blockers",[]))|{"incomplete"})
    return finish()



# Deliberately limited to optional, standard descriptive properties. Never
# rewrite document content, custom properties, comments, links or hidden data.
CORE_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
APP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
AUTO_FIELDS = {
    "docProps/core.xml": (
        CORE_NS, "coreProperties",
        {(DC_NS, name) for name in ("creator", "title", "subject", "description")}
        | {(CORE_NS, name) for name in ("lastModifiedBy", "keywords", "lastPrinted")},
    ),
    "docProps/app.xml": (
        APP_NS, "Properties",
        {(APP_NS, name) for name in ("Company", "Manager", "Template")},
    ),
}


CLEAN_GROUPS = {
    "identity": {"creator", "lastModifiedBy"},
    "description": {"title", "subject", "description", "keywords"},
    "organization": {"Company", "Manager", "Template"},
    "printing": {"lastPrinted"},
}


def cleaned_properties(blob, part, groups=None, *, removed_fields=None):
    """Preserve qualified names/prefixes and only remove the allowlisted nodes."""
    ns, tag, allowed = AUTO_FIELDS[part]
    if groups is not None:
        permitted = set().union(*(CLEAN_GROUPS[g] for g in groups))
        allowed = {entry for entry in allowed if entry[1] in permitted}
    # The same bounded text and DTD guard is used before DOM parsing.
    text = xml_text(blob)
    try:
        doc = minidom.parseString(text)
    except (ExpatError, ValueError) as exc:
        raise ScanError("Cannot safely rewrite document properties.") from exc
    root = doc.documentElement
    if doc.doctype or (root.namespaceURI, root.localName) != (ns, tag):
        return blob, 0
    removed = 0
    for node in list(root.childNodes):
        if node.nodeType != node.ELEMENT_NODE or (node.namespaceURI, node.localName) not in allowed:
            continue
        if any(c.nodeType not in (c.TEXT_NODE, c.CDATA_SECTION_NODE) for c in node.childNodes):
            continue  # unknown/nonstandard structure
        if not "".join(c.data for c in node.childNodes).strip():
            continue
        if removed_fields is not None:
            removed_fields[(part, node.localName)] += 1
        root.removeChild(node)
        node.unlink()
        removed += 1
    if not removed:
        return blob, 0
    return doc.toxml(encoding="UTF-8"), removed


def property_node_counts(blob, part):
    # Independently count allowlisted direct property nodes, not their values.
    ns, tag, allowed = AUTO_FIELDS[part]
    root = xml(blob)
    if root.tag != f"{{{ns}}}{tag}":
        return Counter()
    qnames = {f"{{{namespace}}}{field}":field for namespace, field in allowed}
    return Counter(qnames[node.tag] for node in root if node.tag in qnames)


def comparison_summary(before, after, groups, removed_fields):
    # Fixed-rule counts and standard property identifiers only; never values.
    def aggregates(report):
        occurrences, locations = Counter(), Counter()
        for finding in report["findings"]:
            code = finding["code"]
            occurrences[code] += finding["count"]
            locations[code] += 1
        return occurrences,locations
    old, old_locations = aggregates(before)
    new, new_locations = aggregates(after)
    rules = []
    for code in sorted(old.keys() | new.keys(),key=lambda code:({"high":0,"review":1,"info":2}[RULES[code][0]],code)):
        severity,title,title_ru = RULES[code]
        rules.append({"code":code,"severity":severity,"title":title,"title_ru":title_ru,
                      "before":old[code],"after":new[code],
                      "before_locations":old_locations[code],"after_locations":new_locations[code]})
    fields=[]
    for (part,field),count in sorted(removed_fields.items()):
        group=next(group for group, names in CLEAN_GROUPS.items() if field in names)
        fields.append({"part":part,"field":field,"group":group,"count":count})
    return {"schema":"cybshield-comparison-v1","version":VERSION,
            "original_sha256":before["sha256"],"copy_sha256":after["sha256"],
            "original_status":before["status"],"copy_status":after["status"],
            "groups":sorted(groups),"removed":sum(removed_fields.values()),
            "before":sum(old.values()),"remaining":sum(new.values()),
            "before_locations":sum(old_locations.values()),"remaining_locations":sum(new_locations.values()),
            "before_pii":sum(n for code,n in old.items() if code.startswith("PII_")),
            "remaining_pii":sum(n for code,n in new.items() if code.startswith("PII_")),
            "removed_fields":fields,"rules":rules,
            "verified":["selected_property_nodes","unchanged_other_part_payloads","copy_reinspection","copy_sha256"]}


def clean_metadata(data, name, groups=None, *, comparison=None):
    """Return a new Office package and verified reduction in metadata findings.

    All unmodified parts are stored byte-for-byte; no relationship is followed.
    Reject incomplete scans, signed and macro-enabled packages. A successful
    result is not a guarantee of anonymous or safe disclosure.
    """
    ext = Path(file_name(name)).suffix.lower()
    if ext not in {".docx", ".xlsx", ".pptx"}:
        raise ScanError("Cleanup is available only for DOCX, XLSX or PPTX; PDF is read-only.")
    if groups is None:
        groups = set(CLEAN_GROUPS)
    if not groups or not set(groups).issubset(CLEAN_GROUPS):
        raise ScanError("Choose valid metadata groups before cleanup.")
    before = inspect_bytes(data, name)
    if before["status"] == "incomplete":
        raise ScanError("Cleanup requires a complete DOCX, XLSX or PPTX inspection.")
    if any(f["code"] in {"SIGNATURE", "VBA"} for f in before["findings"]):
        raise ScanError("Signed or macro-enabled documents are not modified.")
    if not any(f["code"] == "AUTHOR" for f in before["findings"]):
        raise ScanError("No supported descriptive properties to remove.")
    edits = {}
    removed_fields = Counter()
    removed = 0
    try:
        with checked_archive(data, verify_payload=False) as archive:
            parts = archive.infolist()
            # Detect signature and VBA indicators even if placed at an unusual path.
            for part in parts:
                n = part.filename
                canonical = canonical_part(n)[0]
                if canonical.startswith("_xmlsignatures/") or "vbaproject" in canonical:
                    raise ScanError("Signed or macro-enabled documents are not modified.")
                if canonical == "[content_types].xml" or canonical.endswith(".rels"):
                    if part.file_size > MAX_XML:
                        raise ScanError("Package relationship or manifest exceeds limit.")
                    for node in xml(archive.read(part)).iter():
                        for k in ("Type", "ContentType"):
                            v = str(attr(node, k, "")).lower()
                            if "digital-signature" in v or "vbaproject" in v or "macroenabled" in v:
                                raise ScanError("Signed or macro-enabled documents are not modified.")
                if n in AUTO_FIELDS:
                    original_properties = archive.read(part)
                    value, count = cleaned_properties(original_properties, n, groups, removed_fields=removed_fields)
                    if count:
                        expected = Counter({field:amount for (location,field),amount in removed_fields.items() if location == n})
                        old_nodes = property_node_counts(original_properties,n)
                        new_nodes = property_node_counts(value,n)
                        actual = Counter({field:old_nodes[field]-new_nodes[field] for field in old_nodes.keys()|new_nodes.keys()
                                          if old_nodes[field]!=new_nodes[field]})
                        if actual != expected or sum(actual.values()) != count:
                            raise ScanError("Expected standard property reduction could not be verified.")
                        edits[n] = value
                        removed += count
            if not removed:
                raise ScanError("No standard descriptive properties can be safely removed.")
            out = io.BytesIO()
            with zipfile.ZipFile(out, "w") as target:
                target.comment = archive.comment
                for part in parts:
                    # Fully reading also checks ZIP CRC. Never extract any path.
                    payload = archive.read(part)
                    if part.filename in edits:
                        payload = edits[part.filename]
                    target.writestr(copy.copy(part), payload)
            result = out.getvalue()
            if len(result) > MAX_FILE:
                raise ScanError("Cleaned package exceeds the compressed size limit.")
            with checked_archive(result, verify_payload=False) as verified:
                if [i.filename for i in verified.infolist()] != [i.filename for i in parts]:
                    raise ScanError("Output package part verification failed.")
                for part in parts:
                    expected = edits[part.filename] if part.filename in edits else archive.read(part)
                    if verified.read(part.filename) != expected:
                        raise ScanError("Output package part verification failed.")
    except ARCHIVE_ERRORS as exc:
        raise ScanError("Cannot safely create the cleaned Office package.") from exc
    after = inspect_bytes(result, name)
    def counts(report):
        return Counter({(f["code"], f["location"]): f["count"] for f in report["findings"]})
    old, new = counts(before), counts(after)
    if after["status"] == "incomplete":
        raise ScanError("Cleaned package did not pass reinspection.")
    if any(old[key] != new[key] for key in old.keys() | new.keys()
           if key[0] != "AUTHOR" and not (key[0].startswith("PII_") and key[1] in edits and new[key] <= old[key])):
        raise ScanError("Unexpected change to other inspection findings.")
    if (sum(v for k, v in old.items() if k[0] == "AUTHOR")
            - sum(v for k, v in new.items() if k[0] == "AUTHOR")) != removed:
        raise ScanError("Expected metadata reduction could not be verified.")
    if comparison is not None:
        summary=comparison_summary(before,after,groups,removed_fields)
        if summary["removed"]!=removed or len(json.dumps(summary,ensure_ascii=False).encode("utf-8"))>MAX_COMPARISON:
            raise ScanError("Comparison report exceeds safe limits.")
        comparison.update(summary)
    return result, removed, after


def redact_xlsx_content(data, name, simplified=False):
    """Create a fresh XLSX with identified cells physically absent, and verify."""
    if Path(file_name(name)).suffix.lower() != ".xlsx":
        raise ScanError("Content cleanup requires ordinary XLSX.")
    before=inspect_bytes(data,name)
    summary=before.get("xlsx_content",{})
    recovery=summary.get("recovery") or {}
    if before["status"]=="incomplete" or not (recovery.get("eligible") if simplified else summary.get("eligible")):
        raise ScanError("Content cleanup refused: workbook unsupported, uncertain or no candidate cells.")
    try:
        with checked_archive(data,verify_payload=False) as archive:
            known={canonical_part(i.filename)[0]:i for i in archive.infolist() if not i.is_dir()}
            model=xlsx_privacy.read_model(archive,known,xml,MAX_XML)
            flags=xlsx_privacy.detect(model)
            if xlsx_privacy.summarize(model,flags)!=summary:
                raise ScanError("Spreadsheet candidate verification failed.")
            # Refuse nonstandard signature/macro markers, even if not classified above.
            for key,part in known.items():
                if key.startswith("_xmlsignatures/") or "vbaproject" in key:
                    raise ScanError("Signed or macro-enabled documents are not modified.")
                if key=="[content_types].xml" or key.endswith(".rels"):
                    if part.file_size>MAX_XML:
                        raise ScanError("Package relationship or manifest exceeds limit.")
                    for node in xml(archive.read(part)).iter():
                        for k in ("Type","ContentType"):
                            v=str(attr(node,k,"")).lower()
                            if "digital-signature" in v or "vbaproject" in v or "macroenabled" in v:
                                raise ScanError("Signed or macro-enabled documents are not modified.")
            omitted_formula=omitted_hidden=0;removed=summary["cells"]
            if simplified:
                projected=xlsx_privacy.recovery(model,flags)
                if not projected or projected[2]!=recovery:raise ScanError("Spreadsheet recovery plan changed.")
                model,flags,counts=projected;removed=counts["cells"];omitted_formula=counts["omitted_formula"];omitted_hidden=counts["omitted_hidden"]
            output, expected, allowed_parts=xlsx_privacy.export_copy(model,flags)
        if len(output)>MAX_FILE:
            raise ScanError("Cleaned package exceeds the compressed size limit.")
        with checked_archive(output) as verified:
            known={canonical_part(i.filename)[0]:i for i in verified.infolist() if not i.is_dir()}
            if set(known)!=allowed_parts or len(known)!=len(verified.infolist()):
                raise ScanError("Spreadsheet output package verification failed.")
            copy_model=xlsx_privacy.read_model(verified,known,xml,MAX_XML)
            if copy_model.blocked or any(sheet.blocked for sheet in copy_model.sheets):
                raise ScanError("Spreadsheet output package verification failed.")
            if [sheet.cells for sheet in copy_model.sheets]!=expected:
                raise ScanError("Spreadsheet output cell verification failed.")
            if any(set(sheet.cells)&set(redacted) for sheet,redacted in zip(copy_model.sheets,flags)):
                raise ScanError("Spreadsheet redacted cell verification failed.")
            after_flags=xlsx_privacy.detect(copy_model)
            if any(after_flags):
                raise ScanError("Spreadsheet copy retains recognized candidate cells.")
        after=inspect_bytes(output,"cybshield-redacted.xlsx")
        if after["status"]=="incomplete" or after.get("xlsx_content",{}).get("reason")!="no_candidates" or after.get("xlsx_content",{}).get("cells")!=0 or any(f["code"].startswith("PII_") for f in after["findings"]):
            raise ScanError("Spreadsheet copy failed independent inspection.")
        meta={"schema":"cybshield-xlsx-redaction-v1","version":VERSION,
              "original_sha256":before["sha256"],"copy_sha256":after["sha256"],
              "removed_cells":removed,"remaining_cells":0,"sheets":summary["sheets"],"omitted_formula":omitted_formula,"omitted_hidden":omitted_hidden}
        return output,meta
    except (xlsx_privacy.XLSXContentError,*ARCHIVE_ERRORS) as exc:
        raise ScanError("Spreadsheet content cleanup could not safely complete.") from exc


def redact_docx_content(data,name,selected=None):
    if Path(file_name(name)).suffix.lower()!=".docx":
        raise ScanError("Content cleanup requires ordinary DOCX.")
    before=inspect_bytes(data,name)
    summary=before.get("docx_content",{})
    if before["status"]=="incomplete" or not summary.get("eligible"):
        raise ScanError("Word text cleanup refused: unsupported structure or no candidates.")
    try:
        with checked_archive(data) as archive:
            known={canonical_part(i.filename)[0]:i for i in archive.infolist() if not i.is_dir()}
            original=docx_privacy.read(archive,known,xml,MAX_XML)
            if selected is not None and (not summary.get("choices") or not isinstance(selected,list)):
                raise ScanError("Word selection unavailable for this scan.")
            cleaned,count,changed,remaining=docx_privacy.apply_selection(original,selected)
        remaining_count=sum(map(len,remaining.values()))
        if count+remaining_count!=summary["matches"] or changed+len(remaining)!=summary["paragraphs"]:
            raise ScanError("Word candidate verification failed.")
        output=docx_privacy.export(cleaned,original.layout)
        if len(output)>MAX_FILE: raise ScanError("Cleaned package exceeds size limit.")
        with checked_archive(output) as verified:
            known={canonical_part(i.filename)[0]:i for i in verified.infolist() if not i.is_dir()}
            if set(known)!=docx_privacy.PARTS or docx_privacy.read(verified,known,xml,MAX_XML)!=docx_privacy.Document(tuple(cleaned),original.layout):
                raise ScanError("Word output verification failed.")
        after=inspect_bytes(output,"cybshield-redacted.docx")
        actual, _=docx_privacy.plan(docx_privacy.Document(tuple(cleaned),original.layout))
        if actual!=remaining or after["status"]=="incomplete" or after.get("docx_content",{}).get("matches")!=remaining_count or after.get("docx_content",{}).get("paragraphs")!=len(remaining) or (not remaining and any(f["code"].startswith("PII_") for f in after["findings"])):
            raise ScanError("Word copy failed independent inspection.")
        return output,{"schema":"cybshield-docx-redaction-v1","version":VERSION,
                       "original_sha256":before["sha256"],"copy_sha256":after["sha256"],
                       "removed_matches":count,"remaining_matches":remaining_count,"paragraphs":changed}
    except (docx_privacy.Unsupported,*ARCHIVE_ERRORS) as exc:
        raise ScanError("Word text cleanup could not safely complete.") from exc


MAX_WORD_PREVIEW_CHARS=4096
MAX_WORD_PREVIEW_BYTES=32768

def preview_docx_paragraph(data,name,paragraph):
    """Return one masked paragraph only, never attach text to a report."""
    if Path(file_name(name)).suffix.lower()!=".docx" or type(paragraph) is not int or not 1<=paragraph<=MAX_TEXT_UNITS:
        raise ScanError("Invalid Word preview location.")
    report=inspect_bytes(data,name)
    if report["status"]=="incomplete" or not report.get("docx_content",{}).get("eligible"):
        raise ScanError("Word preview unavailable for this document.")
    location=f"paragraph:{paragraph}"
    if not any(f["code"].startswith("PII_") and f["location"].lower()=="word/document.xml"
               and any(d==location or d.startswith(location+"/table:") for d in f.get("detail_locations",[])) for f in report["findings"]):
        raise ScanError("Word preview location is not a reported candidate.")
    try:
        with checked_archive(data) as archive:
            known={canonical_part(i.filename)[0]:i for i in archive.infolist() if not i.is_dir()}
            document=docx_privacy.read(archive,known,xml,MAX_XML)
            values=document.paragraphs
        if paragraph>len(values) or len(values[paragraph-1])>MAX_WORD_PREVIEW_CHARS:
            raise ScanError("Word preview exceeds its text limit.")
        masked,count,_,_=docx_privacy.apply_selection(document,[paragraph])
        # Refuse when no match was actually masked or another supported match remains.
        if not count or count_patterns(masked[paragraph-1]):
            raise ScanError("Word preview could not safely mask the selected paragraph.")
        content=masked[paragraph-1].encode("utf-8")
        if not content or len(content)>MAX_WORD_PREVIEW_BYTES:
            raise ScanError("Word preview exceeds its text limit.")
        return content,{"paragraph":paragraph,"sha256":report["sha256"]}
    except (docx_privacy.Unsupported,*ARCHIVE_ERRORS) as exc:
        raise ScanError("Word preview unavailable for this document.") from exc


def incomplete_document(data, name, reason, *, pii_backend="shadow"):
    basename = file_name(name)
    return {"name":basename, "format":FORMATS.get(Path(basename).suffix.lower(), ("Unknown", ""))[0],
            "bytes":len(data), "sha256":hashlib.sha256(data).hexdigest(),
            "version":VERSION, "status":"incomplete", "findings":[],
            "limitations":[reason], "parts_inspected":0, "pii_backend":backend_report(pii_backend)}


def _office_worker(data, name, mode, groups, pipe):
    try:
        if not apply_memory_cap(OFFICE_MEMORY):
            send_result(pipe, {"error":"Office worker memory limit unavailable; inspection refused."})
            return
        with open(os.devnull,"w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            if mode == "inspect":
                report = inspect_bytes(data, name,pii_backend=validate_backend(groups))
                send_result(pipe, {"report":report})
            elif mode=="docx-preview":
                try:
                    content,meta=preview_docx_paragraph(data,name,groups)
                except ScanError as exc:
                    send_result(pipe,{"error":str(exc)})
                    return
                send_result(pipe,meta,content)
            elif mode in {"xlsx-redact","docx-redact"}:
                try:
                    content,meta=redact_xlsx_content(data,name,groups is True) if mode=="xlsx-redact" else redact_docx_content(data,name,groups)
                except ScanError as exc:
                    send_result(pipe,{"error":str(exc)})
                    return
                send_result(pipe,meta,content)
            else:
                try:
                    comparison={}
                    content, removed, report = clean_metadata(data, name, groups, comparison=comparison)
                except ScanError as exc:
                    send_result(pipe, {"error":str(exc)})
                    return
                send_result(pipe, {"removed":removed, "report":report, "comparison":comparison}, content)
    except (OSError, WorkerError, MemoryError):
        pass
    except Exception:
        try:
            send_result(pipe, {"error":"Office document worker could not complete within limits."})
        except (OSError, WorkerError, MemoryError):
            pass
    finally:
        pipe.close()


def inspect_document(data, name, *, pii_backend="shadow"):
    """Public document boundary; Office parsing runs in a bounded worker."""
    mode=validate_backend(pii_backend)
    ext = Path(file_name(name)).suffix.lower()
    if ext not in FORMATS or ext == ".pdf" or len(data) > MAX_FILE:
        return inspect_bytes(data, name,pii_backend=mode)
    try:
        meta, payload = call_worker(_office_worker, (data,name,"inspect",mode), OFFICE_INSPECT_TIMEOUT)
        if payload or not isinstance(meta,dict):
            raise WorkerError("Invalid Office worker result.")
        if meta.get("error"):
            return incomplete_document(data,name,meta["error"],pii_backend=mode)
        report=meta["report"]
        if report["pii_backend"]["requested"]!=mode:
            raise WorkerError("Inspection backend mismatch.")
        return report
    except (WorkerError, KeyError, TypeError):
        return incomplete_document(data,name,"Office inspection worker could not complete within limits.",pii_backend=mode)


def clean_document(data, name, groups=None, *, include_comparison=False):
    """Public cleanup boundary; all rewriting and verification occur in worker."""
    if Path(file_name(name)).suffix.lower() not in {".docx",".xlsx",".pptx"}:
        raise ScanError("Cleanup is available only for DOCX, XLSX or PPTX; PDF is read-only.")
    if len(data) > MAX_FILE:
        raise ScanError("File exceeds the compressed size limit.")
    try:
        meta, payload = call_worker(_office_worker, (data,name,"clean",groups), OFFICE_CLEAN_TIMEOUT)
        if not isinstance(meta,dict):
            raise WorkerError("Invalid Office worker result.")
        if meta.get("error"):
            raise ScanError(meta["error"])
        if not payload or meta["report"]["sha256"] != hashlib.sha256(payload).hexdigest():
            raise WorkerError("Output digest verification failed.")
        if include_comparison:
            comparison=meta["comparison"]
            if (comparison["original_sha256"]!=hashlib.sha256(data).hexdigest()
                    or comparison["copy_sha256"]!=meta["report"]["sha256"]
                    or comparison["removed"]!=meta["removed"]):
                raise WorkerError("Comparison verification failed.")
            return payload,meta["removed"],meta["report"],comparison
        return payload,meta["removed"],meta["report"]
    except (WorkerError, KeyError) as exc:
        raise ScanError("Office cleanup worker could not complete within limits; no copy produced.") from exc


def redact_xlsx_document(data,name,simplified=False):
    if Path(file_name(name)).suffix.lower()!=".xlsx" or len(data)>MAX_FILE:
        raise ScanError("Content cleanup requires ordinary XLSX.")
    try:
        meta,payload=call_worker(_office_worker,(data,name,"xlsx-redact",simplified),OFFICE_CLEAN_TIMEOUT)
        if not isinstance(meta,dict):
            raise WorkerError("Invalid Office worker result.")
        if meta.get("error"):
            raise ScanError(meta["error"])
        if (not payload or meta["schema"]!="cybshield-xlsx-redaction-v1"
                or meta["original_sha256"]!=hashlib.sha256(data).hexdigest()
                or meta["copy_sha256"]!=hashlib.sha256(payload).hexdigest()
                or type(meta["removed_cells"]) is not int or meta["removed_cells"]<(0 if simplified else 1)
                or any(type(meta[k]) is not int or meta[k]<0 for k in ("omitted_formula","omitted_hidden"))
                or (simplified and meta["removed_cells"]+meta["omitted_hidden"]<1)
                or (not simplified and (meta["omitted_formula"] or meta["omitted_hidden"]))
                or meta["remaining_cells"]!=0):
            raise WorkerError("Output digest verification failed.")
        return payload,meta
    except (WorkerError,KeyError) as exc:
        raise ScanError("Spreadsheet content cleanup worker could not complete within limits; no copy produced.") from exc


def redact_docx_document(data,name,selected=None):
    if Path(file_name(name)).suffix.lower()!=".docx" or len(data)>MAX_FILE:
        raise ScanError("Content cleanup requires ordinary DOCX.")
    try:
        meta,payload=call_worker(_office_worker,(data,name,"docx-redact",selected),OFFICE_CLEAN_TIMEOUT)
        if not isinstance(meta,dict): raise WorkerError("Invalid Word worker result.")
        if meta.get("error"): raise ScanError(meta["error"])
        if (not payload or meta["schema"]!="cybshield-docx-redaction-v1"
                or meta["original_sha256"]!=hashlib.sha256(data).hexdigest()
                or meta["copy_sha256"]!=hashlib.sha256(payload).hexdigest()
                or not isinstance(meta["removed_matches"],int) or meta["removed_matches"]<1
                or type(meta["remaining_matches"]) is not int or meta["remaining_matches"]<0 or (selected is None and meta["remaining_matches"]!=0)):
            raise WorkerError("Word output digest verification failed.")
        return payload,meta
    except (WorkerError,KeyError) as exc:
        raise ScanError("Word cleanup worker refused; no copy produced.") from exc


def preview_docx_document(data,name,paragraph):
    if Path(file_name(name)).suffix.lower()!=".docx" or len(data)>MAX_FILE:
        raise ScanError("Word preview requires ordinary DOCX.")
    try:
        meta,content=call_worker(_office_worker,(data,name,"docx-preview",paragraph),OFFICE_INSPECT_TIMEOUT)
        if not isinstance(meta,dict): raise WorkerError("Invalid Word preview result.")
        if meta.get("error"): raise ScanError(meta["error"])
        if (not content or len(content)>MAX_WORD_PREVIEW_BYTES or meta.get("paragraph")!=paragraph
                or meta.get("sha256")!=hashlib.sha256(data).hexdigest()):
            raise WorkerError("Word preview verification failed.")
        # Worker returns masked UTF-8 bytes only. Do not retain, log or return the original.
        content.decode("utf-8",errors="strict")
        return content,meta
    except (WorkerError,UnicodeError) as exc:
        raise ScanError("Word preview worker could not complete.") from exc


def inspect_path(path, *, pii_backend="shadow"):
    mode=validate_backend(pii_backend)
    p = Path(path)
    try:
        with p.open("rb") as f:
            data = f.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            return {"name": p.name, "format": "Unknown", "bytes": p.stat().st_size, "sha256": None, "version": VERSION,
                    "status": "incomplete", "findings": [], "limitations": ["File exceeds the compressed size limit."], "parts_inspected": 0, "pii_backend":backend_report(mode)}
        return inspect_document(data, p.name,pii_backend=mode)
    except OSError:
        return {"name": p.name, "format": "Unknown", "bytes": None, "sha256": None, "version": VERSION,
                "status": "incomplete", "findings": [], "limitations": ["Cannot read file."], "parts_inspected": 0, "pii_backend":backend_report(mode)}


def make_csv(reports):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(["file", "status", "code", "severity", "location", "count", "description", "limitations", "exact_locations", "exact_location_total", "pii_backend"])
    def safe(v):
        return "'" + v if isinstance(v, str) and (v.startswith(("\t", "\r", "\n")) or v.lstrip().startswith(("=", "+", "-", "@"))) else v
    for report in reports:
        for f in report["findings"] or [{}]:
            writer.writerow([safe(v) for v in [report["name"], report["status"], f.get("code"), f.get("severity"),
                f.get("location"), f.get("count"), f.get("title"), "; ".join(report["limitations"]), "; ".join(f.get("detail_locations",[])), f.get("detail_locations_total"), report.get("pii_backend",{}).get("effective","unknown")]])
    return out.getvalue()


class ThreadingHTTPServer(_ThreadingHTTPServer):
    request_queue_size = 8
    # Windows SO_REUSEADDR may allow unrelated processes to bind the same
    # loopback port and receive one another's requests. Never share a port.
    allow_reuse_address = False

    def server_bind(self):
        if sys.platform=="win32" and hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

    def __init__(self, address, handler):
        self.connection_slots = threading.BoundedSemaphore(12)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.connection_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.connection_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connection_slots.release()


class App(BaseHTTPRequestHandler):
    server_version = "CybShield"
    sys_version = ""
    def setup(self):
        super().setup()
        self.connection.settimeout(20)
    def local_host(self):
        try:
            p = urlsplit("//" + self.headers.get("Host", ""))
            return p.hostname in {"localhost", "127.0.0.1"} and not p.username and not p.password
        except ValueError:
            return False
    def output(self, status, content, mime, extra_headers=None):
        if isinstance(content, str):
            content = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, str(value))
        self.end_headers()
        self.wfile.write(content)
    def json(self, status, obj):
        self.output(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")
    def do_GET(self):
        if not self.local_host():
            return self.json(403, {"error": "Use localhost."})
        path = urlsplit(self.path).path
        if path == "/":
            return self.output(200, (WEB/"index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN).replace("__PII_DEFAULT__",getattr(self.server,"pii_backend","shadow")), "text/html; charset=utf-8")
        if path in {"/style.css", "/app.js"}:
            return self.output(200, (WEB/path[1:]).read_bytes(), "text/css" if path.endswith(".css") else "application/javascript")
        return self.json(404, {"error": "Not found."})
    def do_POST(self):
        if not self.local_host() or not hmac.compare_digest(self.headers.get("X-CybShield-Token", ""), TOKEN):
            return self.json(403, {"error": "Invalid session or host."})
        route = urlsplit(self.path).path
        if route not in {"/api/inspect", "/api/clean", "/api/pdf/preview", "/api/pdf/redact", "/api/xlsx/redact", "/api/docx/redact", "/api/docx/preview"}:
            return self.json(404, {"error": "Not found."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.json(400, {"error": "Invalid content length."})
        if not 1 <= length <= MAX_FILE:
            return self.json(413, {"error": "File empty or larger than 32 MiB."})
        if not self.server.slots.acquire(blocking=False):
            return self.json(429, {"error": "Scanner busy; try again."})
        try:
            deadline = time.monotonic() + UPLOAD_TIMEOUT
            body = bytearray()
            while len(body) < length:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise socket.timeout("Upload deadline exceeded.")
                self.connection.settimeout(remaining)
                chunk = self.rfile.read1(min(65536, length-len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            self.connection.settimeout(20)
            data = bytes(body)
            del body
            if len(data) != length:
                return self.json(400, {"error": "Incomplete data."})
            name = unquote(self.headers.get("X-File-Name", "document"))
            if route == "/api/inspect":
                # Only this authenticated local, read-only endpoint accepts an
                # explicit scanner mode. Every copy/preview route ignores it.
                mode=self.headers.get("X-CybShield-PII-Mode",getattr(self.server,"pii_backend","shadow"))
                if mode not in {"shadow","rust-fast"}:
                    return self.json(400,{"error":"Invalid inspection backend."})
                return self.json(200, inspect_document(data, name,pii_backend=mode))
            if not hmac.compare_digest(self.headers.get("X-CybShield-SHA256", ""), hashlib.sha256(data).hexdigest()):
                return self.json(409, {"error": "Source file changed; inspect it again."})
            if route=="/api/docx/preview":
                raw=self.headers.get("X-CybShield-Paragraph","")
                if not re.fullmatch(r"[1-9][0-9]{0,5}",raw):
                    return self.json(422,{"error":"Invalid Word preview location."})
                try:
                    content,meta=preview_docx_document(data,name,int(raw))
                    return self.output(200,content,"text/plain; charset=utf-8",{
                        "X-CybShield-Paragraph":meta["paragraph"],"X-CybShield-Original-SHA256":meta["sha256"]})
                except ScanError as exc:
                    return self.json(422,{"error":str(exc)})
            if route=="/api/docx/redact":
                if self.headers.get("X-CybShield-Review-Confirmed")!="yes":
                    return self.json(422,{"error":"Confirm text-only DOCX copy and review limitations."})
                try:
                    selection=self.headers.get("X-CybShield-Word-Selection")
                    if selection is not None:
                        if not re.fullmatch(r"[1-9][0-9]{0,5}(?:,[1-9][0-9]{0,5}){0,99}",selection):
                            raise ScanError("Invalid Word selection.")
                        selection=[int(v) for v in selection.split(",")]
                    content,meta=redact_docx_document(data,name,selection)
                    return self.output(200,content,"application/vnd.openxmlformats-officedocument.wordprocessingml.document",{
                        "X-CybShield-Original-SHA256":meta["original_sha256"],
                        "X-CybShield-Cleaned-SHA256":meta["copy_sha256"],
                        "X-CybShield-Removed-Matches":meta["removed_matches"],
                        "X-CybShield-Remaining-Matches":meta["remaining_matches"],
                        "X-CybShield-Paragraphs":meta["paragraphs"]})
                except ScanError as exc:
                    return self.json(422,{"error":str(exc)})
            if route=="/api/xlsx/redact":
                if self.headers.get("X-CybShield-Review-Confirmed")!="yes":
                    return self.json(422,{"error":"Confirm values-only XLSX copy and review limitations."})
                try:
                    mode=self.headers.get("X-CybShield-XLSX-Mode", "strict")
                    if mode not in {"strict","visible-values"}:raise ScanError("Unknown XLSX cleanup mode.")
                    content,meta=redact_xlsx_document(data,name,mode=="visible-values")
                    return self.output(200,content,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",{
                        "X-CybShield-Original-SHA256":meta["original_sha256"],
                        "X-CybShield-Cleaned-SHA256":meta["copy_sha256"],
                        "X-CybShield-Removed-Cells":meta["removed_cells"],
                        "X-CybShield-Remaining-Cells":meta["remaining_cells"],
                        "X-CybShield-Sheets":meta["sheets"],"X-CybShield-Omitted-Formula":meta["omitted_formula"],"X-CybShield-Omitted-Hidden":meta["omitted_hidden"]})
                except ScanError as exc:
                    return self.json(422,{"error":str(exc)})
            if route.startswith("/api/pdf/"):
                if Path(file_name(name)).suffix.lower() != ".pdf":
                    return self.json(422, {"error":"Manual raster redaction requires PDF."})
                report=inspect_bytes(data,name)
                risky={"PDF_SIGNATURE","PDF_ENCRYPTED","PDF_FORM","PDF_XFA","PDF_JAVASCRIPT",
                       "PDF_AUTO_ACTION","PDF_EXTERNAL_ACTION","PDF_ACTIVE_MEDIA","PDF_LAYERS","PDF_PREVIOUS_REVISION"}
                if report["status"]=="incomplete" or any(f["code"] in risky for f in report["findings"]):
                    return self.json(422, {"error":"PDF redaction refused: incomplete, signed, encrypted, interactive, layered or revision-bearing PDF."})
                try:
                    if route=="/api/pdf/preview":
                        page=int(self.headers.get("X-CybShield-Page",""))
                        content,meta=run_redaction(data,"preview",page)
                        return self.output(200,content,"image/png",{
                            "X-CybShield-Pages":meta["pages"],"X-CybShield-Width":meta["width"],"X-CybShield-Height":meta["height"]})
                    raw=self.headers.get("X-CybShield-Rectangles","")
                    if not raw or len(raw)>12000 or self.headers.get("X-CybShield-Review-Confirmed")!="yes":
                        return self.json(422, {"error":"Mark areas and confirm review of all pages."})
                    rects=json.loads(raw)
                    content,meta=run_redaction(data,"redact",rects)
                    return self.output(200,content,"application/pdf",{
                        "X-CybShield-Cleaned-SHA256":meta["sha256"],
                        "X-CybShield-Pages":meta["pages"],"X-CybShield-Rectangles":meta["rectangles"]})
                except (RedactError,ValueError,TypeError) as exc:
                    return self.json(422, {"error":str(exc) if isinstance(exc,RedactError) else "Invalid PDF redaction request."})
            try:
                selected = self.headers.get("X-CybShield-Clean-Groups")
                groups = set(selected.split(",")) if selected is not None else None
                mode = self.headers.get("X-CybShield-Result", "")
                if mode not in {"", "comparison-v1"}:
                    raise ScanError("Unsupported cleanup result format.")
                cleaned, removed, after, comparison = clean_document(data, name, groups, include_comparison=True)
                if mode:
                    meta=json.dumps(comparison,ensure_ascii=False,separators=(",",":")).encode("utf-8")
                    if not 0<len(meta)<=MAX_COMPARISON:
                        raise ScanError("Comparison report exceeds safe limits.")
                    content=struct.pack("!I",len(meta))+meta+cleaned
                    mime="application/x-cybshield-comparison"
                else:
                    content,mime=cleaned,"application/octet-stream"
            except ScanError as exc:
                return self.json(422, {"error": str(exc)})
            return self.output(200, content, mime, {
                "X-CybShield-Removed": removed,
                "X-CybShield-Remaining": sum(f["count"] for f in after["findings"]),
                "X-CybShield-Remaining-Locations": len(after["findings"]),
                "X-CybShield-Status": after["status"],
                "X-CybShield-Remaining-PII": sum(f["count"] for f in after["findings"] if f["code"].startswith("PII_")),
                "X-CybShield-Cleaned-SHA256": after["sha256"],
            })
        except (socket.timeout, OSError):
            return
        finally:
            self.server.slots.release()
    def log_message(self, fmt, *args):
        # Do not log filenames or request contents.
        pass


def serve(port, *, open_browser=False, pii_backend="shadow"):
    server = ThreadingHTTPServer(("127.0.0.1", port), App)
    server.slots = threading.BoundedSemaphore(2)
    server.pii_backend=validate_backend(pii_backend)
    print(f"CybShield: http://127.0.0.1:{server.server_port}", flush=True)
    if open_browser:
        import webbrowser
        threading.Thread(target=webbrowser.open, args=(f"http://127.0.0.1:{server.server_port}",), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv=None, *, open_browser=False):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("pii-backend", help="Show the local PII candidate backend (no input)")
    web = sub.add_parser("serve", help="Start a local browser-based inspector")
    web.add_argument("--port", type=int, default=8791)
    web.add_argument("--pii-backend",choices=("shadow","rust-fast"),default="shadow",help="Opt-in fast read-only inspection; PDF and cleanup retain reference checks")
    scan = sub.add_parser("scan", help="Inspect files or immediate contents of folders")
    scan.add_argument("paths", nargs="+")
    scan.add_argument("--format", choices=["json", "csv"], default="json")
    scan.add_argument("--pii-backend",choices=PII_BACKENDS,default="shadow",help="Choose read-only candidate backend; rust-fast skips Python cross-check for accepted Office results")
    scan.add_argument("--out", help="Optional NEW report file (never overwrites)")
    args = parser.parse_args(argv)
    if not args.action:
        parser.print_help()
        return 0
    if args.action == "pii-backend":
        print(backend_name())
        return 0
    if args.action == "serve":
        serve(args.port, open_browser=open_browser,pii_backend=args.pii_backend)
        return 0
    paths = []
    for value in args.paths:
        p = Path(value)
        if p.is_dir():
            paths.extend(sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in FORMATS))
        else:
            paths.append(p)
    if not paths or len(paths) > 250:
        parser.error("Provide 1–250 files.")
    reports = [inspect_path(p,pii_backend=args.pii_backend) for p in paths]
    output = json.dumps(reports, ensure_ascii=False, indent=2) if args.format == "json" else make_csv(reports)
    if args.out:
        try:
            with open(args.out, "x", encoding="utf-8-sig" if args.format == "csv" else "utf-8", newline="") as f:
                f.write(output)
        except FileExistsError:
            parser.error("Output already exists; choose a different filename.")
    else:
        print(output)
    if any(r["status"] == "incomplete" for r in reports):
        return 2
    return 1 if any(r["status"] == "review" for r in reports) else 0


if __name__ == "__main__":
    freeze_support()
    sys.exit(main())
