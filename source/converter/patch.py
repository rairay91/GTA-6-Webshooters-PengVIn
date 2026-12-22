"""data/patchlist.json -> anim.rpf:   patch.py [--check]  = does everything fit?   --install   --uninstall
anim.rpf is always made new out of the untouched archive (kept as anim.rpf.orig) and the animations of every mod in <GTA VI>/fortnite_mods. So the emote
wheel and the web shooters can be put in and taken out in any order. Every table of the archive stays byte-identical."""
import json,os,shutil,subprocess,sys,zlib,config
def rpf(*c):
    r=subprocess.run([config.OPENRAGE,'rpf9',*c,'--exe',config.EXE],capture_output=True,text=True,encoding='utf-8',errors='replace'); return r.returncode,[l for l in (r.stdout+r.stderr).splitlines() if ' INFO ' not in l]
def mine(): return json.load(open(config.data('patchlist.json')))
def check():
    P=mine(); ids=list(P); bad=[]
    def fits(l):
        c,t=rpf('fits',config.original(),*[x for k in l for x in ('--entry',P[k]['entry'],'--with',config.data(P[k]['body']))])
        if c==0: return
        if len(l)==1: bad.append(l[0]); print('DOES NOT FIT',l[0],[x[:160] for x in t][-3:]); return
        h=len(l)//2; fits(l[:h]); fits(l[h:])
    for i in range(0,len(ids),40): fits(ids[i:i+40])
    print('checked',len(ids),'does not fit:',bad); return not bad
def rebuild():
    mods=config.mods(); tree=os.path.join(config.WORK,'_tree'); shutil.rmtree(tree,ignore_errors=True)
    if not mods:
        if os.path.exists(config.ORIG): os.replace(config.ORIG,config.ANIM)
        if os.path.isdir(config.STORE): os.rmdir(config.STORE)
        print('The original anim.rpf is back.'); return
    for m in mods: shutil.copytree(os.path.join(config.STORE,m),tree,dirs_exist_ok=True)
    org,new=config.original(),config.NEWRPF
    if os.path.exists(new): os.remove(new)
    c,t=rpf('patch',org,'--from',tree,'--out',new,'--quiet')
    if c: sys.exit('Patching failed, nothing was changed: '+' '.join(t[-3:])[:400])
    c,t=rpf('verify-patch',org,new)
    if c: sys.exit('The patched copy is not right, nothing was changed: '+' '.join(t[-1:])[:400])
    if config.MOD in mods:                                  # read every one of ours back out of it
        S={s['name']:s for s in json.load(open(config.data('slots.json')))}
        with open(new,'rb') as f:
            for v in mine().values():
                r=b''
                for o,n,u in S[v['dict']]['streams']: f.seek(o); r+=zlib.decompressobj().decompress(f.read(n))
                assert r==open(config.data(v['body']),'rb').read(),v['entry']
    if not os.path.exists(config.ORIG): os.rename(config.ANIM,config.ORIG)      # the untouched archive is kept
    os.replace(new,config.ANIM); shutil.rmtree(tree,ignore_errors=True); print('anim.rpf now has:',', '.join(mods),'- the untouched archive is anim.rpf.orig')
if __name__=='__main__':
    home=os.path.join(config.STORE,config.MOD)
    if '--install' in sys.argv or '--uninstall' in sys.argv:
        if config.running(): sys.exit('Close GTA VI first.')
        if '--install' in sys.argv and not check(): sys.exit(1)
        shutil.rmtree(home,ignore_errors=True)
        if '--install' in sys.argv:
            for v in mine().values(): p=os.path.join(home,*v['entry'].split('/')); os.makedirs(os.path.dirname(p),exist_ok=True); shutil.copy(config.data(v['body']),p)
        rebuild()
    else: sys.exit(not check())
