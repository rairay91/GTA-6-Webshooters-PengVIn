"""Settings for every script: config.json in the main folder (or the file named in the environment variable EMOTE_CONFIG)."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_f = os.environ.get('EMOTE_CONFIG') or os.path.join(ROOT, 'config.json')
if not os.path.exists(_f): sys.exit('No config.json: copy config.example.json to config.json and fill in your folders (README, step 2).')
C = json.load(open(_f, encoding='utf-8'))
WORK = os.path.abspath(os.path.join(os.path.dirname(_f), C.get('work', 'work')))
SRC = os.path.join(WORK, 'fortnite')         # what the exporter wrote: animations, sounds, the web on the wall
DATA = os.path.join(WORK, 'data')            # lists made by the scripts, finished animation files in data/bodies
SIXNG_WORK = os.path.join(WORK, 'sixng')
SKEL = os.path.join(WORK, 'skeleton.glb')    # the player's skeleton, exported from your own game
EXPORTER = os.path.join(ROOT, 'exporter', 'bin', 'Release', 'net10.0', 'FortniteExport.exe')
GAME = C['gta6']; EXE = os.path.join(GAME, 'game_scarlett_master.exe'); SIXNG = C['sixng']; OPENRAGE = C['openrage']
SCRIPTS = os.path.join(C['launcher'], 'scripts')
ANIM = os.path.join(GAME, 'anim.rpf'); ORIG = ANIM + '.orig'; NEWRPF = ANIM + '.new'
STORE = os.path.join(GAME, 'fortnite_mods'); MOD = 'webs'   # every mod keeps its animations in <GTA VI>/fortnite_mods/<mod>
def mods(): return sorted(d for d in os.listdir(STORE) if os.path.isdir(os.path.join(STORE, d))) if os.path.isdir(STORE) else []
def taken(): # entries of anim.rpf that another mod already uses
    r = set()
    for m in mods():
        if m != MOD:
            h = os.path.join(STORE, m)
            for d, _, ff in os.walk(h): r |= {os.path.relpath(os.path.join(d, f), h).replace(os.sep, '/') for f in ff}
    return r
def original(): return ORIG if os.path.exists(ORIG) else ANIM     # anim.rpf.orig = the untouched archive, kept by install
for d in (SRC, DATA, SIXNG_WORK): os.makedirs(d, exist_ok=True)
def data(n): return os.path.join(DATA, n)
def running(): # game archives may only be changed while the game is closed, whatever launcher runs it
    if not os.path.exists(ANIM): return False
    try: os.rename(ANIM, ANIM); return False      # Windows refuses this while a program has the file open
    except OSError: return True
