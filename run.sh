#!/usr/bin/env bash
# TrustLens automation (IBM Course 6): setup, test, BDD, scan, lint, start.
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3.10+ is required"; exit 1; }
[ -d venv ] || python3 -m venv venv
# shellcheck disable=SC1091
source venv/bin/activate
pip install -q -r requirements.txt
echo "== pytest =="; python -m pytest -v
echo "== behave =="; python -m behave
echo "== bandit =="; bandit -q -r . -ll -x ./venv,./tests
echo "== flake8 =="; flake8 .
echo "== starting TrustLens at http://127.0.0.1:5000 =="
python app.py
