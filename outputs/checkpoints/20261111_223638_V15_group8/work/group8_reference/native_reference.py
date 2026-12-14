from pathlib import Path
import xml.etree.ElementTree as E, json, hashlib, collections, sys
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
P=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/HMS Invincible.na')
src=E.parse(R/'work/group8_v15/input.na');old={p['instanceId']:p for p in json.loads((R/'work/group8_v15/previous_parts.json').read_text('utf8'))}
group=next(g for g in src.findall('./ship/partGroups/group') if g.get('hotkey')=='8');ids=set(map(int,group.get('ids').split(',')))
parts=src.findall('./ship/part');cat=collections.Counter();mov=collections.Counter();bounds=[]
for e in parts:
 i=int(e.get('instanceId'))
 if i not in ids:continue
 p=old.get(i,{});cat[p.get('category','unknown')]+=1
 pos=[float(e.find('position').get(k)) for k in 'xyz'];mov[tuple(pos)]+=1
 if e.get('id')=='701':
  d=e.find('vertexData');v=np.array([[float(d.get(k+a)) for a in 'xyz'] for k in ['a','b','c','d','i','ii','iii','iv']]);v=v*np.array([float(e.find('scale').get(k)) for k in 'xyz'])+pos;bounds.append([v.min(0).tolist(),v.max(0).tolist()])
inv=E.parse(P);counts=collections.Counter(e.get('id') for e in inv.findall('./ship/part'));native=[]
for e in inv.findall('./ship/part'):
 if e.get('id')!='0':continue
 data={k:float(v) for k,v in e.find('data').attrib.items()};pos={k:float(v) for k,v in e.find('position').attrib.items()};rot={k:float(v) for k,v in e.find('rotation').attrib.items()};scale={k:float(v) for k,v in e.find('scale').attrib.items()}
 if pos['y']>7 and abs(pos['z'])<75:
  native.append(dict(instanceId=e.get('instanceId'),data=data,position=pos,rotation=rot,scale=scale,color=e.find('color').attrib))
result=dict(input_sha256=hashlib.sha256((R/'work/group8_v15/input.na').read_bytes()).hexdigest(),parts=len(parts),group8_member_count=len(ids),present_group8_members=sum(int(e.get('instanceId')) in ids for e in parts),group8_category_counts=cat,group8_position_counts=[dict(position=k,count=v) for k,v in mov.most_common()],group8_bounds=[np.array(bounds)[:,0,:].min(0).tolist(),np.array(bounds)[:,1,:].max(0).tolist()],invincible_sha256=hashlib.sha256(P.read_bytes()).hexdigest(),invincible_part_id_counts=counts,invincible_upper_native_hulls=native)
(D/'inspection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
print(json.dumps({k:v for k,v in result.items() if k!='invincible_upper_native_hulls'},ensure_ascii=False,indent=2));print('upper hull samples',len(native));print(json.dumps(native[:15],indent=2))
