#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cmake -S "$ROOT" -B "$ROOT/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$ROOT/build" --parallel "$(nproc)"
cp "$ROOT/build/libwebshooters.so" "$ROOT/libwebshooters.so"
file "$ROOT/libwebshooters.so"
nm -D --defined-only "$ROOT/libwebshooters.so" | grep -q ' pengvin_mod_entry$'
echo "Build OK: $ROOT/libwebshooters.so"
