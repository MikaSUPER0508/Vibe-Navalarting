from collections import defaultdict
import numpy as np
from survey import bounds, ng
from sections import source_arrays, components
from probe import parts


def boundaries(t):
    v,ids=np.unique(np.round(t.reshape(-1,3),5),axis=0,return_inverse=True)
    f=ids.reshape(-1,3)
    edges=np.sort(f[:,[[0,1],[1,2],[2,0]]].reshape(-1,2),axis=1)
    edges, counts=np.unique(edges,axis=0,return_counts=True)
    adj=defaultdict(list)
    for a,b in edges[counts==1].tolist():
        adj[a].append(b);adj[b].append(a)
    groups=[]
    while adj:
        seed=next(iter(adj));todo=[seed];done=[]
        while todo:
            p=todo.pop()
            if p not in adj:continue
            todo.extend(adj.pop(p));done.append(p)
        groups.append(v[done])
    return sorted(groups,key=len,reverse=True)


if __name__=='__main__':
    v,objs,primary=source_arrays()
    for key,faces in objs.items():
        if 'gsb038_schlieffen_1944_bow_1_1' in key[0]:
            for g in boundaries(v[faces]):
                print('deck boundary',len(g),bounds(g))
    for g in boundaries(primary['bow_1_0'][0]):
        print('hull boundary',len(g),bounds(g))
    b,_=parts()
    for i in ('1655','1657','1658','1660','1681','1682','1732','1737','1754'):
        w,_=ng.mesh(b[i]);print(i,w.round(4).tolist())
