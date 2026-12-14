from collections import Counter
from pathlib import Path
import json
import shutil
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V39'))
from build_v39 import B, N, SOURCE as BASE38, MODEL as ARCHIVE, components, obj, digest, read, bounds, group_ids, np
from render_v39 import meshes

SOURCE=BASE38.with_name('Grozovoi_V39.na')
BASE=D/'input_live_V39.na'
if not BASE.exists():
    shutil.copyfile(SOURCE,BASE)
assert digest(SOURCE)==digest(BASE)
_,ship,p=read(BASE)
_,arch,r=read(ARCHIVE)
rep=json.loads((ARCHIVE.parent/'Build.json').read_text('utf8'))
c=components()
o=obj()
g=group_ids(ship)
print('base',len(p),digest(BASE),'previous',len(r),'added',[(i,p[i].get('id')) for i in sorted(p.keys()-r.keys())],
      'removed',[(i,r[i].get('id'),rep['added'].get(str(i))) for i in sorted(r.keys()-p.keys())])
print('groups',[(k,len(a)) for k,a in g.items()])
m=meshes()
from scipy.spatial.transform import Rotation
changed=[]
for i in p.keys()&r.keys():
    a,b=p[i],r[i]
    if a.get('id')!=b.get('id'):
        changed.append((i,'id',a.get('id'),b.get('id')))
        continue
    error=max(np.max(abs(B.xyz(a,k)-B.xyz(b,k))) for k in ('position','scale'))
    diff=np.max(abs(N.rotation(a.find('rotation'))-N.rotation(b.find('rotation'))))
    if error>.001 or diff>.001 or a.find('color').get('hex')!=b.find('color').get('hex'):
        changed.append((i,a.get('id'),np.round(B.xyz(b,'position'),3),np.round(B.xyz(a,'position'),3),error,
                        round(float(diff),4),a.find('color').get('hex'),b.find('color').get('hex'),rep['added'].get(str(i))))
print('changed',len(changed),*changed[:80],sep='\n')
print('masts')
for i in (13611,13612,13560,*[int(k) for k,x in rep['added'].items() if x['category']=='mast']):
    if i not in p:
        print(i,'MISSING');continue
    v,f=B.world_mesh(p[i],m)
    print(i,rep['added'].get(str(i),rep['changed'].get(str(i))),np.round(v.min(0),3),np.round(v.max(0),3))
def bb(t):return ' '.join(str(a.round(4).tolist()) for a in bounds(t))
print('components')
for k in ('midfront252','midfront253','midfront265','midfront266','midfront263','midfront264','midfront458','midfront459',
          'midfront444','midfront445','midfront446','midfront447','midfront460','midfront461','midfront462','midfront463',
          'midback290','midback291','midback288','midback289','midback312','midback313','midback226','midback227'):
    print(k,len(c[k]),bb(c[k]))
for k,t in o.items():
    if any(k.startswith(s) for s in ('rm163','cm082')) or 'wire' in k or 'cable' in k:
        print(k,len(t),bb(t))
print('high slim components')
for k,t in c.items():
    if not k.startswith(('midfront','midback')):
        continue
    lo,hi=bounds(t); d=hi-lo
    if hi[1]>14 and d[0]<.48 and (d[2]>.65 or d[1]>.65) or hi[1]>17.1 and sorted(d)[1]<.35 and max(d)>1:
        print(k,len(t),bb(t))
