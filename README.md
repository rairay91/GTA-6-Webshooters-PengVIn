Credits - https://github.com/dreddsy/GTA-6-Webshooters

# Spider-Man Web Shooters — PengVIn native package

This is a Linux/PengVIn integration package for the GPL-3.0 GTA VI Web Shooters source project. It does **not** run the game under Wine/Proton. The native `.so` uses PengVIn ABI v1 and PengVIn's VISE event bridge to register the original Luau script with the already-installed Linux VISE host.

## What is ported

- Original VISE Luau gameplay script (`scripts/web_swing.luau`), not rewritten.
- Sound files in `scripts/webswing/` at the relative paths expected by `vise.audio`.
- Native Linux PengVIn mod (`libwebshooters.so`) which registers the Luau script directory through `vise:register_scripts` and re-registers on `vise:ready`.
- Runtime `levels.rpf` byte overlays parsed from the supplied `web.patch`, using PengVIn's `world.register_vfs_override` API. This avoids the Windows PowerShell patcher for the web strand models.
- Original dance animation replacement files are staged for a Linux OpenRage `rpf9 patch` operation by `install.sh`.

## Requirements

- PengVIn with the built-in **VISE** mod installed and enabled.
- GTA VI build 1.0.2.1 matching the supplied Web Shooters assets.
- Linux `openrage-cli` available in `PATH` for the dance-animation archive patch. The game executable is read as data by OpenRage; it is not launched through Wine.
- `python3`, `unzip`, `cmake`, and a C++20 compiler to build from source.

## Build

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel "$(nproc)"
```

The result is `build/libwebshooters.so`.

## Install

First install this - https://github.com/ragetools/openrage
And make sure to add this ~/.local/bin to PATH if not exist. Check by 'echo "$PATH"'

Find your PengVIn mods directory in Launcher → Mods → Open folder. Then:

```sh
./install.sh --game /path/to/GTA-VI --mods /path/to/PengVIn/mods
```

The installer checks the supplied `levels.rpf` patch's old/new hashes before installing. It keeps `anim.rpf.orig` as a backup and merges the `webs` animation folder into the existing `fortnite_mods` staging folder before asking OpenRage to build a new `anim.rpf`. It does not overwrite `levels.rpf`; the 22 web-model changes are registered as reversible runtime VFS overlays by the native mod.

If OpenRage is not installed, use `--skip-animations` only to test script loading and the simpler line-web fallback; the Fortnite swing animations will not be available.

## Controls

- F8: equip/unequip web shooters.
- Hold left mouse: shoot/hold web; release to detach.
- WASD: steer.
- F9: toggle swing camera.
- Controller: D-pad Right + LB to equip; hold RT to shoot.

The script can take around 20 seconds after loading a save to finish preparing its web props.

## Uninstall

```sh
./uninstall.sh --game /path/to/GTA-VI --mods /path/to/PengVIn/mods
```

This removes the package, removes only the `webs` animation staging directory, rebuilds `anim.rpf` from the original backup if other `fortnite_mods` packages remain, and restores the original `anim.rpf` if none remain. Runtime VFS overlays are removed when PengVIn unloads the mod.

## Compatibility note

The supplied mod was authored for VISE and GTA VI 1.0.2.1. Its Luau API calls are VISE APIs, not Windows APIs. The Linux bridge is implemented against the PengVIn source's `vise-bridge` event contract. The gameplay script itself has not been tested in a live game session here; verify `vise.log` and PengVIn mod logs after enabling it.

## Credits and licensing

Original source: `source/` (GPL-3.0). See `source/LICENSE` and `source/README.md`. The PengVIn C ABI header in `include/pengvin_mod.h` is copied from the PengVIn source tree; retain its upstream licensing/attribution. Fortnite audio/animation data and GTA VI assets remain subject to their respective owners' rights; do not redistribute the converted game assets.
