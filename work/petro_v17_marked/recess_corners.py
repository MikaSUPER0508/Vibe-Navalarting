from build17 import *
slices=[17.607,18.12,19.21,19.29,19.75,20.21]
from shapely import affinity
for y in slices:
 refs=section(ranked[0],np.tile(np.arange(3),(len(ranked[0]),1))+3*np.arange(len(ranked[0]))[:,None],y) if False else section_from_tris(ranked[0],y)
 rr=[p for p in refs if p.area>8 and 5<p.bounds[1]<9]
 for r in rr: 
    a=np.asarray(r.simplify(.001).exterior.coords)
    print('ref',y,a[(a[:,1]<8.01)].round(4).tolist())
for i in [16916,16917,16922,16925,16927,16929,16930,16934,16165,16166,16167,16168]:
 v,f=ng.mesh(current[i]);r=footprint(current[i]); print(i,list(r.exterior.coords))

