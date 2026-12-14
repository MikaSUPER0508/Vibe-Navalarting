from pathlib import Path
import sys,json,numpy as np,xml.etree.ElementTree as E
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
M={p['instanceId']:p for p in json.loads((D.parent/'petro_v7_obj_loft'/'parts.json').read_text('utf8'))};B={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
for i in [10331,14155,14058,14059,14060,14061,14062,13890,13891,13892,13893,13894,13895,13896,13897,13902,13903]:
 e=B[i];v=N.read701(e);q=v[[0,2,6,4]]
 if q[:,0].mean()<0:q=v[[1,3,7,5]]
 print(i,{k:x for k,x in M.get(i,{}).items() if k not in ['v','color','group','label']},'color',e.find('color').attrib,'q=',np.round(q,6).tolist())
print('Deck and nearby bow frames')
for i,p in M.items():
 if i not in B:continue
 if (p['zone']=='diagonal_bow' and p['station'][0]>=.625 and p['bow_level']>=13) or (p['zone']=='deck' and np.array(p['v'])[:,2].max()>115.):
  e=B[i];v=N.read701(e);print(i,p['zone'],p.get('station'),p.get('bow_level'),p['group'],p.get('side'),e.find('color').attrib,'bounds',np.round(v.min(0),6),np.round(v.max(0),6))
