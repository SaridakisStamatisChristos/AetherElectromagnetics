#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info[:2] in ((3,11),(3,12)), "use Python 3.11 or 3.12"'
"$PYTHON" -m venv "$ROOT/.venv"
if [[ $# -eq 1 ]]; then
  HOUSE="$(cd -- "$1" && pwd)"
  "$ROOT/.venv/bin/python" -m pip install --no-index --find-links "$HOUSE" --require-hashes -r "$HOUSE/requirements.lock"
elif [[ $# -eq 0 ]]; then
  "$ROOT/.venv/bin/python" -m pip install "$ROOT"
else
  echo "usage: install.sh [wheelhouse]" >&2; exit 2
fi
"$ROOT/.venv/bin/python" -m aetherelectromagnetics.cli doctor --json
