"""Exact bounded reuse and equivalent normalization/XML-text validation."""
import hashlib
import os
import random
import unittest
from unittest.mock import patch

from pii_patterns import (CandidateCache,PiiScanner,NORMALIZATION,normalize_text,
                          _reference_native,count_patterns,match_spans,count_units)
from xlsx_privacy import decode_text,FORBIDDEN_CELL_TEXT,XLSXContentError
from cybshield import inspect_document
from docx_privacy import export

class CacheTests(unittest.TestCase):
    def test_exact_reuse_coalesces_word_counts_and_spans(self):
        with patch("pii_patterns.backend_name",return_value="rust-shadow-v2"), \
             patch("pii_patterns.scan_native",side_effect=_reference_native) as native:
            scanner=PiiScanner("rust-fast",prefetch_spans=True)
            self.assertEqual(count_patterns("😀a@b.c",scanner=scanner),{"PII_EMAIL":1})
            self.assertEqual(match_spans("😀a@b.c",scanner=scanner),[(1,6)])
            self.assertEqual(native.call_count,1)
            self.assertEqual(scanner.report()["native_calls"],1)
            self.assertEqual(scanner.report()["reused_calls"],1)
            self.assertEqual(scanner.report()["reference_calls"],0)
            # Distinct cells/paragraphs retain their own counts. Normalization
            # is length-preserving, so exact normalized identities are safe.
            a=count_units(["a@b.c","a＠b．c","a@b.c","a@b.c"],scanner=scanner)
            self.assertEqual(a[0],{"PII_EMAIL":4})
            self.assertEqual(a[1],20)
            self.assertFalse(a[2])
            self.assertEqual(native.call_count,2)
            self.assertEqual(scanner.report()["reused_calls"],4)
            self.assertEqual(count_patterns("x@b.c",scanner=scanner),{"PII_EMAIL":1})
            self.assertEqual(native.call_count,3)
            # Another document never shares cached text or results.
            separate=PiiScanner("rust-fast")
            count_patterns("a@b.c",scanner=separate)
            self.assertEqual(native.call_count,4)
            scanner.close()
            self.assertEqual(len(scanner.cache.items),0)
            self.assertEqual(scanner.cache.cost,0)
            self.assertEqual(scanner.cache.chars,0)

    def test_cache_bounds_eviction_and_immutable_offsets(self):
        with patch("pii_patterns.CACHE_MAX_ENTRIES",2), \
             patch("pii_patterns.CACHE_MAX_CHARS",12), \
             patch("pii_patterns.CACHE_MAX_COST",2000):
            cache=CandidateCache()
            raw=[(0,5)]
            cache.put("a@b.c",((1,)*9,raw))
            raw[0]=(0,100)
            hit=cache.get("a@b.c",True)
            self.assertEqual(hit[1],[(0,5)])
            hit[1].append((5,6))
            self.assertEqual(cache.get("a@b.c",True)[1],[(0,5)])
            cache.put("b@b.c",((1,)*9,None))
            self.assertIsNone(cache.get("b@b.c",True))
            self.assertIsNotNone(cache.get("a@b.c",False))
            cache.put("c@b.c",((1,)*9,None))
            self.assertIsNone(cache.get("b@b.c",False))
            self.assertLessEqual(len(cache.items),2)
            self.assertLessEqual(cache.cost,2000)
            self.assertLessEqual(cache.chars,12)
            cache.put("x"*13,((0,)*9,None))
            self.assertIsNone(cache.get("x"*13,False))
            cache.close()
            self.assertEqual((len(cache.items),cache.cost,cache.chars),(0,0,0))

    def test_coalescing_falls_back_and_default_does_not_cache(self):
        def native(text,*,include_spans=False):
            return None if include_spans else _reference_native(text)
        with patch("pii_patterns.backend_name",return_value="rust-shadow-v2"), \
             patch("pii_patterns.scan_native",side_effect=native) as mocked:
            scanner=PiiScanner("rust-fast",prefetch_spans=True)
            self.assertEqual(count_patterns("a@b.c",scanner=scanner),{"PII_EMAIL":1})
            self.assertEqual(mocked.call_count,2)
            self.assertEqual(match_spans("a@b.c",scanner=scanner),[(0,5)])
            self.assertEqual(scanner.reference_calls,1)
            self.assertEqual(scanner.reused_calls,0)
        with patch("pii_patterns.scan_native",side_effect=_reference_native) as mocked:
            scanner=PiiScanner("shadow",prefetch_spans=True)
            for _ in range(2):
                count_patterns("a@b.c",scanner=scanner)
            self.assertEqual(mocked.call_count,2)
            self.assertEqual(scanner.report()["reference_calls"],2)
            self.assertEqual(scanner.report()["reused_calls"],0)
            self.assertIsNone(scanner.cache)

    def test_normalization_and_excel_rejection_exact(self):
        rng=random.Random(31004)
        values=["","abc","Москва","😀","".join(map(chr,NORMALIZATION))]
        for _ in range(1500):
            values.append("".join(chr(rng.randrange(0x110000)) for _ in range(16)))
        for text in values:
            self.assertEqual(normalize_text(text),text.translate(NORMALIZATION))
        # Exhaustively compare the old character predicate, including
        # surrogates and noncharacters on every Unicode plane.
        for cp in range(0x110000):
            c=chr(cp)
            old=(cp<32 and c not in "\t\n\r") or 0xD800<=cp<=0xDFFF or cp in {0xFFFE,0xFFFF}
            if bool(FORBIDDEN_CELL_TEXT.search(c))!=old:
                self.fail(f"Forbidden character predicate mismatch U+{cp:04X}")
        for value,expected in [("_x0009_","\t"),("_X000A_","\n"),("_x005F_x0041_","_x0041_"),("😀abc","😀abc"),("\U0001fffe","\U0001fffe")]:
            self.assertEqual(decode_text(value),expected)
        for value in ("_x0000_","_x000B_","_xD800_","_xFFFF_","_xFFFE_"):
            with self.assertRaises(XLSXContentError):
                decode_text(value)

    def test_actual_worker_repeated_paragraphs_and_original(self):
        blob=export(["a@b.c","a@b.c","a＠b．c","synthetic record"])
        digest=hashlib.sha256(blob).hexdigest()
        safe=inspect_document(blob,"repeated.docx")
        fast=inspect_document(blob,"repeated.docx",pii_backend="rust-fast")
        self.assertEqual({k:v for k,v in fast.items() if k!="pii_backend"},{k:v for k,v in safe.items() if k!="pii_backend"})
        self.assertEqual(next(f for f in fast["findings"] if f["code"]=="PII_EMAIL")["count"],3)
        self.assertEqual(next(f for f in fast["findings"] if f["code"]=="PII_EMAIL")["detail_locations"],["paragraph:1","paragraph:2","paragraph:3"])
        if os.environ.get("CYBSHIELD_TEST_REQUIRE_RUST")=="1":
            self.assertEqual(fast["pii_backend"]["native_calls"],2)
            self.assertEqual(fast["pii_backend"]["reused_calls"],6)
            self.assertEqual(fast["pii_backend"]["reference_calls"],0)
        self.assertEqual(hashlib.sha256(blob).hexdigest(),digest)

if __name__=="__main__":
    unittest.main()
