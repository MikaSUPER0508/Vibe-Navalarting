import sys,json
from pathlib import Path
W=Path(__file__).resolve().parent
sys.path.insert(0,str(W.parent/'schlieffen_v38'))
from refit import *
from platforms import *
base.HERE=W
marked=W/'marked.na'
green=W/'01_green.na'
red=W/'02_red.na'
blue=W/'03_funnels.na'
out=W/'Schlieffen_V39.na'
orig=read_path(FINAL)[1]
def restore(r,*colors):
 for i,x in r.parts.items():
  if color(x) in colors and i not in r.removed:
   v=r.edits.setdefault(i,ET.fromstring(ET.tostring(x)))
   v.find('color').attrib.update(orig[i].find('color').attrib)
def gaps(p,pairs,label):
 ds={f'{a}/{b}':float(base.best_vertex_gap(verts(p[a]),verts(p[b]))[k-1]) for a,b,k in pairs}
 print(label,max(ds.values()),len(ds))
 assert max(ds.values())<=.001,ds
 (W/(label+'.json')).write_text(json.dumps(ds,indent=1))
def stock(p,t):
 def vec(key):return np.array([float(p.find(key).get(k)) for k in 'xyz'])
 return (t*vec('scale'))@ng.rotation(p.find('rotation')).T+vec('position')
def clone(x):return ET.fromstring(ET.tostring(x))
def xyz(x,key='position'):return np.array([float(x.find(key).get(k)) for k in 'xyz'])
def report(name,data):
 (W/(name+'.json')).write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding='utf8')

