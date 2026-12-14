#!/bin/bash
# Copyright 2026 Whisper Notes
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# Single-window research host. Run manually on a compatible Apple Silicon Mac.
set -euo pipefail
umask 077
[[ $# == 2 ]] || { echo "usage: bash build.sh MODEL NEW_BUILD_DIR"; exit 2; }
src="$(cd "$(dirname "$0")" && pwd)"
model="$(cd "$1" && pwd)"
mkdir "$2"
out="$(cd "$2" && pwd)"
mkdir "$out"/{compiled,modules}
for m in CohereEncoder NanoBoundary NanoCrossKV NanoDecoderStep; do
  xcrun coremlcompiler compile "$model/$m.mlpackage" "$out/compiled"
done
files=()
for f in "$src"/Sources/*.swift; do
  if [[ "$f" != "$src/Sources/main.swift" ]]; then files+=("$f"); fi
done
[[ $(printf '%s\n' "$src"/Sources/*.swift | wc -l) -eq 10 ]]
xcrun swiftc -target arm64-apple-macosx15.0 -swift-version 5 -O -whole-module-optimization \
  -module-cache-path "$out/modules" "${files[@]}" "$src/Sources/main.swift" -o "$out/bench"
xcrun swiftc --version > "$out/toolchain.txt"
