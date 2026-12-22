#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
GAME=""; MODS=""
while (($#)); do case "$1" in --game) GAME="${2:?}"; shift 2;; --mods) MODS="${2:?}"; shift 2;; -h|--help) echo "Usage: $0 --game GAME_DIR --mods PENGVIN_MODS_DIR"; exit 0;; *) echo "Unknown argument $1" >&2; exit 2;; esac; done
[[ -n "$GAME" && -n "$MODS" ]] || { echo "Usage: $0 --game GAME_DIR --mods PENGVIN_MODS_DIR" >&2; exit 2; }
GAME="$(realpath -e "$GAME")"; MODS="$(realpath -e "$MODS")"
rm -rf -- "$MODS/webshooters"
STORE="$GAME/fortnite_mods"; ORIG="$GAME/anim.rpf.orig"; ANIM="$GAME/anim.rpf"; NEW="$GAME/anim.rpf.new"
if [[ -d "$STORE/webs" ]]; then rm -rf -- "$STORE/webs"; fi
if [[ -d "$STORE" ]]; then
  shopt -s nullglob
  dirs=()
  for d in "$STORE"/*/; do
    [[ -d "$d" && "$(basename "$d")" != _all ]] && dirs+=("$d")
  done
  if ((${#dirs[@]} == 0)); then
    [[ -f "$ORIG" ]] && { rm -f "$ANIM"; mv "$ORIG" "$ANIM"; }
    rmdir "$STORE" 2>/dev/null || true
  else
    CLI="$(command -v openrage-cli || command -v openrage || true)"
    [[ -n "$CLI" && -f "$ORIG" ]] || { echo "Other animation mods remain. Keep anim.rpf as-is; rebuild them with OpenRage from $ORIG after removing this mod." >&2; exit 3; }
    rm -rf "$STORE/_all"; mkdir -p "$STORE/_all"
    for d in "${dirs[@]}"; do [[ "$(basename "$d")" == _all ]] || cp -a "$d"/. "$STORE/_all"/; done
    EXE="$(find "$GAME" -maxdepth 1 -type f -iname 'game_scarlett*.exe' -print -quit)"
    rm -f "$NEW"; "$CLI" rpf9 patch "$ORIG" --from "$STORE/_all" --out "$NEW" --exe "$EXE" --quiet
    mv -f "$NEW" "$ANIM"; rm -rf "$STORE/_all"
  fi
elif [[ -f "$ORIG" ]]; then
  rm -f "$ANIM"; mv "$ORIG" "$ANIM"
fi
echo "Removed Spider-Man Web Shooters. VISE and other mods were left installed."
