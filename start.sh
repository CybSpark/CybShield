#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import pypdf; assert pypdf.__version__ == "7.4.2"' >/dev/null 2>&1; then
  echo 'Install the PDF parser first: python3 -m pip install -r requirements.txt' >&2
  exit 1
fi
echo 'Open http://localhost:8791 once the inspector starts.'
exec python3 cybshield.py serve "$@"
