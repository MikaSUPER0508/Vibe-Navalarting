from pathlib import Path
import sys,json,numpy as np,collections,xml.etree.ElementTree as E,hashlib
sys.path.insert(0,'work/shaft_20261114');from native_geometry import mesh
p=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V1_Hull.na');d=Path('work/petro_v2_3000');d.mkdir(exist_ok=True);(d/'input.na').write_bytes(p.read_bytes());root=E.parse(p);P=root.findall('./ship/part');print('hash',hashlib.sha256(p.read_bytes()).hexdigest(),'parts',len(P),'types',dict(collections.Counter(e.get('id') for e in P)))
for g in root.findall('./ship/partGroups/group'):print(g.get('name'),len(g.get('ids').split(',')))
old={int(e.get('instanceId')):e for e in E.parse('work/petro_20261114/candidate.na').findall('./ship/part')};same=0;deltas=[];missing=[]
for e in P:
 i=int(e.get('instanceId'));o=old.get(i)
 if o is None:missing.append(i);continue
 x=mesh(e);y=mesh(o)
 if x and y and len(x[0])==len(y[0]):
  delta=np.max(abs(x[0]-y[0]));deltas.append((delta,i))
  if delta<.0001:same+=1
print('same geometry same ID',same,'deltas max',sorted(deltas,reverse=True)[:20],'unmatched',missing[:30]);print('parts changed total',sum(x>.0001 for x,i in deltas));print('removed oldids',sorted(set(old)-{int(e.get('instanceId')) for e in P})[:90])
