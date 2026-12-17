#!/bin/bash
# Copyright 2026 Whisper Notes. Licensed under Apache-2.0.
# Build the fixed-window experiment in a new scratch directory.
set -euo pipefail
umask 077
if [[ $# -ne 4 ]]; then
  echo 'Usage: bash setup.sh LIBRISPEECH_TEST_CLEAN WN_MODEL FLUID_Q8 NEW_DIRECTORY' >&2
  exit 2
fi
here="$(cd "$(dirname "$0")" && pwd -P)"
repo="$(cd "$here/../.." && pwd -P)"
input="$(cd "$1" && pwd -P)"
model="$(cd "$2" && pwd -P)"
q8="$(cd "$3" && pwd -P)"
out="$4"
if [[ -z "$out" || -e "$out" || -L "$out" ]]; then
  echo 'Choose a new output directory.' >&2
  exit 2
fi
for tool in git python3.12 flac xcrun sandbox-exec; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
(cd "$here" && shasum -a 256 -c SHA256SUMS)
(cd "$repo/example" && echo 'b485bc23d0478d660b55427c15079c9d61163619f3d36a0ac71dd83630153bc2  SHA256SUMS' | shasum -a 256 -c - && shasum -a 256 -c SHA256SUMS)
mkdir "$out"
cd "$out"
work="$(pwd -P)"
python3.12 -ISB "$here/prepare.py" "$repo/benchmarks/Nano-v5-paired-audit.zip" "$input" audio
python3.12 -ISB "$here/paired.py" --model "$model" --q8 "$q8" --check-assets

sdk=e2097ea7cca9e1457c927d16e3aea97053f0e3b0
git init -q FluidAudio
git -C FluidAudio fetch --quiet --depth 1 https://github.com/FluidInference/FluidAudio.git "$sdk"
git -C FluidAudio checkout --quiet --detach "$sdk"
test "$(git -C FluidAudio rev-parse 'HEAD^{tree}')" = eddc18bcb94cfc7a66f0b4dab3a946ba22311650
test -z "$(git -C FluidAudio status --porcelain)"
mkdir -p SDKProbe/Sources/SDKProbe
cp "$here/SDKProbe/Package.swift" SDKProbe/
for f in IO Probe QuietWindows; do
  cp "$here/SDKProbe/Sources/SDKProbe/$f.swift" SDKProbe/Sources/SDKProbe/
done
bash "$repo/example/build.sh" "$model" "$work/wn-build"
(cd SDKProbe && xcrun swift build -c release --product SDKProbe -j 2)
test -x SDKProbe/.build/release/SDKProbe
echo "Both hosts are ready in $work"
