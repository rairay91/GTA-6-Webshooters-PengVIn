"""Block tail = the game's shortcut to the mover tracks (decoder 0x507C200): header byte 0x1F = translation entries << 4 | rotation entries, then
entries (u8 class, u8 component, u16 dword offset from block+0x20, u16 bit offset in the frame row), translation first. Offsets of a wrong table = AV."""
from zcd import *
def movertail(blk,im,ir):
    """blk = whole block (any tail), im / ir = track index of moverAbsoluteTranslation / Rotation -> (count byte, tail)"""
    do,nf,stride=U32(blk,0xc),U16(blk,0x16),U16(blk,0x18); ca=0x20+do+nf*stride; cnt=struct.unpack_from('<11H',blk,ca); ip=ca+22; idx=[]
    for c in cnt: idx.append(struct.unpack_from(f'<{c}H',blk,ip) if c else ()); ip+=2*((c+3)&~3)
    assert ip==U32(blk,0x10); w=0; bit=0; E=[]
    for k in (0,1,2):
        for s in idx[k]: E.append((k,s,w,0)); w+=1 if k==2 else 3
    for s in idx[4]: E.append((4,s,w,bit)); bit+=U32(blk,0x20+4*w); w+=3
    for s in idx[5]: E.append((5,s,w,bit)); bit+=U32(blk,0x20+4*w); w+=5+U32(blk,0x20+4*w+8)
    for k in (3,9,10): assert not any(s//4 in (im,ir) for s in idx[k]),k
    for k in (7,8):
        for s in idx[k]: E.append((k,s,w,bit))
    r=[[(k,s&3,o,b) for k,s,o,b in E if s//4==t] for t in (im,ir)]
    return len(r[0])<<4|len(r[1]),b''.join(struct.pack('<BBHH',*e) for x in r for e in x)
def anims(b):
    for a in range(U16(b,0x78)):
        ad=ptr(b,ptr(b,0x70)+16*a)
        for h,o in walk(b,ptr(b,ad+0x48),U16(b,ad+0x50)): yield o
def mover(b,o):
    tp=ptr(b,o+0x60); t=[struct.unpack_from('<2I',b,tp+12*k) for k in range(U16(b,o+0x68))]
    return (t.index((0,MT)),t.index((0,MR))) if (0,MT) in t and (0,MR) in t else None
