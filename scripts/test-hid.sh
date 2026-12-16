#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ ${1-} == --all ]]
check_pins
mkdir -p build/hid
in_builder '
 export ZEPHYR_TOOLCHAIN_VARIANT=host
 for mode in OFF ON PROBE; do
    d=/workspace/build/hid-$mode
    if [[ ! -f "$d/build.ninja" ]]; then
    cmake -G Ninja -S /project/tests/hid -B "$d" -DBOARD=native_posix_64 \
      -DZEPHYR_MODULES="" -DB1_ROUTER="$mode" -DKCONFIG_ROOT=/ref/tests/simulation/Kconfig \
      -DCONF_FILE=/ref/tests/simulation/prj.conf -DCONFIG_ADAPATIVE_NKRO=y
    fi
    cmake --build "$d" -j 4
    timeout 45 "$d/zephyr/zephyr.exe" | tee "/out/hid/$mode.log"
    grep -q HID_PASS "/out/hid/$mode.log"
    grep "^NATIVE " "/out/hid/$mode.log" >"/out/hid/$mode.trace"
 done
 cmp /out/hid/OFF.trace /out/hid/ON.trace
 cmp /out/hid/OFF.trace /out/hid/PROBE.trace
 for link in USB BLE; do
    for mode in ON PROBE; do
       grep -qx "STARTUP USB BLE 24G PASS" "/out/hid/$mode.log"
       grep -qx "ESC_SAFETY $link PASS" "/out/hid/$mode.log"
       grep -qx "TAB_PARITY $link PASS" "/out/hid/$mode.log"
       grep -qx "ESC_SYNC $link 0:21 0:0 0:145 0:0 1:0 0:0 0:41 0:0" "/out/hid/$mode.log"
       grep -qx "CTRL CANCEL RETRY AND OWNERSHIP PASS" "/out/hid/$mode.log"
       grep -q "^CTRL_TIMING $link " "/out/hid/$mode.log"
       grep -q "^CTRL_TIMING USB-DELAY " "/out/hid/$mode.log"
       grep -q "^CTRL_TIMING 24G " "/out/hid/$mode.log"
       grep -qx "SETTINGS HOLD STORAGE SCAN PASS" "/out/hid/$mode.log"
       grep -qx "ESC_FIVE $link PASS" "/out/hid/$mode.log"
       grep -qx "ESC_REPEAT $link 0:21 0:0 0:14 0:0 0:145 0:0 1:0 0:0 0:41 0:0 0:14 0:0 0:9 0:0" "/out/hid/$mode.log"
    done
    grep -qx "PROFILE_RECOVERY PASS" "/out/hid/$mode.log"
    grep -qx "LANG_PROBE $link 39 144 released" /out/hid/PROBE.log
    grep -qx "LANG_PROBE $link 40 145 released" /out/hid/PROBE.log
 done
 if grep -q "^LANG_PROBE " /out/hid/ON.log; then exit 1; fi
' >build/hid/sim.log 2>&1 || { tail -22 build/hid/sim.log | cut -c1-200; exit 1; }
echo "HID native replay matches. Router tests passed."
