"""Parity of the native preview against the original Python matching rules."""
import os
import random
import re
import unittest
from collections import Counter
from unittest.mock import patch

from pii_native import backend_name, scan_native
from pii_patterns import (
    ASCII_CODES, CARD, PATTERNS, NORMALIZATION, _reference_ascii,
    count_patterns, match_spans, count_units, luhn,
)


def original(text):
    norm = text.translate(NORMALIZATION)
    counts = Counter()
    spans = []
    for code, pattern in PATTERNS.items():
        matches = list(pattern.finditer(norm))
        counts[code] = len(matches)
        spans.extend(m.span() for m in matches)
    cards = [m for m in CARD.finditer(norm) if luhn(re.sub(r"[^0-9]", "", m.group()))]
    counts["PII_CARD"] = len(cards)
    spans.extend(m.span() for m in cards)
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = merged[-1][0], max(end, merged[-1][1])
        else:
            merged.append((start, end))
    return +counts, merged


def corpus():
    fixed = [
        "", "😀я a@b.c +7 (900) 000-00-00 4111 1111 1111 1111",
        "ＦИО: Тестов Иван Иванович; ＤＯＢ: 02.03.1999", "ФИО: Тестов Иван; DOB 2.3.1999",
        "СНИЛС 12345678901 ИНН 123456789012 Паспорт 00 00 000000; ОМС 0000 0000 0000 0000",
        "width＠example．invalid ＋７\u00a0(９００)\u202f０００-００-００ ４１１１ １１１１ １１１１ １１１１",
        "0+79000000000 8(900)0000000 4111111111111112 0000000000000000",
        "a@b.c.d.e.f.g.h", "a@b.c..", "a@b.c."+"d"*64, "a@"+"b"*64+".c",
        "a"*64+"@x.test", "a"*65+"@x.test", "a@b."+"c"*63,
        "0a@b.c😀8 900 000 00 00", "éa@b.c\0a@b.c", "аa@b.c",
        "١a@b.c ٨9000000000 +79000000000١ ١4111111111111111١",
        "1234 5678 9012 3456 4111 1111 1111 1111",
        "a@@b.c a+b.c_d%q@sub-d.test. +7-900-000-00-00 89000000000",
        "12345678901234567 4111 1111 1111 1111,4111111111111111",
        "😀"*100 + "a@example.invalid" + "☃"*100 + "+79000000000",
    ]
    rng=random.Random(606)
    alphabet = "ab.A-+_@%0123456789() \n\t😀ёЯ١９\u202f"
    segments = ["a@b.c","a@b.c."+("x"*64),"@x.test","0","4111111111111111","+79000000000","8 (900) 000-00-00","1234 5678 9012 3456", "\0"]
    for _ in range(2500):
        chunks = [rng.choice(segments) if rng.random()<0.45 else "".join(rng.choices(alphabet,k=rng.randrange(0,100))) for _ in range(rng.randrange(1,9))]
        fixed.append("".join(chunks))
    return fixed


class NativeTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("CYBSHIELD_TEST_REQUIRE_RUST") == "1":
            self.assertEqual(backend_name(),"rust-shadow-v1")

    def test_exact_native_count_and_raw_span_parity(self):
        if backend_name() != "rust-shadow-v1":
            self.skipTest("Optional Rust core not compiled")
        for idx,text in enumerate(corpus()):
            normalized=text.translate(NORMALIZATION)
            for spans in (False,True):
                # Failure messages expose only fixture IDs, not matching data.
                self.assertEqual(scan_native(normalized,include_spans=spans),
                                 _reference_ascii(normalized,include_spans=spans),
                                 f"synthetic case #{idx}, spans={spans}")

    def test_full_migration_equivalent_and_limits(self):
        for idx,text in enumerate(corpus()):
            counts,spans=original(text)
            self.assertEqual(count_patterns(text),counts,f"synthetic case #{idx}")
            self.assertEqual(match_spans(text),spans,f"synthetic case #{idx}")
        self.assertEqual(count_units(["x"*8,"a@b.c"],max_chars=8),(Counter(),8,True))
        self.assertEqual(count_units(["a@","b.c"]),(Counter(),5,False))
        if backend_name()=="rust-shadow-v1":
            large="я"*(2_000_000-5)+"a@b.c"
            self.assertEqual(scan_native(large,include_spans=True),((1,0,0),[(1_999_995,2_000_000)]))
            self.assertIsNone(scan_native(large+"x"))

    def test_fallback_on_absent_invalid_and_semantic_mismatch(self):
        text="😀a@b.c +79000000000 4111111111111111"
        expected=original(text)
        for native in (None, ((0,0,0),None), ((1,1,1),[(1,5),(6,10),(10,15)])):
            with patch("pii_patterns.scan_native",return_value=native):
                self.assertEqual(count_patterns(text),expected[0])
                self.assertEqual(match_spans(text),expected[1])
        with patch("pii_native._LIBRARY",None):
            self.assertEqual(backend_name(),"python")
            self.assertEqual(count_patterns(text),expected[0])
            self.assertEqual(match_spans(text),expected[1])

    def test_native_result_shape_is_validated(self):
        class Fake:
            def __init__(self,status,quantity,span):
                self.status,self.quantity,self.span=status,quantity,span
            def cybshield_pii_scan(self,data,length,counts,spans,capacity):
                counts[0]=self.quantity
                if spans is not None and capacity:
                    spans[0][0],spans[0][1]=self.span
                return self.status
        for fake in (Fake(1,1,(0,5)),Fake(0,999,(0,5)),Fake(0,1,(0,99)),Fake(0,1,(3,1))):
            with patch("pii_native._LIBRARY",fake):
                self.assertIsNone(scan_native("a@b.c",include_spans=True))

    def test_no_spans_for_empty_or_nonmatching_input(self):
        if backend_name()=="rust-shadow-v1":
            self.assertEqual(scan_native("",include_spans=True),((0,0,0),[]))
            self.assertEqual(scan_native("😀",include_spans=True),((0,0,0),[]))


if __name__=="__main__":
    unittest.main()
