#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
sw_vers
xcode-select -p
xcodebuild -version
xcodebuild -checkFirstLaunchStatus
xcrun --sdk macosx --show-sdk-path
xcrun --sdk iphonesimulator --show-sdk-path
xcrun --find clang
xcrun --find swiftc
xcrun simctl list -j devices available | python3 -c '
import sys,json
devices = [d for runtime,items in json.load(sys.stdin)["devices"].items()
           if ".iOS-26-" in runtime for d in items if d["name"] == "B1Pro-IME-iPadOS26"]
if len(devices)!=1: sys.exit("Expected a dedicated iPadOS 26 simulator")
print(devices[0]["udid"])'
check_pins
test -f "$lib"
test "$(git -C .local/sources/libhangul rev-parse HEAD)" = 7aa71a1477093f8e26598e702bb74a08d880bf51
docker version --format '{{.Server.Version}}'
mkdir -p build
in_builder 'test "$(uname -m)" = x86_64; west --version; test -x /usr/bin/gcc'
python3 -c 'from scripts.uf2 import verify, Path; print(verify(Path(".local/recovery/stock-071a.uf2").read_bytes(),True))'
