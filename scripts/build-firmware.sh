#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
probe=n
case ${1-} in
  baseline) feature=n ;;
  sebeolsik390) feature=y ;;
  lang-probe) feature=y; probe=y ;;
  *) echo "usage: $0 baseline|sebeolsik390|lang-probe" >&2; exit 2 ;;
esac
check_pins
mkdir -p "build/$1"
cmp "$ref/config/west.yml" firmware/zmk/config/west.yml
in_builder '
  west zephyr-export >/dev/null
  out=/out/$1
  d=build/b1-$1
  if [[ -f "$d/build.ninja" ]]; then
    grep -qx "BOARD:STRING=keychron" "$d/CMakeCache.txt"
    grep -qx "SHIELD:STRING=keychron_b1_usn" "$d/CMakeCache.txt"
    cmake --build "$d" -j 4
  else
  west build -p auto -b keychron -d "$d" -s zmk/app -- \
     -DSHIELD=keychron_b1_usn -DCONFIG_B1_SEBEOL="$2" -DCONFIG_B1_LANG_PROBE="$3" \
     -DZMK_CONFIG=/workspace/config/config -DBUILD_VERSION=b1-071a-"$1"
  fi
  cd "$d/zephyr"
  for f in .config zephyr.dts zmk.map zmk.elf zmk.hex zmk.uf2; do
    cp "$f" "$out/$f"
  done
  west list -f "{name}" | grep -vx manifest | xargs west list -f "{name} {path} {sha}" > "$out/manifest.lock"
  west --version > "$out/toolchain.txt"
' "$1" "$feature" "$probe" > "build/$1/build.log" 2>&1 || { tail -50 "build/$1/build.log"; exit 1; }
dir=build/$1
grep -qi "^CONFIG_USB_DEVICE_PID=0x071a$" "$dir/.config"
grep -qi "^CONFIG_USB_DEVICE_VID=0x3434$" "$dir/.config"
for flag in BOARD_KEYCHRON SHIELD_KEYCHRON_B1_US_N ADAPATIVE_NKRO EN_FIX_CAPS_ALT_DEL ZMK_LAUNCHER ZMK_NRF_24G_ECB; do
  grep -qx "CONFIG_${flag}=y" "$dir/.config" || { echo "Missing $flag"; exit 1; }
done
if [[ $probe = y ]]; then
  grep -qx CONFIG_B1_LANG_PROBE=y "$dir/.config"
  python3 scripts/check-shortcuts.py --dts "$dir/zephyr.dts" --probe
else
  if grep -qx CONFIG_B1_LANG_PROBE=y "$dir/.config"; then exit 1; fi
  python3 scripts/check-shortcuts.py --dts "$dir/zephyr.dts"
fi
if [[ $feature = y ]]; then
  grep -qx CONFIG_B1_SEBEOL=y "$dir/.config"
  grep -qx CONFIG_SETTINGS_NVS=y "$dir/.config"
  grep -qx CONFIG_GPIO=y "$dir/.config"
  for symbol in b1_scan_drop b1_position_drop b1_feedback __wrap_zmk_factory_recover __wrap_zmk_hid_keyboard_clear; do
    grep -q " $symbol$" "$dir/zmk.map" || { echo "Missing $symbol"; exit 1; }
  done
  python3 - "$dir/zmk.map" <<'PY'
import sys
data = open(sys.argv[1]).read()
for listener, event in [('hid_listener','keycode'), ('keymap','position')]:
    suffix = 'zmk_'+event+'_state_changed'
    if data.index('zmk_event_sub_b1'+suffix) >= data.index('zmk_event_sub_'+listener+suffix):
        raise SystemExit('Wrong listener order')
PY
else
  ! grep -qx CONFIG_B1_SEBEOL=y "$dir/.config" || exit 1
fi
python3 -c 'from scripts.uf2 import verify,Path; import sys; print(verify(Path(sys.argv[1]).read_bytes()))' "$dir/zmk.uf2"
cp "$dir/zmk.uf2" "build/b1pro-071a-$1.uf2"
printf '%s\n' "$image" >> "$dir/toolchain.txt"
git -C "$workspace/zephyr" rev-parse HEAD > "$dir/zephyr-patched"
shasum -a 256 "$workspace/zmk/0001-esb-nrf-fix.patch" >> "$dir/zephyr-patched"
git rev-parse HEAD > "$dir/source-head"
shasum -a 256 "build/b1pro-071a-$1.uf2" | tee "$dir/sha256"
tail -6 "$dir/build.log"
if [[ $1 = sebeolsik390 ]]; then
  python3 scripts/package-firmware.py --build
fi
