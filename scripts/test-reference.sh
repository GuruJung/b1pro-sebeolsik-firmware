#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ ${1-} == --all ]]
bash scripts/test-core.sh
python3 tests/reference/check.py
