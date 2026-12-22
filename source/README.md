# Spider-Man web shooters for GTA VI

Swing through GTA VI (the Xbox Series version, run on PC) with the web shooters from Fortnite: its animations, its sounds and its way of swinging.

## Controls

| | Controller | Keyboard |
|---|---|---|
| Put them on / off | D-pad right + LB | F8 |
| Shoot a web | hold RT | hold left mouse |
| Steer | left stick | WASD |
| Swing camera on / off | | F9 |

- **Swing:** aim at anything solid up to 35-50 m away and hold. Let go to fly off.
- **Hang:** keep holding after the swing.
- **Gain height:** tap. The web pulls you up a few metres, and the next one is ready 1.5 seconds later.
- **Cars:** hit one and it drags you along behind it.

## What you need

- GTA VI 1.0.2.1 running on PC. Any launcher that VISE works with is fine: [VODKA](https://github.com/skuza-oss/vodka), larp, victory, aura and about 40 others
- [VISE](https://github.com/letilav0/VISE), the script loader, installed into the folder of your launcher

## Set it up
**Extract the zip in any folder and run the install.cmd (read the included readme.txt if theres any confusion)** 

## Building it yourself
**Requirements:**
- [SixNG](https://github.com/holdmysocks/SixNG) and [OpenRage](https://github.com/ragetools/openrage): they read and patch GTA VI's archives
- [Python 3.11 or newer](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) and the [.NET 10 SDK](https://dotnet.microsoft.com/download)
- `radadec.exe` from [RadA-Decoder](https://github.com/GhostScissors/RadA-Decoder/releases), for the music. Newer Fortnite music is in a format that only this tool opens
- Recommended: [FModel](https://github.com/4sval/FModel) ([fmodel.app](https://fmodel.app)), see below
**1. Get the code and build the exporter**

```powershell
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File exporter\setup.ps1
```

`setup.ps1` downloads [CUE4Parse](https://github.com/FabianFG/CUE4Parse), the library FModel is built on, and compiles the exporter.

**2. Tell it where everything is**

Copy `config.example.json` to `config.json` and fill in your folders. Write every `\` twice.

| Setting | What goes in |
|---|---|
| `fortnite` | **The link to your Fortnite install**: the folder `...\Fortnite\FortniteGame\Content\Paks`. Not sure where it is? Epic Games Launcher > Library > the three dots on Fortnite > Manage > the folder icon next to Installation, then go into `FortniteGame\Content\Paks` |
| `unreal_version` | Unreal version of the current Fortnite. `GAME_UE6_0` at the moment |
| `aes_url`, `mappings_url` | Where the keys and mappings come from (next section) |
| `use_fmodel` | `yes`: use FModel's keys, mappings and decoders when the links don't answer |
| `streamed_files` | `no` is right here |
| `gta6` | The folder with `game_scarlett_master.exe` and `anim.rpf` |
| `launcher` | The folder of your launcher, where you installed VISE (the one with `vise_core.dll` in it) |
| `sixng`, `openrage` | The path of `sixng.exe` and `openrage-cli.exe` |
| `work` | Where converted files go |

**3. Put `radadec.exe` into `work\tools`** (make the folder if it isn't there). If you have FModel and can play Fortnite sounds in it, you can skip this: its copy is found by itself.

**4. Convert and install**

```powershell
python mod.py setup
python mod.py convert
python mod.py install
```

`setup` reads your copy of GTA VI and takes 5 to 10 minutes, only once. Close the game before `install`.

## Keys and mappings

Fortnite's files are encrypted, and their layout changes with every update. To open them you need two things:

- **AES keys**, which unlock the files: <https://uedb.dev/svc/api/v1/fortnite/aes>
- **Mappings** (`.usmap`), which describe the layout: <https://uedb.dev/svc/api/v1/fortnite/mappings>

These are the same addresses FModel gets them from. The exporter downloads both by itself every time it starts, so there is nothing to copy by hand and it works **without FModel**. If an address ever changes, put the new one into `config.json`; the answer has to look like this:

```text
keys:      { "mainKey": "0x...", "dynamicKeys": [ { "guid": "...", "key": "0x..." } ] }
mappings:  { "mappings": { "ZStandard": "https://.../name.usmap" } }
```

**FModel is still recommended**, to look at animations and sounds before you change something. It is also the fallback: if the links are down, the exporter uses the keys and mappings FModel saved last time.

## Undo

```powershell
python mod.py uninstall
```

`install` keeps your untouched archive as `anim.rpf.orig` (another 4.4 GB) and the original web models in `web_shooters.undo`. Don't delete either file. Run `uninstall` before you update the game.

## Make it your own

The numbers are at the top of [script/web_swing.template.luau](script/web_swing.template.luau). `F` holds Fortnite's own values (reel speed, range, jump), `TUNE` the ones made for GTA VI:

| In `TUNE` | What it does |
|---|---|
| `wait` | Seconds between two webs |
| `lift` | How fast a tap throws you up (m/s) |
| `swing`, `swingTop` | How hard you can push a swing, and up to what speed |
| `calm` | How quickly a held swing comes to rest |
| `clear` | Height of your feet above the road at the bottom of the arc |

`LOUD` is the volume of all sounds. `python mod.py script` puts your change into the running game.

## How it works

| Folder | What it does |
|---|---|
| `exporter` | C#. Takes the files of [fortnite_files.txt](fortnite_files.txt) out of Fortnite |
| `converter` | Python. Moves the animations onto GTA VI's skeleton, encodes them the way the game does, and writes them into some of the game's own dance clips |
| `webs` | Python. Makes the web strands and writes them into six small models that the game never places in its world |
| `script` | The Luau script for VISE: rope physics, collision, camera, animations |
| `tests` | Flies through a fake city with the finished script, no GTA needed |

While you swing, the player hangs on an invisible object that the script moves. The web is a rope of a certain length: gravity and steering move you along its arc, and it gets shorter until you clear the road. The script feels for walls and ground with rays.

GTA VI has no free slots for new animations that a script could use, so these **replace dances of the people in the game**.

It works together with the Fortnite emote wheel. Both keep their animations in the folder `fortnite_mods` next to the game, so you can install and uninstall them in any order.

## Good to know

- After loading a save, the webs need about 20 seconds until they are ready.
- `webs/hosts.json` holds places in `levels.rpf` for GTA VI 1.0.2.1. With another version of the game, the web models are refused and the script draws simple lines instead.
- **After a Fortnite update** the exporter may stop working until the keys and mappings are out, usually within hours. If it still fails, get a newer CUE4Parse: `exporter\setup.ps1 -Commit master`

| Problem | Try this |
|---|---|
| `no Fortnite files in ...` | The path in `fortnite` has to end in `Content\Paks`, with every `\` written twice |
| `nothing could be opened` | The keys are older than your Fortnite. Wait for the new ones, or update Fortnite |
| `conversion from RADA failed` | `radadec.exe` is missing in `work\tools` |
| Shooting only clicks | Nothing solid in range, the next web isn't ready yet, or the webs are still loading |
| Nothing happens at all | Look for lines with `webswing` in `vise.log` in your launcher's folder |

Set the environment variable `EMOTE_DEBUG` to `1` to see the exporter's full error messages.

## Licence and credits

The code is under the [GNU GPL v3](LICENSE). `converter/zcd.py` is a Python port of the animation reader in [SixNG](https://github.com/holdmysocks/SixNG) (GPL-3.0).

Thanks to the people behind CUE4Parse, FModel, SixNG, OpenRage, VISE, VODKA, RadA-Decoder, [vgmstream](https://github.com/vgmstream/vgmstream) and [zopfli](https://github.com/google/zopfli).

Not affiliated with Epic Games, Rockstar Games or Marvel. Fortnite belongs to Epic Games, Grand Theft Auto VI to Rockstar Games and Spider-Man to Marvel. Please don't share converted animations, sounds, models or game files.
