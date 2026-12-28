#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo "Install Python 3 from python.org first, then open this again."; read -r -p "Press Enter to close."; exit 1
fi
if [ ! -f .venv/ready ]; then
  echo "First run: installing (about a minute)..."
  python3 -m venv .venv && .venv/bin/python -m pip install -q -r live/requirements.txt && touch .venv/ready || { read -r -p "Install failed. Press Enter to close."; exit 1; }
fi
.venv/bin/python live/run.py setup
read -r -p "Press Enter to close."
