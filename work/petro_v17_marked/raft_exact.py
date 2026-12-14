from basis17 import *
from study import T,OB,split_components
from shapely.geometry import MultiPoint
ii=np.flatnonzero(OB=='rsc043_petropavlovsk_1957_midback_220')
want={82965,82971,83003,83071,83107,83387,133172,133184,133190,141388}
mapping={}
for jj in split_components(T[ii],5):
    ix=ii[jj];key=int(ix.min())
    if key not in want:continue
    mapping[key]=ix.tolist()
    p=np.unique(T[ix].reshape(-1,3).round(5),axis=0)
    print(key,len(ix),MultiPoint(p[:,:2]).convex_hull.wkt,p.min(0),p.max(0))
assert set(mapping)==want
report_json('raft_exact.json',mapping)

