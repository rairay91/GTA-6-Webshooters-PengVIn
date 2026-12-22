#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
c++ -std=c++20 -I"$ROOT/include" "$ROOT/tests/abi_smoke.cpp" -ldl -o "$ROOT/build/abi-smoke"
"$ROOT/build/abi-smoke" "$ROOT/build/libwebshooters.so"
