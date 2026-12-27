"""Conservative local pattern matching. No values are returned or logged."""
from collections import Counter
import re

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


def count_patterns(text):
    """Fixed code/count only; matching data never leaves this function."""
    text=text.translate(str.maketrans("０１２３４５６７８９＋＠．\u00a0\u202f","0123456789+@.  "))
    found=Counter()
    for code, pattern in PATTERNS.items():
        found[code]=sum(1 for _ in pattern.finditer(text))
    found["PII_CARD"]=sum(luhn(re.sub(r"[^0-9]","",m.group())) for m in CARD.finditer(text))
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
    normalized=text.translate(str.maketrans("０１２３４５６７８９＋＠．\u00a0\u202f","0123456789+@.  "))
    spans=[m.span() for pattern in PATTERNS.values() for m in pattern.finditer(normalized)]
    spans.extend(m.span() for m in CARD.finditer(normalized) if luhn(re.sub(r"[^0-9]","",m.group())))
    merged=[]
    for start,end in sorted(spans):
        if merged and start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    return merged
