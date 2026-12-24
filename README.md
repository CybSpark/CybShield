<div align="center">

![CybShield — CybSpark](docs/cover.jpg)

# ◈ CybShield

**Know what you share.**

An offline, read-only privacy preflight for Office documents.

[English](README.md) · [Русский](README.ru.md)

[![Tests](https://github.com/CybSpark/CybShield/actions/workflows/tests.yml/badge.svg)](https://github.com/CybSpark/CybShield/actions)

</div>

CybShield inspects Word, Excel and PowerPoint documents for structural privacy risks that are easy to miss when you only see the rendered page. It runs locally, requires no Microsoft Office installation, and never modifies the originals.

## Try without installation

Download [demo.html](demo.html) using GitHub’s download button and open it locally. This is a self-contained synthetic preview; file selection is disabled and it cannot inspect real documents.

For the real scanner, double-click `start-windows.cmd` on Windows, or run `sh start.sh` on Linux/macOS. Then open http://localhost:8791. Python is required, but no external packages.

## Windows standalone executable (x64)

Download `CybShield-Windows-x64.exe` and its SHA-256 checksum from [Releases](https://github.com/CybSpark/CybShield/releases). No Python installation is needed for the executable. Double-click to start the local server and open http://127.0.0.1:8791. Keep the console window open while working; press Ctrl+C to stop the server. File inspection stays local and originals are never modified.

The executable is **unsigned** and may trigger Windows SmartScreen. Verify its SHA-256 against the published manifest before running; follow your organization's software approval policy. It is built and smoke-tested on a Windows GitHub Actions runner. Command-line options remain available: `CybShield-Windows-x64.exe --help`.

## Screenshots

Actual screenshots from the automated Chromium browser test using **synthetic demo data**.

![CybShield desktop dashboard](docs/cybshield-desktop.webp)

[Mobile layout (Russian)](docs/cybshield-mobile.webp)

## Quick start

Requirements: Python 3.10+ and a browser. **No third-party Python packages.**

```bash
python cybshield.py serve
```

Open **http://localhost:8791**. Choose multiple documents or drag them onto the panel. Try the clearly labeled synthetic demo before inspecting your own files. Review each finding and download a JSON/CSV report if needed. The dashboard keeps results only in the open browser tab.

For the command line:

```bash
python cybshield.py scan report.xlsx brief.docx slides.pptx --out findings.json
python cybshield.py scan documents/ --format csv --out findings.csv
```

A folder argument scans its immediate supported files. Reports never overwrite an existing output file. Exit codes: `0` no supported rule flagged anything; `1` review findings; `2` incomplete inspection or invalid command.

## Supported file types

DOCX / DOCM, XLSX / XLSM, PPTX / PPTM. The legacy binary formats DOC, XLS, PPT, encrypted Office files, PDF and image-only documents are not supported in this preview.

| Check | What is reported |
| --- | --- |
| Document properties | Nonempty author/title and selected descriptive fields, custom properties |
| Word | Tracked revision markers, hidden text formatting, comment parts |
| Excel | Hidden or very hidden sheets; hidden row/column definitions; pivot cache parts; external workbook/connection parts |
| PowerPoint | Hidden slide flag; speaker notes parts |
| OOXML relationships | External relationships and hyperlinks, excluding target values |
| Other package parts | Embedded files/OLE/ActiveX, macro-format/VBA indicators, custom XML, embedded media, signature parts |

The report provides package locations and counts, not content values. A formatting flag, cache, notes part or comment part indicates something to review; it does not prove that the part contains sensitive information. A hidden-text style declaration may be unused. Normal media and hyperlinks may be expected.

## Privacy and security

- Read-only ZIP/XML parsing. No Office app launch, macro execution or relationship dereferencing.
- No network lookups, telemetry, external services, uploaded file persistence or automatic cleanup.
- The web interface binds only to 127.0.0.1. Host checks, per-run mutation token, strict CSP, and bounded simultaneous scans help protect the local endpoint. Not suitable for public or multi-user deployment.
- File limit 32 MiB, expanded package limit 128 MiB, 4,096 parts, inspected XML part limit 8 MiB. Duplicate/path-traversal archive entries, encrypted parts, XML DTDs/entities, malformed required XML, and limit violations are refused or marked incomplete.
- JSON and CSV reports include filenames, internal package locations, and counts; JSON also includes file SHA-256. Review them before sharing. They may still reveal identifying metadata such as filenames. CSV guards against common formula-injection prefixes.

**Important:** this is a structural preflight, not a complete PII detector, malware scanner, signature validator or certification of safe disclosure. It does not read all text, inspect embedded images/EXIF, nested files, external destinations, or every possible OOXML variation. Unsupported or incomplete inspection must not be interpreted as clean. No finding does not guarantee safety. Use an approved manual review workflow for sensitive documents.

## Testing

```bash
python -m unittest discover -s tests -v
node --check web/app.js
```

Ten automated tests cover hidden flags, changes, cache, relationship privacy, corrupt/unsupported input, DTD refusal (UTF-8/16), resource limits, non-modification, CSV and local API authorization. The scanner was additionally exercised on synthetic but real DOCX/XLSX/PPTX generated with python-docx, openpyxl and python-pptx (not runtime dependencies). CI includes a Playwright browser test for the demo, language switch, real scanner API on a synthetic package, export, and mobile layout.

## Roadmap

- More OOXML content coverage with explicit evidence and test fixtures.
- File-by-file guidance and safe, opt-in cleanup with structural verification.
- PDF privacy checks and scanned-document review.
- A signed portable desktop distribution.

No hospital records, actual personal data or production files are included.
