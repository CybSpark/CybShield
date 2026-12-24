"""CybShield — read-only local Office document privacy preflight."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import hmac
import io
import json
from pathlib import Path, PurePosixPath
import re
import secrets
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
import zipfile

VERSION = "0.2.0"
WEB = Path(__file__).parent / "web"
MAX_FILE = 32 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_XML = 8 * 1024 * 1024
MAX_PARTS = 4096
MAX_FINDINGS = 5000
TOKEN = secrets.token_urlsafe(32)
BOOL_TRUE = {"1", "true", "on"}
BOOL_FALSE = {"0", "false", "off"}
FORMATS = {
    ".docx": ("Word", "word/document.xml"), ".docm": ("Word", "word/document.xml"),
    ".xlsx": ("Excel", "xl/workbook.xml"), ".xlsm": ("Excel", "xl/workbook.xml"),
    ".pptx": ("PowerPoint", "ppt/presentation.xml"), ".pptm": ("PowerPoint", "ppt/presentation.xml")
}
RULES = {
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
    "SIGNATURE": ("info", "Digital signature part (not validated)", "Блок электронной подписи (не проверена)")
}


class ScanError(Exception):
    """Unsupported, corrupt, or outside explicit resource limits."""


def local(name):
    return name.rsplit("}", 1)[-1]


def attr(node, name, default=None):
    return next((v for k, v in node.attrib.items() if local(k) == name), default)


def true(value):
    return str(value).lower() in BOOL_TRUE


def not_false(value):
    return value is None or str(value).lower() not in BOOL_FALSE


def xml(data):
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
    try:
        return ET.fromstring(text)
    except ET.ParseError as exc:
        raise ScanError("Invalid XML.") from exc


def file_name(name):
    # No absolute paths appear in reports. Filenames themselves may be sensitive.
    clean = str(name).replace("\\", "/").split("/")[-1][:255]
    return clean or "document"


def classify_part(name):
    lower = name.lower()
    if name.startswith("_xmlsignatures/"):
        return "SIGNATURE"
    if re.match(r"^(word|xl|ppt)/(?:embeddings|activex)/", lower):
        return "EMBEDDED"
    if re.match(r"^(word|xl|ppt)/media/", lower):
        return "MEDIA"
    if "vbaproject.bin" in lower:
        return "VBA"
    if name.startswith("customXml/") and not name.endswith(".rels"):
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


def inspect_bytes(data, name):
    """Report only rule names, counts and package locations, never document values."""
    name = file_name(name)
    ext = Path(name).suffix.lower()
    family, main = FORMATS.get(ext, ("Unknown", ""))
    result = {"name": name, "format": family, "sha256": hashlib.sha256(data).hexdigest(),
              "bytes": len(data), "version": VERSION, "status": "incomplete",
              "findings": [], "limitations": [], "parts_inspected": 0}
    findings = Counter()
    limits = set()

    def add(rule, location, count=1):
        if count:
            if len(findings) < MAX_FINDINGS or (rule, location) in findings:
                findings[(rule, location)] += count
            else:
                limits.add("Finding limit reached; results are incomplete.")

    def finish():
        for (code, location), count in sorted(findings.items(), key=lambda p: ({"high": 0, "review": 1, "info": 2}[RULES[p[0][0]][0]], p[0])):
            severity, en, ru = RULES[code]
            result["findings"].append({"code": code, "severity": severity, "title": en, "title_ru": ru, "location": location, "count": count})
        result["limitations"] = sorted(limits)
        if limits:
            result["status"] = "incomplete"
        elif any(f["severity"] in {"high", "review"} for f in result["findings"]):
            result["status"] = "review"
        else:
            result["status"] = "no_findings"
        return result

    if ext not in FORMATS:
        limits.add("Unsupported file type. Use DOCX/DOCM, XLSX/XLSM or PPTX/PPTM.")
        return finish()
    if len(data) > MAX_FILE:
        limits.add("File exceeds the compressed size limit.")
        return finish()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts = [i for i in archive.infolist() if not i.is_dir()]
            names = [i.filename for i in parts]
            if len(parts) > MAX_PARTS:
                raise ScanError("Too many package parts.")
            if len(set(names)) != len(names):
                raise ScanError("Duplicate archive part names.")
            if sum(i.file_size for i in parts) > MAX_EXPANDED:
                raise ScanError("Expanded package exceeds the size limit.")
            if any(i.flag_bits & 1 for i in parts):
                raise ScanError("Encrypted ZIP parts are unsupported.")
            if any(i.filename.startswith("/") or "\\" in i.filename or ".." in PurePosixPath(i.filename).parts for i in parts):
                raise ScanError("Unusual archive paths; inspection refused.")
            known = {i.filename: i for i in parts}
            if "[Content_Types].xml" not in known or main not in known:
                raise ScanError("Office package is missing expected main parts.")
            if ext in {".docm", ".xlsm", ".pptm"}:
                add("VBA", "File format")
            for part in parts:
                n = part.filename
                label = classify_part(n)
                # Location is bounded, escaped by the UI and never dereferenced.
                loc = n[:180]
                if label:
                    add(label, loc)
                is_xml = n == "[Content_Types].xml" or n.endswith((".xml", ".rels"))
                relevant = (n == "[Content_Types].xml" or n.endswith(".rels") or
                    n in {"docProps/core.xml", "docProps/app.xml", "docProps/custom.xml", "word/styles.xml", main} or
                    re.fullmatch(r"word/(?:header\d+|footer\d+|footnotes|endnotes)\.xml", n) or
                    re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n) or
                    re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
                if not is_xml or not relevant:
                    continue
                if part.file_size > MAX_XML:
                    limits.add("An inspected XML part exceeds the size limit.")
                    continue
                try:
                    with archive.open(part) as f:
                        blob = f.read(MAX_XML + 1)
                    root = xml(blob)
                except (ScanError, zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError):
                    limits.add("One or more required XML parts could not be inspected.")
                    continue
                result["parts_inspected"] += 1
                if n == main and local(root.tag) != {"Word":"document","Excel":"workbook","PowerPoint":"presentation"}[family]:
                    limits.add("Unexpected Office main document structure.")
                    continue
                nodes = list(root.iter())
                if n == "[Content_Types].xml":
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
                elif n in {"docProps/core.xml", "docProps/app.xml"}:
                    for node in nodes:
                        field = local(node.tag)
                        if field in {"creator", "lastModifiedBy", "company", "Company", "Manager", "title", "subject", "description", "keywords", "lastPrinted", "template", "Template"} and (node.text or "").strip():
                            add("AUTHOR", loc)
                elif n == "docProps/custom.xml":
                    add("CUSTOM_PROPERTIES", loc, sum(local(node.tag) == "property" for node in nodes))
                elif family == "Word":
                    for node in nodes:
                        key = local(node.tag)
                        if key in {"ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange", "tblPrChange", "tcPrChange", "sectPrChange", "trPrChange"}:
                            add("TRACKED_CHANGES", loc)
                        if key in {"vanish", "webHidden", "specVanish"} and not_false(attr(node, "val")):
                            add("HIDDEN_TEXT", loc)
                elif family == "Excel":
                    for node in nodes:
                        key = local(node.tag)
                        if key == "sheet" and str(attr(node, "state", "")).lower() in {"hidden", "veryhidden"}:
                            add("HIDDEN_SHEET", loc)
                        if key == "row" and true(attr(node, "hidden")):
                            add("HIDDEN_ROW", loc)
                        if key == "col" and true(attr(node, "hidden")):
                            add("HIDDEN_COLUMN", loc)
                elif family == "PowerPoint" and re.fullmatch(r"ppt/slides/slide\d+\.xml", n):
                    if str(attr(root, "show", "")).lower() in BOOL_FALSE:
                        add("HIDDEN_SLIDE", loc)
    except (ScanError, zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as exc:
        limits.add(str(exc) if isinstance(exc, ScanError) else "Cannot read Office ZIP package (unsupported, corrupted or encrypted).")
    return finish()


def inspect_path(path):
    p = Path(path)
    try:
        with p.open("rb") as f:
            data = f.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            return {"name": p.name, "format": "Unknown", "bytes": p.stat().st_size, "sha256": None, "version": VERSION,
                    "status": "incomplete", "findings": [], "limitations": ["File exceeds the compressed size limit."], "parts_inspected": 0}
        return inspect_bytes(data, p.name)
    except OSError:
        return {"name": p.name, "format": "Unknown", "bytes": None, "sha256": None, "version": VERSION,
                "status": "incomplete", "findings": [], "limitations": ["Cannot read file."], "parts_inspected": 0}


def make_csv(reports):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(["file", "status", "code", "severity", "location", "count", "description", "limitations"])
    def safe(v):
        return "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else v
    for report in reports:
        for f in report["findings"] or [{}]:
            writer.writerow([safe(v) for v in [report["name"], report["status"], f.get("code"), f.get("severity"),
                f.get("location"), f.get("count"), f.get("title"), "; ".join(report["limitations"])]])
    return out.getvalue()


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
    def output(self, status, content, mime):
        if isinstance(content, str):
            content = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)
    def json(self, status, obj):
        self.output(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")
    def do_GET(self):
        if not self.local_host():
            return self.json(403, {"error": "Use localhost."})
        path = urlsplit(self.path).path
        if path == "/":
            return self.output(200, (WEB/"index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN), "text/html; charset=utf-8")
        if path in {"/style.css", "/app.js"}:
            return self.output(200, (WEB/path[1:]).read_bytes(), "text/css" if path.endswith(".css") else "application/javascript")
        return self.json(404, {"error": "Not found."})
    def do_POST(self):
        if not self.local_host() or not hmac.compare_digest(self.headers.get("X-CybShield-Token", ""), TOKEN):
            return self.json(403, {"error": "Invalid session or host."})
        if urlsplit(self.path).path != "/api/inspect":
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
            data = self.rfile.read(length)
            if len(data) != length:
                return self.json(400, {"error": "Incomplete data."})
            name = unquote(self.headers.get("X-File-Name", "document"))
            return self.json(200, inspect_bytes(data, name))
        except (socket.timeout, OSError):
            return
        finally:
            self.server.slots.release()
    def log_message(self, fmt, *args):
        # Do not log filenames or request contents.
        pass


def serve(port, *, open_browser=False):
    server = ThreadingHTTPServer(("127.0.0.1", port), App)
    server.slots = threading.BoundedSemaphore(2)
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
    web = sub.add_parser("serve", help="Start a local browser-based inspector")
    web.add_argument("--port", type=int, default=8791)
    scan = sub.add_parser("scan", help="Inspect files or immediate contents of folders")
    scan.add_argument("paths", nargs="+")
    scan.add_argument("--format", choices=["json", "csv"], default="json")
    scan.add_argument("--out", help="Optional NEW report file (never overwrites)")
    args = parser.parse_args(argv)
    if not args.action:
        parser.print_help()
        return 0
    if args.action == "serve":
        serve(args.port, open_browser=open_browser)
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
    reports = [inspect_path(p) for p in paths]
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
    sys.exit(main())
