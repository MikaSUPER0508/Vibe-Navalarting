from info import *
from collections import defaultdict
obj=source_hull.__globals__['OBJ']
d=defaultdict(list)
for line in obj.open(encoding='utf-8-sig'):
 if line.startswith('o '):o=line.split()[1]
 if line.startswith('v ') and o.startswith(('gm','am','sm','gsb')):d[o].append(list(map(float,line.split()[1:4])))
g=defaultdict(list)
for o,a in d.items():
 v=np.array(a)*15;l,h=v.min(0),v.max(0)
 if not o.startswith('gsb'):g[o.split('_')[0]].append([*l,*h])
np.savez('bounds.npz',**g)
for k,w in g.items():
 a=np.array(w);lo=a[:,:3];hi=a[:,3:];print(k,len(a),np.median(hi-lo,axis=0).round(2),lo[:,1].min().round(1),hi[:,1].max().round(1),np.max(abs(hi[:,0])).round(1))
