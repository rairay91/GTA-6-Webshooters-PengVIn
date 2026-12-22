"""Run after every pack.py: emulates the game's mover decode (0x507C200 / 0x507C300) on every block of every body; compares with the full decode. Exits 1 on any fault."""
import sys,json,config
from movertail import *; from cliptags import entries,CONSTRAINT; import numpy as np
def dec(blk,fr):
    n=blk[0x1f]; tb=U32(blk,16); do,st_,nf=U32(blk,0xc),U16(blk,0x18),U16(blk,0x16); row=0x20+do+st_*fr; out=[[0,0,0,0.],[0,0,0,1.]]; p=tb
    for which,c in ((0,n>>4),(1,n&15)):
        for _ in range(c):
            k,d,o,b=struct.unpack_from('<BBHH',blk,p); p+=6; a=0x20+4*o; assert d<4 and (k in(7,8) or a+12<=0x20+do),('offset',k,d,o)
            if k==0: v=struct.unpack_from('<3f',blk,a); out[which][:3]=v; out[which][3]=max(0,1-sum(x*x for x in v))**.5
            elif k==1: out[which][:3]=struct.unpack_from('<3f',blk,a)
            elif k==2: out[which][d]=F(blk,a)
            elif k==4:
                w=U32(blk,a); assert w<=32 and (b+w+7)//8<=st_,('bits',w,b); out[which][d]=F(blk,a+8)+F(blk,a+4)*((int.from_bytes(blk[row+b//32*4:row+b//32*4+8],'little')>>(b&31))&((1<<w)-1))
            else: raise AssertionError(('class',k))
    assert p==len(blk); return out
bad=0; N=0; con=0
L=json.load(open(config.data('patchlist.json')))
for i,p in L.items():
    b=open(config.data(p['body']),'rb').read(); A={a['off']:a for a in parse(b)['anims']}; names=set('pack:/'+c+'.clip' for c in p['clips'].values()); mine=set()
    for c in parse(b)['clips']:
        if c['name'] in names: mine|={w[0] for w in c['win']}
    for h,co in walk(b,ptr(b,0x48),U16(b,0x50)):
        if st(b,co+0x28) in names: con+=sum(U32(b,a+0x40)==CONSTRAINT for a in entries(b,co)[1])
    for j,(o,a) in enumerate(A.items()):
        if j not in mine: continue
        mv=mover(b,o)
        if not mv: continue
        z=ptr(b,ptr(b,o+0x50)); blk=b[z:z+0x20+U32(b,z+4)]; T=a['tracks']
        try:
            for fr in range(U16(blk,0x16)):
                t,r=dec(blk,fr); N+=1
                assert max(abs(np.array(t[:3])-T[(0,MT)][1][fr,:3]))<1e-4 and abs(np.array(r)-T[(0,MR)][1][fr]).max()<1e-4,('value',fr,t,T[(0,MT)][1][fr])
        except Exception as e: bad+=1; print(i,repr(e)[:160])
print(N,'frames, dances with faults',bad,'constraint tags left',con); sys.exit(bool(bad or con))
