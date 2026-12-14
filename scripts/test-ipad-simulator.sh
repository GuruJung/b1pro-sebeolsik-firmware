#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
udid=$(cat .local/ipad.udid)
xcrun simctl list devices available | grep -F "B1Pro-IME-iPadOS26 ($udid)"
if [[ ${1-} == --replay ]]; then
  bash scripts/test-hid.sh --all
  xcrun swiftc tools/simulator/Replay.swift -o build/row-replay
fi
app=build/IMEProbe.app
mkdir -p "$app"
cp tools/ipad/Info.plist "$app/"
xcrun --sdk iphonesimulator swiftc -parse-as-library -target arm64-apple-ios26.0-simulator \
 -sdk "$(xcrun --sdk iphonesimulator --show-sdk-path)" tools/ipad/Probe.swift -o "$app/IMEProbe"
codesign -s - --force "$app"
xcrun simctl bootstatus "$udid" -b
bundle=local.b1pro.imeprobe
xcrun simctl install "$udid" "$app"
opts=()
if [[ ${1-} == --physical-shift ]]; then opts=(--physical-shift); fi
if [[ ${1-} == --replay ]]; then
  opts=(--replay)
  keyboard() { osascript tools/simulator/Keyboard.applescript "$1"; }
  # Device Hub updates the checkmark asynchronously. Click only once.
  wait_keyboard() {
    local i
    for i in {1..8}; do
      if [[ $(keyboard query) == "$1" ]]; then return 0; fi
      sleep 0.5
    done
    return 1
  }
  pid=""
  restore_keyboard=false
  cleanup_replay() {
    if [[ -n ${pid-} ]]; then
      xcrun simctl terminate "$udid" "$bundle" >/dev/null 2>&1 || true
    fi
    if $restore_keyboard; then
      keyboard off >/dev/null && wait_keyboard off || {
        echo "Restore Simulate Hardware Keyboard to off in Device Hub" >&2
        exit 1
      }
    fi
  }
  open -b com.apple.dt.Devices
  sleep 1
  original=$(keyboard query)
  trap cleanup_replay EXIT
  if [[ $original == off ]]; then
    restore_keyboard=true
    keyboard on >/dev/null
  fi
  wait_keyboard on
fi
if [[ ${1-} = --diagnostic ]]; then opts+=(--diagnostic); fi
if [[ ${1-} = --language ]]; then opts+=(--diagnostic --free-language); fi
launch=$(xcrun simctl launch --terminate-running-process "$udid" "$bundle" ${opts[@]+"${opts[@]}"})
echo "$launch"
pid=${launch##* }
dir="$(xcrun simctl get_app_container "$udid" "$bundle" data)/Documents"
for i in {1..60}; do grep -Eq "\"pid\" *: *$pid([, ]|$)" "$dir/ready.json" 2>/dev/null && break; sleep 1; done
grep -Eq "\"pid\" *: *$pid([, ]|$)" "$dir/ready.json"
cat "$dir/ready.json"
if [[ ${1-} = --verify ]]; then
  xcrun clang -std=c11 -Icore/include core/src/sebeol.c tests/unit/core.c -o build/ipad-engine
  python3 tools/ipad/verify.py "$dir" build/ipad-engine
fi

if [[ ${1-} == --replay ]]; then
  build/row-replay "$dir" "$pid"
  cp "$dir/replay.json" build/replay-"$pid".json
fi
