#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case ${1-} in
  --probe|--pilot|--run|--resume|--resume=*|--manual)
    app=build/IMEExperiment.app
    mkdir -p "$app"
    cp tools/ipad/Info.plist "$app/"
    plutil -replace CFBundleIdentifier -string local.b1pro.imeexperiment "$app/Info.plist"
    plutil -replace CFBundleName -string IMEExperiment "$app/Info.plist"
    xcrun --sdk iphonesimulator swiftc -parse-as-library -D IME_EXPERIMENT \
      -target arm64-apple-ios26.0-simulator -sdk "$(xcrun --sdk iphonesimulator --show-sdk-path)" \
      tools/ipad/Probe.swift tools/ipad/Experiment.swift -o "$app/IMEProbe"
    codesign -s - --force "$app"
    xcrun swiftc tools/simulator/IMEKeys.swift -o build/ime-keys
    ;;
  --selftest|--report|--report=*|-h|--help) ;;
  *) echo "Use the full action name first. See --help." >&2; exit 2 ;;
esac
exec python3 -u tools/simulator/ime.py "$@"
