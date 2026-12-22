"""Once per game version: reads what the converter needs out of YOUR copy of the game (nothing of it is in this repository).
1. SixNG index of anim.rpf and packs.rpf   2. names of the clip dictionaries   3. the player's skeleton   4. the list of dance dictionaries to write into"""
import subprocess,os,config,slots
def sixng(*a,ok=lambda:True):
    if ok(): print('SixNG',' '.join(a[:3]),'...',flush=True); r=subprocess.run([config.SIXNG,*a,'--game',config.GAME,'--work',config.SIXNG_WORK,'--quiet'],stdout=subprocess.DEVNULL); assert r.returncode==0,'SixNG stopped with an error'
X=lambda n:os.path.join(config.SIXNG_WORK,'index',n)
sixng('index','anim','packs',ok=lambda:not(os.path.exists(X('anim.json')) and os.path.exists(X('packs.json'))))
sixng('clips','--limit','1',ok=lambda:not os.path.exists(X('anim.clipdicts.json')))
sixng('outfit','player_story000_00','-o',config.SKEL,ok=lambda:not os.path.exists(config.SKEL))
f=config.data('clip_stand.json')
if not os.path.exists(f):
    print('OpenRage list ...',flush=True); r=subprocess.run([config.OPENRAGE,'rpf9','list',config.original(),'anim/ingame/ambient/scenarios/clip_stand','--json','--exe',config.EXE],capture_output=True,text=True,encoding='utf-8'); t=r.stdout; assert '[' in t,r.stderr[-400:]
    open(f,'w',encoding='utf-8').write(t[t.index('['):])
if not os.path.exists(config.data('slots.json')): slots.survey()
print('Ready.')
