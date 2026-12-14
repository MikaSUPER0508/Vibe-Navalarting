from pathlib import Path
import xml.etree.ElementTree as E,collections,sys,json,numpy as np
sys.path.insert(0,'work/shaft_20261114');from native_geometry import mesh
p=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Save1.na');d=Path('work/petro_20261114');(d/'Save1_reference.na').write_bytes(p.read_bytes());r=E.parse(p);P=r.findall('./ship/part');print('parts',len(P),'types',collections.Counter(e.get('id') for e in P));print('ship',r.find('ship').attrib)
for g in r.findall('./ship/partGroups/group'):print('group',g.attrib)
allv=[];rows=[]
for e in P:
 q=mesh(e)
 if q is None:continue
 v,f=q;allv.append(v);rows.append(dict(id=e.get('id'),instanceId=e.get('instanceId'),lo=v.min(0).tolist(),hi=v.max(0).tolist(),v=v.tolist(),color=e.find('color').get('hex')))
print('bounds',np.vstack(allv).min(0),np.vstack(allv).max(0))
(d/'Save1_reference_parts.json').write_text(json.dumps(rows),'utf8')
for a in sorted(rows,key=lambda a:-a['hi'][2])[:30]:print(a['instanceId'],a['id'],np.round(a['lo'],3),np.round(a['hi'],3),a['color'])
