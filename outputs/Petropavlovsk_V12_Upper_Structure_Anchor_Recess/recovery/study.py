from collections import defaultdict,Counter
from pathlib import Path
import json
import math
from survey import D, REF, OLD, load, ng, vec
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely import union_all, get_parts
from shapely.geometry import Polygon, box

STUDY = np.load(REF/'source.npz')
V = STUDY['v']
F = STUDY['f']
OB = STUDY['objects']
MAT = STUDY['materials']
T = V[F]
ALL_PARTS = json.loads((D/'parts.json').read_text('utf8'))
OBJ_INFO = json.loads((D/'sources.json').read_text('utf8'))


def split_components(triangles, precision=5):
    vt, index = np.unique(np.round(triangles.reshape(-1,3),precision),axis=0,return_inverse=True)
    f = index.reshape(-1,3)
    a = np.concatenate([f[:,0],f[:,1],f[:,2]])
    b = np.concatenate([f[:,1],f[:,2],f[:,0]])
    _,labels=connected_components(coo_matrix((np.ones(len(a)),(a,b)),shape=(len(vt),len(vt))),directed=False)
    fl = labels[f[:,0]]
    by = defaultdict(list)
    for i,k in enumerate(fl):
        by[k].append(i)
    return [np.array(ids) for ids in sorted(by.values(),key=len,reverse=True)]


def report_components(mask, pred=lambda lo,hi,p,n:True):
    indexes = np.flatnonzero(mask)
    result=[]
    for ids in split_components(T[indexes]):
        ids=indexes[ids]
        c=T[ids].reshape(-1,3)
        lo=c.min(0);hi=c.max(0);p=np.ptp(c,axis=0)
        if pred(lo,hi,p,len(ids)):
            result.append(dict(n=len(ids), lo=np.round(lo,4).tolist(), hi=np.round(hi,4).tolist(),
                               materials=list(np.unique(MAT[ids])), faces=ids.tolist()))
    return result


def flat_polygons(v,f,y,tol=3e-5):
    ts=v[f]
    good=ts[(np.max(abs(ts[:,:,1]-y),axis=1)<tol)]
    return [Polygon(t[:,[0,2]]) for t in good if Polygon(t[:,[0,2]]).area>1e-10]


def decks_and_walls(parts):
    tagged=defaultdict(list)
    for k,q in ALL_PARTS.items():
        if q['tag']:
            tagged[q['tag']].append(int(k))
    result=[]
    for tag,ids in tagged.items():
        if not tag.startswith('floor_'):continue
        y=float(tag.split('_')[1])
        pol=[]
        groups=Counter()
        for i in ids:
            v,f=ng.mesh(parts[i])
            fp=flat_polygons(v,f,y)
            pol+=fp
            if len(fp):groups[parts[i].find('color').get('hex')]+=1
        floor=union_all(pol,grid_size=1e-5)
        walls=tagged.get('bulwark_'+tag.split('_')[1],[])
        result.append(dict(y=y,parts=ids,surfaces=len(pol),colors=dict(groups),wall_ids=walls,
                       floor_plans=[dict(bounds=list(p.bounds),area=p.area,n=len(p.exterior.coords)-1,
                                    holes=len(p.interiors)) for p in get_parts(floor) if p.geom_type=='Polygon']))
    result.sort(key=lambda t:t['y'])
    return result


def main():
    _,parts=load(D/'input.na')
    solid = np.char.startswith(OB,'rsc043_')
    ylo=T[:,:,1].min(1);yhi=T[:,:,1].max(1);zmid=T[:,:,2].mean(1)
    waves={}
    for label,z0,z1 in [('forward',53,66.5),('amid_fore',23.5,34.5),('aft',-82,-67)]:
        recs=report_components(solid & (zmid>z0)&(zmid<z1)&(yhi>4.65)&(ylo>3.6),
                lambda lo,hi,p,n:n>=3 and p[1]>.10 and n<2000)
        waves[label]=recs
        print('WAVES',label,len(recs))
        for q in recs[:35]:
            print(q['n'],q['lo'],q['hi'],[m[:4] for m in q['materials']])
    top=report_components(solid & (yhi>5.7) & (ylo>4.5) & (zmid>-50) & (zmid<25),
                lambda lo,hi,p,n: len(np.flatnonzero(p>.05))>1 and (n>=8 and (n>100 or p[1]>.2)))
    colors=Counter((m,len(np.flatnonzero((MAT==m)&solid))) for m in np.unique(MAT[solid]))
    print('OBJ material face totals',sorted(colors))
    print('TOP components (not rails yet)',len(top))
    for q in top[:65]:
        print(q['n'],q['lo'],q['hi'],[m[:4] for m in q['materials']])
    decks=decks_and_walls(parts)
    for q in decks:
        print('FLOOR',q['y'],len(q['parts']),q['surfaces'],q['colors'],len(q['wall_ids']),q['floor_plans'])
    candidates=[7,80,84,322,330,340,498,507,504,505,72,104,107,111,110,508,133,143,308,309,520,521,524,527,528,536,538,540,541,542]
    known={}
    for i in candidates:
        e=parts[i];v,f=ng.mesh(e)
        known[i]=dict(v=v.tolist(),f=f.tolist())
        print('WAVE CANDIDATE',i,np.round(v,3).tolist())
    (D/'study.json').write_text(json.dumps(dict(waves=waves,upper=top,decks=decks,wave_candidates=known),
                                          ensure_ascii=False,indent=2),'utf8')


if __name__=='__main__':
    main()
