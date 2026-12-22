"""The web models: five strands (2.5 .. 40 m) and the web on the wall -> data/web.patch (for webs.ps1) + data/webmodels.json (for the script)"""
import hashlib,json,os,struct,sys,zlib,numpy as np; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','converter'))
import config,meshes
from bodies import fit; from exact import exact
H=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'hosts.json'))); RPF=os.path.join(config.GAME,'levels.rpf'); F=open(RPF,'rb'); R=[]
UNDO={}                                                         # the originals, if the webs are in the game already
u=os.path.join(config.GAME,'web_shooters.undo')
if os.path.exists(u):
    with open(u,'rb') as f:
        assert f.read(4)==b'LCP1'
        for _ in range(struct.unpack('<I',f.read(4))[0]): n=f.read(struct.unpack('<H',f.read(2))[0]); o,c=struct.unpack('<QI',f.read(12)); f.read(64); UNDO[o]=f.read(c)
def rd(o,n): F.seek(o); return UNDO.get(o) or F.read(n)
TEX={'c8e8c282':0x1c6ea005fe5e831c,'739e3d0d':0x59932052cc65cbee,'c6f46e79':0x3c0cc23f5bc737ba}; NORMAL=0x984614f3ca6c6fd5; WHITE=(0.73876953125,0.236328125)   # plain white texture of the game
def white(M): P,N,U,I=M; return P,N,np.stack([WHITE[0]+(U[:,0]-.5)*.03,WHITE[1]+((U[:,1]*.5)%1-.5)*.06],1),I
def wall():
    if not os.path.exists(os.path.join(config.SRC,'SpiderWebshooter_Anchor.pskx')): return []
    return sorted([(len(M[0]),-s,M) for s,st,kp in ((4,1,99),(3,1,99),(3,2,99),(3,4,99),(3,9,99),(3,4,16),(3,9,16),(3,9,10),(3,9,6),(3,9,4)) for M in [meshes.anchor(1.5,s,st,kp)]],key=lambda x:-x[0])
FAN=wall()
def maker(k): return (lambda n:next((f[2] for f in FAN if f[0]<=n),None)) if k=='fan' else (lambda n:meshes.strand(float(k[1:]),n))
def add(o,new): old=rd(o,len(new)); assert len(old)==len(new); R.append(('levels.rpf',o,old,new))
def body(k,r):
    make=maker(k); why=''; orig=b''.join(zlib.decompressobj().decompress(rd(o,c)) for o,c,u in r['streams']); assert len(orig)==sum(s[2] for s in r['streams'])
    for q in (.97,.9,.82,.74,.66,.6,.54,.48,.42,.36,.3):
        full=make(int(r['verts'][0]*q))
        if full is None: return None
        def lod(nv,l):
            if l==0: return white(full)
            for s in (1,.9,.8,.7,.6,.5,.4,.3,.2):
                M=make(int(int(nv*.9)*s*min(1,q/.9)))
                if M is not None and len(M[0])<=int(nv*.9): return white(M)
        x=fit('web_'+k.replace('.','_'),r['name'],dict(raw=orig,streams=r['streams'],t=r['type']),lod)
        if isinstance(x,str): why=x; continue                     # too big: the next smaller one
        raw=bytearray(x[0])
        for ph,h in r['textures']: old,new=struct.pack('<Q',int(h,16)),struct.pack('<Q',TEX[ph]); assert raw.count(old) or old==new,ph; raw=bytearray(bytes(raw).replace(old,new))
        i=raw.find(struct.pack('<Q',TEX['c8e8c282'])); raw[i+0x60:i+0x68]=struct.pack('<Q',NORMAL); P=full[0]; lo,hi=P.min(0)-.01,P.max(0)+.01; c=(lo+hi)/2; rad=float(np.linalg.norm(hi-lo)/2)
        if r['type']=='ft': struct.pack_into('<4f',raw,0x80,*c,rad)          # breakable models keep a sphere of their own
        o=0; Z=[]
        for off,n,size in r['streams']: z=exact(bytes(raw[o:o+size]),n); o+=size; Z.append((off,z))
        if all(z for _,z in Z): print(k,'->',r['name'],x[1],flush=True); return Z,lo,hi,c,rad
    print(k,'DOES NOT FIT',why[:150])
W={'strands':[]}; defs={}
for k,r in H['hosts'].items():
    b=body(k,r)
    if not b: continue
    Z,lo,hi,c,rad=b; [add(o,z) for o,z in Z]
    for i,o in r['definitions']: defs.setdefault(i,[]).append((o,lo,hi,c,rad,150. if k=='fan' else 300.))
    m=dict(len=round(float(hi[2]-.01),2) if k=='fan' else float(k[1:]),name=r['name'],axis='z',**{'from':0})
    if k=='fan': W['fan']=m
    else: W['strands'].append(m)
for i,L in defs.items():                                        # their definitions: box, sphere, how far away they are drawn
    st=H['definition_files'][i]; b=bytearray(b''.join(zlib.decompressobj().decompress(rd(o,c)) for o,c,u in st)); touched=set()
    for o,lo,hi,c,rad,far in L: struct.pack_into('<f',b,o+0x38,far); struct.pack_into('<3f',b,o+0x40,*lo); struct.pack_into('<3f',b,o+0x4C,*hi); struct.pack_into('<3f',b,o+0x58,*c); struct.pack_into('<f',b,o+0x64,rad); touched|={o+0x38,o+0x68}
    p=0
    for o,n,u in st:
        if any(p<=t<p+u for t in touched): z=exact(bytes(b[p:p+u]),n); assert z,('definition does not fit',i); add(o,z)
        p+=u
W['strands'].sort(key=lambda d:d['len']); json.dump(W,open(config.data('webmodels.json'),'w'),indent=1); h=lambda b:hashlib.sha256(b).digest()
with open(config.data('web.patch'),'wb') as f:
    f.write(b'LCP1'+struct.pack('<I',len(R)))
    for rel,off,old,new in R: n=rel.encode(); f.write(struct.pack('<H',len(n))+n+struct.pack('<QI',off,len(new))+h(old)+h(new)+new)
print(len(R),'places in levels.rpf,',len(W['strands']),'strands'+(', web on the wall' if 'fan' in W else ''))
