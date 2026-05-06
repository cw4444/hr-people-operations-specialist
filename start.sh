#!/usr/bin/env bash
set -e

echo ""
echo "  HR Operations — starting up..."
echo ""

# Check Python 3
if ! command -v python3 &>/dev/null; then
  echo "  Error: Python 3 is required. Install it from https://www.python.org/"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Install dependencies into a local venv if not already done
if [ ! -d ".venv" ]; then
  echo "  First run: setting up virtual environment..."
  python3 -m venv .venv
  .venv/bin/pip install --quiet -r requirements.txt
  echo "  Setup complete."
  echo ""
fi

.venv/bin/python hr.py
