"""Fortnite's web shooter animations -> dance dictionaries of the game: data/bodies/*.bin + data/patchlist.json
As Fortnite's animation blueprint does it: swing pose by the place on the arc + a 4 s performance on top + lean to the side, all additive (rotation = additive * base)."""
import sys,os,json,config
import numpy as np, psa, pack; from psa import qm,qn,qc; from retarget import run; from slots import body
A=os.path.join(config.SRC,'WestSausage_'); OUT=config.data('bodies'); os.makedirs(OUT,exist_ok=True)
rd=lambda n:psa.read(A+n+'.psa'); ADD={1:rd('Swing_1hand_ADD'),2:rd('Swing_2hand_ADD')}; ROLL={'l':rd('Swing_Idle_Base_Roll_Left'),'r':rd('Swing_Idle_Base_RollRight')}
def still(a,n): return dict(a,rot=np.repeat(a['rot'][:1],n,0),pos=np.repeat(a['pos'][:1],n,0),n=n,rate=30.)
def add(a,d,f=1.):
    ix={b:i for i,b in enumerate(a['names'])}; r,p=a['rot'].copy(),a['pos'].copy()
    for j,b in enumerate(d['names']):
        if b not in ix: continue
        q,t=d['rot'][:,j],d['pos'][:,j]
        if len(q)!=a['n']: q,t=np.repeat(q[:1],a['n'],0),np.repeat(t[:1],a['n'],0)
        if f!=1: q=q*np.where(q[:,3:]<0,-1,1); q=qn(np.concatenate([q[:,:3]*f,1-(1-q[:,3:])*f],1)); t=t*f
        i=ix[b]; r[:,i]=qn(qm(q,r[:,i])); p[:,i]+=t
    return dict(a,rot=r,pos=p)
def perf(nm,hands,roll=None):
    a=add(still(rd(nm),ADD[hands]['n']),ADD[hands]); a=add(a,ROLL[roll],.5) if roll else a         # roll clips = 45 degrees
    for k in('rot','pos'): a[k]=np.concatenate([a[k],a[k][:1]])                                       # last frame = first frame
    a['n']+=1; return a
def pose(nm): return still(rd(nm),31)
def clip(s):
    if callable(s): return s()
    a=rd(s); return dict(a,rate=30.)
P=lambda k,r=None:(lambda:perf(f'Swing_Arc_1Hand_Pose_{k}',1,r)); Q=lambda k,r=None:(lambda:perf(f'Swing_Arc_Pose_{k}',2,r))
SK=dict(fast='Swing_Skid_Fast',left='Swing_Skid_Left',right='Swing_Skid_Right',back='Swing_Skid_180',leftt='Swing_Skid_Left_Twist',rightt='Swing_Skid_Right_Twist')
SETS=dict(
 arc1={f'a{k}':P(k) for k in range(1,6)}, arc1l={f'a{k}l':P(k,'l') for k in range(1,6)}, arc1r={f'a{k}r':P(k,'r') for k in range(1,6)},
 arc2={f'b{k}':Q(k) for k in range(1,6)}, arc2l={f'b{k}l':Q(k,'l') for k in range(1,6)}, arc2r={f'b{k}r':Q(k,'r') for k in range(1,6)},
 cast=dict(up1='CastWeb_Up_1hand',down1='CastWeb_Down_1hand',up2='CastWeb_Up_2hands',down2='CastWeb_Down_2hands',equip='Equip_CMM'),
 low=dict(low=lambda:perf('Swing_Parallel_Pose',1),hang='Swing_Hanging_Idle'),
 gl={f'gl{k}':(lambda k=k:pose(f'Swing_Ground_Arc_Pose_1hand_Left_{k}')) for k in range(1,5)},
 gr={f'gr{k}':(lambda k=k:pose(f'Swing_Ground_Arc_Pose_1hand_Right_{k}')) for k in range(1,5)},
 rel1=dict(r0='Release_0',rm45='Release_-45',rm90='Release_-90',rground='Release_-90_Ground'),
 rel2=dict(r45='Release_45',r45b='Release_45_2',r45c='Release_45_3',r90='Release_90',r90b='Release_90_2'),
 fall=dict(fallinto='Fall_Into',fallloop='Fall_Loop',freefall='FreeFalling',wall='Release_Wall_Contact',castskid='CastWeb_To_Skid'),
 skm={f'm_{k}':v for k,v in SK.items() if k in('fast','left','right')}, skm2={f'm_{k}':v for k,v in SK.items() if k not in('fast','left','right')},
 skf={f'f_{k}':v+'_Female' for k,v in SK.items() if k in('fast','left','right')}, skf2={f'f_{k}':v+'_Female' for k,v in SK.items() if k not in('fast','left','right')})
def source(name):
    T={};sec={};N=0;R=None; pad=lambda v,m:np.concatenate([v,np.repeat(v[-1:],m,0)]) if m else v
    for s,nm in SETS[name].items():
        a=clip(nm); R=run(a); n=R['n']; up=-(-(n-1)//6)*6+1; tr=R['tracks']; st=N; sec[s]=(st/30,(st+n-1)/30)
        for k,v in tr.items(): T.setdefault(k,[]).append(pad(v,up-n+5))
        N+=up+5
    R['tracks']={k:np.concatenate(v)[:N-5] for k,v in T.items()}; R['n']=N-5; R['rate']=30.; R['mover']=np.tile([0,0,1.],(N-5,1)); return R,sec
if __name__=='__main__':
    import multiprocessing as mp
    f=open(config.original(),'rb'); used=set(); taken=config.taken(); pack.MARGIN=.04; S=[]
    for s in json.load(open(config.data('slots.json'))):
        if any(c['missing'] for c in s['clips']) or s['hash'] in pack.BAD or 'anim/ingame/ambient/scenarios/clip_stand/hash_'+s['hash'][2:] in taken: continue
        g={tuple(sorted(c['anims'])) for c in s['clips']}; k=max((sum(1 for c in s['clips'] if tuple(sorted(c['anims']))==x),sum(s['anims'][i][3] for i in set(x))) for x in g); S.append((k[1],k[0],s))
    S.sort(key=lambda x:x[0]); out={}; want=sys.argv[1:] or list(SETS)
    with mp.Pool(5) as p: src=dict(zip(want,p.map(source,want)))
    for n in sorted(want,key=lambda n:(-len(src[n][1]),-src[n][0]['n'])):
        R,sec=src[n]; done=None
        for tol in (7e-4,1.2e-3,2e-3,3e-3):
            need=None
            for have,k,s in S:
                if s['name'] in used or k<len(sec) or (need and have<need*.985): continue
                try: b,nd,hv,use=pack.build(R,sec,body(s,f),tol,tol/2)
                except AssertionError: continue
                if nd: need=nd if need is None else min(need,nd)
                if b and pack.deflates(b,s):
                    m,x=pack.check(b,R,sec,use)
                    if x>(4 if tol<2e-3 else 8): continue
                    done=(s,b,use,tol); break
            if done: break
        if not done: print('NO SLOT',n,R['n'],need,flush=True); continue
        s,b,use,tol=done; used.add(s['name']); open(os.path.join(OUT,n+'.bin'),'wb').write(b)
        out[n]=dict(dict=s['name'],entry='anim/ingame/ambient/scenarios/clip_stand/hash_'+s['hash'][2:],body=f'bodies/{n}.bin',clips=use,ms={k:round((e-a)*1000) for k,(a,e) in sec.items()},streams=len(s['streams']))
        print(f"{n:7}{R['n']/30:6.1f}s {len(sec)} clips need {need} tol {tol} err {m:.2f}/{x:.1f} cm {s['name'][29:]}",flush=True)
    json.dump(out,open(config.data('patchlist.json'),'w'),indent=1); print(len(out),'dicts',sum(len(v['clips']) for v in out.values()),'clips')
