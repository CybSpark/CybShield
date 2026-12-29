"""Measure the actual bounded document worker on synthetic DOCX and XLSX.

No document values enter the output. Exact report equality (other than the
backend counters) is a hard precondition, not a timing assumption.
"""
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import statistics
import sys
import time
from xml.etree import ElementTree as ET
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import docx_privacy as d
import xlsx_privacy as x
from cybshield import inspect_document
from pii_native import backend_name

EXAMPLES=[
    "обычная запись: синтетические данные",
    "контакт synthetic@example.invalid",
    "ИНН 0000000000",
    "СНИЛС 000-000-000 00",
    "паспорт 00 00 000000",
    "ФИО Тестов Иван Иванович",
    "телефон +79000000000",
    "DOB 1.2.1999",
    "ОМС 0000 0000 0000 0000",
    "проверка: 4111111111111111",
]
def fixtures():
    rng=random.Random(31003)
    # Mixed paragraphs (some long narrative, some short labels) and small
    # spreadsheet cells, all generated here, no Office install necessary.
    paragraphs=[]
    for i in range(420):
        blocks=[rng.choice(EXAMPLES) for _ in range(45)]
        paragraphs.append(f"Синтетический абзац {i+1}: "+"; ".join(blocks))
    docx=d.export(paragraphs)
    rows=650;cols=12
    wb=ET.Element(x.q(x.S,"workbook"))
    sheets=ET.SubElement(wb,x.q(x.S,"sheets"))
    ET.SubElement(sheets,x.q(x.S,"sheet"),{"name":"Synthetic","sheetId":"1",x.q(x.R,"id"):"rId1"})
    rels=ET.Element(x.q(x.P,"Relationships"))
    x.relationship(rels,"rId1","worksheet","worksheets/sheet1.xml")
    sheet=ET.Element(x.q(x.S,"worksheet"));body=ET.SubElement(sheet,x.q(x.S,"sheetData"))
    chars=0
    for row in range(1,rows+1):
        node=ET.SubElement(body,x.q(x.S,"row"),{"r":str(row)})
        for col in range(1,cols+1):
            value="; ".join(rng.choice(EXAMPLES) for _ in range(3))
            chars+=len(value)
            cell=ET.SubElement(node,x.q(x.S,"c"),{"r":f"{x.column_name(col)}{row}","t":"inlineStr"})
            ET.SubElement(ET.SubElement(cell,x.q(x.S,"is")),x.q(x.S,"t")).text=value
    manifest='<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
    parts={"[Content_Types].xml":manifest,"xl/workbook.xml":x.xml_bytes(wb),
           "xl/_rels/workbook.xml.rels":x.xml_bytes(rels),
           "xl/worksheets/sheet1.xml":x.xml_bytes(sheet)}
    out=BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for name,value in parts.items():z.writestr(name,value)
    return [
        ("representative.docx",docx,sum(map(len,paragraphs)),len(paragraphs)),
        ("representative.xlsx",out.getvalue(),chars,rows*cols),
    ]

def comparable(report):
    return {k:v for k,v in report.items() if k!="pii_backend"}

def main():
    assert backend_name()=="rust-shadow-v2","Native backend required"
    workloads=[]
    for name,blob,chars,units in fixtures():
        digest=hashlib.sha256(blob).hexdigest()
        python=inspect_document(blob,name,pii_backend="python")
        assert python["status"]=="review" and python["findings"],"Fixture must be supported with findings"
        samples={mode:[] for mode in ("python","shadow","rust-fast")}
        # warmup, and alternate order per repetition to reduce order effects.
        for mode in samples:
            r=inspect_document(blob,name,pii_backend=mode)
            assert comparable(r)==comparable(python),f"Report mismatch: {name}, {mode}"
            if mode=="rust-fast":
                assert r["pii_backend"]["effective"]=="rust-fast" and r["pii_backend"]["reference_calls"]==0
        for rep in range(5):
            ordered=list(samples)
            if rep%2:ordered.reverse()
            for mode in ordered:
                start=time.perf_counter_ns()
                report=inspect_document(blob,name,pii_backend=mode)
                samples[mode].append((time.perf_counter_ns()-start)/1e6)
                assert comparable(report)==comparable(python),f"Report mismatch: {name}, {mode}"
                assert hashlib.sha256(blob).hexdigest()==digest
                if mode=="rust-fast":
                    assert report["pii_backend"]["effective"]=="rust-fast" and report["pii_backend"]["reference_calls"]==0
        medians={k:round(statistics.median(v),3) for k,v in samples.items()}
        workloads.append({"fixture":name,"archive_bytes":len(blob),"text_characters":chars,"paragraphs_or_cells":units,
                          "report_findings":len(python["findings"]),"backend_median_ms":medians,
                          "python_to_fast_speedup":round(medians["python"]/medians["rust-fast"],3),
                          "shadow_to_fast_speedup":round(medians["shadow"]/medians["rust-fast"],3)})
    result={"format":1,"scope":"actual inspect_document disposable worker; excludes browser, rendering and copy creation",
            "platform":platform.platform(),"machine":platform.machine(),"processor":platform.processor(),
            "logical_cpus":os.cpu_count(),"python":platform.python_version(),"rust":os.environ.get("CYBSHIELD_BENCH_RUST","not recorded"),
            "repetitions":5,"statistic":"median elapsed ms; one warm-up per mode; verified identical reports on synthetic data",
            "workloads":workloads}
    print(json.dumps(result,indent=2))
    if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
