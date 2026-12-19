#!/usr/bin/env bash
# One-command launcher for macOS / Linux. Creates a private virtual environment on first run, then starts FundIQ.
#   ./run.sh            start and open your browser
#   ./run.sh --demo     load fictional demo data first (empty installs only)
#   PORT=9000 ./run.sh  use another port
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then PY="$c"; break; fi
  done
fi
[ -n "$PY" ] || { echo "FundIQ needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and re-run."; exit 1; }

VENV="${FUNDIQ_VENV:-.venv}"
if [ ! -x "$VENV/bin/fundiq" ]; then
  echo "First run: setting up FundIQ (about a minute)…"
  if ! "$PY" -m venv "$VENV" 2>/dev/null; then
    rm -rf "$VENV"
    echo "Could not create a virtual environment. On Debian/Ubuntu run:  sudo apt install python3-venv"
    echo "On Fedora/RHEL it is built in; on Arch install 'python'. Then re-run ./run.sh"
    exit 1
  fi
  "$VENV/bin/pip" install --quiet --upgrade pip
  "$VENV/bin/pip" install --quiet .
fi

if [ "${1:-}" = "--demo" ]; then "$VENV/bin/fundiq" demo >/dev/null || true; shift; fi
exec "$VENV/bin/fundiq" serve --port "${PORT:-8787}" --open "$@"
