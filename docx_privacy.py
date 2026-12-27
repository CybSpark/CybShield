"""Conservative text-only DOCX copy. No original ZIP parts are copied."""
from io import BytesIO
from xml.etree import ElementTree as ET
import zipfile
from pii_patterns import match_spans, MAX_TEXT_CHARS, MAX_TEXT_UNITS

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
    paragraphs=[]; chars=0
    for p in bodies[0]:
        if p.tag==q(W,"sectPr"):
            # Reject header/footer references and other section-specific content.
            if any(local(n.tag) not in {"pgSz","pgMar","cols","docGrid","type","titlePg","pgNumType","lnNumType","vAlign","paperSrc","textDirection","bidi","formProt","noEndnote","rtlGutter"} for n in p):
                raise Unsupported("Unsupported section")
            continue
        if p.tag!=q(W,"p"): raise Unsupported("Only ordinary text paragraphs are supported")
        if len(paragraphs)>=MAX_TEXT_UNITS: raise Unsupported("Paragraph limit")
        runs=[]
        for run in p:
            if run.tag==q(W,"pPr"):
                for node in run:
                    if node.tag not in {q(W,key) for key in PAR}: raise Unsupported("Unsupported paragraph properties")
                    if node.tag==q(W,"rPr") and any(x.tag not in {q(W,key) for key in FMT} or len(x) for x in node):
                        raise Unsupported("Unsupported paragraph run properties")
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
    return paragraphs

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

def summary(paragraphs):
    _,count,changed=redact(paragraphs)
    return {"eligible":bool(count),"matches":count,"paragraphs":changed,"reason":"ready" if count else "no_candidates"}

def export(paragraphs):
    # Explicit default namespaces are accepted by Office and LibreOffice.
    types=(f'<Types xmlns="{C}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
           '</Types>').encode()
    rels=(f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>').encode()
    document=ET.Element(q(W,"document")); body=ET.SubElement(document,q(W,"body"))
    for value in paragraphs:
        p=ET.SubElement(body,q(W,"p"))
        r=ET.SubElement(p,q(W,"r"))
        ET.SubElement(r,q(W,"t"),{q(XML,"space"):"preserve"}).text=value
    out=BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,blob in (("[Content_Types].xml",types),("_rels/.rels",rels),("word/document.xml",ET.tostring(document,encoding="utf-8",xml_declaration=True))):
            z.writestr(name,blob)
    return out.getvalue()
