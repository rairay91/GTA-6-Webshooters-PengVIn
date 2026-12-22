"""A mesh into the place of one of the game's models: same size, same parts (OpenRage writes the geometry)."""
import base64,json,os,struct,subprocess,zlib,numpy as np,config
TMP=os.path.join(config.WORK,'models'); os.makedirs(TMP,exist_ok=True)
CT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}; N={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def run(*a): r=subprocess.run([config.OPENRAGE,*a],capture_output=True,text=True,encoding='utf-8',errors='replace'); return r.returncode,r.stdout+r.stderr
def load(p):
    g=json.load(open(p)); B=[]
    for b in g['buffers']:
        u=b['uri']; B.append(base64.b64decode(u.split(',',1)[1]) if u.startswith('data:') else open(os.path.join(os.path.dirname(p),u),'rb').read())
    def acc(i):
        a=g['accessors'][i]; v=g['bufferViews'][a['bufferView']]; d=np.dtype(CT[a['componentType']]); n=N[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',0) or d.itemsize*n
        raw=np.frombuffer(B[v['buffer']],'u1')
        idx=o+np.arange(a['count'])[:,None]*st+np.arange(d.itemsize*n)[None]
        r=raw[idx].copy().view(d).reshape(a['count'],n)
        if a.get('normalized'): r=r.astype('f4')/np.iinfo(d).max
        return r
    return g,acc
def ptr(b,o): p=struct.unpack_from('<Q',b,o)[0]; return (p&0xfffffff) if (p>>28)==5 else None
def root(b,rt): return ptr(b,0x18) if rt=='ft' else 0
def words(b,rt):
    r=root(b,rt); t=ptr(b,r+0xb0); ver=b[r+0xb8]; n=struct.unpack_from('<H',b,t+8)[0]; a=ptr(b,t); return ver,a,n//4
def ratios(gl):
    g,acc=load(gl); R=[]
    for m in g['meshes']:
        p=m['primitives'][0]; P=acc(p['attributes']['POSITION']).astype(float); U=acc(p['attributes']['TEXCOORD_0']).astype(float); I=acc(p['indices']).astype(int).reshape(-1,3)
        w=np.linalg.norm(np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]),axis=1).sum(); a,b=U[I[:,1]]-U[I[:,0]],U[I[:,2]]-U[I[:,0]]; t=abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]).sum(); R.append(w/t)
    return R
def restore(raw,streams,path): # raw body as zlib blocks on 16 byte boundaries (input for OpenRage only, sizes free)
    out=b'';o=0
    for off,c,u in streams:
        while len(out)%16: out+=b'\0'
        out+=zlib.compress(bytes(raw[o:o+u]),9); o+=u
    return out
def prep(name,rt,streams): # donor whose row 0 words stand at 4^0 x ratio
    p=f'{TMP}/{name}.stored'; raw=bytearray(inflate(p)); assert len(raw)==sum(s[2] for s in streams)
    ver,a,n=words(raw,rt); R=ratios(f'{TMP}/{name}.gltf'); assert n==len(R),(n,len(R)); old=[struct.unpack_from('<4f',raw,a+16*i) for i in range(n)]
    for i,r in enumerate(R): struct.pack_into('<f',raw,a+16*i,r)
    s=restore(raw,streams,p)
    return ver,[(round(w[0]/r,3)) for w,r in zip(old,R)],old[0],s,bytes(raw)
def wind(P,N,I): # share of triangles whose winding agrees with the normals
    g=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]); return ((g*N[I].sum(1)).sum(1)>0).mean()
def tangents(P,N,U,I):
    e1,e2=P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]; d1,d2=U[I[:,1]]-U[I[:,0]],U[I[:,2]]-U[I[:,0]]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-12,1,1/np.where(abs(r)<1e-12,1,r))[:,None]
    T=(e1*d2[:,1:]-e2*d1[:,1:])*r; t=np.zeros_like(P)
    for k in range(3): np.add.at(t,I[:,k],T)
    t-=N*(t*N).sum(1,keepdims=True); l=np.linalg.norm(t,axis=1,keepdims=True); alt=np.cross(N,np.where(abs(N[:,2:])<.9,[[0,0,1.]],[[1.,0,0]])); t=np.where(l>1e-9,t/np.maximum(l,1e-12),alt/np.linalg.norm(alt,axis=1,keepdims=True)); return np.concatenate([t,np.ones((len(t),1))],1).astype('f4')
def mkgltf(don,make,out):
    g,acc=load(f'{TMP}/{don}.gltf'); blob=b''; BV=[];AC=[]; st=[]
    def add(a,ty,ct,target=None):
        nonlocal blob
        while len(blob)%4: blob+=b'\0'
        BV.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes)); blob+=a.tobytes(); d=dict(bufferView=len(BV)-1,componentType=ct,count=len(a),type=ty)
        if ty=='VEC3': d.update(min=[float(x) for x in a.min(0)],max=[float(x) for x in a.max(0)])
        AC.append(d); return len(AC)-1
    nm=[]
    for x in g['meshes']:
        p=x['primitives'][0]; a=p['attributes']; nv=g['accessors'][a['POSITION']]['count']; lod=int(p['extras']['rage']['lod'][-1])
        S=make(nv,lod)
        if S is None: return None
        P,N,U,I=S; st.append((nv,len(P),len(I))); n=len(P); T=tangents(P,N,U,I); b={}
        for k in a:
            o=g['accessors'][a[k]]; v=acc(a[k])
            if k=='POSITION': w,c=P.astype('f4'),5126
            elif k=='NORMAL': w,c=N.astype('f4'),5126
            elif k=='TANGENT': w,c=T,5126
            elif k.startswith('TEXCOORD'): w,c=U.astype('f4'),5126
            elif k.startswith('COLOR'): w,c=np.ones((n,v.shape[1]),'f4'),5126
            elif k.startswith('JOINTS'): w,c=np.tile(v[:1],(n,1)).astype('<u2'),5123
            elif k.startswith('WEIGHTS'): w,c=np.tile(v[:1],(n,1)).astype('f4'),5126
            else: raise Exception(k)
            b[k]=add(w,o['type'],c)
        p['attributes']=b; p['indices']=add(I.astype('<u4').reshape(-1,1),'SCALAR',5125)
    for s in g.get('skins',[]): s['inverseBindMatrices']=add(acc(s['inverseBindMatrices']).astype('f4'),'MAT4',5126)
    g['accessors']=AC; g['bufferViews']=BV; g['buffers']=[dict(byteLength=len(blob),uri=os.path.basename(out)+'.bin')]; open(out+'.bin','wb').write(blob); json.dump(g,open(out,'w')); return st
def inflate(p): # stored body -> raw bytes
    d=open(p,'rb').read(); out=b'';o=0
    while o<len(d):
        if d[o]==0x78:
            z=zlib.decompressobj()
            try: x=z.decompress(d[o:])
            except zlib.error: o+=1; continue
            out+=x; o=len(d)-len(z.unused_data)
        else: o+=1
    return out
def fit(m,don,e,make):
    b=f'{TMP}/{don}'
    if not os.path.exists(b+'.gltf'): # e['raw'] = the model's original data, also when the webs are in the game already
        open(b+'.stored','wb').write(restore(e['raw'],e['streams'],None)); run('rpf','scan-export',b+'.stored','0',b+'.gltf','--every-lod')
    if not os.path.exists(b+'.gltf'): return 'no export'
    out=f'{TMP}/{m}__{don}'; st=mkgltf(don,make,out+'.gltf')
    if not st: return 'lod'
    if os.path.exists(out+'.dr'): os.remove(out+'.dr')
    pr=prep(don,e['t'],e['streams']); open(b+'.prep','wb').write(pr[3])
    rc,log=run('model','replace',b+'.prep',out+'.gltf','--out',out+'.dr')
    if not os.path.exists(out+'.dr'): return 'replace: '+log.strip().splitlines()[-1][:160]
    raw=bytearray(inflate(out+'.dr')); sz=[s[2] for s in e['streams']]
    if len(raw)!=sum(sz): return f'size {len(raw)} of {sum(sz)}'
    return raw,st,sz
