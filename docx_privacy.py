"""Conservative DOCX text and simple table copy. No original ZIP parts are copied."""
from io import BytesIO
from dataclasses import dataclass
from xml.etree import ElementTree as ET
import zipfile
from pii_patterns import match_spans, MAX_TEXT_CHARS, MAX_TEXT_UNITS
from xlsx_privacy import HEADER_CODE, PASSPORT_CONTEXT, header_key, CATEGORY_TITLES

W="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
C="http://schemas.openxmlformats.org/package/2006/content-types"
P="http://schemas.openxmlformats.org/package/2006/relationships"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XML="http://www.w3.org/XML/1998/namespace"
PARTS={"[content_types].xml","_rels/.rels","word/document.xml"}
ALLOWED=PARTS|{"word/_rels/document.xml.rels","word/styles.xml","word/styleswitheffects.xml",
               "word/settings.xml","word/websettings.xml","word/fonttable.xml","word/theme/theme1.xml",
               "word/numbering.xml","docprops/core.xml","docprops/app.xml","docprops/custom.xml",
               "docprops/thumbnail.jpeg","docprops/thumbnail.png"}
FMT={"b","bCs","i","iCs","u","sz","szCs","color","rFonts","lang","highlight","strike","dstrike",
     "spacing","kern","position","vertAlign","caps","smallCaps","shd","rtl","cs"}
PAR={"pStyle","jc","spacing","ind","keepNext","keepLines","widowControl","contextualSpacing","rPr","bidi","outlineLvl"}

class Unsupported(ValueError): pass

MARKER="[REDACTED]"
MAX_SELECTION=100
# First-row exact headers only, including a small explicit neutral vocabulary.
# Avoid treating key/value forms or arbitrary prose as column headers.
NEUTRAL_HEADERS={"номер","номер записи","порядковый номер","п п","n","no","id","код","должность","отделение","подразделение","примечание","комментарий","статус","дата","номер заказа","order","reference","notes","status","department","position","date"}
COLUMN_TITLES={code.replace("PII_CELL_","PII_WORD_COLUMN_"): ("Word: "+en,"Word: "+ru) for code,(en,ru) in CATEGORY_TITLES.items() if code not in {"PII_CELL_PATTERN","PII_CELL_REPEAT"}}

def contextual(document):
    """Fixed paragraph indexes/categories; no values enter reports."""
    flags={}
    for block in document.layout:
        if isinstance(block,int) or len(block)<2:continue
        labels=[]
        for cell in block[0]:
            value=" ".join(document.paragraphs[i] for i in cell).strip()
            labels.append(header_key(value) if 0<len(value)<=100 else "")
        columns={i:HEADER_CODE[label] for i,label in enumerate(labels) if label in HEADER_CODE}
        if not columns:continue
        passport="PII_CELL_PASSPORT" in columns.values()
        if passport:columns.update({i:"PII_CELL_PASSPORT" for i,label in enumerate(labels) if label in PASSPORT_CONTEXT})
        if any(i not in columns and label not in NEUTRAL_HEADERS for i,label in enumerate(labels)):continue
        for row in block[1:]:
            for col,code in columns.items():
                for i in row[col]:
                    value=document.paragraphs[i]
                    if value.strip() and value.strip()!=MARKER:
                        flags[i]=code.replace("PII_CELL_","PII_WORD_COLUMN_")
    return flags

def plan(document, *, scanner=None):
    flags=contextual(document); spans={}
    for i,value in enumerate(document.paragraphs):
        found=[(0,len(value))] if i in flags else match_spans(value,scanner=scanner)
        if found:spans[i]=found
    return spans,flags

def apply_selection(document,selected=None):
    spans,_=plan(document)
    if selected is not None:
        if not isinstance(selected,list) or not 1<=len(selected)<=MAX_SELECTION or any(type(i) is not int or i<1 for i in selected) or len(set(selected))!=len(selected) or any(i-1 not in spans for i in selected):
            raise Unsupported("Invalid or unreported Word selection")
        wanted={i-1 for i in selected}
    else:wanted=set(spans)
    cleaned=list(document.paragraphs);count=0
    for i in wanted:
        start=0;pieces=[];text=cleaned[i]
        for a,b in spans[i]:pieces.extend([text[start:a],MARKER]);start=b;count+=1
        pieces.append(text[start:]);cleaned[i]="".join(pieces)
    return cleaned,count,len(wanted),{i:s for i,s in spans.items() if i not in wanted}


@dataclass(frozen=True)
class Document:
    paragraphs: tuple[str, ...]
    # Each block is a paragraph index or a tuple of rows of cells of paragraph indices.
    layout: tuple

    def table_locations(self):
        locations={}; table=0
        for block in self.layout:
            if isinstance(block,int): continue
            table+=1
            for row,cells in enumerate(block,1):
                for col,indices in enumerate(cells,1):
                    for i in indices:
                        locations[f"paragraph:{i+1}"]=f"paragraph:{i+1}/table:{table}/row:{row}/cell:{col}"
        return locations

# Formatting is discarded, not copied. Permit only ordinary structural/visual
# properties; refuse gridSpan/vMerge/hMerge, nesting, revision and conditional data.
TABLE_FMT={"tblStyle","tblW","jc","tblCellSpacing","tblInd","tblBorders","shd","tblLayout","tblCellMar","tblLook","tblCaption","tblDescription"}
ROW_FMT={"cantSplit","trHeight","tblHeader","tblCellSpacing","jc"}
CELL_FMT={"tcW","tcBorders","shd","noWrap","tcMar","vAlign","hideMark"}
BORDER_NAMES={"top","left","bottom","right","insideH","insideV","start","end","tl2br","tr2bl"}
MARGIN_NAMES={"top","left","bottom","right","start","end"}
MAX_TABLE_COLUMNS=63

def table_props(node,allowed):
    seen=set()
    for child in node:
        name=local(child.tag)
        if child.tag!=q(W,name) or name not in allowed or name in seen:
            raise Unsupported("Unsupported table properties")
        seen.add(name)
        nested=BORDER_NAMES if name.endswith("Borders") else MARGIN_NAMES if name.endswith("Mar") else set()
        if any(c.tag not in {q(W,key) for key in nested} or len(c) for c in child):
            raise Unsupported("Unsupported table property structure")


def q(ns,name): return f"{{{ns}}}{name}"

def local(tag): return tag.split("}")[-1]

def read(archive,known,parse,max_xml):
    if not PARTS.issubset(known) or not set(known).issubset(ALLOWED):
        raise Unsupported("Unsupported document parts")
    def part(name):
        item=known[name]
        if item.file_size>max_xml: raise Unsupported("Document part too large")
        return parse(archive.read(item))
    # No external, macro, signature, embedded or unrecognized relationships.
    known_kinds={"officeDocument","styles","stylesWithEffects","settings","webSettings","fontTable","theme","numbering",
                 "core-properties","extended-properties","custom-properties","thumbnail"}
    for name in known:
        if name.endswith(".rels"):
            root=part(name)
            if root.tag!=q(P,"Relationships"): raise Unsupported("Invalid relationship manifest")
            for rel in root:
                if rel.tag!=q(P,"Relationship") or rel.get("TargetMode","").lower()=="external" or rel.get("Type","").rsplit("/",1)[-1] not in known_kinds:
                    raise Unsupported("Unsupported relationships")
    # Do not expose text hidden via style inheritance or protection.
    for name in ("word/styles.xml","word/styleswitheffects.xml","word/settings.xml"):
        if name in known:
            for node in part(name).iter():
                if node.tag in {q(W,key) for key in ("vanish","webHidden","specVanish","documentProtection","writeProtection")}:
                    if node.get(q(W,"val"),"1").lower() not in {"0","false","off"}:
                        raise Unsupported("Hidden or protected content")
    root=part("word/document.xml")
    bodies=root.findall(q(W,"body"))
    if root.tag!=q(W,"document") or len(bodies)!=1 or len(root)!=1:
        raise Unsupported("Unsupported document structure")
    paragraphs=[]; chars=0; layout=[]
    def paragraph(p):
        nonlocal chars
        if p.tag!=q(W,"p"): raise Unsupported("Unsupported paragraph")
        if len(paragraphs)>=MAX_TEXT_UNITS: raise Unsupported("Paragraph limit")
        runs=[]
        for run in p:
            if run.tag==q(W,"pPr"):
                for node in run:
                    if node.tag not in {q(W,key) for key in PAR}: raise Unsupported("Unsupported paragraph properties")
                    if node.tag==q(W,"rPr"):
                        if any(x.tag not in {q(W,key) for key in FMT} or len(x) for x in node):
                            raise Unsupported("Unsupported paragraph run properties")
                    elif len(node): raise Unsupported("Unsupported nested paragraph properties")
                continue
            if run.tag!=q(W,"r"): raise Unsupported("Unsupported run")
            for node in run:
                if node.tag==q(W,"rPr"):
                    if any(x.tag not in {q(W,key) for key in FMT} or len(x) for x in node):
                        raise Unsupported("Unsupported run formatting")
                elif node.tag==q(W,"t") and not len(node):
                    text=node.text or ""
                    chars+=len(text)
                    if chars>MAX_TEXT_CHARS: raise Unsupported("Text limit")
                    runs.append(text)
                else: raise Unsupported("Unsupported visible text structure")
        paragraphs.append("".join(runs))
        return len(paragraphs)-1

    def table(tbl):
        rows=[]; grid=None; seen_props=False
        for child in tbl:
            if child.tag==q(W,"tblPr") and not rows and grid is None and not seen_props:
                table_props(child,TABLE_FMT); seen_props=True
            elif child.tag==q(W,"tblGrid") and not rows and grid is None:
                if not 1<=len(child)<=MAX_TABLE_COLUMNS or any(c.tag!=q(W,"gridCol") or len(c) for c in child):
                    raise Unsupported("Unsupported table grid")
                grid=len(child)
            elif child.tag==q(W,"tr") and grid is not None:
                cells=[]; row_props=False
                for item in child:
                    if item.tag==q(W,"trPr") and not cells and not row_props:
                        table_props(item,ROW_FMT); row_props=True
                        continue
                    if item.tag!=q(W,"tc"): raise Unsupported("Unsupported row structure")
                    indices=[]; cell_props=False
                    for content in item:
                        if content.tag==q(W,"tcPr") and not indices and not cell_props:
                            table_props(content,CELL_FMT); cell_props=True
                            continue
                        indices.append(paragraph(content))
                    if not indices: raise Unsupported("Cell has no paragraph")
                    cells.append(tuple(indices))
                    if len(cells)>grid: raise Unsupported("Nonrectangular table")
                if len(cells)!=grid: raise Unsupported("Nonrectangular table")
                rows.append(tuple(cells))
            else: raise Unsupported("Unsupported table structure")
        if not rows: raise Unsupported("Table has no rows")
        return tuple(rows)
    sections=False
    for p in bodies[0]:
        if p.tag==q(W,"sectPr") and not sections:
            if any(n.tag not in {q(W,key) for key in {"pgSz","pgMar","cols","docGrid","type","titlePg","pgNumType","lnNumType","vAlign","paperSrc","textDirection","bidi","formProt","noEndnote","rtlGutter"}} for n in p):
                raise Unsupported("Unsupported section")
            sections=True
            continue
        if sections: raise Unsupported("Content after final section")
        if p.tag==q(W,"p"): layout.append(paragraph(p))
        elif p.tag==q(W,"tbl"): layout.append(table(p))
        else: raise Unsupported("Unsupported body structure")
    return Document(tuple(paragraphs),tuple(layout))

def redact(paragraphs):
    cleaned=[]; count=0; changed=0
    for text in paragraphs:
        spans=match_spans(text)
        if spans: changed+=1
        count+=len(spans)
        start=0; pieces=[]
        for a,b in spans:
            pieces.extend([text[start:a],"[REDACTED]"]); start=b
        pieces.append(text[start:])
        cleaned.append("".join(pieces))
    return cleaned,count,changed

def summary(document, *, scanner=None):
    spans,flags=plan(document,scanner=scanner);locations=document.table_locations();count=sum(map(len,spans.values()))
    choices=[{"paragraph":i+1,"location":locations.get(f"paragraph:{i+1}",f"paragraph:{i+1}"),"matches":len(s),"contextual":i in flags} for i,s in spans.items()] if len(spans)<=MAX_SELECTION else []
    return {"eligible":bool(count),"matches":count,"paragraphs":len(spans),"reason":"ready" if count else "no_candidates","choices":choices,"contextual_paragraphs":len(flags)}

def export(paragraphs,layout=None):
    # Explicit default namespaces are accepted by Office and LibreOffice.
    types=(f'<Types xmlns="{C}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
           '</Types>').encode()
    rels=(f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>').encode()
    document=ET.Element(q(W,"document")); body=ET.SubElement(document,q(W,"body"))
    def append_paragraph(parent,value):
        p=ET.SubElement(parent,q(W,"p"))
        r=ET.SubElement(p,q(W,"r"))
        ET.SubElement(r,q(W,"t"),{q(XML,"space"):"preserve"}).text=value
    for block in range(len(paragraphs)) if layout is None else layout:
        if isinstance(block,int):
            append_paragraph(body,paragraphs[block]); continue
        tbl=ET.SubElement(body,q(W,"tbl"))
        prop=ET.SubElement(tbl,q(W,"tblPr"))
        ET.SubElement(prop,q(W,"tblW"),{q(W,"w"):"0",q(W,"type"):"auto"})
        borders=ET.SubElement(prop,q(W,"tblBorders"))
        for edge in ("top","left","bottom","right","insideH","insideV"):
            ET.SubElement(borders,q(W,edge),{q(W,"val"):"single",q(W,"sz"):"4",q(W,"color"):"auto"})
        grid=ET.SubElement(tbl,q(W,"tblGrid"))
        for _ in block[0]: ET.SubElement(grid,q(W,"gridCol"),{q(W,"w"):str(9000//len(block[0]))})
        for row in block:
            tr=ET.SubElement(tbl,q(W,"tr"))
            for cell in row:
                tc=ET.SubElement(tr,q(W,"tc"))
                for i in cell: append_paragraph(tc,paragraphs[i])
    out=BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,blob in (("[Content_Types].xml",types),("_rels/.rels",rels),("word/document.xml",ET.tostring(document,encoding="utf-8",xml_declaration=True))):
            z.writestr(name,blob)
    return out.getvalue()
