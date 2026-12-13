#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p .local/{sources,recovery}
cd .local/sources
fetch_source() {
 local name=$1 repo=$2 pin=$3
 if ! test -d "$name/.git"; then git init -q "$name"; git -C "$name" remote add origin "https://github.com/$repo.git"; fi
 if [[ $(git -C "$name" rev-parse HEAD 2>/dev/null || :) = "$pin" ]]; then git -C "$name" diff --quiet HEAD --; return; fi
 git -C "$name" fetch --depth=1 origin "$pin" && git -C "$name" checkout -q --detach "$pin" && test "$(git -C "$name" rev-parse HEAD)" = "$pin"
}
fetch_source libhangul libhangul/libhangul 7aa71a1477093f8e26598e702bb74a08d880bf51 &
a=$!
fetch_source usjis goyamamoto/zmk-kb1-usjis 3a0f2b03aa994ddd42a6655fcf776b718dc58d1f &
b=$!
if ! test -f ../recovery/stock-071a.uf2; then
curl -fsSL 'https://cdn.shopify.com/s/files/1/0059/0630/1017/files/zmk_b1pro25_us_v1.00_2508221110.uf2?v=1770258484' -o ../recovery/stock-071a.uf2.partial
echo 'f60e1bbca6b1992bbae97f48dcfdddcf7bd6b44aaee483696a72aba1b4d093c1  ../recovery/stock-071a.uf2.partial' | shasum -a 256 -c -
mv ../recovery/stock-071a.uf2{.partial,}
fi
echo 'f60e1bbca6b1992bbae97f48dcfdddcf7bd6b44aaee483696a72aba1b4d093c1  ../recovery/stock-071a.uf2' | shasum -a 256 -c -
wait "$a"; wait "$b"
cd ../..
cmake --fresh -S .local/sources/libhangul -B .local/hangul -G Ninja -DENABLE_EXTERNAL_KEYBOARDS=OFF -DBUILD_TESTING=OFF -DBUILD_SHARED_LIBS=ON -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_OSX_SYSROOT="$(xcrun --sdk macosx --show-sdk-path)" >.local/lib-build.log 2>&1 && cmake --build .local/hangul --target hangul -j 2 >>.local/lib-build.log 2>&1 || { tail -24 .local/lib-build.log; exit 1; }
tail -5 .local/lib-build.log
find .local/hangul -name '*.dylib'
SHIELD=keychron_b1_usn bash .local/sources/usjis/scripts/build-firmware.sh prepare >.local/west.log 2>&1 || { tail -30 .local/west.log; exit 1; }
tail -8 .local/west.log
check_pins
