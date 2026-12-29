"""Reproducible, synthetic-only Rust/Python benchmark; no real user input.

Reports direct core and guarded integrated count/span paths separately.
Timings are informational, non-gating; parity is a hard precondition.
"""
from collections import Counter
import json
import os
from pathlib import Path
import platform
import statistics
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pii_native import backend_name,scan_native
from pii_patterns import (NATIVE_CODES,NORMALIZATION,_reference_native,
                          count_patterns,match_spans)
from unittest.mock import patch

assert backend_name()=="rust-shadow-v2","Native ABI/Unicode self-check unavailable"

cells=[
    "Обычная строка документа","№ записи 00001","СНИЛС 00000000000","ИНН 0000000000",
    "ФИО Тестов Иван Иванович","DOB 1.2.1999","паспорт 00 00 000000",
    "ОМС 0000 0000 0000 0000","a@example.invalid","+79000000000","4111111111111111",
    "😀данные без совпадений","12/34/0000","Пусто","",
]
para=("Синтетический тестовый документ. Никаких записей реальных людей. "
      + " ".join(cells) + "\n") 
large=(para * (1_000_000//len(para)+1))[:1_000_000]
near_unit=("a"*64+"@x."+"b"*64+" "+"ИНН---------00000000000 "+
           "полис"+" "*100+"не ОМС "+"12345678901234567 "+"😀я"*8+"\n")
near=(near_unit*(1_000_000//len(near_unit)+1))[:1_000_000]
samples=[
    ("small_cells_counts",cells*30,False),
    ("large_mixed_counts",[large],False),
    ("large_near_miss_counts",[near],False),
    ("large_mixed_spans",[large],True),
]
def median_ms(fn, repetitions=5):
    fn() # warmup
    values=[]
    for _ in range(repetitions):
        start=time.perf_counter_ns()
        fn()
        values.append((time.perf_counter_ns()-start)/1e6)
    return round(statistics.median(values),3)

results=[]
for name,source,spans in samples:
    normalized=[s.translate(NORMALIZATION) for s in source]
    for s in normalized:
        assert scan_native(s,include_spans=spans)==_reference_native(s,include_spans=spans), f"Parity failed in {name}"
    direct_py=lambda:[_reference_native(s,include_spans=spans) for s in normalized]
    direct_rust=lambda:[scan_native(s,include_spans=spans) for s in normalized]
    integrated=(lambda:[match_spans(s) for s in source]) if spans else (lambda:[count_patterns(s) for s in source])
    guarded=median_ms(integrated)
    # Baseline uses the identical normalization, output shape, merge and caller
    # path without Rust. Patch only the optional native call, not the rules.
    with patch("pii_patterns.scan_native",new=lambda *args,**kwargs: None):
        baseline=median_ms(integrated)
    results.append({
        "workload":name,"units":len(source),"characters":sum(map(len,source)),
        "reference_core_ms":median_ms(direct_py),"native_core_ms":median_ms(direct_rust),
        "integrated_python_ms":baseline,"integrated_guarded_ms":guarded,
    })
report={"format":1,"backend":backend_name(),"platform":platform.platform(),
        "machine":platform.machine(),"processor":platform.processor(),"logical_cpus":os.cpu_count(),
        "python":platform.python_version(),"rust":os.environ.get("CYBSHIELD_BENCH_RUST","not recorded"),
        "repetitions":5,"statistic":"median elapsed ms; one warm-up; synthetic data only",
        "workloads":results}
print(json.dumps(report,indent=2))
if len(sys.argv)>1:
    out=Path(sys.argv[1])
    out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
