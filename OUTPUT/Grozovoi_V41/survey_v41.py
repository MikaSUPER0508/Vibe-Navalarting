from collections import Counter
from pathlib import Path
import shutil
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V40'))
from build_v40 import B,N,OBJ,MODEL as V40, SOURCE as V39,components,digest,group_ids,np,read
from render_v39 import meshes
from check_v40 import same_xml

SOURCE=V39.with_name('Grozovoi_V40.na')
BASE=D/'input_live_V40.na'
MODEL=D/'Grozovoi_V41.na'

def survey():
    if not BASE.exists():
        shutil.copyfile(SOURCE,BASE)
    assert digest(BASE)==digest(SOURCE)
    _,ship,parts=read(BASE)
    _,old,prev=read(V40)
    m=meshes();gs=group_ids(ship)
    rev={i:k for k,v in gs.items() for i in v}
    def color(p):
        return p.find('color').get('hex').upper()
    def pose(p):
        return np.r_[B.xyz(p,'position'),B.xyz(p,'rotation'),B.xyz(p,'scale')]
    print('SOURCE',digest(BASE),len(parts),list((g,len(v)) for g,v in gs.items()))
    print('ADDED',[(k,parts[k].get('id'),rev.get(k)) for k in sorted(parts.keys()-prev.keys())],
          'REMOVED',[(k,prev[k].get('id')) for k in sorted(prev.keys()-parts.keys())])
    changes=[]
    for k in sorted(parts.keys()&prev.keys()):
        p,q=parts[k],prev[k]
        if p.get('id')!=q.get('id') or np.max(abs(pose(p)-pose(q)))>.001 or color(p)!=color(q):
            changes.append((k,p.get('id'),rev.get(k),color(p),color(q),np.round(B.xyz(p,'position'),4)))
    print('CHANGED',len(changes),*changes[:130],sep='\n')
    for k,p in sorted(parts.items()):
        if not color(p).startswith('FF0000'):continue
        v,f=B.world_mesh(p,m)
        print('MARK',k,p.get('id'),rev.get(k),color(p),np.round(v.min(0),4),np.round(v.max(0),4),p.find('armor').attrib)
        if p.get('id')=='701':
            print(np.round(v,6).tolist())
    for g in ('Deck','Deck Edges','Bow Hull','Stern Hull','Hull Midbody','Anchor Recesses'):
        print(g,Counter((parts[i].get('id'),color(parts[i])) for i in gs[g]).most_common(14))

if __name__=='__main__':survey()
