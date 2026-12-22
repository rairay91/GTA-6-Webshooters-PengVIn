#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
GAME=""; MODS=""; SKIP_ANIM=0
usage(){ echo "Usage: $0 --game /path/to/GTA-VI --mods /path/to/PengVIn/mods [--skip-animations]"; }
while (($#)); do
  case "$1" in
    --game) GAME="${2:?missing path}"; shift 2;;
    --mods) MODS="${2:?missing path}"; shift 2;;
    --skip-animations) SKIP_ANIM=1; shift;;
    -h|--help) usage; exit 0;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2;;
  esac
done
[[ -n "$GAME" && -n "$MODS" ]] || { usage >&2; exit 2; }
GAME="$(realpath -e "$GAME")"; mkdir -p "$MODS"; MODS="$(realpath -e "$MODS")"
[[ -f "$GAME/levels.rpf" && -f "$GAME/anim.rpf" ]] || { echo "Game folder must contain levels.rpf and anim.rpf" >&2; exit 1; }
EXE="$(find "$GAME" -maxdepth 1 -type f -iname 'game_scarlett*.exe' -print -quit)"
[[ -n "$EXE" ]] || { echo "Could not find game_scarlett*.exe next to anim.rpf" >&2; exit 1; }

# Check the exact target spans for the web model patch before installing anything.
python3 - "$GAME/levels.rpf" "$ROOT/vfs/web.patch" <<'PY'
import hashlib,struct,sys
path,patch=sys.argv[1:]
b=open(patch,'rb').read(); f=open(path,'rb')
if b[:4] != b'LCP1': raise SystemExit('Invalid web.patch header')
n=struct.unpack_from('<I',b,4)[0]; p=8; old=new=bad=0
for i in range(n):
 k=struct.unpack_from('<H',b,p)[0]; p+=2; name=b[p:p+k].decode(); p+=k
 off=struct.unpack_from('<Q',b,p)[0]; p+=8; size=struct.unpack_from('<I',b,p)[0]; p+=4
 oldhash,newhash=b[p:p+32],b[p+32:p+64]; p+=64; data=b[p:p+size]; p+=size
 if name != 'levels.rpf': raise SystemExit('Unexpected target in web.patch: '+name)
 f.seek(off); got=hashlib.sha256(f.read(size)).digest()
 if got==oldhash: old+=1
 elif got==newhash: new+=1
 else: bad+=1
if bad: raise SystemExit(f'levels.rpf mismatch: {bad}/{n} patch spans do not match. Wrong game build or conflicting mod; no changes made.')
print(f'levels.rpf patch verified: {old} original, {new} already patched, {n} spans total')
PY

# Install the PengVIn package (the launcher will discover it on next refresh/restart).
DEST="$MODS/webshooters"
mkdir -p "$DEST"
cp "$ROOT/mod.toml" "$ROOT/README.md" "$DEST/"
cp -a "$ROOT/include" "$ROOT/scripts" "$ROOT/vfs" "$DEST/"
cp "$ROOT/libwebshooters.so" "$DEST/libwebshooters.so"

if (( SKIP_ANIM )); then
  echo "Skipping animation archive patch. Script and runtime web-model VFS patch are installed; animation clips will be absent."
else
  CLI="$(command -v openrage-cli || command -v openrage || true)"
  if [[ -z "$CLI" ]]; then
    echo "openrage-cli not found. Package installed for script/line-web testing, but animation clips were NOT patched." >&2
    echo "Install OpenRage for Linux, then rerun without --skip-animations." >&2
    exit 3
  fi
  ANIM="$GAME/anim.rpf"; ORIG="$GAME/anim.rpf.orig"; STORE="$GAME/fortnite_mods"; NEW="$GAME/anim.rpf.new"
  BASE="$ANIM"; [[ -f "$ORIG" ]] && BASE="$ORIG"
  SIZE="$(stat -c '%s' "$BASE")"
  [[ "$SIZE" == 4407626384 ]] || { echo "anim.rpf is not the expected 1.0.2.1 archive size (got $SIZE); refusing to patch." >&2; exit 1; }
  mkdir -p "$STORE"
  rm -rf "$STORE/webs" "$STORE/_all"
  cp -a "$ROOT/data/anim/webs" "$STORE/webs"
  mkdir -p "$STORE/_all"
  shopt -s dotglob nullglob
  for d in "$STORE"/*; do
    [[ -d "$d" && "$(basename "$d")" != _all ]] || continue
    cp -a "$d"/. "$STORE/_all"/
  done
  rm -f "$NEW"
  echo "Patching animation clips with Linux OpenRage CLI..."
  "$CLI" rpf9 patch "$BASE" --from "$STORE/_all" --out "$NEW" --exe "$EXE" --quiet
  [[ -s "$NEW" ]] || { echo "OpenRage did not produce anim.rpf.new" >&2; exit 1; }
  if [[ ! -f "$ORIG" ]]; then cp --reflink=auto --sparse=always "$ANIM" "$ORIG"; fi
  mv -f "$NEW" "$ANIM"
  rm -rf "$STORE/_all"
  echo "Animation patch installed; original archive retained at $ORIG"
fi

echo "Installed Spider-Man Web Shooters into: $DEST"
echo "Enable 'Spider-Man Web Shooters' in PengVIn Launcher → Mods, keep VISE enabled, then launch the game."
