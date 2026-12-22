"""Clip tags of a GTA VI clip dictionary. Container clip+0x40: +0x10 clip ptr, +0x18 n,n, +0x20 offset (from that field; 1 = none) -> entries of 0x50:
+0x10 n,n +0x18 offset = attributes, +0x20 n,n +0x28 offset = 2nd list, +0x30 container ptr, +0x38 2|index<<16, +0x3c id, +0x40 type (joaat), +0x48 start, +0x4c end."""
import struct
from zcd import *
CONSTRAINT,POSEFIXUP,LOOKIK,GESTURE=[joaat(x) for x in ('constraint','posefixup','LookIK','gesturecontrol')]
KEEP={LOOKIK,GESTURE,0x1f30dca7,0x0e2623a6}        # whole-clip tags that do not hold the body in the old pose
def entries(b,co):
    q=ptr(b,co+0x40)
    if q is None: return None,[]
    n,m=struct.unpack_from('<2I',b,q+0x18); assert n==m; r=[]
    if n:
        e=(q+0x20+U32(b,q+0x20))&0xffffffff
        for k in range(n):
            at=e+0x50*k; assert ptr(b,at+0x30)==q and U32(b,at+0x38)==2|k<<16,(hex(at),k); r.append(at)
    return q,r
def attrs(b,at):
    r=[]
    for f in (0x10,0x20):
        n=U32(b,at+f); o=U32(b,at+f+8)
        if n: p=(at+f+8+o)&0xffffffff; r+=[struct.unpack_from('<3I',b,p+12*k) for k in range(n)]
    return r
def clean(b,co):
    """b = bytearray; drop every tag but KEEP (moved to the front, stretched over the whole clip). -> (kept, dropped)"""
    q,E=entries(b,co)
    if q is None: return 0,0
    seen=set(); new=[]
    for at in E:
        t=U32(b,at+0x40)
        if t in KEEP and t not in seen: seen.add(t); new.append((at,bytes(b[at:at+0x50])))
    for k,(at,d) in enumerate(new):
        to=E[k]; d=bytearray(d)
        for f in (0x10,0x20):
            if U32(d,f): struct.pack_into('<I',d,f+8,(U32(d,f+8)+at-to)&0xffffffff)
        struct.pack_into('<I',d,0x38,2|k<<16)
        if F(d,0x4c)>0 or U32(d,0x40)!=0x1f30dca7: struct.pack_into('<2f',d,0x48,0.,1.)
        b[to:to+0x50]=d
    struct.pack_into('<3I',b,q+0x18,len(new),len(new),U32(b,q+0x20) if new else 1)
    return len(new),len(E)-len(new)
