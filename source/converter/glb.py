"""glTF binary header reader, joaat hash."""
import json,struct,sys
def load(p):
    d=open(p,'rb').read(); n=struct.unpack_from('<I',d,12)[0]; j=json.loads(d[20:20+n]); 
    b=d[20+n+8:] if len(d)>20+n+8 else b''
    return j,b
def joaat(s):
    h=0
    for c in s.lower().encode():
        h=(h+c)&0xFFFFFFFF; h=(h+(h<<10))&0xFFFFFFFF; h^=h>>6
    h=(h+(h<<3))&0xFFFFFFFF; h^=h>>11; h=(h+(h<<15))&0xFFFFFFFF; return h
