#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
bash scripts/test-core.sh
actual=$(printf '%s\n' mfskgw kfX jd2uf jtXuf kkf kfkkf kfxkf mfxk4 '<N<L' | build/core-test --stream)
expected=$(printf '%s\n' gksrmf rkqt dlTek djqtek Rk rkRk rkrrk gkrry 2026)
test "$actual" = "$expected"
grep -q 'keychron_b1_usn' scripts/build-firmware.sh
grep -q 'depends on SHIELD_KEYCHRON_B1_US_N' firmware/zmk/Kconfig
grep -q "$zmk" firmware/zmk/config/west.yml
grep -q "$zephyr" firmware/zmk/config/west.yml
bash scripts/verify-uf2.sh --selftest
python3 scripts/check-shortcuts.py --selftest >/dev/null
PYTHONPATH=scripts python3 tests/unit/hardware.py
echo "071A smoke OK"
