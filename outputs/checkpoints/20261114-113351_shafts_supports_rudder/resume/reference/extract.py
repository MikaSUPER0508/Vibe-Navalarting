from pathlib import Path
import pickle,json,collections,hashlib
import numpy as np
W=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work')
D=Path(__file__).parent
p=pickle.loads((W/'parsed.pkl').read_bytes());V=p['v']*15
report=[]
for gi,g in enumerate(p['groups']):
 f=g['faces'];vs=V[f.ravel()]
 if vs[:,1].min()>-3 or vs[:,2].min()>-90:continue
 u,inv=np.unique(np.round(vs,5),axis=0,return_inverse=True);ff=inv.reshape(-1,3)
 parent=np.arange(len(u))
 def root(x):
  while x!=parent[x]:parent[x]=parent[parent[x]];x=parent[x]
  return x
 for a,b,c in ff:
  r=root(a)
  for j in [b,c]:parent[root(j)]=r
 sets=collections.defaultdict(list)
 for i,t in enumerate(ff):sets[root(t[0])].append(i)
 cs=[]
 for j,inds in enumerate(sets.values()):
  cv=V[f[inds].ravel()];lo,hi=cv.min(0),cv.max(0)
  cs.append(dict(component=j,faces=len(inds),lo=lo.tolist(),hi=hi.tolist(),indices=inds))
 report.append(dict(group=gi,name=g['name'],components=cs))
 print(gi,g['name'],len(cs),[(c['component'],c['faces'],np.round(c['lo'],3).tolist(),np.round(c['hi'],3).tolist()) for c in cs if c['faces']>8])
(D/'components.json').write_text(json.dumps(report,indent=2),'utf-8')
