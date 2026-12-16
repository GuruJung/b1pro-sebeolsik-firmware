#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p build
case "$(uname -s)" in
  Darwin) compiler=(xcrun clang) ;;
  Linux) compiler=("${CC:-cc}") ;;
  *) echo "Use macOS or Linux for the C tests." >&2; exit 2 ;;
esac
flags=(-std=c11 -Wall -Wextra -Werror -Icore/include)
if [[ ${1-} = --sanitize ]]; then flags+=(-fsanitize=address,undefined -fno-sanitize-recover=all); fi
"${compiler[@]}" "${flags[@]}" core/src/sebeol.c tests/unit/core.c -o build/core-test
build/core-test
"${compiler[@]}" "${flags[@]}" tests/unit/feedback.c -o build/feedback-test
build/feedback-test
