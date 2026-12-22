"""The webs as meshes: wound strand (lengths 2.5 .. 40 m along +Z, fine at the start, coarse further out) and Fortnite's web on the wall as solid threads"""
import numpy as np,struct,os,config
def tube(C,R,sides,flip=False,u0=0.,seed=0): # C (n,3) centre line, R (n) radius -> P N U(0..1 around, metres along) I
    n=len(C); T=np.gradient(C,axis=0); T/=np.maximum(np.linalg.norm(T,axis=1,keepdims=True),1e-9)
    a=np.cross(T[0],[1,0,0]) if abs(T[0][0])<.9 else np.cross(T[0],[0,1,0]); a/=np.linalg.norm(a); X=[a]
    for k in range(1,n): b=X[-1]-T[k]*(X[-1]@T[k]); X.append(b/np.linalg.norm(b))
    X=np.array(X); Y=np.cross(T,X); s=np.arange(sides+1)/sides; c=np.cos(2*np.pi*s); q=np.sin(2*np.pi*s)
    N=(X[:,None]*c[None,:,None]+Y[:,None]*q[None,:,None]); P=C[:,None]+N*np.asarray(R)[:,None,None]; L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))])
    U=np.stack(np.broadcast_arrays(s[None],L[:,None]),-1); i=np.arange(n-1)[:,None]*(sides+1)+np.arange(sides)[None]; i=i.reshape(-1); w=sides+1
    I=np.concatenate([np.stack([i,i+1,i+w+1],1),np.stack([i,i+w+1,i+w],1)]); return P.reshape(-1,3),N.reshape(-1,3),U.reshape(-1,2),I
def join(L):
    P,N,U,I=[],[],[],[]; k=0
    for p,n,u,i in L: P.append(p);N.append(n);U.append(u);I.append(i+k);k+=len(p)
    return np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(I)
def strand(L,verts):
    """threads wound round each other; ring spacing grows with the distance from the start"""
    rng=np.random.default_rng(7); sides=3; TH=[(.0105,.0075,1.,0.),(.0105,.0075,1.,2.1),(.0105,.0075,1.,4.2),(.0175,.0035,-.62,1.),(.0185,.003,.8,3.5)] # wound at radius, thick, turns, phase
    rings=max(6,int(verts/len(TH)/(sides+1)))
    t=np.linspace(0,1,rings); k=1.0 if L<=3 else 2.2 if L<=12 else 3.; z=L*t**k                   # fine near the start
    dz=np.gradient(z); turn=np.cumsum(np.minimum(dz*14,1.05)); turn-=turn[0]                          # about 0.45 m a turn, never more than 60 degrees a ring
    fat=1+.7*np.clip(z/30,0,1); M=[]
    for a,(r,th,w,ph) in enumerate(TH):
        wob=1+.35*np.interp(t,np.linspace(0,1,rings//2+2),rng.uniform(-1,1,rings//2+2)); rr=r*fat*wob; an=turn*w+ph
        C=np.stack([np.cos(an)*rr,np.sin(an)*rr,z],1); th_=th*fat*(1+.25*np.interp(t,np.linspace(0,1,rings//2+2),rng.uniform(-1,1,rings//2+2))); M.append(tube(C,th_,sides))
    return join(M)
def psk(p):
    b=open(p,'rb').read(); o=0; C={}
    while o+32<=len(b): n=b[o:o+20].split(b'\0')[0].decode(); _,s,c=struct.unpack_from('<iii',b,o+20); o+=32; C[n]=(s,c,b[o:o+s*c]); o+=s*c
    return C
def anchor(scale=1.5,sides=4,step=1,keep=99):
    C=psk(os.path.join(config.SRC,'SpiderWebshooter_Anchor.pskx')); P=np.frombuffer(C['PNTS0000'][2],'<f4').reshape(-1,3).astype(float)/100; W=np.array([struct.unpack_from('<I',C['VTXW0000'][2],i*16)[0] for i in range(C['VTXW0000'][1])]); uv=np.array([struct.unpack_from('<ff',C['VTXW0000'][2],i*16+4) for i in range(C['VTXW0000'][1])])
    F=[struct.unpack_from('<HHH',C['FACE0000'][2],i*12) for i in range(C['FACE0000'][1])]; par=list(range(len(W)))
    def f(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for a,b,c in F: par[f(a)]=f(b); par[f(b)]=f(c)
    G={}
    for i in range(len(W)): G.setdefault(f(i),[]).append(i)
    M=[]
    for g in G.values():
        g=np.array(g); v=uv[g,1]; left=g[uv[g,0]<.5]; right=g[uv[g,0]>=.5]
        if len(left)<2 or len(left)!=len(right): continue
        l=left[np.argsort(uv[left,1])]; r=right[np.argsort(uv[right,1])]; c=(P[W[l]]+P[W[r]])/2*scale
        c=c[np.r_[0,1+np.flatnonzero(np.linalg.norm(np.diff(c,axis=0),axis=1)>1e-4)]]
        if step>1 and len(c)>4: c=c[np.unique(np.r_[np.arange(0,len(c),step),len(c)-1])]
        if len(c)<2: continue
        lon=np.ptp(c[:,0])>.3*scale; R=np.full(len(c),.0052 if lon else .0036)*scale/1.5*1.15
        M.append((-np.linalg.norm(np.diff(c,axis=0),axis=1).sum(),len(M),tube(np.stack([c[:,1],c[:,2],-c[:,0]],1),R,sides)))     # +Z = out of the wall, the fan lies on z = 0
    return join([m[2] for m in sorted(M)[:keep]])
