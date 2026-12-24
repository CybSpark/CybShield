#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import pypdf, pypdfium2, PIL; assert pypdf.__version__ == "7.4.2" and PIL.__version__ == "13.0.0"' >/dev/null 2>&1; then
  echo 'Install the pinned dependencies first: python3 -m pip install -r requirements.txt' >&2
  exit 1
fi
echo 'Open http://localhost:8791 once the inspector starts.'
exec python3 cybshield.py serve "$@"
