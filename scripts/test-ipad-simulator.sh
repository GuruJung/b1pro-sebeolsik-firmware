#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
udid=$(cat .local/ipad.udid)
xcrun simctl list devices available | grep -F "B1Pro-IME-iPadOS26 ($udid)"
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
