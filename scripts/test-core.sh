#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p build
flags=(-std=c11 -Wall -Wextra -Werror -Icore/include)
if [[ ${1-} = --sanitize ]]; then flags+=(-fsanitize=address,undefined -fno-sanitize-recover=all); fi
xcrun clang "${flags[@]}" core/src/sebeol.c tests/unit/core.c -o build/core-test
build/core-test
xcrun clang "${flags[@]}" tests/unit/feedback.c -o build/feedback-test
build/feedback-test
