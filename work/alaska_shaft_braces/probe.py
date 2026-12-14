from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
V3=D.parent/"alaska_v3"
sys.path.insert(0,str(V3))
from survey import geometry,load,native,np
from sculpt import Decks,F,groups,ids

INPUT=D/"input.na"


if __name__=="__main__":
    tree,p=load(INPUT)
    _,base=load(D.parents[1]/"OUTPUT/Alaska_Hull_V3.2.na")
    print("Source",sha256(INPUT.read_bytes()).hexdigest(),len(p),Counter(q.get("id") for q in p.values()))
    print("added",sorted(set(p)-set(base)),"removed",sorted(set(base)-set(p)))
    print("element changes",Counter(c.tag for i in set(p)&set(base) for c in p[i]
                                 if base[i].find(c.tag) is None or c.attrib!=base[i].find(c.tag).attrib))
    for k,g in groups(tree.find("ship")).items():
        print(k,len(ids(g)))
    o,_,t,_=geometry()
    cc=o[2].components()
    for i in (4,5):
        c=np.unique(t[cc[i]].reshape(-1,3),axis=0)
        center=c.mean(0)
        _,_,va=np.linalg.svd(c-center)
        axis=va[0]*np.sign(va[0,2])
        z=(c-center)@axis
        r=np.linalg.norm(c-(center+z[:,None]*axis),axis=1)
        print("shafts",i,len(c),"center",center,"axis",axis)
        print("PCA rings",np.c_[z,r,c][np.argsort(z)].round(4).tolist())
