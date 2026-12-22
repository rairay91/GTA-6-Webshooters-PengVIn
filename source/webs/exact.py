"""zlib streams of exactly n bytes: the new data has to fill the old place to the byte."""
import struct,zlib
def _one(raw,n): # empty deflate blocks as filler
    best=None
    for lv,st in ((9,0),(9,1),(8,0)):
        c=zlib.compressobj(lv,zlib.DEFLATED,15,9,st); z=c.compress(raw)+c.flush()
        if best is None or len(z)<len(best[0]): best=(z,lv,st)
    if len(best[0])==n: return best[0]
    c=zlib.compressobj(best[1],zlib.DEFLATED,15,9,best[2]); z=c.compress(raw)+c.flush(zlib.Z_SYNC_FLUSH); tail=b'\x01\0\0\xff\xff'+struct.pack('>I',zlib.adler32(raw)); k=n-len(z)-len(tail)
    if k<0: return None if len(best[0])>n else 'short'
    # k = 5a (empty stored block) + 6b (empty fixed block, then stored header)
    for b in range(5):
        if k>=6*b and (k-6*b)%5==0: z+=b'\x02\0\0\0\xff\xff'*b+b'\0\0\0\xff\xff'*((k-6*b)//5)+tail; assert zlib.decompress(z)==raw and len(z)==n; return z
    return 'short'
def _two(raw,n): # more settings
    c=[]
    for st in (0,1,4,2):
        for lv in (9,8,7,6,5,4):
            for mem in (9,8,7,6): o=zlib.compressobj(lv,zlib.DEFLATED,15,mem,st); z=o.compress(raw)+o.flush(zlib.Z_SYNC_FLUSH); c.append((len(z),z))
    c.sort(key=lambda q:q[0]); tail=b'\x01\0\0\xff\xff'+struct.pack('>I',zlib.adler32(raw))
    for l,z in c:
        k=n-l-len(tail)
        for b in range(5):
            if k>=6*b and (k-6*b)%5==0: w=z+b'\x02\0\0\0\xff\xff'*b+b'\0\0\0\xff\xff'*((k-6*b)//5)+tail; assert zlib.decompress(w)==raw and len(w)==n; return w
def _three(raw,n,it=15): # zopfli packs tighter than zlib, filler in front
    import zopfli.zlib as Z
    z=Z.compress(raw,numiterations=it)[2:-4]; k=n-len(z)-6
    if k<0: return None
    for b in range(5):
        if k>=6*b and (k-6*b)%5==0:
            w=b'\x78\xda'+b'\x02\0\0\0\xff\xff'*b+b'\0\0\0\xff\xff'*((k-6*b)//5)+z+struct.pack('>I',zlib.adler32(raw)); assert zlib.decompress(w)==raw and len(w)==n; return w
def exact(raw,n):
    z=_one(raw,n); z=z if z and z!='short' else _two(raw,n); return z or _three(raw,n)
