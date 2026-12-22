"""GTA VI animation encoder: one keyframe block, only with the channel classes the game itself uses for such clips (0,1,2,4,7,8)."""
import math
from zcd import *; from movertail import movertail
def quant(v,tol):
    lo,hi=float(v.min()),float(v.max())
    if hi-lo<=2*tol: return None
    n=max(1,math.ceil(math.log2((hi-lo)/(2*tol)+1))); q=(hi-lo)/((1<<n)-1); return n,q,lo,np.round((v-lo)/q).astype(np.int64)
def block_bytes(orig,tracks,nf,tr_tol,rot_tol,mv=None):
    """orig = the slot's old block (magic, flags, tail); tracks = [(type, array[nf,4])] in track order."""
    nt=len(tracks); C={k:[] for k in range(11)}
    def comp(slot,v,tol):
        r=quant(v,tol)
        if r is None: C[2].append((slot,float((v.min()+v.max())/2)))
        else: C[4].append((slot,)+r)
    for i,(ty,v) in enumerate(tracks):
        s=4*i; v=np.asarray(v,float)
        if ty==0:
            v=v[:,:4]/np.linalg.norm(v[:,:4],axis=1,keepdims=True); v=v.copy()
            for f in range(1,nf):
                if v[f]@v[f-1]<0: v[f]*=-1
            if np.abs(v-v[0]).max()<=rot_tol:
                q=v[0]*(1 if v[0,3]>=0 else -1); C[0].append((s,q[:3])); continue
            ok=[c for c in range(4) if (v[:,c]>0).all() or (v[:,c]<0).all()]; k=max(ok,key=lambda c:abs(v[:,c]).min()) if ok else None
            if k is not None and abs(v[:,k]).min()>.15:
                if v[0,k]<0: v=-v
                for j,c in enumerate([c for c in range(4) if c!=k]): comp(s+j,v[:,c],rot_tol)
                C[7].append((s+k,))
            else:
                for c in range(4): comp(s+c,v[:,c],rot_tol)
                C[8].append((s,))
        elif ty==2:
            if np.abs(v[:,:3]-v[0,:3]).max()<=tr_tol: C[1].append((s,v[0,:3]))
            else:
                for c in range(3): comp(s+c,v[:,c],tr_tol)
        elif ty==3:
            for c in range(2): comp(s+c,v[:,c],tr_tol)
        else: comp(s,v[:,0],tr_tol)
    d=b''.join(struct.pack('<3f',*x[1]) for x in C[0])+b''.join(struct.pack('<3f',*x[1]) for x in C[1])+b''.join(struct.pack('<f',x[1]) for x in C[2])+b''.join(struct.pack('<I2f',x[1],x[2],x[3]) for x in C[4])
    bpf=sum(x[1] for x in C[4]); stride=(bpf+31)//32*4; fr=bytearray()
    for f in range(nf):
        a=0;p=0
        for _,n,q,lo,u in C[4]: a|=int(u[f])<<p; p+=n
        fr+=a.to_bytes(stride,'little')
    ix=struct.pack('<11H',*[len(C[k]) for k in range(11)])
    for k in range(11):
        if C[k]: l=[x[0] for x in C[k]]; l+=[4*nt]*(-len(l)%4); ix+=struct.pack(f'<{len(l)}H',*l)
    ie=0x20+len(d)+len(fr)+len(ix)
    h=orig[:4]+struct.pack('<4I',0,0,len(d),ie)+struct.pack('<5H',2,nf,stride,0,bpf)+orig[30:31]+b'\0'; assert len(h)==0x20
    r=h+d+bytes(fr)+ix; n,tail=movertail(r,*mv) if mv else (0,b''); assert bool(n)==(orig[31]>0)
    r=bytearray(r+tail); r[31]=n; struct.pack_into('<I',r,4,len(r)-0x20); return bytes(r)
