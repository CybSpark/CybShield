"""Conservative local pattern matching. No values are returned or logged."""
from collections import Counter, OrderedDict
import re
from pii_native import scan_native, backend_name

MAX_TEXT_CHARS = 2_000_000
MAX_TEXT_UNITS = 100_000

# Bounded regexes; results are candidates, not identifications of people.
PATTERNS = {
    "PII_EMAIL": re.compile(r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]{1,63}(?:\.[A-Za-z0-9\-]{1,63}){1,5}(?![A-Za-z0-9\-])", re.ASCII),
    "PII_PHONE": re.compile(r"(?<!\d)(?:\+7|8)[ \-]?(?:\(\d{3}\)|\d{3})[ \-]?\d{3}[ \-]?\d{2}[ \-]?\d{2}(?!\d)", re.ASCII),
    "PII_SNILS": re.compile(r"(?<!\d)(?:\d{3}[- ]\d{3}[- ]\d{3}[ -]\d{2}|(?:СНИЛС|SNILS)[ :№\t-]{0,8}\d{11})(?!\d)",re.I),
    "PII_INN": re.compile(r"\b(?:ИНН|INN)[ :№\t-]{0,8}(?:\d{12}|\d{10})(?!\d)",re.I),
    "PII_FIO": re.compile(r"(?i:\b(?:ФИО|Ф\.И\.О\.))[ :№\t-]{0,8}[А-ЯЁ][а-яё]{1,39}(?:[ -][А-ЯЁ][а-яё]{1,39}){1,2}"),
    "PII_BIRTHDATE": re.compile(r"(?i:\b(?:дата рождения|date of birth|DOB))[ :\t-]{0,8}(?:0?[1-9]|[12]\d|3[01])[./-](?:0?[1-9]|1[0-2])[./-](?:19|20)\d{2}(?!\d)"),
    "PII_PASSPORT": re.compile(r"\b(?:паспорт(?:а)?|passport)[ :№\t-]{0,12}\d{2}[ -]?\d{2}[ -]?\d{6}(?!\d)",re.I),
    "PII_OMS": re.compile(r"\b(?:полис(?:а)?\s+ОМС|ОМС)[ :№\t-]{0,12}\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)",re.I),
}
CARD = re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)", re.ASCII)


def luhn(digits):
    if len(digits) != 16 or len(set(digits)) == 1:
        return False
    total=0
    for i,c in enumerate(reversed(digits)):
        num=int(c)
        if i%2:
            num*=2
            if num>9: num-=9
        total+=num
    return total%10==0


NATIVE_CODES = ("PII_EMAIL", "PII_PHONE", "PII_CARD", "PII_SNILS", "PII_INN", "PII_FIO", "PII_BIRTHDATE", "PII_PASSPORT", "PII_OMS")
NORMALIZATION = str.maketrans("０１２３４５６７８９＋＠．\u00a0\u202f","0123456789+@.  ")
_NORMALIZE_NEEDED = re.compile("[" + re.escape("".join(map(chr,NORMALIZATION))) + "]")


def normalize_text(text):
    """Same translation as before, skip the per-codepoint map if unnecessary."""
    if text.isascii() or not _NORMALIZE_NEEDED.search(text):
        return text
    return text.translate(NORMALIZATION)


def _reference_native(text, *, include_spans=False):
    """Preserve all original Python rules, including finditer order."""
    counts=[]
    spans=[] if include_spans else None
    for code in NATIVE_CODES:
        pattern=CARD if code=="PII_CARD" else PATTERNS[code]
        count=0
        for match in pattern.finditer(text):
            if code=="PII_CARD" and not luhn(re.sub(r"[^0-9]","",match.group())):
                continue
            count+=1
            if include_spans:
                spans.append(match.span())
        counts.append(count)
    return tuple(counts),spans


def _native_matches(text, *, include_spans=False):
    # Preview safety gate: compare *every* native count or raw span against
    # the Python reference. A missing DLL, ABI/sizing error, or disagreement
    # uses Python, so migration cannot weaken existing privacy detection.
    # This first stage deliberately makes no speedup claim.
    native=scan_native(text,include_spans=include_spans)
    reference=_reference_native(text,include_spans=include_spans)
    return native if native is not None and native==reference else reference


PII_BACKENDS = ("shadow", "python", "rust-fast")


def validate_backend(mode):
    if mode not in PII_BACKENDS:
        raise ValueError("Invalid PII inspection backend")
    return mode


def backend_report(requested, effective="not-run", native_calls=0, reference_calls=0, reason=None, reused_calls=0):
    """Fixed non-sensitive report metadata. Calls can revisit the same text."""
    result={"requested":validate_backend(requested),"effective":effective,
            "native_calls":native_calls,"reference_calls":reference_calls,"reused_calls":reused_calls}
    if reason is not None:
        result["reason"]=reason
    return result


# Only first-party, successful native results are memoized; exact strings and
# immutable candidate offsets stay inside this disposable inspection. Counts
# and locations are still consumed independently for every cell/paragraph.
CACHE_MAX_ENTRIES = 8192
CACHE_MAX_COST = 8 * 1024 * 1024
CACHE_MAX_CHARS = 1_000_000
CACHE_MAX_TEXT = 8192
CACHE_MAX_SPANS = 512


class CandidateCache:
    """Bounded LRU; no persistent state, hash-only key guesses, or matched values."""
    def __init__(self):
        self.items=OrderedDict()
        self.cost=0
        self.chars=0

    def get(self,text,include_spans):
        entry=self.items.get(text)
        if entry is None:
            return None
        counts,spans,cost=entry
        if include_spans and spans is None:
            return None
        self.items.move_to_end(text)
        return counts,list(spans) if include_spans else None

    def put(self,text,result):
        counts,raw_spans=result
        if CACHE_MAX_ENTRIES<1 or len(text)>CACHE_MAX_TEXT or raw_spans is not None and len(raw_spans)>CACHE_MAX_SPANS:
            return
        spans=tuple(raw_spans) if raw_spans is not None else None
        # Conservative memory estimate, including worst-case UTF-32 text,
        # dictionary/tuple overhead and Python integer/tuple span payloads.
        cost=512+4*len(text)+128*(len(spans) if spans is not None else 0)
        if cost>CACHE_MAX_COST or len(text)>CACHE_MAX_CHARS:
            return
        old=self.items.get(text)
        if old is not None and old[1] is not None and spans is None:
            return
        if old is not None:
            self.items.pop(text)
            self.cost-=old[2]
            self.chars-=len(text)
        while self.items and (len(self.items)>=CACHE_MAX_ENTRIES or self.cost+cost>CACHE_MAX_COST or self.chars+len(text)>CACHE_MAX_CHARS):
            key,(_,_,weight)=self.items.popitem(last=False)
            self.cost-=weight
            self.chars-=len(key)
        self.items[text]=(counts,spans,cost)
        self.cost+=cost
        self.chars+=len(text)

    def close(self):
        self.items.clear()
        self.cost=0
        self.chars=0


class PiiScanner:
    """Explicit, document-scoped read-only inspection policy.

    Never installed globally or used by cleanup. Fast mode purposefully does
    not run the Python reference for a structurally valid native result.
    """
    def __init__(self, mode, *, prefetch_spans=False):
        self.mode=validate_backend(mode)
        self.available=mode=="rust-fast" and backend_name()=="rust-shadow-v2"
        self.prefetch_spans=bool(prefetch_spans and self.available)
        self.cache=CandidateCache() if self.available else None
        self.native_calls=0
        self.reference_calls=0
        self.reused_calls=0

    def scan(self,text,*,include_spans=False):
        if self.mode=="rust-fast" and self.available:
            cached=self.cache.get(text,include_spans)
            if cached is not None:
                self.reused_calls+=1
                return cached
            # Ordinary Word paragraphs are inspected twice: candidate counts
            # then spans for the report. Ask for both up front on bounded
            # paragraphs, retaining exactly the normalized input identity.
            want_spans=include_spans or (self.prefetch_spans and len(text)<=CACHE_MAX_TEXT)
            native=scan_native(text,include_spans=want_spans)
            if native is None and want_spans and not include_spans:
                # Coalescing must not introduce a new failure or weaken limits.
                native=scan_native(text,include_spans=False)
            if native is not None:
                self.native_calls+=1
                self.cache.put(text,native)
                return native if include_spans else (native[0],None)
        self.reference_calls+=1
        if self.mode=="shadow":
            return _native_matches(text,include_spans=include_spans)
        return _reference_native(text,include_spans=include_spans)

    def close(self):
        if self.cache is not None:
            self.cache.close()

    def report(self):
        if self.mode=="shadow":
            effective="reference-checked" if self.reference_calls else "not-run"
        elif self.native_calls:
            effective="mixed" if self.reference_calls else "rust-fast"
        elif self.reference_calls:
            effective="python-fallback" if self.mode=="rust-fast" else "python-reference"
        else:
            effective="not-run"
        return backend_report(self.mode,effective,self.native_calls,self.reference_calls,reused_calls=self.reused_calls)


def count_patterns(text, *, scanner=None):
    """Fixed code/count only; matching data never leaves this function."""
    text=normalize_text(text)
    native_counts,_=scanner.scan(text) if scanner is not None else _native_matches(text)
    by_code=dict(zip(NATIVE_CODES,native_counts))
    found=Counter()
    for code, pattern in PATTERNS.items():
        found[code]=by_code[code]
    found["PII_CARD"]=by_code["PII_CARD"]
    return +found


def count_units(units, *, max_chars=MAX_TEXT_CHARS, max_units=MAX_TEXT_UNITS, scanner=None):
    """Return counts and explicit limit flag; independent units aren't concatenated."""
    counts=Counter()
    chars=0
    for i, text in enumerate(units):
        if i>=max_units or chars+len(text)>max_chars:
            return counts,chars,True
        chars+=len(text)
        if text:
            counts.update(count_patterns(text,scanner=scanner))
    return counts,chars,False


def match_spans(text, *, scanner=None):
    """Union of local candidate spans; normalization preserves code-point offsets."""
    normalized=normalize_text(text)
    _,spans=scanner.scan(normalized,include_spans=True) if scanner is not None else _native_matches(normalized,include_spans=True)
    merged=[]
    for start,end in sorted(spans):
        if merged and start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    return merged
