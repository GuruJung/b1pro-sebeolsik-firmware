#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p build
xcrun clang -Icore/include -c core/src/sebeol.c -o build/engine.o
xcrun swiftc -parse-as-library -import-objc-header tools/simulator/Bridge.h \
  -Icore/include -I.local/sources/libhangul/hangul tools/simulator/RecordingKeys.swift tools/simulator/Lab.swift \
  build/engine.o "$lib" -Xlinker -rpath -Xlinker "$(dirname "$lib")" -o build/B1Lab
xcrun swiftc tools/simulator/RecordingKeys.swift tests/unit/RecordingTest.swift -o build/recording-test
build/recording-test
if [[ ${1-} == --run ]]; then exec build/B1Lab; fi
