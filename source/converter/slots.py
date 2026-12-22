"""The places for the dances: every dance dictionary of anim/ingame/ambient/scenarios/clip_stand with its clips and tracks -> data/slots.json"""
import json,collections,os,config
from zcd import *; from retarget import pairs
def body(e,f):
    r=b''
    for o,c,u in e['streams']: f.seek(o); r+=zlib.decompress(f.read(c))
    return r
def survey():
    E={e['id']:e for e in json.load(open(os.path.join(config.SIXNG_WORK,'index','anim.json'),encoding='utf-8'))['entries']}
    CS={(e.get('name32') or '').lower():e for e in json.load(open(config.data('clip_stand.json'),encoding='utf-8'))}
    need={joaat(d) for s,d in pairs()}|{joaat('SKEL_ROOT')}
    out=[];why=collections.Counter()
    with open(config.original(),'rb') as f:
        for c in json.load(open(os.path.join(config.SIXNG_WORK,'index','anim.clipdicts.json'),encoding='utf-8')):
            n=c['name']
            if not (n.startswith('ambient@scenarios@stand') and '@dance@' in n and '@lod' not in n): continue
            h='0x%08x'%joaat(n)
            if h not in CS: why['not in clip_stand']+=1; continue
            try: b=body(E[c['id']],f); D=parse(b)
            except Exception as x: why['err '+type(x).__name__+str(x)[:40]]+=1; continue
            A=D['anims']; cl=[]
            for k in D['clips']:
                g=[w[0] for w in k['win']]; tr=set()
                for i in g:
                    if i is not None: tr|={x[0] for x in A[i]['tracks'] if x[1]==ROT}
                cl.append(dict(name=k['name'],dur=k['duration'],anims=g,missing=len(need-tr)))
            out.append(dict(name=n,id=c['id'],hash=CS[h]['hash'],size=len(b),streams=E[c['id']]['streams'],clips=cl,anims=[(a['name'],a['frames'],a['duration'],a['bytes'],len(a['tracks'])) for a in A],animbytes=sum(a['bytes'] for a in A)))
    json.dump(out,open(config.data('slots.json'),'w')); print(len(out),why)
if __name__=='__main__': survey()
