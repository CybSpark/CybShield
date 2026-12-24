#!/bin/sh
set -eu
cd "$(dirname "$0")"
echo 'Open http://localhost:8791 once the inspector starts.'
exec python3 cybshield.py serve "$@"
