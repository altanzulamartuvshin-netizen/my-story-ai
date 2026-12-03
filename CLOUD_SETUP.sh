#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ "${CODESPACES:-}" != true ]]; then echo 'Use only inside GitHub Codespaces'; exit 1; fi
if ! command -v gh >/dev/null; then echo 'GitHub CLI missing; stop'; exit 1; fi
if [[ ! -f /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf ]]; then
  sudo apt-get update && sudo apt-get install -y --no-install-recommends fonts-dejavu-core
fi
python -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.lock
.venv/bin/python SMOKE_ISOLATED.py
