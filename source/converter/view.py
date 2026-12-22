"""Poses of the player skeleton + stick figure sheets to look at a result."""
import numpy as np
from PIL import Image,ImageDraw
from psa import fk
BONES=['SKEL_ROOT','SKEL_Spine0','SKEL_Spine3','SKEL_Spine6','SKEL_Neck0','SKEL_Head']
CH=[['SKEL_Pelvis']+[f'SKEL_{s}_{b}' for b in ('Thigh','Calf','Foot','Toe0')] for s in 'LR']+[['SKEL_Spine6']+[f'SKEL_{s}_{b}' for b in ('Clavicle','UpperArm','Forearm','Hand','Finger21','Finger23')] for s in 'LR']+[['SKEL_Spine_Root']+[f'SKEL_Spine{i}' for i in range(7)]+['SKEL_Neck0','SKEL_Neck2','SKEL_Head']]
COL=['#d33','#36c','#e80','#0aa','#222']
def pose(skel,tr,f):
    n,par,lr,lp=skel; R=[tr.get((x,'rotation'),None) for x in n]; T=[tr.get((x,'translation'),None) for x in n]
    return dict(zip(n,fk(par,[lr[i] if R[i] is None else R[i][f] for i in range(len(n))],[lp[i] if T[i] is None else T[i][f] for i in range(len(n))])[1]))
def sheet(rows,path,H=230,W=170):
    im=Image.new('RGB',(W*max(len(r) for r in rows),H*len(rows)),'white'); d=ImageDraw.Draw(im)
    for y,r in enumerate(rows):
        for x,(P,ch,cols,ax) in enumerate(r):
            pr=lambda p:(x*W+W/2+ax(p)*95,y*H+H*.86-(p[2]+1.0)*95); d.line([(x*W,y*H+H*.86),(x*W+W,y*H+H*.86)],fill='#ccc')
            for c,k in zip(ch,cols): d.line([pr(P[b]) for b in c if b in P],fill=k,width=3)
    im.save(path)
