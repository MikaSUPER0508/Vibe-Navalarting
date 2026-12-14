from pathlib import Path
import sys,json,numpy as np,xml.etree.ElementTree as E,collections
sys.path.insert(0,'work/shaft_20261114');from native_geometry import mesh
D=Path('work/petro_v2_3000');P=E.parse(D/'input.na').findall('./ship/part');old=E.parse('work/petro_20261114/candidate.na');meta={p['instanceId']:p for p in json.loads(Path('work/petro_20261114/parts.json').read_text('utf8'))};out=collections.defaultdict(list)
for e in P:
 i=int(e.get('instanceId'));o=old.find(f"./ship/part[@instanceId='{i}']");m=meta.get(i,{})
 if o is not None:
  a,b=mesh(e),mesh(o)
  if a and b:
   if np.max(abs(a[0]-b[0]))>.0001:out[m.get('group')].append((i,(a[0]-b[0]).mean(0).round(4).tolist()))
 else:print('added',i,E.tostring(e,encoding='unicode'))
for k,v in out.items():print(k,len(v),'examples',v[:4])
removed=set(meta)-{int(p.get('instanceId')) for p in P}
print('removed groups',dict(collections.Counter(meta[i]['group'] for i in removed)))
print('removed labels',[(i,meta[i]['label']) for i in sorted(removed)])
print('gun XML',[(e.get('instanceId'),e.find('position').attrib,e.find('rotation').attrib,e.find('scale').attrib) for e in P if e.get('id')=='35616'])
