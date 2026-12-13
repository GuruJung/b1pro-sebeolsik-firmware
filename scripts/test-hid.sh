#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ ${1-} == --all ]]
check_pins
mkdir -p build/hid
in_builder '
 export ZEPHYR_TOOLCHAIN_VARIANT=host
 for mode in OFF ON; do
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
' >build/hid/sim.log 2>&1 || { tail -22 build/hid/sim.log | cut -c1-200; exit 1; }
echo "HID native replay matches. Router tests passed."
