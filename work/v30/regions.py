from pathlib import Path
exec(Path('work/v30/source.py').read_text().split('C=collections')[0])
d=np.load('work/v23/compare.npz')['source']
from collections import Counter
for y in [19.6,21.6]:
 print('windows',[(i,w.mean(0).round(1).tolist()) for i,w in vs.items() if abs(w.mean(0)[1]-y)<.8 and P[i].find('color').get('hex')=='000000'][:25])
print('source sec')
for y in [4,7.8,8.5,9.3,10.14]:
 t=d[(d[:,:,1].min(1)<y)&(d[:,:,1].max(1)>y)]
 print(y,len(t))
