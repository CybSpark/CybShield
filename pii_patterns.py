"""Conservative local pattern matching. No values are returned or logged."""
from collections import Counter
import re
from pii_native import scan_native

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


ASCII_CODES = ("PII_EMAIL", "PII_PHONE", "PII_CARD")
NORMALIZATION = str.maketrans("０１２３４５６７８９＋＠．\u00a0\u202f","0123456789+@.  ")


def _reference_ascii(text, *, include_spans=False):
    """Preserve the exact baseline ASCII rules, including finditer order."""
    counts=[]
    spans=[] if include_spans else None
    for code in ASCII_CODES:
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


def _ascii_matches(text, *, include_spans=False):
    # Preview safety gate: compare *every* native count or raw span against
    # the Python reference. A missing DLL, ABI/sizing error, or disagreement
    # uses Python, so migration cannot weaken existing privacy detection.
    # This first stage deliberately makes no speedup claim.
    native=scan_native(text,include_spans=include_spans)
    reference=_reference_ascii(text,include_spans=include_spans)
    return native if native is not None and native==reference else reference


def count_patterns(text):
    """Fixed code/count only; matching data never leaves this function."""
    text=text.translate(NORMALIZATION)
    ascii_counts,_=_ascii_matches(text)
    by_code=dict(zip(ASCII_CODES,ascii_counts))
    found=Counter()
    for code, pattern in PATTERNS.items():
        found[code]=by_code[code] if code in by_code else sum(1 for _ in pattern.finditer(text))
    found["PII_CARD"]=by_code["PII_CARD"]
    return +found


def count_units(units, *, max_chars=MAX_TEXT_CHARS, max_units=MAX_TEXT_UNITS):
    """Return counts and explicit limit flag; independent units aren't concatenated."""
    counts=Counter()
    chars=0
    for i, text in enumerate(units):
        if i>=max_units or chars+len(text)>max_chars:
            return counts,chars,True
        chars+=len(text)
        if text:
            counts.update(count_patterns(text))
    return counts,chars,False


def match_spans(text):
    """Union of local candidate spans; normalization preserves code-point offsets."""
    normalized=text.translate(NORMALIZATION)
    _,spans=_ascii_matches(normalized,include_spans=True)
    spans.extend(m.span() for code,pattern in PATTERNS.items() if code not in ASCII_CODES for m in pattern.finditer(normalized))
    merged=[]
    for start,end in sorted(spans):
        if merged and start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    return merged
