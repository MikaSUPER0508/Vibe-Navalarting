from pathlib import Path
import sys,json,collections
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;S=D.parent/'petro_20261114'
d=np.load(S/'source.npz');V=d['v'];F=d['f'];C=json.loads((S/'components.json').read_text('utf8'));T=V[F[C[0]['ix']]]
n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);area=np.linalg.norm(n,axis=1)/2
pos=(T[:,:,0].min(1)>=-.00001)&(T[:,:,0].max(1)>.00001)&(abs(n[:,0])>1e-8)
print('source',len(T),'positive projected',sum(pos),'positive sign',sum(pos&(n[:,0]>0)),'negative sign',sum(pos&(n[:,0]<0)))
for y in [-8.05,-.1,1.4,4,6]:
 q=T[pos & (T[:,:,1].max(1)>y)];pol=[Polygon(t[:,[2,1]]) for t in q];a=sum(p.area for p in pol);u=unary_union(pol);print('above',y,'tris',len(q),'sum projected',a,'union',u.area,'overlap',a-u.area)
print('mixed x',sum((T[:,:,0].min(1)<-.00001)&(T[:,:,0].max(1)>.00001)))
for sign in [-1,1]:
 q=T[pos&(n[:,0]*sign>0)];p=[Polygon(t[:,[2,1]]) for t in q];u=unary_union(p);print('SIGN',sign,'count',len(q),'overlap',sum(x.area for x in p)-u.area,'union',u.area)
print('negative oriented',[(i,np.round(T[i].mean(0),3).tolist()) for i in np.where(pos&(n[:,0]<0))[0]][:40])
np.savez_compressed(D/'source_side.npz',T=T[pos],source_index=np.where(pos)[0])
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
fig,axes=plt.subplots(2,1,figsize=(18,9))
for ax,(lo,hi) in zip(axes,[(-115,-85),(95,120)]):
 ids=pos&(T[:,:,2].max(1)>lo)&(T[:,:,2].min(1)<hi)
 q=T[ids];cols=['#ae705b' if x>0 else '#799eae' for x in n[ids,0]]
 ax.add_collection(PolyCollection(q[:,:,[2,1]],facecolors=cols,edgecolors='#22323c',linewidth=.35,alpha=.7));ax.set_xlim(lo,hi);ax.set_ylim(-8.5,8.3);ax.set_aspect('equal');ax.grid(alpha=.15)
fig.tight_layout();fig.savefig(D/'source_end_topology.png',dpi=160)
