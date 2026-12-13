#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
runtime=com.apple.CoreSimulator.SimRuntime.iOS-26-5
name=B1Pro-IME-iPadOS26
if ! xcrun simctl list runtimes available | grep -Fq "$runtime"; then
  echo "Install the iOS 26.5 simulator runtime before proceeding" >&2
  exit 1
fi
udid=$(xcrun simctl list -j devices | python3 -c '
import sys,json
pairs=[(runtime, d) for runtime,items in json.load(sys.stdin)["devices"].items()
       for d in items if d["name"]==sys.argv[1]]
if pairs:
    if len(pairs)!=1 or pairs[0][0]!=sys.argv[2] or not pairs[0][1]["isAvailable"]:
        sys.exit("Simulator name in use, cannot reuse safely")
    print(pairs[0][1]["udid"])' "$name" "$runtime")
if [[ -z "$udid" ]]; then
  udid=$(xcrun simctl create "$name" com.apple.CoreSimulator.SimDeviceType.iPad-Air-11-inch-M3 "$runtime")
fi
echo "$udid" >.local/ipad.udid
xcrun simctl bootstatus "$udid" -b
xcrun simctl list devices available | grep -F "$udid"
