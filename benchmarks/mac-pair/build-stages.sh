#!/bin/bash
# Copyright 2026 Whisper Notes. Licensed under Apache-2.0.
# Compile a second research host. Leave the original hosts and models in place.
set -euo pipefail
umask 077
[[ $# == 1 && -x "$1/bench" && -d "$1/compiled" ]] || {
  echo 'Usage: bash build-stages.sh /path/to/wn-build (run setup.sh first)' >&2
  exit 2
}
here="$(cd "$(dirname "$0")" && pwd -P)"
src="$(cd "$here/../../example" && pwd -P)"
out="$(cd "$1" && pwd -P)"
(cd "$here" && shasum -a 256 -c SHA256SUMS)
(cd "$src" && echo 'b485bc23d0478d660b55427c15079c9d61163619f3d36a0ac71dd83630153bc2  SHA256SUMS' | shasum -a 256 -c - && shasum -a 256 -c SHA256SUMS)
tmp="$(mktemp -d "$out/.stages.XXXXXXXX")"
trap 'rm -rf "$tmp"' EXIT
cp "$src"/Sources/*.swift "$tmp/"
cd "$tmp"
patch -s -F 0 -p1 < "$here/stages.patch"
files=()
for f in *.swift; do
  if [[ "$f" != main.swift ]]; then files+=("$f"); fi
done
[[ ${#files[@]} == 9 ]]
xcrun swiftc -target arm64-apple-macosx15.0 -swift-version 5 -O -whole-module-optimization \
  -module-cache-path "$out/modules" "${files[@]}" main.swift -o bench-stages
xcrun swiftc --version > "$out/stages-toolchain.txt"
mv bench-stages "$out/bench-stages"
echo 'Timing host built. Add --stages to paired.py and choose a new output directory.'
