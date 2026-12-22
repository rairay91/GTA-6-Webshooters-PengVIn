"""Fortnite .psa -> GTA VI raw bone tracks."""
import numpy as np, psa, config
from psa import qm,qc,qr,qn,fk
from glb import load
def skel(path=config.SKEL):
    j,_=load(path); N=j['nodes']; par={c:i for i,n in enumerate(N) for c in n.get('children',[])}
    order=[];root=[i for i,n in enumerate(N) if n.get('name')=='SKEL_ROOT'][0]
    def go(i):
        order.append(i)
        for c in N[i].get('children',[]): go(c)
    go(root); ix={n:i for i,n in enumerate(order)}
    U=lambda v:np.array([v[0],-v[2],v[1]]+list(v[3:]),float)   # SixNG glTF (x,z,-y) -> raw
    g=lambda n,k,d:U(N[n].get(k,d))
    return [N[i]['name'] for i in order],[ix.get(par.get(i,-1),-1) for i in order],[qn(g(i,'rotation',[0,0,0,1])) for i in order],[g(i,'translation',[0,0,0]) for i in order]
def pairs():
    r=[('spine_01','SKEL_Spine1'),('spine_02','SKEL_Spine2'),('spine_03','SKEL_Spine3'),('spine_04','SKEL_Spine4'),('spine_05','SKEL_Spine5'),('spine_05','SKEL_Spine6'),('neck_01','SKEL_Neck0'),('neck_02','SKEL_Neck2'),('head','SKEL_Head'),('pelvis','SKEL_Spine0')]
    for s,S in (('l','L'),('r','R')):
        r+=[(a+s,f'SKEL_{S}_'+b) for a,b in (('clavicle_','Clavicle'),('upperarm_','UpperArm'),('lowerarm_','Forearm'),('hand_','Hand'),('thigh_','Thigh'),('calf_','Calf'),('foot_','Foot'),('ball_','Toe0'))]
        r+=[(f'thumb_0{j}_{s}',f'SKEL_{S}_Finger0{j-1}') for j in (1,2,3)]
        for f,n in ((1,'index'),(2,'middle'),(3,'ring'),(4,'pinky')): r+=[(f'{n}_metacarpal_{s}',f'SKEL_{S}_Finger{f}0')]+[(f'{n}_0{j}_{s}',f'SKEL_{S}_Finger{f}{j}') for j in (1,2,3)]
    return r
def ft(a,b):
    c=np.cross(a,b); return qn(np.append(c,1+a@b)) if 1+a@b>1e-6 else np.array([1.,0,0,0])
nz=lambda v:v/np.linalg.norm(v)
def two(a,an,b,bn):
    q=ft(a,b); n=qr(q,an); p=nz(n-b*(n@b)); r=nz(bn-b*(bn@b)); t=np.arctan2(np.cross(p,r)@b,p@r); return qn(qm(np.append(b*np.sin(t/2),np.cos(t/2)),q))
Z180=np.array([0,0,1.,0])
def run(path,turn=Z180):
    A=psa.read(path) if isinstance(path,str) else path; sn={n:i for i,n in enumerate(A['names'])}; SW,SP=fk(A['par'],A['rr'],A['rp'])
    names,par,lr,lp=skel(); g={n:i for i,n in enumerate(names)}; W,P=fk(par,lr,lp)
    pr=[(s,d) for s,d in pairs() if s in sn and d in g]; src={g[d]:sn[s] for s,d in pr}; dst={}
    for s,d in pr: dst.setdefault(s,d)
    al={}; palm=lambda Q,s:nz(np.cross(Q('index_01_'+s)-Q('pinky_01_'+s),Q('middle_01_'+s)-Q('hand_'+s)))
    gp=lambda n:P[g[dst[n]]]; sp=lambda n:SP[sn[n]]
    def A2(b,c,hand):
        if b not in dst or c not in dst: return
        a=nz(gp(c)-gp(b)); t=nz(sp(c)-sp(b)); al[g[dst[b]]]=two(a,palm(gp,b[-1]),t,palm(sp,b[-1])) if hand else ft(a,t)
    for s in 'lr':
        for b,c in (('clavicle','upperarm'),('upperarm','lowerarm'),('lowerarm','hand'),('thigh','calf'),('calf','foot'),('foot','ball')): A2(f'{b}_{s}',f'{c}_{s}',False)
        A2(f'hand_{s}',f'middle_01_{s}',True)
        for f in ('thumb','index','middle','ring','pinky'):
            if f!='thumb': A2(f'{f}_metacarpal_{s}',f'{f}_01_{s}',True)
            A2(f'{f}_01_{s}',f'{f}_02_{s}',True); A2(f'{f}_02_{s}',f'{f}_03_{s}',True)
            k=g.get(dst.get(f'{f}_02_{s}')); e=g.get(dst.get(f'{f}_03_{s}'))
            if k in al and e is not None: al[e]=al[k]
    leg=lambda Q,n:np.linalg.norm(Q(n[1])-Q(n[0]))+np.linalg.norm(Q(n[2])-Q(n[1])); L=('thigh_l','calf_l','foot_l'); scale=leg(gp,L)/leg(sp,L)
    nf=A['n']; sw,spp=fk(A['par'],[A['rot'][:,i] for i in range(len(sn))],[A['pos'][:,i] for i in range(len(sn))])
    one=np.tile(np.array([0,0,0,1.]),(nf,1)); I=np.array([0,0,0,1.]); pel=sn['pelvis']; D=lambda s:qm(sw[s],qc(SW[s]))
    NW={};out={}
    rootW=qn(qm(qm(turn,D(pel)),W[0])); NW[0]=rootW
    sc=spp[pel]-SP[pel]
    rootP=P[0]+qr(turn,sc*scale); out[('SKEL_ROOT','rotation')]=rootW; out[('SKEL_ROOT','translation')]=rootP
    for i in range(1,len(names)):
        pw=NW[par[i]]
        if i in src: NW[i]=qn(qm(qm(turn,D(src[i])),qm(al.get(i,I),W[i]))); out[(names[i],'rotation')]=qn(qm(qc(pw),NW[i]))
        else: NW[i]=qn(qm(pw,np.tile(lr[i],(nf,1))))
        if names[i] in ('SKEL_Pelvis','SKEL_Spine_Root'): out[(names[i],'rotation')]=np.tile(lr[i],(nf,1))
    for k,v in out.items():
        if k[1]=='rotation':
            for f in range(1,nf):
                if v[f]@v[f-1]<0: v[f]*=-1
    return dict(tracks=out,n=nf,rate=A['rate'],scale=scale,skel=(names,par,lr,lp),src=(A,sw,spp,SP),restP=P,g=g,sn=sn,dst=dst)
