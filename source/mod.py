"""Everything in one place:
  python mod.py setup        once: reads the skeleton and the list of dance clips out of your own game
  python mod.py convert      animations, sounds and the web out of Fortnite, converted and checked
  python mod.py install      animations into anim.rpf, webs into levels.rpf (the originals are kept), script into your launcher's scripts folder
  python mod.py script       only the script again, works while the game runs
  python mod.py uninstall    everything back as it was"""
import os, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'converter'); sys.path.insert(0, C); a = sys.argv[1:]
if not a or a[0] not in ('setup', 'convert', 'install', 'script', 'uninstall'): sys.exit(__doc__)
import config
def run(*c, stop=True):
    print('>', *(os.path.relpath(x, H) if x.startswith(H) else x for x in c[:4]), flush=True); e = dict(os.environ, PYTHONPATH=C + os.pathsep + os.environ.get('PYTHONPATH', ''))
    r = subprocess.run(c, env=e).returncode
    if r and stop: sys.exit('That step stopped with an error.')
    return r
def py(s, *x): return run(sys.executable, os.path.join(H, *s.split('/')), *x)
def webs(*x): return run('powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(H, 'webs', 'webs.ps1'), '-Patch', config.data('web.patch'), '-Game', config.GAME, *x)
if a[0] == 'setup': py('converter/prepare.py')
if a[0] == 'convert':
    run(config.EXPORTER, 'take', os.path.join(H, 'fortnite_files.txt'), config.SRC); py('converter/clips.py'); py('converter/verify.py'); py('webs/make.py'); print('Done. Next: python mod.py install')
if a[0] == 'install':
    if config.running(): sys.exit('Close GTA VI first.')
    py('converter/patch.py', '--install')
    if os.path.exists(os.path.join(config.GAME, 'web_shooters.undo')): webs('-Uninstall')
    webs(); py('script/build.py')
if a[0] == 'script': py('script/build.py')
if a[0] == 'uninstall':
    py('converter/patch.py', '--uninstall'); webs('-Uninstall'); p = os.path.join(config.SCRIPTS, 'web_swing.luau')
    if os.path.exists(p): os.remove(p)
    shutil.rmtree(os.path.join(config.SCRIPTS, 'webswing'), ignore_errors=True); print('Web shooters removed.')
