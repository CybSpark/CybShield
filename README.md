![CybShield — CybSpark](docs/cover.jpg)

# CybShield

Local document inspection, XLSX personal-data cell removal, selective Office cleanup and manual raster PDF redaction. **1.0 release candidate 5 (RC5).**

[English](README.md) · [Русский](README.ru.md)

[![Tests](https://github.com/CybSpark/CybShield/actions/workflows/tests.yml/badge.svg)](https://github.com/CybSpark/CybShield/actions)

CybShield inspects Word, Excel, PowerPoint and PDF documents for structural privacy risks that are easy to miss when you only see the rendered page. It runs locally, requires no Microsoft Office installation, and never modifies the originals.

## Try without installation

Download [demo.html](demo.html) using GitHub’s download button and open it locally. This is a self-contained synthetic preview; file selection is disabled and it cannot inspect real documents.

For the real scanner, double-click `start-windows.cmd` on Windows, or run `sh start.sh` on Linux/macOS. Then open http://localhost:8791. Python 3.11+ and the pinned PDF parsing dependency are required: install them first with `python -m pip install -r requirements.txt`.

## Windows standalone executable (x64)

Download `CybShield-Windows-x64.exe` and its SHA-256 checksum from [Releases](https://github.com/CybSpark/CybShield/releases). No Python installation is needed for the executable. Double-click to start the local server on an exclusive automatically allocated loopback port and open that URL. CLI `serve --port 8791` remains available. Keep the console window open while working; press Ctrl+C to stop the server. File inspection stays local and originals are never modified.

The executable is **unsigned** and may trigger Windows SmartScreen. Verify its SHA-256 against the published manifest before running; follow your organization's software approval policy. It is built and smoke-tested on a Windows GitHub Actions runner. Command-line options remain available: `CybShield-Windows-x64.exe --help`.

## Interface

The source and synthetic [HTML demo](demo.html) use a light, task-focused document workbench. Its visual guidelines are documented in [DESIGN.md](DESIGN.md). RC4 retains RC3's bounded archive and PDF workers and improves document review: priority sorting, explicit incomplete/unsupported reasons, paginated findings, and verified Office copy comparisons.

## Quick start

Requirements: Python 3.11+ and a browser. PDF support uses [pypdf](https://pypi.org/project/pypdf/7.4.2/) 7.4.2 (BSD-3-Clause, see [third-party notice](THIRD_PARTY_NOTICES.txt)). Manual editing uses [pypdfium2](https://pypi.org/project/pypdfium2/5.16.0/) 5.16.0 and Pillow 13.0.0. Install the pinned dependencies once; inspection itself is offline. The standalone EXE bundles all runtime dependencies; original discovered wheel/runtime license notices and build evidence are bundled with each new Windows release. The evidence is not a complete runtime SBOM or a hash-locked resolver.

```bash
python -m pip install -r requirements.txt
python cybshield.py serve
```

Open **http://localhost:8791**. Choose multiple documents or drag them onto the panel. Try the clearly labeled synthetic demo before inspecting your own files. Review findings by priority (incomplete checks first, then high-priority findings, other review items and no flagged findings). Filter the view or restore original file order; the filter does not change exports or the batch cleanup scope. Findings are displayed in pages of 50 per document. The workbench keeps results only in the open browser tab, bounded to 16 MiB of retained report responses and 20,000 retained finding locations per session; a report that exceeds those limits is explicitly incomplete and should be inspected separately.

For the command line:

```bash
python cybshield.py scan report.xlsx brief.docx slides.pptx document.pdf --out findings.json
python cybshield.py scan documents/ --format csv --out findings.csv
```

A folder argument scans its immediate supported files. Reports never overwrite an existing output file. Exit codes: `0` no supported rule flagged anything; `1` review findings; `2` incomplete inspection or invalid command.

## Local personal-data candidates

The inspector matches limited patterns in supported Office text parts (paragraphs, cells/shared strings, common notes/comments and document properties) and extractable PDF page text and Info properties. It reports only candidate type, location and count. Patterns cover email, Russian phone formats, labeled full name/date of birth/INN/passport/OMS policy, formatted or labeled SNILS and 16-digit Luhn-valid card candidates. This is heuristic: false positives and misses are possible, especially for unlabeled identifiers, names, addresses, text split across lines/cells, unusual encodings, images and scans. It does not use cloud AI, OCR, name recognition, databases or validate identities. No actual matches are shown or copied into reports. A PDF page without extractable text is explicitly flagged. Work is bounded to 2 million text characters, 100 PDF pages and a 2 MiB page-content limit, plus the existing structure/worker limits; exceeding a limit means incomplete.

### Rust candidate core (migration preview, stage 4)

All nine candidate matching rules have a dependency-free Rust implementation. Only counts and code-point offsets cross the bounded ABI; maximum 200,000 native spans per call (overflow uses Python). The build generates exact word/decimal/whitespace and case-insensitive literal tables from the installed Python standard library. The Python bridge rejects an incompatible ABI or Unicode version. Document parsing, verification, UI, and bounded workers remain Python.

**Default:** guarded mode compares all native results against the Python reference. **Opt-in fast inspection:** select “Fast Rust inspection (preview)” before choosing files. For read-only Office inspection only, a valid native result is accepted **without a Python cross-check**. Missing/incompatible libraries, unsupported or invalid output, and exceeded native bounds fall back to Python. Each report shows its effective mode and fixed call counts (not document values). PDF inspection still uses the guarded path. Fast reports do not establish that a document is safe or anonymized. Copy creation, masked text previews and final copy checks always use the guarded reference path; the interface requires “Recheck imported files safely” before enabling them. Uncheck fast inspection or restart normally to return to the default. No originals are modified.

Stage 4 avoids repeated candidate calculations in fast Office inspection. It reuses only successful native results for **exact normalized text** within one disposable document worker, and coalesces counts/spans for bounded Word paragraphs. The cache has at most 8,192 entries, 1,000,000 total key characters and a conservative estimated 8 MiB cost; each entry is limited to 8,192 characters and 512 spans. It is cleared at inspection completion and never persisted or exported. Each independent cell/paragraph still consumes its own counts and locations, and contextual rules are never cached. The default guarded and cleanup paths do not use this cache. Equivalent normalization and spreadsheet forbidden-character validation also reduce unnecessary per-character work without changing accepted inputs. Reports distinguish actual native/reference candidate calls from reused results.

CLI: `CybShield-Windows-x64.exe serve --port 0 --pii-backend rust-fast` preselects the UI option; `CybShield-Windows-x64.exe scan --pii-backend rust-fast report.docx` requests fast read-only inspection. Use `--pii-backend shadow` (default) or `scan --pii-backend python` for the Python-only baseline. JSON/CSV reports identify the effective backend. Run `CybShield-Windows-x64.exe pii-backend` to check availability of the v2 Rust library (capability label `rust-shadow-v2`, not the active per-document mode).

For source builds with trusted installed Python 3.11+ matching the app's Unicode version and Rust 1.85+, use `cargo build --release --offline --locked --manifest-path rust-core/Cargo.toml`. When Python's Unicode version changes, run `cargo clean --manifest-path rust-core/Cargo.toml` first. The optional module never loads from a document, cwd or arbitrary parameter. CI verifies direct count/span parity on expanded synthetic Unicode and near-miss cases, the actual Office worker, copy safety, the Windows executable and browser. Run `python ci/benchmark_pii.py` for core measurements and `python ci/benchmark_documents.py` for the actual bounded DOCX/XLSX inspection path on synthetic files; results include medians, environment and equivalent reports, not a guarantee of application-wide speedups. The Windows preview bundles measured results and runtime notices. `python ci/benchmark_stage4.py stage4-results.json` compares the pinned stage 3 commit with the current source, using the same installed runtime and identical synthetic small/large, repeated/unique documents; the exact parent must be present in Git history. It measures the disposable inspection worker including startup, ZIP/XML and IPC, not UI rendering or copy creation.

## Locate and remove personal-data cells (XLSX preview)

For ordinary XLSX exports, CybShield resolves shared strings and inline cells, recognizes unambiguous headers such as INN, SNILS, passport series/number/issue date/division code, full name, birth date, phone, email, address and OMS policy, and also checks supported personal-data patterns in other cells. The report lists worksheet **order** and exact cell addresses/ranges (e.g. `A2:A47`), not the matching values or worksheet names. Adjacent rows are compacted into ranges; large location lists are explicitly capped. Enter an address in Excel’s Name Box. Supported Word/PowerPoint text findings also include paragraph numbers in their document part; PDF text findings already include page numbers. Word paragraph numbers are structural, not printed-page numbers.

**Remove personal data from XLSX copy** requires explicit confirmation. It creates a new values-only XLSX, physically omits identified cells, preserves remaining scalar values in their positions and generic worksheet order, and does not copy original XML parts, shared strings, formatting, names, charts, comments, links, pivot caches, metadata or embedded content. Exact repeated candidate values of four or more characters are also removed. Formula-bearing and hidden-data workbooks, ambiguous headers, macros, signatures or unsupported structures are refused. The output is independently reparsed: expected part allowlist, every retained value, absence of marked cells, zero supported cell candidates, and SHA-256 verified before browser download. Originals are untouched. This is not a full PII detector; unrecognized data may remain. Review the copy and do not treat it as certified anonymization.

Metadata cleanup and PDF manual raster redaction remain separate actions. Content cleanup for other document formats is not yet available.

## Clean metadata and download

After inspection, a supported unsigned DOCX, XLSX or PPTX with standard descriptive properties has a **Clean metadata & download** button. Select identity, descriptive, organization/template and/or printing property groups in the cleanup panel. The browser verifies the downloaded copy against its rescanned SHA-256. The comparison separates the names and counts of standard property nodes actually removed (no values) from occurrences and finding locations before and after the verified copy, grouped by rule. It reports remaining PII-pattern candidates, unchanged non-edited package-part payloads, the rescanned copy's status, and both SHA-256 digests. The findings list below remains the original inspection. JSON includes the original reports and successfully prepared copy comparisons; CSV includes separate original, comparison and removed-property rows. Reports may contain identifying filenames, package locations and hashes. **Clean supported files to ZIP** processes eligible files sequentially, into one store-only ZIP bounded to 128 MiB including headers and manifest (max 4 MiB), with uniquely numbered copies and a JSON comparison manifest including skipped files and reasons. The eligible input total is limited to 128 MiB; the output may be smaller to reserve manifest space. The batch operates on all eligible files, even when filtered out of the display. Successful copies are marked packaged only after the archive is constructed and download is initiated; files skipped or unsuccessful are explicitly reported. The manifest includes filenames and SHA-256; review before sharing. It creates a separate `*_cleaned.docx/xlsx/pptx` copy in memory and downloads it; the original is never changed. The new package is verified part-by-part and rescanned before returning it. The browser verifies the comparison structure and counts against its original scan and verifies the returned bytes' SHA-256. A verified copy means these specific checks passed, not that it is anonymous, free of private data, or safe to send. A download is initiated in the browser; saving the file is controlled by the browser.

- Removes selected standard author, last editor, title, subject, description, keywords, last printed, Company, Manager and Template properties. The entire Office document body and other package parts are preserved byte-for-byte; fields that reference document properties may display different values when recalculated.
- **Does not** automatically remove comments, tracked changes, hidden sheets/rows/columns/text/slides, notes, custom properties, embedded content, links or macros. Review those manually. Other metadata can remain.
- Refuses incomplete inspections, signed packages and macro-enabled files. It does not validate signatures. Review the resulting copy before sharing. A successful cleanup is not an anonymity or confidentiality guarantee.
- This function requires the locally running app. The online and standalone HTML previews use synthetic data only and cannot clean real files.

## Supported file types

DOCX / DOCM, XLSX / XLSM, PPTX / PPTM and **PDF (read-only inspection and opt-in raster copy)**. Legacy binary DOC/XLS/PPT and encrypted Office files are unsupported. Encrypted PDFs are flagged as incomplete; no password is requested. Image-only PDFs can be checked structurally, but no OCR or image-content analysis is performed.

| Check | What is reported |
| --- | --- |
| Document properties | Nonempty author/title and selected descriptive fields, custom properties |
| Word | Tracked revision markers, hidden text formatting, comment parts |
| Excel | Hidden or very hidden sheets; hidden row/column definitions; pivot cache parts; external workbook/connection parts |
| PowerPoint | Hidden slide flag; speaker notes parts |
| OOXML relationships | External relationships and hyperlinks, excluding target values |
| Other package parts | Embedded files/OLE/ActiveX, macro-format/VBA indicators, custom XML, embedded media, signature parts |
| PDF properties | Document information dictionary property count and metadata/XMP stream presence (values and stream content omitted) |
| PDF interactivity | Annotation entries, form/XFA structures, embedded/associated file indicators, JavaScript and open/event-action indicators, URI links and external actions, interactive media |
| PDF other indicators | Optional-content layers, application-private data, signature and previous-revision indicators where exposed by the current structure |

The report provides package locations or PDF structural object numbers and counts, not content values. A formatting flag, cache, notes part or comment part indicates something to review; it does not prove that the part contains sensitive information. A hidden-text style declaration may be unused. Normal media and hyperlinks may be expected.

## PDF inspection (read-only)

A supported PDF is parsed in a disposable local process using strict parsing. The scanner follows reachable structural dictionaries/arrays, counts the indicated structures, and omits actual metadata, annotation/field text, attachment names and contents, and link destinations. It also checks selected patterns in extractable, bounded page text. It does not render PDFs, execute actions, fetch URLs, extract attachments, scan malware, OCR, inspect all text, reconstruct earlier revisions or verify signatures. Counts refer to structural indicators; one file or form may produce several related indicators. The inspector does not change sources. The separate manual raster redaction workflow below is optional; automatic PDF text replacement and OCR are not available. Review findings in an approved workflow.

The PDF input limit is 32 MiB. A maximum of 12,000 traversed entries / 64 levels and 4,000 PDF finding locations is enforced, along with bounded parser stream and collection settings, a 15-second complete-response deadline, and a 768 MiB worker memory limit. The pinned parser observes parsed /Prev indicators in both classic xref tables and streams; hybrid xref structures and parser warnings are conservatively marked incomplete. Prior revision content is never reconstructed. Malformed, encrypted, timed-out, unsupported or limit-exceeded files are marked incomplete, not cleared for sharing.

## Manual PDF redaction (image-only copy)

1. Inspect a PDF, then choose **Mark redaction areas in PDF** if available.
2. Navigate every page, draw opaque rectangular marks over all sensitive visible pixels, and review the marked previews. Undo or clear page marks if needed.
3. Confirm that every page and every area was reviewed and choose **Download redacted raster copy**. The resulting `*_redacted_raster.pdf` is separate from the original.

PDFium renders each page at 144 DPI at normal PDF canvas sizes, ignoring annotations and interactive form rendering. The selected pixels are replaced by black pixels in memory. A fresh PDF is built from losslessly embedded RGB page images only; source page objects, text layer, links, notes, attachments, metadata, revisions and interactive elements are not copied. The output is independently reparsed: one image and one known drawing command per page, no text layer or extra document structures, exact image pixel hash verification. The browser verifies the output SHA-256. **This is not a guarantee of anonymization: every unmarked visible pixel remains and may be OCR-readable.** Review the downloaded copy manually. The conversion discards text search, accessibility, links, forms and annotations and can decrease visual resolution. It does not preserve or validate digital signatures.

Limits: 1–20 pages, 5 million pixels per page, 40 million total pixels, up to 200 marked areas and 32 MiB output. Page preview and redaction operate in disposable local workers, with 20-second preview and 55-second redaction complete-response deadlines and a 1 GiB worker memory limit. Incomplete, signed, encrypted, layered, interactive/action-bearing or incremental-revision PDFs are refused conservatively; original files remain unchanged. Ordinary annotations/links are not rendered or retained. The demo has no real-file upload or editing.

## Privacy and security

- Inspection uses read-only ZIP/XML or PDF structure parsing. Optional Office cleanup rewrites only selected descriptive metadata; manual PDF editing creates a completely new image-only copy. No Office app launch, macro execution or relationship dereferencing.
- No network lookups, telemetry, external services, uploaded file persistence or unattended cleanup.
- The web interface binds only to 127.0.0.1. Host checks, per-run mutation token, strict CSP, a bounded 12-connection pool, two processing slots, and a 20-second complete request-body deadline help protect the local endpoint. Not suitable for public or multi-user deployment.
- File limit 32 MiB, expanded package limit 128 MiB, 4,096 total ZIP entries (including directories), inspected XML part limit 8 MiB. Bounded central/local ZIP records and canonical names are checked before allocating archive entries. Payloads are verified to their declared size and CRC, without interpreting embedded contents. Conflicting or noncanonical names, encrypted/unsupported compression, malformed streams, multi-disk/ZIP64 packages, XML DTDs/entities and limit violations are refused or marked incomplete. Office inspection and cleanup run in disposable 1 GiB workers with complete-response deadlines of 30 and 90 seconds respectively.
- Before parsing/rendering, workers require a verified memory cap: POSIX address-space limit or Windows per-process committed-memory Job Object. If the OS cannot apply the cap (for example, a restrictive parent Job Object), inspection is incomplete and copy generation is refused. Worker results use bounded JSON/bytes IPC, with termination on timeout (brief teardown grace may follow). These protections are not a privilege, native-code, filesystem or network sandbox; process permissions remain those of the user.
- JSON and CSV reports include filenames, internal package locations, and counts; JSON also includes file SHA-256. Review them before sharing. They may still reveal identifying metadata such as filenames. CSV guards common formula-injection and raw tab/CR/LF prefixes in both CLI and browser exports.

**Important:** this is a structural preflight, not a complete PII detector, malware scanner, signature validator or certification of safe disclosure. It does not read all text, inspect embedded images/EXIF, nested files, external destinations, prior PDF revisions or every possible OOXML/PDF variation. Unsupported or incomplete inspection must not be interpreted as clean. No finding does not guarantee safety. Use an approved manual review workflow for sensitive documents.

## Testing

```bash
python -m unittest discover -s tests -v
node --check web/app.js
node tests/test_comparison_js.js
```

Automated tests additionally check independently verified property removals, residual rule counts, invalid comparison refusal, exact ZIP bounds, and all ZIP entries, malformed compression, canonical names, both PDF xref revision forms, hybrid ambiguity, parser warnings, worker timeouts, and batch continuation. Tests cover hidden flags, changes, cache, relationship privacy, corrupt/unsupported input, DTD refusal (UTF-8/16), resource limits, non-modification, CSV and local API authorization. The scanner was additionally exercised on synthetic but real DOCX/XLSX/PPTX generated with python-docx, openpyxl and python-pptx (not runtime dependencies). CI includes a Playwright browser test for the demo, language switch, synthetic Office/PDF uploads, verified Office copy download, report export, and mobile layout. PDF tests cover fixed-label indicators, absence of private sentinel values, unchanged source, read-only cleanup refusal, encrypted and malformed inputs, and timeout/structure limits. Cleanup tests cover unchanged package parts, residual findings, unsupported/signature/macro refusal and digest-bound API authorization. Raster redaction tests independently compare source preview and exact output pixels, test output structure without text or original objects, validate coordinate limits, endpoint authorization, review confirmation and refusal conditions; browser tests select regions and download copies, and the actual Windows EXE is smoke-tested.

## Road to 1.0

This release is a preview, not a certified disclosure tool. The 1.0 release candidate includes local pattern inspection, selective/batch Office cleanup, before/after comparison, and a separate verified manual raster PDF redaction workflow. Stable 1.0 requires real-world pilot testing on non-sensitive documents, broader interoperability and security review. No automatic redaction or safety certification is claimed.

## Roadmap

- More OOXML content coverage with explicit evidence and test fixtures.
- More file-by-file guidance and carefully tested opt-in remediation rules.
- More PDF coverage and separately validated OCR / text-preserving redaction.
- Packaging and usability improvements; signature work is deferred.

No hospital records, actual personal data or production files are included.

## Screenshot

Actual RC4 Chromium acceptance screenshot (CI run 51665704875), with synthetic data only.

![CybShield document inspection](docs/cybshield-desktop-rc4.png)

[Actual verified before/after comparison on a synthetic XLSX](docs/cybshield-cleanup-mobile-rc4.png)

**For subsequent Windows x64 builds (CPython 3.12.10):** ten wheel inputs are pinned by SHA-256 to the previously verified official-wheel set. CI requires those hashes and validates the actual install report. This is a trust-on-first-use lock, not an independent upstream signature; the previously published release is unchanged. Bootstrap pip, OS and compiler are outside the lock.

### Experimental Word text cleanup (preview branch)

Ordinary DOCX paragraphs and simple rectangular tables can be exported into a fresh DOCX preserving cell/paragraph order and structure with supported pattern matches replaced by `[REDACTED]`, including matches split across text runs. Original formatting and package metadata are discarded; the source is unchanged. Merged or nested tables, fields, images, comments, hidden/edited/protected content and unsupported structures prevent cleanup. Patterns are matched within each paragraph, not across cells; supported exact first-row headers classify sensitive columns when all remaining headers are recognized or explicitly neutral. Eligible table findings include table, row and cell ordinals. Review remaining text; pattern matching is not complete anonymization and may miss unlabelled repeats.

For eligible plain DOCX findings, expand exact locations, pick a paragraph, and click **Show location**. The local preview masks recognized matches; other sensitive context may remain. Preview text is never included in the exported JSON/CSV report. Unsupported structures and incomplete scans do not enable preview.

Word cleanup can optionally select up to 100 affected paragraphs (including table cells). A partial copy explicitly reports remaining recognized matches and is not anonymized. Contextual column findings mask the entire affected paragraph. No original formatting is retained.

For supported ordinary XLSX with formulas and/or explicitly hidden rows, columns or sheets, a separate opt-in simplified copy is available. It discards normal formula cells and cached formula results, hidden scalar cells, all formatting and metadata; hidden sheets become empty placeholders. It reports exact omitted counts, leaves the original unchanged, and rescans the copy. Shared/array formulas, ambiguous headers, unsupported structures, protection and dangerous packages remain refused. This is not a calculated workbook or complete anonymization.
