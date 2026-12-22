"""Writes animations into one dance dictionary of the game without changing its size (used by clips.py)."""
import math,os,zlib
import numpy as np
from encode import *; import cliptags; from view import pose
HZ=(30,15,10)
def tracks(R,a,hz,n):
    names={joaat(x):x for x in R['skel'][0]}; T=[]
    for (bone,kind),(ty,v) in a['tracks'].items():
        k=(names.get(bone),'rotation' if kind==ROT else 'translation' if kind==TRA else None)
        x=R['tracks'].get(k)
        if x is None and (bone,kind)==(0,MT): x=R['mover']
        if x is not None:
            st=30//hz; x=x[::st]; assert len(x)==n,(len(x),n,hz); x=np.pad(x,((0,0),(0,4-x.shape[1])))
        elif (bone,kind)==(0,MR): x=np.tile([0,0,0,1.],(n,1))
        else: x=np.tile(v[0],(n,1))
        T.append((ty,x))
    return T
def mvix(a):
    k=list(a['tracks']); return (k.index((0,MT)),k.index((0,MR))) if (0,MT) in k else None
def pick(D):
    """clips that share one full animation triple -> (anim ids, clip names); none of the three used by any other clip"""
    best=None
    for c in D['clips']:
        g=tuple(sorted(w[0] for w in c['win'])); same=[x for x in D['clips'] if tuple(sorted(w[0] for w in x['win']))==g]
        if len(set(g))!=3 or any(set(w[0] for w in x['win'])&set(g) for x in D['clips'] if x not in same): continue
        hz={i:round((D['anims'][i]['frames']-1)/D['anims'][i]['duration']) for i in g}
        if sorted(hz.values())!=[10,15,30]: continue
        if best is None or len(same)>len(best[1]): best=(hz,[x['name'] for x in same])
    return best
def build(R,sec,raw,rt,tt):
    D=parse(raw); P=pick(D); b=bytearray(raw)
    if not P or len(P[1])<len(sec): return None,0,0,None
    hz,names=P; free=[];todo=[]
    for i,h in hz.items():
        a=D['anims'][i]; o=a['off']; arr=ptr(raw,o+0x50); z0=None
        for k in range(U16(raw,o+0x58)):
            z=ptr(raw,arr+8*k); sz=U32(raw,z+4)+0x20; free.append([z,z+sz]); b[z:z+sz]=bytes(sz); z0=(z,sz) if z0 is None else z0
        n=(R['n']-1)//(30//h)+1; nb=block_bytes(raw[z0[0]:z0[0]+z0[1]],tracks(R,a,h,n),n,tt,rt,mvix(a)); todo.append((len(nb),o,nb))
        struct.pack_into('<HH',b,o+0x24,n,-(-n//16)*16-1); struct.pack_into('<f',b,o+0x28,(n-1)/h); struct.pack_into('<I',b,o+0x48,len(nb)); struct.pack_into('<H',b,o+0x58,1)
    free.sort(); m=[]
    for z,e in free:
        if m and z-m[-1][1]<16: m[-1][1]=e
        else: m.append([z,e])
    need=sum(t[0] for t in todo); have=sum(e-z for z,e in m)
    for sz,o,nb in sorted(todo,key=lambda t:-t[0]):
        c=[f for f in m if f[1]-f[0]>=sz]
        if not c: return None,need,have,None
        f=min(c,key=lambda f:f[1]-f[0]); at=f[0]; f[0]=(at+sz+15)&~15; assert not any(b[at:at+sz])
        b[at:at+sz]=nb; struct.pack_into('<Q',b,ptr(raw,o+0x50),0x50000000|at)
    use=dict(zip(names,sec)); main='loop' if 'loop' in sec else 'once' if 'once' in sec else next(iter(sec))
    for h,co in walk(raw,ptr(raw,0x48),U16(raw,0x50)):
        nm=st(raw,co+0x28)
        if nm not in names: continue
        s,e=sec[use.get(nm,main)]; struct.pack_into('<f',b,co+0x78,e-s); H=ptr(raw,co+0x68)
        for p in range(U16(raw,co+0x70)):
            struct.pack_into('<f',b,H+0x18*p+0x10,e-s); w=ptr(raw,H+0x18*p)
            for i in range(U16(raw,H+0x18*p+8)):
                struct.pack_into('<3f',b,w+0x38*i+0x28,s,e,1.0)
                struct.pack_into('<3Q',b,w+0x38*i+0x10,0,0,0)   # vanilla time curve (remap) off
    for h,co in walk(raw,ptr(raw,0x48),U16(raw,0x50)):
        if st(raw,co+0x28) in names: cliptags.clean(b,co)          # vanilla 'constraint' tags pin the hands / arms to the old pose
    return bytes(b),need,have,{v:k.replace('pack:/','').replace('.clip','') for k,v in use.items()}
def sampleclip(D,name,skel,ts):
    nm={joaat(n):n for n in skel[0]}; tr={}; c=next(x for x in D['clips'] if x['name']=='pack:/'+name+'.clip'); mv=None
    for i,s,e,r in c['win']:
        a=D['anims'][i]; hz=(a['frames']-1)/a['duration']; x=np.clip((s+ts*r)*hz,0,a['frames']-1); k=np.minimum(x.astype(int),a['frames']-2); f=(x-k)[:,None]
        for (b,T),(ty,v) in a['tracks'].items():
            if (b,T)==(0,MT): mv=v[k,:3]*(1-f)+v[k+1,:3]*f
            if b in nm and T in (ROT,TRA):
                w=v[:,:4 if T==ROT else 3]; p,q=w[k],w[k+1].copy()
                if T==ROT: q[(p*q).sum(1)<0]*=-1
                y=p*(1-f)+q*f; tr[(nm[b],'rotation' if T==ROT else 'translation')]=y/np.linalg.norm(y,axis=1,keepdims=True) if T==ROT else y
    return tr,mv,c['duration']
MARGIN=0.0
BAD={'0x5dd759362c8130c7','0xc91e81713ddc7ef0'}   # OpenRage's own deflate can't fit a body back into these two
def deflates(b,s): return all(len(zlib.compress(b[65536*i:65536*(i+1)],9))<=c*(1-MARGIN) for i,(o,c,u) in enumerate(s['streams']))
def check(b,R,sec,use):
    D=parse(b); er=[]
    for k,(s,e) in sec.items():
        q=np.arange(round(s*30),round(e*30)+1,5); T,mv,dur=sampleclip(D,use[k],R['skel'],q/30-s); assert abs(dur-(e-s))<1e-3
        if np.abs(mv-R['mover'][q]).max()>.02: raise AssertionError(f'mover {np.abs(mv-R["mover"][q]).max()}')
        for j,f in enumerate(q):
            p=pose(R['skel'],T,j); o=pose(R['skel'],R['tracks'],f); er+=[np.linalg.norm(p[x]-o[x])*100 for x in ('SKEL_Pelvis','SKEL_Head','SKEL_L_Hand','SKEL_R_Hand','SKEL_L_Foot','SKEL_R_Foot')]
    return float(np.mean(er)),float(np.max(er))
