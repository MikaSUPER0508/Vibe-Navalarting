from pathlib import Path
import numpy as np,collections,json
D=Path(__file__).parent
d=np.load(D/'source.npz');v=d['v'];f=d['f'];names=d['names'];mats=d['mats']
u,inv=np.unique(np.round(v,5),axis=0,return_inverse=True)
parent=np.arange(len(u))
def root(i):
 while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
 return i
for tri in inv[f]:
 a,b,c=[root(i) for i in tri];parent[b]=parent[c]=a
cc=collections.defaultdict(list)
for i,t in enumerate(inv[f]):cc[root(t[0])].append(i)
T=v[f];ar=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
rows=[]
for ix in cc.values():
 w=T[ix].reshape(-1,3);lo=w.min(0);hi=w.max(0)
 rows.append(dict(id=min(ix),faces=len(ix),area=float(ar[ix].sum()),lo=lo.tolist(),hi=hi.tolist(),size=(hi-lo).tolist(),name=str(names[ix[0]]),materials=dict(collections.Counter(mats[ix])),ix=ix))
rows.sort(key=lambda r:r['area'],reverse=True)
(D/'components.json').write_text(json.dumps(rows,ensure_ascii=False),'utf8')
print('components',len(rows))
for r in rows[:100]:print(r['id'],r['faces'],round(r['area'],2),np.round(r['lo'],3),np.round(r['hi'],3),r['materials'])
