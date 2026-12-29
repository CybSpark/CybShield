"""Same-run exact stage-3 versus current Office-worker timings.

Extract the pinned parent source with git archive. Each timed invocation runs
the actual inspect_document disposable worker; Python process launch for this
benchmark harness itself is excluded. Synthetic fixtures, unchanged original
hashes, identical complete report digests except backend counters, no values
in output. Compare both explicit fast and default guarded paths.
"""
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree as ET
import zipfile

BASELINE = "842e66084ab21af580a90adaac143f315e68cc8e"
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve()
RUNTIME = ["cybshield.py","docx_privacy.py","xlsx_privacy.py","pii_patterns.py","pii_native.py",
           "pdf_inspector.py","pdf_redact.py","worker_limits.py","rust-core","web"]

def digest(data):
    return hashlib.sha256(data).hexdigest()

def worker(source,path,mode):
    """Run one measurement in an interpreter with only the selected app source."""
    sys.path.insert(0,str(source))
    import cybshield
    from pii_native import backend_name
    assert Path(cybshield.__file__).resolve()==source/"cybshield.py"
    assert backend_name()=="rust-shadow-v2"
    original=Path(path).read_bytes()
    start=time.perf_counter_ns()
    report=cybshield.inspect_document(original,Path(path).name,pii_backend=mode)
    elapsed=(time.perf_counter_ns()-start)/1e6
    assert report["status"]=="review" and report["findings"]
    assert report["sha256"]==digest(original)==digest(Path(path).read_bytes())
    summary=report.pop("pii_backend")
    assert summary["requested"]==mode
    if mode=="rust-fast":
        assert summary["effective"]=="rust-fast" and summary["reference_calls"]==0
    else:
        assert summary["effective"]=="reference-checked"
    return {"ms":elapsed,"report_sha256":digest(json.dumps(report,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")),
            "original_sha256":report["sha256"],
            "findings":len(report["findings"]),"backend":summary}

def extract_baseline(destination):
    found=subprocess.check_output(["git","rev-parse",BASELINE+"^{commit}"],cwd=ROOT,text=True).strip()
    assert found==BASELINE
    subprocess.run(["git","merge-base","--is-ancestor",BASELINE,"HEAD"],cwd=ROOT,check=True)
    data=subprocess.check_output(["git","archive","--format=zip",BASELINE,*RUNTIME],cwd=ROOT)
    with zipfile.ZipFile(BytesIO(data)) as z:
        for name in z.namelist():
            assert not Path(name).is_absolute() and ".." not in Path(name).parts
        z.extractall(destination)
    # Stage4's Rust source is unchanged. Reuse exactly the same compiled native
    # bytes in both isolated source snapshots; if a future branch changes it,
    # compile the pinned baseline offline instead.
    target=Path("rust-core")/"target"/"release"
    libname=("cybshield_pii.dll" if os.name=="nt" else
             "libcybshield_pii.dylib" if sys.platform=="darwin" else "libcybshield_pii.so")
    same=subprocess.run(["git","diff","--quiet",BASELINE,"HEAD","--","rust-core"],cwd=ROOT).returncode==0
    if same:
        (destination/target).mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/target/libname,destination/target/libname)
        assert digest((ROOT/target/libname).read_bytes())==digest((destination/target/libname).read_bytes())
    else:
        subprocess.run(["cargo","build","--offline","--locked","--release","--manifest-path",str(destination/"rust-core/Cargo.toml")],cwd=destination,check=True)
    return same

def workload_files():
    from ci.benchmark_documents import fixtures
    import docx_privacy as d
    import xlsx_privacy as x
    original=fixtures()
    word,xlsx=original
    yield word
    yield xlsx
    # Preserve the exact workbook structure but add a unique ordinary suffix
    # to every inline cell, stressing the bounded cache on non-repeated data.
    def transform(blob,small=False):
        with zipfile.ZipFile(BytesIO(blob)) as z:
            parts={n:z.read(n) for n in z.namelist()}
        root=ET.fromstring(parts["xl/worksheets/sheet1.xml"])
        body=root.find(x.q(x.S,"sheetData"))
        if small:
            for i,row in enumerate(list(body)):
                if i>=12:body.remove(row)
                else:
                    for j,cell in enumerate(list(row)):
                        if j>=6:row.remove(cell)
        for i,node in enumerate(root.iter(x.q(x.S,"t")),1):
            if not small:node.text=(node.text or "")+f" ; ordinary unit {i}"
        chars=sum(len(n.text or "") for n in root.iter(x.q(x.S,"t")))
        cells=sum(1 for _ in root.iter(x.q(x.S,"c")))
        parts["xl/worksheets/sheet1.xml"]=x.xml_bytes(root)
        out=BytesIO()
        with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
            for name,data in parts.items():z.writestr(name,data)
        return out.getvalue(),chars,cells
    unique,chars,cells=transform(xlsx[1])
    yield "unique.xlsx",unique,chars,cells
    short=["Синтетический тест", "Контакт synthetic@example.invalid",
           "ИНН 0000000000", "СНИЛС 000-000-000 00",
           "обычный абзац с сохранением границ","😀ФИО Тестов Иван Иванович"]
    yield "small.docx",d.export(short),sum(map(len,short)),len(short)
    small,chars,cells=transform(xlsx[1],small=True)
    yield "small.xlsx",small,chars,cells

def invoke(source,path,mode):
    env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1"}
    p=subprocess.run([sys.executable,str(SCRIPT),"--worker",str(source),str(path),mode],
                     cwd=source,env=env,capture_output=True,timeout=60)
    if p.returncode!=0:
        raise RuntimeError(f"Synthetic worker failed: {path.name}, {mode}")
    return json.loads(p.stdout)

def main(output):
    sys.path.insert(0,str(ROOT))
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    with tempfile.TemporaryDirectory(prefix="cybshield-stage4-") as tmp:
        tmp=Path(tmp).resolve()
        baseline=tmp/"baseline";baseline.mkdir()
        same=extract_baseline(baseline)
        fixtures=tmp/"fixtures";fixtures.mkdir()
        workloads=[]
        versions={"stage3":baseline,"stage4":ROOT}
        modes=("rust-fast","shadow")
        for name,blob,chars,units in workload_files():
            p=fixtures/name;p.write_bytes(blob)
            original_hash=digest(blob)
            medians={}
            backends={}
            expected_digest=None
            findings=None
            for mode in modes:
                elapsed={k:[] for k in versions}
                for repetition in range(6): # first is untimed warmup on each variant
                    order=list(versions)
                    if repetition%2:order.reverse()
                    for variant in order:
                        result=invoke(versions[variant],p,mode)
                        assert result["original_sha256"]==original_hash
                        assert digest(p.read_bytes())==original_hash
                        if expected_digest is None:
                            expected_digest=result["report_sha256"];findings=result["findings"]
                        assert result["report_sha256"]==expected_digest, f"Report mismatch {name} {variant} {mode}"
                        if repetition:elapsed[variant].append(result["ms"])
                        backends[(variant,mode)]=result["backend"]
                old,new=(round(statistics.median(elapsed[k]),3) for k in versions)
                medians[mode]={"stage3_ms":old,"stage4_ms":new,"speedup":round(old/new,3)}
                if mode=="rust-fast":
                    a,b=backends[("stage3",mode)],backends[("stage4",mode)]
                    assert a["native_calls"]==b["native_calls"]+b["reused_calls"]
                else:
                    assert backends[("stage3",mode)]["reference_calls"]==backends[("stage4",mode)]["reference_calls"]
            a,b=backends[("stage3","rust-fast")],backends[("stage4","rust-fast")]
            workloads.append({"fixture":name,"archive_bytes":len(blob),"text_characters":chars,"paragraphs_or_cells":units,
                              "report_findings":findings,"identical_report_sha256":expected_digest,
                              "original_sha256":original_hash,"modes":medians,
                              "fast_native_calls_stage3":a["native_calls"],"fast_native_calls_stage4":b["native_calls"],
                              "fast_reused_calls_stage4":b["reused_calls"]})
        report={"format":1,"baseline_commit":BASELINE,"current_commit":head,"same_native_binary":same,
                "scope":"actual inspect_document disposable worker; identical synthetic files/reports; excludes benchmark harness startup, browser rendering and copy creation",
                "platform":platform.platform(),"machine":platform.machine(),"processor":platform.processor(),"logical_cpus":os.cpu_count(),
                "python":platform.python_version(),"rust":os.environ.get("CYBSHIELD_BENCH_RUST","not recorded"),
                "repetitions":5,"statistic":"median elapsed ms; alternating old/new order; one warm-up per mode/variant",
                "workloads":workloads}
    print(json.dumps(report,indent=2))
    Path(output).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--worker":
        print(json.dumps(worker(Path(sys.argv[2]).resolve(),Path(sys.argv[3]),sys.argv[4])))
    else:
        main(sys.argv[1])
