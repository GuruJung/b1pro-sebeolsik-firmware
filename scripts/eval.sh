#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p build/evaluation
python3 scripts/evaluate.py
