"""Private, local bridge to the optional first-party Rust candidate scanner.

No dynamic path supplied by documents, environment variables, PATH, or cwd.
Only a library built in the source tree or bundled with this executable is used.
The default and every cleanup compare against Python. Explicit read-only
fast inspection accepts validated native results and falls back to Python
when unavailable or invalid; it does not compare on every call.
"""
import ctypes
from pathlib import Path
import sys
import unicodedata

MAX_CHARS = 2_000_000
MIN_LENGTHS = (5, 11, 16, 14, 13, 8, 11, 17, 19)
MAX_SPANS = 200_000
ABI = 2
Span = ctypes.c_uint32 * 2


def _load():
    if sys.platform == "win32":
        filename = "cybshield_pii.dll"
    elif sys.platform == "darwin":
        filename = "libcybshield_pii.dylib"
    elif sys.platform.startswith("linux"):
        filename = "libcybshield_pii.so"
    else:
        return None
    try:
        frozen = getattr(sys, "frozen", False)
        base = Path(sys._MEIPASS if frozen else Path(__file__).parent).resolve(strict=True)
        relative = ("rust-core", filename) if frozen else ("rust-core", "target", "release", filename)
        dll = base.joinpath(*relative).resolve(strict=True)
        if not dll.is_relative_to(base) or not dll.is_file():
            return None
        # Absolute path; on Windows, restrict dependent DLL lookup to the
        # library's own directory and System32, not the current directory/PATH.
        lib = ctypes.CDLL(str(dll), **({"winmode": 0x900} if sys.platform == "win32" else {}))
        lib.cybshield_pii_abi_version.argtypes = []
        lib.cybshield_pii_abi_version.restype = ctypes.c_uint32
        if lib.cybshield_pii_abi_version() != ABI:
            return None
        lib.cybshield_pii_unicode_version.argtypes = []
        lib.cybshield_pii_unicode_version.restype = ctypes.c_uint32
        parts = tuple(map(int, unicodedata.unidata_version.split(".")))
        if len(parts) != 3 or any(not 0 <= v < 100 for v in parts):
            return None
        if lib.cybshield_pii_unicode_version() != parts[0]*10000+parts[1]*100+parts[2]:
            return None
        lib.cybshield_pii_scan.argtypes = [
            ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(Span), ctypes.c_size_t,
        ]
        lib.cybshield_pii_scan.restype = ctypes.c_uint32
        return lib
    except (OSError, RuntimeError, AttributeError, ValueError):
        return None


_LIBRARY = _load()


def backend_name():
    """Report only backend capability, never input, matches, or user paths."""
    if _LIBRARY is None:
        return "python"
    sample="😀a@b.c ИНН 1234567890"
    expected=((1,0,0,0,1,0,0,0,0),[(1,6),(7,21)])
    return "rust-shadow-v2" if scan_native(sample,include_spans=True)==expected else "python"


def scan_native(text, *, include_spans=False):
    """Fixed tuple of counts and optional ordered code-point spans, or None.

    Only normalized text is passed; all memory is caller-owned for this single
    synchronous C ABI call. Validate every returned count and span before use.
    """
    lib = _LIBRARY
    if lib is None or len(text) > MAX_CHARS:
        return None
    try:
        encoded = text.encode("utf-8")
        counts = (ctypes.c_uint32 * len(MIN_LENGTHS))()
        capacity = min(MAX_SPANS, sum(len(text) // n for n in MIN_LENGTHS)) if include_spans else 0
        spans = (Span * capacity)() if include_spans else None
        if lib.cybshield_pii_scan(encoded, len(encoded), counts, spans, capacity) != 0:
            return None
        result = tuple(counts)
        if any(count > len(text) // minimum for count, minimum in zip(result, MIN_LENGTHS)):
            return None
        if not include_spans:
            return result, None
        if sum(result) > capacity:
            return None
        ordered = []
        idx = 0
        for count, minimum in zip(result, MIN_LENGTHS):
            previous_end = 0
            for _ in range(count):
                start, end = spans[idx]
                idx += 1
                if not (previous_end <= start < end <= len(text) and end - start >= minimum):
                    return None
                ordered.append((start, end))
                previous_end = end
        return result, ordered
    except (OSError, ValueError, UnicodeError, OverflowError, TypeError, ctypes.ArgumentError, MemoryError):
        return None
