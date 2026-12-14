import sys,os
sys.path.insert(0,'../schlieffen_v4')
from survey import *
from sections import components
v,objs=read_obj(WORK/'Source.obj')
data={};keys={}
for (name,mat),f in objs.items():
 if not name.startswith(('gsb','gm','cm')):continue
 t=v[f]
 if t[:,:,1].max()<4:continue
 for a in components(t):
  b=a.reshape(-1,3);l,h=b.min(0),b.max(0)
  if h[1]<4:continue
  k=str(len(data));data[k]=a;keys[k]=[name,mat,len(a),*l,*h]
np.savez('source.npz',**data)
Path('keys.json').write_text(json.dumps(keys))
