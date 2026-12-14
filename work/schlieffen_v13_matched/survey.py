import json
import numpy as np
from base import *
from apertures import BOW_RECESS
from anchor_probe import boundaries
from aft import tail_guides
from loft import perimeter
from inspect_inputs import source
from pockets import reference_x
e=Revision13()
print(sha(INPUT))
s=source()["bow_1_0.0"]
for loop in boundaries(s):
    if loop[:,0].mean()<=0: continue
    print('obj',len(loop),loop.mean(0),np.ptp(loop,axis=0))
    if len(loop)==8: print(loop)
r=np.asarray(V10_BUILD["end_profiles"]["艏"]["guide_rings"])
v=np.asarray(V12['bow']['complete_rings'])
print('Z tips',r[:, -1,2].round(3))
print('bow roof',np.asarray(V12['bow']['roof'])[:,2].round(4))
for spec in V11_BUILD['openings']:
    p=e.parts[spec['exterior']]
    a=np.array(spec['joints'][0][1])
    b=np.array(spec['joints'][1][1])
    print(spec['name'],spec['exterior'],rvec(p,'position'),rvec(p,'scale'),a.mean(0),b.mean(0))
p=np.asarray(V12['stern']['joint'][1])
print('aft seat',p.round(3))
low,top=tail_guides()[-2:]
q=(1.777-low[:,1])/(top[:,1]-low[:,1]); ix=np.flatnonzero(low[:,0]+q*(top[:,0]-low[:,0])>.575)[-1]
print('aft ix',ix)
a=np.r_[low[ix:]*REFLECT,low[ix:][::-1]]
b=np.r_[top[ix:]*REFLECT,top[ix:][::-1]]
for y in (1.777,3.15):
    print((a+((y-a[:,1])/(b[:,1]-a[:,1]))[:,None]*(b-a)).round(3))
for k in sorted(MARKED):
    v=e.meshes[k][0]
    print(k,e.owners[k], v[:4].mean(0).round(5),v[4:].mean(0).round(5))
