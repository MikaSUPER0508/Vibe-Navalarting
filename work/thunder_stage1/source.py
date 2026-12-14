from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
D=Path(__file__).parent
def load():
    v=[]; faces=defaultdict(list); grp=defaultdict(list); obj=''; g=''
    for line in (D/'雷暴.obj').open(encoding='utf-8-sig'):
        a=line.split()
        if not a: continue
        if a[0]=='v': v.append(list(map(float,a[1:4])))
        elif a[0]=='o': obj=a[1]
        elif a[0]=='g': g=a[1]
        elif a[0]=='f':
            ids=[int(x.split('/')[0])-1 for x in a[1:]]
            for i in range(1,len(ids)-1):
                faces[obj].append([ids[0],ids[i],ids[i+1]])
                grp[obj].append(g)
    return np.array(v)*15,{k:np.asarray(f) for k,f in faces.items()},grp
if __name__=='__main__':
    V,F,G=load()
    np.savez_compressed(D/'obj.npz',v=V,**F)
    for k,f in F.items():
        if k.startswith(('rsd','rsh','rss','rsm','rsb','rsc')) or any(s in k.lower() for s in ['anchor','deck','hull','chimney','funnel','bridge','superstructure','stern','bow','barbette','bulwark']):
            v=V[f.ravel()]
            print(k,len(f),v.min(0).round(3),v.max(0).round(3),Counter(G[k]) if k.startswith('rsd') else '')
    print('Objects',len(F),'faces',sum(map(len,F.values())),'bounds',V.min(0),V.max(0))
    print(Counter(k.rsplit('_',1)[0] for k in F))

