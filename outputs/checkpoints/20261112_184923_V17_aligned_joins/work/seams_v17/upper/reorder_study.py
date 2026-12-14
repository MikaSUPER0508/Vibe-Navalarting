from pathlib import Path
import json,itertools,time
import numpy as np
D=Path(__file__).parent;rows=json.loads((D/'inventory.json').read_text('utf8'));F=np.array([[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],[4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]])
P=np.array(list(itertools.permutations(range(8))),dtype=np.int32)
def best(v):
 vv=v[P];t=vv[:,F];norm=np.cross(t[:,:,1]-t[:,:,0],t[:,:,2]-t[:,:,0]);length=np.linalg.norm(norm,axis=2);norm/=np.maximum(length,1e-12)[:,:,None]
 distances=np.einsum('ptvk,ptk->ptv',vv[:,None,:,:]-t[:,:,0,None,:],norm);scores=distances.max((1,2));vol=np.einsum('ptk,ptk->pt',t[:,:,0],np.cross(t[:,:,1],t[:,:,2])).sum(1)/6;scores[vol<1e-10]=1e10;j=int(scores.argmin());return float(scores[j]),P[j].tolist()
for i in [286,287,288,289,290,554,555,556,557]:
 r=next(r for r in rows if r['id']==i);s=time.time();err,order=best(np.array(r['v']));print(i,'before',r['error'],'best',err,'order',order,'time',round(time.time()-s,2),flush=True)
