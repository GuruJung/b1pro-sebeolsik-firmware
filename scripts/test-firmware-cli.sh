#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 1 || $1 != --compat ]]; then
  echo "usage: $0 --compat" >&2
  exit 2
fi
python3 -m unittest discover -s tests/firmware_package -v
python3 scripts/test-firmware-cli.py
