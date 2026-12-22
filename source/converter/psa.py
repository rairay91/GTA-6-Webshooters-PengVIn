"""Reader for .psa animations + quaternion helpers."""
import struct,numpy as np
def qn(q): return q/np.linalg.norm(q,axis=-1,keepdims=True)
def qm(a,b):
    ax,ay,az,aw=np.moveaxis(np.asarray(a),-1,0); bx,by,bz,bw=np.moveaxis(np.asarray(b),-1,0)
    return np.stack([aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx, aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz],-1)
def qc(q): return np.asarray(q)*np.array([-1,-1,-1,1.])
def qr(q,v):
    q=np.asarray(q);v=np.asarray(v);u=q[...,:3];w=q[...,3:4]; t=2*np.cross(u,v); return v+w*t+np.cross(u,t)
def fk(par,lr,lp):
    W=[None]*len(par);P=[None]*len(par)
    for i,p in enumerate(par):
        if p<0: W[i],P[i]=lr[i],lp[i]
        else: W[i]=qm(W[p],lr[i]); P[i]=P[p]+qr(W[p],lp[i])
    return W,P
def read(path):
    d=open(path,'rb').read(); ch={};p=0
    while p<len(d):
        i=d[p:p+20].split(b'\0')[0].decode(); s,c=struct.unpack_from('<2i',d,p+24); p+=32; ch[i]=(p,s,c); p+=s*c
    bp,bs,bc=ch['BONENAMES']; names=[];par=[];rr=[];rp=[]
    for i in range(bc):
        o=bp+i*bs; nm=d[o:o+64].split(b'\0')[0].decode(); names.append(nm.lower() if nm.lower() in ('root','spine_01','spine_02','spine_03') else nm);  # old (13.x) skeleton: 'Spine_01'
        par.append(-1 if i==0 else struct.unpack_from('<i',d,o+72)[0])
        x,y,z,w,a,b,c=struct.unpack_from('<7f',d,o+76); rr.append(qn(np.array([-x,y,-z,w]))); rp.append(np.array([a,-b,c])*.01)
    ap=ch['ANIMINFO'][0]; rate=struct.unpack_from('<f',d,ap+152)[0]; nf=struct.unpack_from('<i',d,ap+164)[0]
    kp,ks,kc=ch['ANIMKEYS']; k=np.frombuffer(d,'<f4',kc*ks//4,kp).reshape(nf,bc,ks//4).astype(float)
    return dict(names=names,par=par,rr=rr,rp=rp,rate=rate,n=nf,pos=k[...,:3]*.01,rot=qn(k[...,3:7]*np.array([-1,-1,-1,1.])))
