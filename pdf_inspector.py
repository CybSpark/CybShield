"""Read-only bounded PDF structure and text-pattern inspection; no action executed."""
from __future__ import annotations

from collections import Counter
import contextlib
import io
import logging
import os
from pii_patterns import count_units, MAX_TEXT_CHARS
from worker_limits import apply_memory_cap, send_result, call_worker, WorkerError

MAX_PDF_NODES = 12000
MAX_PDF_DEPTH = 64
MAX_PDF_FINDINGS = 4000
PDF_TIMEOUT = 15
PDF_TEXT_PAGES = 100
PDF_PAGE_CONTENT_LIMIT = 2 * 1024 * 1024
PDF_MEMORY_LIMIT = 768 * 1024 * 1024  # POSIX worker only; Windows has parser/work/time limits


class LimitReached(Exception):
    pass


def _scan(data):
    """Walk reachable PDF objects conservatively; return fixed labels, not values."""
    from pypdf import PdfReader, overwrite_configuration, __version__
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, NullObject

    overwrite_configuration(
        maximum_declared_stream_length=32 * 1024 * 1024,
        array_based_stream_maximum_output_length=16 * 1024 * 1024,
        zlib_maximum_output_length=16 * 1024 * 1024,
        lzw_maximum_output_length=16 * 1024 * 1024,
        run_length_maximum_output_length=16 * 1024 * 1024,
        brotli_maximum_output_length=16 * 1024 * 1024,
        ascii85_maximum_output_length=16 * 1024 * 1024,
        stream_decoding_work_maximum_length=64 * 1024 * 1024,
        array_maximum_element_count=MAX_PDF_NODES,
        dictionary_maximum_element_count=MAX_PDF_NODES,
        stream_parsing_work_maximum_count=100000,
        jbig2dec_binary=None,
    )
    # The pinned parser does not retain /Prev from xref streams in its
    # merged trailer. Observe its parsed trailer-offset hook for both forms.
    class RevisionReader(PdfReader):
        def __init__(self, *args, **kwargs):
            self.trailers_observed = 0
            self.previous_revision = False
            self.hybrid_xref = False
            super().__init__(*args, **kwargs)

        def _get_trailer_offset(self, *, trailer, key):
            if key == "/Prev":
                self.trailers_observed += 1
                if key in trailer:
                    self.previous_revision = True
            if key == "/XRefStm" and key in trailer:
                # The supplemental stream may contain revision data not
                # exposed by the merged trailer. Refuse ambiguous hybrids.
                self.hybrid_xref = True
            return super()._get_trailer_offset(trailer=trailer, key=key)

    class WarningCounter(logging.Handler):
        def __init__(self):
            super().__init__(logging.WARNING)
            self.seen = False

        def emit(self, record):
            self.seen = True  # Never retain parser message or document values.

    if __version__ != "7.4.2" or not hasattr(PdfReader, "_get_trailer_offset"):
        return [], ["PDF revision verification requires the pinned parser."], 0
    parser_warnings = WarningCounter()
    logger = logging.getLogger("pypdf")
    old_level, old_propagate, old_handlers = logger.level, logger.propagate, list(logger.handlers)
    old_disable = logging.root.manager.disable
    logging.disable(logging.NOTSET)
    logger.handlers = [parser_warnings]
    logger.propagate = False
    logger.setLevel(logging.WARNING)
    findings = Counter()
    limits = set()
    parts = 0
    text_chars = 0
    page_nodes = 0

    def add(code, location, count=1):
        if count:
            if len(findings) >= MAX_PDF_FINDINGS and (code, location) not in findings:
                raise LimitReached
            findings[code, location] += count

    def finish():
        return [(code, loc, count) for (code, loc), count in findings.items()], sorted(limits | ({"PDF parser reported a structural warning; inspection incomplete."} if parser_warnings.seen else set())), parts

    def value(node, key):
        raw = node.get(key)
        # Bound chains too: never recurse through attacker-controlled indirections.
        refs = set()
        while isinstance(raw, IndirectObject):
            ident = (raw.idnum, raw.generation)
            if ident in refs or len(refs) >= MAX_PDF_DEPTH:
                raise LimitReached
            refs.add(ident)
            raw = raw.get_object()
            if raw is None:
                raise ValueError("Missing PDF object")
        return raw

    def present(node, key):
        return key in node and not isinstance(node.get(key), NullObject)

    try:
        # Strict parsing refuses the ambiguous cases a repair parser might accept.
        reader = RevisionReader(io.BytesIO(data), strict=True, root_object_recovery_limit=0,
                           xref_stream_maximum_entries=MAX_PDF_NODES,
                           xref_rebuild_maximum_entries=MAX_PDF_NODES)
        if not reader.trailers_observed:
            limits.add("PDF revision structure could not be verified.")
        if reader.previous_revision or "/Prev" in reader.trailer:
            add("PDF_PREVIOUS_REVISION", "PDF trailer")
        if reader.hybrid_xref:
            limits.add("Hybrid PDF xref revision structure cannot be completely verified.")
        if reader.is_encrypted:
            add("PDF_ENCRYPTED", "PDF trailer")
            limits.add("Encrypted PDF: content not inspected; passwords are not accepted.")
            return finish()
        # The Info dictionary's values must not be copied out. Only field count.
        if "/Info" in reader.trailer:
            info = value(reader.trailer, "/Info")
            if info is not None and not isinstance(info, (DictionaryObject, NullObject)):
                raise ValueError("Invalid Info")
            if isinstance(info, DictionaryObject):
                add("PDF_PROPERTIES", "PDF document information",
                    sum(not isinstance(v, NullObject) for v in info.values()))
                candidates, scanned, capped = count_units(v for v in info.values() if isinstance(v,str))
                text_chars += scanned
                for code, count in candidates.items():
                    add(code, "PDF document information", count)
                if capped:
                    limits.add("PDF text limit reached; remaining patterns not inspected.")
        root = reader.root_object
        if not isinstance(root, DictionaryObject) or value(root, "/Type") != "/Catalog":
            raise ValueError("Invalid catalog")
        pages = value(root, "/Pages")
        if not isinstance(pages, DictionaryObject) or value(pages, "/Type") != "/Pages" or not isinstance(value(pages, "/Kids"), ArrayObject):
            raise ValueError("Invalid page tree")

        # Use raw dictionary values, not the convenience field/page/attachment APIs.
        # Those APIs may flatten deep trees, read extracted text or decode binary data.
        stack = [(root, "PDF catalog", 0)]
        seen_refs = set()
        seen_objects = set()
        while stack:
            raw, location, depth = stack.pop()
            if depth > MAX_PDF_DEPTH:
                raise LimitReached
            parts += 1
            if parts > MAX_PDF_NODES:
                raise LimitReached
            chain = 0
            while isinstance(raw, IndirectObject):
                ident = (raw.idnum, raw.generation)
                if ident in seen_refs:
                    raw = None
                    break
                seen_refs.add(ident)
                chain += 1
                if len(seen_refs) > MAX_PDF_NODES or chain > MAX_PDF_DEPTH:
                    raise LimitReached
                location = f"PDF object {raw.idnum} {raw.generation}"
                raw = raw.get_object()
                if raw is None:
                    raise ValueError("Missing object")
            if not isinstance(raw, (DictionaryObject, ArrayObject)):
                continue
            if id(raw) in seen_objects:
                continue
            seen_objects.add(id(raw))
            children = []
            if isinstance(raw, DictionaryObject):
                kind = value(raw, "/Type")
                if kind == "/Page":
                    page_nodes += 1
                subtype = value(raw, "/Subtype")
                action = value(raw, "/S")
                field_type = value(raw, "/FT")
                if present(raw, "/Metadata") or kind == "/Metadata":
                    add("PDF_XMP", location)
                if (present(raw, "/EmbeddedFiles") or present(raw, "/EF") or present(raw, "/AF")
                        or kind == "/EmbeddedFile" or subtype == "/FileAttachment"):
                    add("PDF_ATTACHMENT", location)
                annots = value(raw, "/Annots")
                if annots is not None and not isinstance(annots, NullObject):
                    if not isinstance(annots, ArrayObject):
                        raise ValueError("Invalid annotations")
                    add("PDF_ANNOTATION", location, len(annots))
                if present(raw, "/AcroForm") or present(raw, "/FT") or subtype == "/Widget":
                    add("PDF_FORM", location)
                if present(raw, "/XFA"):
                    add("PDF_XFA", location)
                if present(raw, "/OpenAction") or present(raw, "/AA"):
                    add("PDF_AUTO_ACTION", location)
                if action == "/JavaScript" or present(raw, "/JS") or present(raw, "/JavaScript"):
                    add("PDF_JAVASCRIPT", location)
                if action == "/URI" or present(raw, "/URI"):
                    add("PDF_EXTERNAL_LINK", location)
                if action in ("/Launch", "/GoToR", "/GoToE", "/SubmitForm", "/ImportData"):
                    add("PDF_EXTERNAL_ACTION", location)
                if (subtype in ("/RichMedia", "/Movie", "/Sound", "/3D", "/Screen")
                        or action in ("/Rendition", "/RichMediaExecute", "/Movie", "/Sound")):
                    add("PDF_ACTIVE_MEDIA", location)
                if present(raw, "/OCProperties") or kind == "/OCG":
                    add("PDF_LAYERS", location)
                if present(raw, "/PieceInfo"):
                    add("PDF_PRIVATE_DATA", location)
                if kind == "/Sig" or field_type == "/Sig":
                    add("PDF_SIGNATURE", location)
                for key, child in raw.items():
                    # Content streams, image/font payloads and attachments are not evaluated.
                    # Stream dictionaries themselves remain inspectable. Do not follow back-pointers.
                    if key not in ("/Parent", "/P", "/Prev") and isinstance(child, (ArrayObject, DictionaryObject, IndirectObject)):
                        children.append(child)
            else:
                children = [v for v in raw if isinstance(v, (ArrayObject, DictionaryObject, IndirectObject))]
            if len(stack) + len(children) + parts > MAX_PDF_NODES:
                raise LimitReached
            stack.extend((v, location, depth + 1) for v in reversed(children))
        # Pattern matching uses extractable text only, not rendering/OCR or actions.
        # Structural traversal above bounds the page tree first.
        if page_nodes > PDF_TEXT_PAGES:
            limits.add("PDF text inspection page limit reached; remaining pages not inspected.")
        declared = value(pages, "/Count")
        if not isinstance(declared, int) or declared < 0 or declared > MAX_PDF_NODES:
            raise LimitReached
        if declared != page_nodes:
            limits.add("PDF page tree is inconsistent; text inspection withheld.")
        else:
            for index in range(min(page_nodes, PDF_TEXT_PAGES)):
                if text_chars >= MAX_TEXT_CHARS:
                    limits.add("PDF text limit reached; remaining patterns not inspected.")
                    break
                loc = f"PDF page {index+1}"
                try:
                    page = reader.pages[index]
                    contents = page.get_contents()
                    if contents is not None and len(contents.get_data()) > PDF_PAGE_CONTENT_LIMIT:
                        limits.add("A PDF page exceeds the text extraction content limit.")
                        continue
                    text = page.extract_text() or ""
                    if not text.strip():
                        add("PDF_TEXT_UNAVAILABLE", loc)
                        continue
                    counts, scanned, capped = count_units((text,), max_chars=MAX_TEXT_CHARS-text_chars)
                    text_chars+=scanned
                    for code, count in counts.items():
                        add(code, loc, count)
                    if capped:
                        limits.add("PDF text limit reached; remaining patterns not inspected.")
                        break
                except LimitReached:
                    raise
                except Exception:
                    limits.add("PDF text extraction incomplete on one or more pages.")
    except LimitReached:
        limits.add("PDF structure limit reached; remaining objects were not inspected.")
    except Exception:
        # Parser exception strings can contain sensitive PDF values. Never expose them.
        limits.add("PDF parsing incomplete: malformed or unsupported structure, encryption or parser limit.")
    finally:
        logger.handlers = old_handlers
        logger.propagate = old_propagate
        logger.setLevel(old_level)
        logging.disable(old_disable)
    return finish()


def _worker(data, pipe):
    # Fixed failure message. Do not retain parser diagnostics or values.
    try:
        if not apply_memory_cap(PDF_MEMORY_LIMIT):
            send_result(pipe, [[], ["PDF worker memory limit unavailable; inspection refused."], 0])
            return
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            try:
                result = _scan(data)
            except ImportError:
                result = [], ["PDF parser unavailable. Install requirements.txt before inspecting PDF files."], 0
            except Exception:
                result = [], ["PDF inspection could not complete within parser limits."], 0
        send_result(pipe, result)
    except (OSError, WorkerError, MemoryError):
        pass
    finally:
        pipe.close()


def inspect_pdf(data):
    """Spawn a disposable worker; bound the entire result and wall time."""
    try:
        meta, payload = call_worker(_worker, (data,), PDF_TIMEOUT)
        if payload or not isinstance(meta, list) or len(meta) != 3:
            raise WorkerError("Invalid worker result.")
        return tuple(meta)
    except WorkerError:
        return [], ["PDF inspection worker could not complete within limits."], 0
