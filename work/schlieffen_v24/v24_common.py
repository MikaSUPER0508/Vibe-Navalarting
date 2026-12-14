from pathlib import Path
from collections import Counter
import os,sys,xml.etree.ElementTree as ET,numpy as np,json
w=Path(__file__).resolve().parent
sys.path[:0]=[str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'),str(Path.cwd()/'work/schlieffen_v4')]
from native_geometry import mesh,F,PRE,volume,fmt,make_vertex_hull
from sections import cut,components
s=ET.parse(w/'input_V23.na').find('ship'); ps={int(p.get('instanceId')):p for p in s.findall('part')}
g={p.get('hotkey'):set(map(int,p.get('ids').split(','))) for p in s.findall('partGroups/group')}
def load_stern():
 import zipfile
 with zipfile.ZipFile('E:/海军素材/模型/施里芬.zip') as ar,ar.open(next(n for n in ar.namelist() if n.endswith('.obj'))) as doc:
  verts=[];faces=[];obj='';mat=''
  for raw in doc:
   if raw.startswith(b'v '):verts.append(list(map(float,raw.split()[1:4])))
   elif raw.startswith(b'o '):obj=raw.split()[1].decode()
   elif raw.startswith(b'usemtl '):mat=raw.split()[1].decode()
   elif raw.startswith(b'f ') and obj.startswith('gsb038_schlieffen_1944_stern') and obj.endswith('_24'):
    ids=[int(a.split(b'/')[0])-1 for a in raw.split()[1:]]
    faces.extend((mat,[ids[0],j,k]) for j,k in zip(ids[1:-1],ids[2:]))
  v=np.array(verts)*15
  return {m:v[[f for mt,f in faces if mt==m]] for m in dict.fromkeys(mt for mt,f in faces)}
def primary_src():
 arr=load_stern(); t=max(arr.values(),key=len);return max(components(t),key=lambda t:np.ptp(t[:,:,2]))
def partinfo(i):
 p=ps[i]; return (i,p.get('id'),p.find('color').get('hex'),tuple(float(p.find('position').get(k)) for k in 'xyz'))
if __name__=='__main__':
 import csv
 print('native railing:',[(r['id'],r['name_zh']) for r in csv.DictReader(open('work/工作07_5000/dataset/NavalArt_Vanilla_Parts/data/navalart_parts.csv',encoding='utf-8-sig')) if r['id'].isdigit() and 1293<=int(r['id'])<=1312])
 print('gun',[(i,partinfo(i)[-1]) for i,p in ps.items() if p.get('id')=='618'])
 print('upperwood',Counter(round(mesh(ps[i])[0][:,1].max(),2) for i,p in ps.items() if i in g['0'] and p.find('color').get('deckType') and mesh(p) is not None))
 print('wood',[(key,Counter(round(mesh(ps[i])[0][:,1].max(),1) for i in ids if ps[i].find('color').get('deckType') and mesh(ps[i]) is not None).most_common(15)) for key,ids in g.items()])
 for k,t in load_stern().items():
  print('source',k,len(t));c=components(t)
  for j,a in enumerate(c):
   q=a.reshape(-1,3);lo=q.min(0);hi=q.max(0)
   if lo[2]<-110 and hi[2]>-122 and lo[1]<5 and hi[1]>4.5 and np.ptp(q[:,2])>7:print(j,len(a),lo,hi)
 t=primary_src()
 print('source footprint rows x positive')
 for z in (-109,-112,-114.35,-116.7,-119,-121,-123.25):
  seg=cut(t,2,z)
  print(z,[[tuple(v[:2].round(3)) for v in a] for a in seg if np.max(a[:,0])>3.5 and np.max(a[:,1])>3.04 and np.min(a[:,1])<5.45])
