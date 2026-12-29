"""Bounded XLSX cell inspection and fresh values-only redaction copies.

This is not a general spreadsheet editor or anonymization guarantee. Original
package parts (including shared strings, comments, caches, names, properties,
styles and relationships) are never copied. Formula-bearing and hidden data
workbooks are refused for the first release instead of exposing hidden values
or silently replacing formulas with stale caches.
"""
from collections import Counter
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import PurePosixPath
import re
import unicodedata
from xml.etree import ElementTree as ET
import zipfile

from pii_patterns import count_patterns

S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P = "http://schemas.openxmlformats.org/package/2006/relationships"
C = "http://schemas.openxmlformats.org/package/2006/content-types"
XML = "http://www.w3.org/XML/1998/namespace"
MAX_CELLS = 100_000
MAX_CHARS = 2_000_000
MAX_SHEETS = 64
MAX_HEADER_ROW = 25
MAX_ROW = 1_048_576
MAX_COL = 16_384
ADDRESS = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})\Z")
NUMERIC = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?\Z")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,9})?(?:Z|[+-][0-9]{2}:[0-9]{2})?)?\Z")
ESC = re.compile(r"_x([0-9a-fA-F]{4})_", re.I)
# Exactly the same forbidden codepoints as the original per-character test.
FORBIDDEN_CELL_TEXT = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
ERRORS = {"#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#N/A", "#GETTING_DATA"}

# Context is derived from the exact header only. Numeric INN/passport series,
# date serials and invalid identifiers are still sensitive under these headers.
HEADER_GROUPS = {
    "PII_CELL_INN": {"инн", "инн физического лица", "индивидуальный номер налогоплательщика", "inn", "tax id", "taxpayer id"},
    "PII_CELL_SNILS": {"снилс", "страховой номер индивидуального лицевого счета", "snils"},
    "PII_CELL_PASSPORT": {"паспорт", "паспорт серия", "серия паспорта", "паспорт номер", "номер паспорта", "паспорт серия номер", "серия и номер паспорта", "паспортные данные", "passport", "passport series", "passport number"},
    "PII_CELL_FIO": {"фио", "ф и о", "фамилия имя отчество", "фамилия", "имя", "отчество", "фио пациента", "фио сотрудника", "full name", "surname", "first name", "last name", "middle name"},
    "PII_CELL_BIRTHDATE": {"дата рождения", "день рождения", "date of birth", "birth date", "dob"},
    "PII_CELL_OMS": {"омс", "полис омс", "номер полиса омс", "номер полиса", "полис обязательного медицинского страхования", "енп"},
    "PII_CELL_PHONE": {"телефон", "номер телефона", "мобильный телефон", "телефон пациента", "phone", "mobile phone", "phone number"},
    "PII_CELL_EMAIL": {"электронная почта", "адрес электронной почты", "email", "e mail", "email address"},
    "PII_CELL_ADDRESS": {"адрес", "адрес регистрации", "адрес проживания", "место жительства", "домашний адрес", "address", "home address"},
    "PII_CELL_CARD": {"номер карты", "номер банковской карты", "банковская карта", "card number"},
}
PASSPORT_CONTEXT = {"дата выдачи", "паспорт дата выдачи", "дата выдачи паспорта", "код подразделения", "паспорт код подразделения", "код подразделения паспорта", "кем выдан", "кем выдан паспорт", "passport issue date", "issuing authority"}
HEADER_CODE = {label: code for code, labels in HEADER_GROUPS.items() for label in labels}
CATEGORY_TITLES = {
    "PII_CELL_INN": ("INN column cells", "Ячейки столбцов ИНН"),
    "PII_CELL_SNILS": ("SNILS column cells", "Ячейки столбцов СНИЛС"),
    "PII_CELL_PASSPORT": ("Passport column cells", "Ячейки столбцов паспорта"),
    "PII_CELL_FIO": ("Name column cells", "Ячейки столбцов ФИО"),
    "PII_CELL_BIRTHDATE": ("Birthdate column cells", "Ячейки столбцов даты рождения"),
    "PII_CELL_OMS": ("OMS policy column cells", "Ячейки столбцов ОМС"),
    "PII_CELL_PHONE": ("Phone column cells", "Ячейки столбцов телефона"),
    "PII_CELL_EMAIL": ("Email column cells", "Ячейки столбцов электронной почты"),
    "PII_CELL_ADDRESS": ("Address column cells", "Ячейки столбцов адреса"),
    "PII_CELL_CARD": ("Card column cells", "Ячейки столбцов номера карты"),
    "PII_CELL_PATTERN": ("Cells with a supported personal-data pattern", "Ячейки с шаблоном персональных данных"),
    "PII_CELL_REPEAT": ("Exact repeated candidate cells", "Ячейки с точным повтором выявленного значения"),
}


class XLSXContentError(Exception):
    """Fixed, non-content failure reason."""


def q(ns, name):
    return f"{{{ns}}}{name}"


def header_key(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("ё", "е")
    return " ".join(re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).replace("_", " ").split())


def decode_text(value):
    # The escape is consumed once; an escaped underscore does not cascade.
    result = ESC.sub(lambda m: chr(int(m.group(1), 16)), value)
    if FORBIDDEN_CELL_TEXT.search(result):
        raise XLSXContentError("Unsupported spreadsheet text encoding.")
    return result


def encode_text(value):
    value = ESC.sub(lambda m: "_x005F_" + m.group(0)[1:], value)
    return value.replace("\r", "_x000D_")


def string_value(node):
    # Only visible text runs; never carry phonetic annotations or other XML.
    parts = []
    for child in node:
        if child.tag == q(S, "t"):
            parts.append(child.text or "")
        elif child.tag == q(S, "r"):
            parts.extend(n.text or "" for n in child if n.tag == q(S, "t"))
    return decode_text("".join(parts))


def coordinate(ref):
    m = ADDRESS.fullmatch(ref or "")
    if not m:
        raise XLSXContentError("Invalid spreadsheet cell address.")
    col = 0
    for ch in m.group(1):
        col = col * 26 + ord(ch) - 64
    row = int(m.group(2))
    if row > MAX_ROW or col > MAX_COL:
        raise XLSXContentError("Spreadsheet cell address exceeds Excel limits.")
    return row, col


def column_name(col):
    out = ""
    while col:
        col, rem = divmod(col - 1, 26)
        out = chr(65 + rem) + out
    return out


@dataclass(frozen=True)
class Cell:
    kind: str
    value: str


@dataclass
class Sheet:
    cells: dict
    blocked: bool = False
    source_part: str = ""
    blockers: set = field(default_factory=set)
    hidden_cells: set = field(default_factory=set)
    formula_count: int = 0


@dataclass
class Model:
    sheets: list[Sheet]
    blocked: bool = False
    blockers: set = field(default_factory=set)


def read_model(archive, known, parse_xml, max_xml):
    """Resolve only internal ordinary worksheet parts and shared strings."""
    total_cells = 0
    total_chars = 0
    shared = []

    def part(key, expected):
        item = known.get(key.lower())
        if item is None or item.file_size > max_xml:
            raise XLSXContentError("Spreadsheet XML part missing or too large.")
        root = parse_xml(archive.read(item))
        if root.tag != expected:
            raise XLSXContentError("Unsupported spreadsheet XML namespace or structure.")
        return root

    def add_chars(value):
        nonlocal total_chars
        total_chars += len(value)
        if total_chars > MAX_CHARS:
            raise XLSXContentError("Spreadsheet content analysis limit reached.")
        return value

    workbook = part("xl/workbook.xml", q(S, "workbook"))
    rels = part("xl/_rels/workbook.xml.rels", q(P, "Relationships"))
    targets = {}
    blocked = False
    blockers=set()
    if workbook.find(q(S,"workbookProtection")) is not None:
        blocked=True;blockers.add("protected")
    for relationship in rels:
        if relationship.tag != q(P, "Relationship"):
            raise XLSXContentError("Malformed workbook relationships.")
        ident, kind, target = (relationship.get(k, "") for k in ("Id", "Type", "Target"))
        if not ident or ident in targets:
            raise XLSXContentError("Ambiguous workbook relationships.")
        if relationship.get("TargetMode", "").casefold() == "external":
            blocked = True;blockers.add("external")
        targets[ident] = (kind, target, relationship.get("TargetMode", ""))
    if "xl/sharedstrings.xml" in known:
        root = part("xl/sharedstrings.xml", q(S, "sst"))
        for si in root:
            if si.tag != q(S, "si"):
                raise XLSXContentError("Unsupported shared string structure.")
            if len(shared) >= MAX_CELLS:
                raise XLSXContentError("Spreadsheet content analysis limit reached.")
            shared.append(add_chars(string_value(si)))
    sheet_roots=workbook.findall(q(S,"sheets"))
    if len(sheet_roots)!=1:
        raise XLSXContentError("Malformed workbook sheet list.")
    sheets_root=sheet_roots[0]
    if not 1 <= len(sheets_root) <= MAX_SHEETS:
        raise XLSXContentError("Unsupported number of worksheets.")
    sheets = []
    visited = set()
    for entry in sheets_root:
        if entry.tag != q(S, "sheet"):
            raise XLSXContentError("Unsupported workbook sheet type.")
        ident = entry.get(q(R, "id"), "")
        relation = targets.get(ident)
        if not relation or relation[0] != R + "/worksheet" or relation[2] not in {"", "Internal"}:
            raise XLSXContentError("Unsupported worksheet relationship.")
        target = relation[1]
        if target.startswith("/xl/"):
            target = target[1:]
        else:
            target = "xl/" + target
        if not re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", target, re.I) or target.lower() in visited:
            raise XLSXContentError("Unsupported or duplicate worksheet part.")
        visited.add(target.lower())
        root = part(target, q(S, "worksheet"))
        hidden_sheet=entry.get("state", "visible") != "visible"
        sheet_blockers=set();hidden_columns=set();hidden_cells=set();formula_count=0
        if hidden_sheet:sheet_blockers.add("hidden_sheet")
        def hidden(node):
            if node.get("hidden", "").casefold() not in {"", "0", "false", "off"}:return True
            size=node.get("ht" if node.tag==q(S,"row") else "width","")
            return bool(re.fullmatch(r"0+(?:\.0+)?",size))
        for n in root.iter(q(S,"col")):
            if hidden(n):
                lo,hi=n.get("min",""),n.get("max","")
                if not re.fullmatch(r"[1-9][0-9]{0,4}",lo) or not re.fullmatch(r"[1-9][0-9]{0,4}",hi) or not 1<=int(lo)<=int(hi)<=MAX_COL:
                    raise XLSXContentError("Invalid hidden column range.")
                hidden_columns.update(range(int(lo),int(hi)+1));sheet_blockers.add("hidden_column")
        if any(hidden(n) for n in root.iter(q(S,"row"))):sheet_blockers.add("hidden_row")
        if root.find(q(S,"sheetProtection")) is not None:sheet_blockers.add("protected")
        if any(n.get("zeroHeight","").casefold() not in {"", "0", "false", "off"} for n in root.iter(q(S,"sheetFormatPr"))):sheet_blockers.add("unknown_visibility")
        contents=root.findall(q(S,"sheetData"))
        if len(contents)!=1:
            raise XLSXContentError("Missing or repeated sheet data.")
        content=contents[0]
        cells = {}
        seen = set()
        for row in content:
            if row.tag != q(S, "row"):
                raise XLSXContentError("Unsupported worksheet row structure.")
            row_hidden=hidden(row)
            for item in row:
                if item.tag != q(S, "c"):
                    raise XLSXContentError("Unsupported worksheet cell structure.")
                total_cells += 1
                if total_cells > MAX_CELLS:
                    raise XLSXContentError("Spreadsheet content analysis limit reached.")
                rownum, col = coordinate(item.get("r"))
                if row.get("r") not in {None, str(rownum)} or (rownum, col) in seen:
                    raise XLSXContentError("Duplicate or inconsistent worksheet cell.")
                seen.add((rownum, col))
                kinds=Counter(n.tag for n in item)
                if any(tag not in {q(S,"f"),q(S,"v"),q(S,"is"),q(S,"extLst")} or count!=1 for tag,count in kinds.items()):
                    raise XLSXContentError("Unsupported or repeated spreadsheet value part.")
                if q(S,"extLst") in kinds:sheet_blockers.add("cell_extension")
                if q(S,"f") in kinds:
                    formula_count+=1;sheet_blockers.add("formula")
                    # No cached values are copied. Complex/shared/array formulas
                    # may cover cells without an f node: do not flatten them.
                    f=item.find(q(S,"f"))
                    if f.attrib or len(f):sheet_blockers.add("complex_formula")
                    continue
                kind = item.get("t", "n")
                if (kind=="inlineStr" and q(S,"v") in kinds) or (kind!="inlineStr" and q(S,"is") in kinds):
                    raise XLSXContentError("Conflicting spreadsheet cell types.")
                value_node = item.find(q(S, "v"))
                value = value_node.text if value_node is not None else None
                if kind == "s":
                    if value is None or not re.fullmatch(r"[0-9]{1,6}", value) or int(value) >= len(shared):
                        raise XLSXContentError("Invalid shared string reference.")
                    value = shared[int(value)]
                    kind = "text"
                elif kind == "inlineStr":
                    inline = item.find(q(S, "is"))
                    if inline is None:
                        raise XLSXContentError("Invalid inline string cell.")
                    value = string_value(inline)
                    kind = "text"
                elif kind == "str":
                    value = decode_text(value or "")
                    kind = "text"
                elif kind == "n":
                    if value is not None and (len(value) > 100 or not NUMERIC.fullmatch(value)):
                        raise XLSXContentError("Unsupported numeric cell.")
                elif kind == "b":
                    if value not in {"0", "1", None}:
                        raise XLSXContentError("Unsupported Boolean cell.")
                elif kind == "d":
                    if value is not None and not ISO_DATE.fullmatch(value):
                        raise XLSXContentError("Unsupported date cell.")
                elif kind == "e":
                    if value not in ERRORS and value is not None:
                        raise XLSXContentError("Unsupported spreadsheet error cell.")
                else:
                    raise XLSXContentError("Unsupported spreadsheet cell type.")
                if value not in {None, ""}:
                    cells[(rownum, col)] = Cell(kind, add_chars(value))
                    if hidden_sheet or row_hidden or col in hidden_columns:hidden_cells.add((rownum,col))
        sheets.append(Sheet(cells,bool(sheet_blockers),target.lower(),sheet_blockers,hidden_cells,formula_count))
    # An unreferenced worksheet must not silently disappear from an export.
    all_worksheets = {n for n in known if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", n, re.I)}
    if visited != all_worksheets:
        raise XLSXContentError("Unreferenced or missing worksheet parts.")
    return Model(sheets,blocked,blockers)


def detect(model, *, scanner=None):
    """Return coordinates and fixed rule categories; no values in results."""
    marked = []
    header_cells = []
    all_values = set()
    for sheet in model.sheets:
        rows = {}
        for (row, col), cell in sheet.cells.items():
            if row <= MAX_HEADER_ROW and cell.kind == "text":
                key = header_key(cell.value)
                if key in HEADER_CODE or key in PASSPORT_CONTEXT:
                    rows.setdefault(row, {})[col] = key
        candidates = []
        for row, labels in rows.items():
            header = {col: HEADER_CODE[key] for col, key in labels.items() if key in HEADER_CODE}
            if "PII_CELL_PASSPORT" in header.values():
                header.update({col: "PII_CELL_PASSPORT" for col, key in labels.items() if key in PASSPORT_CONTEXT})
            if header:
                candidates.append((row, header))
        # Prefer the row with the most recognized fields, then the earliest
        # on ties. If another row describes a different table, fail closed.
        candidates.sort(key=lambda t: (-len(t[1]), t[0]))
        if candidates:
            header_row, header = candidates[0]
            if any(other != header for _, other in candidates[1:]):
                sheet.blocked = True;sheet.blockers.add("ambiguous_header")
        else:
            header_row, header = 0, {}
        preserved_headers = {(row, col) for row, labels in candidates if labels == header for col in labels}
        header_cells.append(preserved_headers)
        flags = {}
        for coord, cell in sheet.cells.items():
            row, col = coord
            if row > header_row and col in header and coord not in preserved_headers:
                flags[coord] = header[col]
            elif count_patterns(cell.value,scanner=scanner):
                flags[coord] = "PII_CELL_PATTERN"
        for coord in flags:
            value = sheet.cells[coord].value
            if len(value) >= 4:
                all_values.add(value)
        marked.append(flags)
    # Exact repeated long candidate values may be stored in an unrelated
    # column. Remove the cell there too; never attempt arbitrary substring guesses.
    for sheet, flags, preserved in zip(model.sheets, marked, header_cells):
        for coord, cell in sheet.cells.items():
            if coord not in flags and coord not in preserved and cell.value in all_values:
                flags[coord] = "PII_CELL_REPEAT"
    return marked


def location_ranges(flags):
    """Fixed addresses only: vertical adjacent cells are compacted."""
    by_column={}
    for (row,col),code in flags.items():
        by_column.setdefault((code,col),[]).append(row)
    for (code,col),rows in sorted(by_column.items()):
        name=column_name(col)
        start=last=None
        for row in sorted(rows):
            if last is not None and row != last+1:
                yield code, f"{name}{start}" if start==last else f"{name}{start}:{name}{last}"
                start=None
            if start is None:
                start=row
            last=row
        if start is not None:
            yield code, f"{name}{start}" if start==last else f"{name}{start}:{name}{last}"


def blocker_codes(model):
    return sorted(model.blockers.union(*(sheet.blockers for sheet in model.sheets)))


def recovery(model, marked):
    """Explicit static-values copy. Never copy formulas/caches or hidden cells.

    Original contextual detections are retained and unioned with detections in
    the projected visible data. Generic empty sheets preserve sheet ordinals.
    """
    reasons=set(blocker_codes(model));allowed={"formula","hidden_sheet","hidden_row","hidden_column"}
    if not reasons or reasons-allowed:return None
    sheets=[Sheet({coord:cell for coord,cell in sheet.cells.items() if coord not in sheet.hidden_cells}) for sheet in model.sheets]
    projected=Model(sheets);new=detect(projected)
    if any(s.blocked for s in projected.sheets):return None
    flags=[]
    for sheet,before,after in zip(sheets,marked,new):
        flags.append({**after,**{coord:code for coord,code in before.items() if coord in sheet.cells}})
    omitted_formula=sum(s.formula_count for s in model.sheets);omitted_hidden=sum(len(s.hidden_cells) for s in model.sheets)
    return projected,flags,{"eligible":bool(any(s.cells for s in sheets) and (sum(map(len,flags)) or (sum(map(len,marked)) and omitted_hidden))),"cells":sum(map(len,flags)),"omitted_formula":omitted_formula,"omitted_hidden":omitted_hidden}


def summarize(model, marked):
    counts = Counter(code for sheet in marked for code in sheet.values())
    blocked = model.blocked or any(sheet.blocked for sheet in model.sheets)
    projection=recovery(model,marked)
    return {"eligible": bool(counts) and not blocked, "cells": sum(counts.values()),
            "categories": dict(sorted(counts.items())), "sheets": len(model.sheets),
            "reason": "unsupported_structure" if blocked else ("ready" if counts else "no_candidates"),
            "blockers":blocker_codes(model),"recovery":projection[2] if projection else None}


def xml_bytes(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def relationship(root, ident, kind, target):
    ET.SubElement(root, q(P, "Relationship"), {"Id": ident, "Type": R + "/" + kind, "Target": target})


def export_copy(model, marked):
    """New minimal package: only safe cell scalars, generic sheet names."""
    package = {}
    types = ET.Element(q(C, "Types"))
    ET.SubElement(types, q(C, "Default"), {"Extension": "rels", "ContentType": "application/vnd.openxmlformats-package.relationships+xml"})
    ET.SubElement(types, q(C, "Default"), {"Extension": "xml", "ContentType": "application/xml"})
    ET.SubElement(types, q(C, "Override"), {"PartName": "/xl/workbook.xml", "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"})
    rootrels = ET.Element(q(P, "Relationships"))
    relationship(rootrels, "rId1", "officeDocument", "xl/workbook.xml")
    workbook = ET.Element(q(S, "workbook"))
    sheets = ET.SubElement(workbook, q(S, "sheets"))
    wb_rels = ET.Element(q(P, "Relationships"))
    expected = []
    for index, (sheet, flags) in enumerate(zip(model.sheets, marked), 1):
        relid, path = f"rId{index}", f"worksheets/sheet{index}.xml"
        ET.SubElement(sheets, q(S, "sheet"), {"name": f"Sheet {index}", "sheetId": str(index), q(R, "id"): relid})
        relationship(wb_rels, relid, "worksheet", path)
        ET.SubElement(types, q(C, "Override"), {"PartName": "/xl/" + path, "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"})
        worksheet = ET.Element(q(S, "worksheet"))
        data = ET.SubElement(worksheet, q(S, "sheetData"))
        retained = {coord: cell for coord, cell in sheet.cells.items() if coord not in flags}
        expected.append(retained)
        last_row, row_node = 0, None
        for (row, col), cell in sorted(retained.items()):
            if row != last_row:
                row_node = ET.SubElement(data, q(S, "row"), {"r": str(row)})
                last_row = row
            attrs = {"r": f"{column_name(col)}{row}", "t": "inlineStr" if cell.kind == "text" else cell.kind}
            node = ET.SubElement(row_node, q(S, "c"), attrs)
            if cell.kind == "text":
                # Explicit inline strings: a leading = or + remains text,
                # not an Excel formula or external command.
                inline = ET.SubElement(node, q(S, "is"))
                ET.SubElement(inline, q(S, "t"), {q(XML, "space"): "preserve"}).text = encode_text(cell.value)
            else:
                ET.SubElement(node, q(S, "v")).text = cell.value
        package["xl/" + path] = xml_bytes(worksheet)
    package["[Content_Types].xml"] = xml_bytes(types)
    package["_rels/.rels"] = xml_bytes(rootrels)
    package["xl/workbook.xml"] = xml_bytes(workbook)
    package["xl/_rels/workbook.xml.rels"] = xml_bytes(wb_rels)
    output = BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for path, blob in sorted(package.items()):
            info = zipfile.ZipInfo(path)
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, blob)
    return output.getvalue(), expected, {part.lower() for part in package}
