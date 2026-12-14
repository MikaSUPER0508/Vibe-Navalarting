from pathlib import Path
import sys, re, json, hashlib, os
from collections import Counter
import xml.etree.ElementTree as ET
import numpy as np
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(ROOT/'work/petro_v19_windows'))
from probe import ng,vec,read_obj,read_parts,clip
SRC=ROOT/'work/petro_v19_windows/inputs/reference.obj'
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V23_Reassigned_Deflectors.na'
OLD=ROOT/'outputs/Petropavlovsk_V23_Reassigned_Deflectors.na'
SNAP=D/'v23_live.na'

def col(p):
    c=p.find('color')
    return c.get('hex') if c is not None else ''
def signature(p):
    return [(e.tag,sorted(e.attrib.items()),(e.text or '').strip()) for e in p.iter()]
def fp(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

if __name__=='__main__':
    SNAP.write_bytes(LIVE.read_bytes())
    _,ss,by,g=read_parts(SNAP)
    _,_,old,og=read_parts(OLD)
    print('V23 SHA256',fp(SNAP),'reference',fp(SRC),len(by),len(old))
    print('kinds',Counter(p.get('id') for p in by.values()).most_common(40))
    print('diff',sorted(by.keys()-old.keys()),sorted(old.keys()-by.keys()),'common diff',sum(signature(by[i])!=signature(old[i]) for i in by.keys()&old.keys()))
    for i,p in by.items():
        color=col(p).upper()
        if not(color in ('FF0000','FFFF00','0000FF') or color.startswith(('FF0000','FFFF00')) or p.get('id')=='255' or i==255):
            continue
        print('MARK',i,p.get('id'),color,vec(p).round(5).tolist(),{x.tag:x.attrib for x in p if x.tag not in ('vertexData','advancedHullDesign')})
    v,f,l,objects,materials=read_obj()
    tri=v[f]
    # Preserve whole triangles whose envelopes reach the four reference mast boxes.
    allow=clip(tri,[-8,4,-48],[8,54,22])
    np.savez_compressed(D/'mast_source.npz',xyz=tri[allow],groups=np.asarray(objects)[l[allow,0]])
    names=np.asarray(objects)[l[allow,0]]
    t=tri[allow]
    for n in np.unique(names):
        a=t[names==n]
        lo,hi=a.min((0,1)),a.max((0,1))
        if ((hi[1]>23 and lo[2]<20) or any(x in n.lower() for x in ('radar','anten','mast','rig','wire','guy','signal','shtag'))) and  lo[1]>4:
            print('OBJ',n,len(a),lo.round(4).tolist(),hi.round(4).tolist())

