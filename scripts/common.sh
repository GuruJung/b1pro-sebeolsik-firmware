#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export DOCKER_CONTEXT=${B1_DOCKER_CONTEXT:-colima-b1pro}
image='zmkfirmware/zmk-build-arm:3.2@sha256:ca704b1fe68535b9e426aa6c8a800dcec5a4c00576aaf593fbabea0146897a73'
ref="$PWD/.local/sources/usjis"
workspace="$ref/workspace/firmware"
lib="$PWD/.local/hangul/hangul/libhangul.dylib"
zmk=c284513085c005edf5f9a52b28c8090cc6ed01d2
zephyr=1ae0eb5ce8adafcec993e6fb8f4eeb6f818a7772
check_pins() {
  test "$(git -C "$ref" rev-parse HEAD)" = 3a0f2b03aa994ddd42a6655fcf776b718dc58d1f
  test "$(git -C "$workspace/zmk" rev-parse HEAD)" = "$zmk"
  test "$(git -C "$workspace/zephyr" rev-parse HEAD~1)" = "$zephyr"
  test "$(git -C "$workspace/zephyr" rev-parse 'HEAD^{tree}')" = 85434b2dae462f04b7946d9b78a984e761a65bda
  git -C "$workspace/zephyr" apply --check --reverse "$workspace/zmk/0001-esb-nrf-fix.patch"
  for path in "$workspace/zmk" "$workspace/zephyr" "$ref"; do
    git -C "$path" diff --quiet HEAD --
  done
}
in_builder() {
  local mounts=()
  if [[ ${standalone_app:-n} = y ]]; then
    # Mask the original app on every project, reference and west mount.
    local app="$PWD/build/standalone/app"
    mounts=(-v "$app:/workspace/zmk/app:ro"
            -v "$app:/ref/workspace/firmware/zmk/app:ro"
            -v "$app:/project/.local/sources/usjis/workspace/firmware/zmk/app:ro")
  fi
  docker run --rm --network none --platform linux/amd64 --cpus=4 \
    --user "$(id -u):$(id -g)" --env HOME=/workspace/.home \
    -e ZEPHYR_BASE=/workspace/zephyr -e SOURCE_DATE_EPOCH=1788514815 \
    -v "$workspace:/workspace" -v "$ref:/ref:ro" \
    -v "$PWD:/project:ro" -v "$PWD/build:/out" \
    -v "$PWD/firmware/zmk:/workspace/config:ro" -w /workspace \
    ${mounts[@]+"${mounts[@]}"} "$image" bash -euo pipefail -c "$1" bash "${@:2}"
}
