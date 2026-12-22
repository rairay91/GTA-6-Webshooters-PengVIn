"""Reader for GTA VI clip dictionaries (inflated system page), a Python port of anim.rs from SixNG (GPL-3.0)."""
import struct,zlib,numpy as np
from glb import joaat
U16=lambda b,o:struct.unpack_from('<H',b,o)[0]; U32=lambda b,o:struct.unpack_from('<I',b,o)[0]
F=lambda b,o:struct.unpack_from('<f',b,o)[0]; Q64=lambda b,o:struct.unpack_from('<Q',b,o)[0]
def inflate(p):
    d=open(p,'rb').read(); r=b''; o=0      # one zlib stream per 64 KiB block, each on a 16-byte boundary
    if d[:1]!=b'\x78': return d
    while o<len(d) and d[o]==0x78:
        z=zlib.decompressobj(); r+=z.decompress(d[o:]); o=len(d)-len(z.unused_data)
        while o<len(d) and d[o]!=0x78: o+=1
    return r
def ptr(b,o):
    v=Q64(b,o); return (v&0xfffffff) if v>>28==5 and (v&0xfffffff)<len(b) else None
def st(b,o):
    t=b[o+15]
    if t&0x80: return b[o:o+(t&0x7f)].decode('latin1')
    p=ptr(b,o); return None if p is None else b[p:b.index(b'\0',p)].decode('latin1')
def bits(b,bit,n):
    if not n: return 0
    by=bit>>3; return (int.from_bytes(b[by:by+8],'little')>>(bit&7))&((1<<n)-1)
def walk(b,bk,n):
    r=[]
    for i in range(n):
        p=ptr(b,bk+8*i)
        while p is not None:
            v=ptr(b,p+8)
            if v is not None: r.append((U32(b,p),v))
            p=ptr(b,p+16)
    return r
def i32(x): x&=0xFFFFFFFF; return x-(1<<32) if x>>31 else x
def class10(nf,raw):
    dw=U32(raw,0); b4,b5,b6=raw[4],raw[5],raw[6]; q,off=F(raw,8),F(raw,12)
    npref=dw-4-8*b6; pref=raw[16:16+4*npref]; lb=16+4*npref
    lanes=[b''.join(raw[lb+4*(8*s+l):lb+4*(8*s+l)+4] for s in range(b6)) for l in range(8)]
    ns=-(-nf//64); anch=[bits(pref,ns*b4+i*b5,b5) for i in range(ns)]
    P=int.from_bytes(pref,'little'); top=P.bit_length(); ng=-(-(nf-1)//8); runs=[]; p=ns*(b4+b5)
    while p<top:
        z=0
        while p<top and not (P>>p)&1: z+=1;p+=1
        if p<top: p+=1; runs.append(z)
    assert len(runs)==ng,(len(runs),ng)
    d=[];bp=0
    for w in runs:
        for l in lanes:
            u=bits(l,bp,w); d.append((u>>1)^-(u&1))
        bp+=w
    v=[0]*nf
    for sb in range(ns):
        t0=64*sb; pos=i32(anch[sb]); vel=0; v[t0]=pos
        for t in range(t0+1,min(nf,t0+64)):
            vel=i32(vel+(d[t-1] if t-1<len(d) else 0)); pos=i32(pos+vel); v[t]=pos
    return off+np.array(v,dtype=np.float64)*q
def block(b,o,nt):
    size,do,ie,nf,stride,bpf=U32(b,o+4),U32(b,o+0xc),U32(b,o+0x10),U16(b,o+0x16),U16(b,o+0x18),U16(b,o+0x1c)
    assert b[o+0x1e]==11; blk=b[o:o+0x20+size]; ca=0x20+do+nf*stride
    cnt=struct.unpack_from('<11H',blk,ca); ip=ca+22; idx=[]
    for c in cnt: idx.append(struct.unpack_from(f'<{c}H',blk,ip) if c else ()); ip+=2*((c+3)&~3)
    assert ip==ie,(ip,ie)
    ns=max(4*nt,max([(m+4)&~3 for i in idx for m in i] or [0])); sl=np.zeros((ns,nf)); pos=0x20
    for s in idx[0]:
        x=np.array(struct.unpack_from('<3f',blk,pos)); pos+=12; sl[s:s+3]=x[:,None]; sl[s+3]=max(0,1-x@x)**.5
    for s in idx[1]: sl[s:s+3]=np.array(struct.unpack_from('<3f',blk,pos))[:,None]; pos+=12
    for s in idx[2]: sl[s]=F(blk,pos); pos+=4
    q4=[]
    for _ in idx[4]: q4.append((U32(blk,pos),F(blk,pos+4),F(blk,pos+8))); pos+=12
    assert sum(x[0] for x in q4)==bpf
    c5=[]
    for _ in idx[5]:
        ib,vb,dw=struct.unpack_from('<3I',blk,pos); q,off=struct.unpack_from('<2f',blk,pos+12); r=blk[pos+20:pos+20+4*dw]
        c5.append((ib,[off+bits(r,i*vb,vb)*q for i in range(32*dw//vb)] if vb else [])); pos+=20+4*dw
    for s in idx[10]:
        dw=U32(blk,pos); sl[s]=class10(nf,blk[pos:pos+4*dw]); pos+=4*dw
    assert pos==0x20+do,(pos,do)
    for f in range(nf):
        fr=int.from_bytes(blk[0x20+do+f*stride:0x20+do+(f+1)*stride],'little'); bp=0
        for k,(n,q,off) in enumerate(q4): sl[idx[4][k],f]=off+((fr>>bp)&((1<<n)-1))*q; bp+=n
        for k,(n,l) in enumerate(c5):
            u=(fr>>bp)&((1<<n)-1); bp+=n
            if u<len(l): sl[idx[5][k],f]=l[u]
    for s in idx[7]:
        B,k=s&~3,s&3; a=sl[B:B+3].copy(); r=np.sqrt(np.maximum(0,1-(a*a).sum(0))); a=list(a); a.insert(k,r); a=np.array(a); sl[B:B+4]=a/np.sqrt((a*a).sum(0))
    for s in idx[8]:
        B=s&~3; sl[B:B+4]/=np.maximum(1e-9,np.sqrt((sl[B:B+4]**2).sum(0)))
    return nf,sl,cnt
def animation(b,o,h):
    nt=U16(b,o+0x68); tp=ptr(b,o+0x60); bl=ptr(b,o+0x50); tr=[struct.unpack_from('<3I',b,tp+12*t) for t in range(nt)]
    parts=[];cn=[];sz=0
    for k in range(U16(b,o+0x58)):
        bo=ptr(b,bl+8*k); nf,sl,c=block(b,bo,nt); cn.append(c); sz+=U32(b,bo+4)+0x20; parts.append(sl[:4*nt,(1 if k else 0):])
    d=np.concatenate(parts,1)
    return dict(hash=h,off=o,name=st(b,o+0x30),frames=U16(b,o+0x24),duration=F(b,o+0x28),counts=cn,bytes=sz,tracks={(t[0],t[1]):(t[2],d[4*i:4*i+4].T) for i,t in enumerate(tr)})
def parse(b):
    an=[];at={}
    arr=ptr(b,0x70)
    for i in range(U16(b,0x78)):
        ad=ptr(b,arr+16*i)
        for h,ao in walk(b,ptr(b,ad+0x48),U16(b,ad+0x50)): at[ao]=len(an); an.append(animation(b,ao,h))
    cl=[]
    for h,co in walk(b,ptr(b,0x48),U16(b,0x50)):
        c=dict(hash=h,name=st(b,co+0x28),duration=F(b,co+0x78),win=[]); H=ptr(b,co+0x68)
        for s in range(U16(b,co+0x70)):
            a=ptr(b,H+0x18*s)
            for i in range(U16(b,H+0x18*s+8)):
                e=a+0x38*i; c['win'].append((at.get(ptr(b,e)),F(b,e+0x28),F(b,e+0x2c),F(b,e+0x30)))
        cl.append(c)
    return dict(name=st(b,0x38),anims=an,clips=cl)
ROT,TRA,MR,MT=[joaat(x) for x in ('boneRotation','boneTranslation','moverAbsoluteRotation','moverAbsoluteTranslation')]
