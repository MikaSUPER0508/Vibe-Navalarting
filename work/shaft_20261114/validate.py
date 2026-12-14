from pathlib import Path
import json,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
from native_geometry import mesh,volume
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
oldroot=E.parse(D/'input.na');newroot=E.parse(D/'candidate.na')
old={int(p.get('instanceId')):p for p in oldroot.findall('./ship/part')};new={int(p.get('instanceId')):p for p in newroot.findall('./ship/part')}
r=json.loads((D/'build_report.json').read_text('utf-8'));assert sha(D/'candidate.na')==r['sha256'] and sha(D/'input.na')==r['input_sha256']
added=set(new)-set(old);removed=set(old)-set(new);assert removed=={4581,4583} and len(added)==20<=40
assert len(new)==len(newroot.findall('./ship/part'))==4602
for i in old.keys()&new.keys():assert content(old[i])==content(new[i]),i
originalprops=oldroot.find('ship').attrib;props=newroot.find('ship').attrib
assert {k:v for k,v in originalprops.items() if k!='alwaysgeneratenewthumbnail'}=={k:v for k,v in props.items() if k!='alwaysgeneratenewthumbnail'}
og=oldroot.findall('./ship/partGroups/group');ng=newroot.findall('./ship/partGroups/group');assert len(ng)==len(og)+1
for a,b in zip(og,ng):
 assert {k:v for k,v in a.attrib.items() if k not in ['ids','primary']}=={k:v for k,v in b.attrib.items() if k not in ['ids','primary']}
 assert [int(i) for i in b.get('ids').split(',') if i]==[int(i) for i in a.get('ids').split(',') if i and int(i) not in removed]
 assert a.get('primary')==b.get('primary')
assert set(map(int,ng[-1].get('ids').split(',')))==added
assert len({g.get('hotkey') for g in ng})==len(ng)<=10
maxendpoint=0.;maxradius=0.;minimum=1e9;data={}
for p in r['parts']:
 i=p['instanceId'];e=new[i];assert i in added and e.get('id')=='0'
 d=e.find('data');assert d.get('upCurve')==d.get('downCurve')=='1' and d.get('frontSpread')==d.get('backSpread')=='0'
 assert 0<float(d.get('heightScale'))<=1 and d.get('heightOffset')=='0'
 for n in e:
  for k,value in n.attrib.items():
   if n.tag=='color' and k=='hex':continue
   try:x=float(value)
   except ValueError:continue
   assert np.isfinite(x) and abs(x-round(x,5))<1e-10
 v,f=mesh(e);minimum=min(minimum,volume(v,f));assert volume(v,f)>0
 endpoints=[np.array(p['front_center']),np.array(p['back_center'])];radii=[p['front_radius'],p['back_radius']]
 rings=[v[:24],v[24:]]
 for ring,point,radius in zip(rings,endpoints,radii):
  center=ring.mean(0);maxendpoint=max(maxendpoint,float(np.linalg.norm(center-point)))
  maxradius=max(maxradius,float(np.max(abs(np.linalg.norm(ring-center,axis=1)-radius))))
 data[(p['family'],p['side'],p['label'])]=dict(v=v,rings=rings,record=p)
assert maxendpoint<.00003 and maxradius<.00002
symmetry=0.
for (family,side,label),p in data.items():
 if side<0:continue
 mirror=p['v']*np.array([-1,1,1]);other=data[(family,-1,label)]['v'];dist=np.linalg.norm(mirror[:,None,:]-other[None,:,:],axis=2)
 symmetry=max(symmetry,float(dist.min(1).max()))
assert symmetry<.00003
gaps=[]
for family in ['outer','inner']:
 for side in [-1,1]:
  for j in [1,2]:
   a=data[(family,side,f'bearing sleeve {j}')];b=data[(family,side,f'bearing sleeve {j+1}')]
   pair=min(((x,y) for x in a['rings'] for y in b['rings']),key=lambda pair:np.linalg.norm(pair[0].mean(0)-pair[1].mean(0)))
   diff=np.linalg.norm(pair[0][:,None,:]-pair[1][None,:,:],axis=2).min(1).max();gaps.append(float(diff))
assert max(gaps)<.00004
joins=json.loads((D/'join_probe.json').read_text('utf-8'));overlaps=[]
for row in joins:
 hits=row['body_ray_hits'];overlap=min(row['original_front_distance'],hits[1])-hits[0];assert overlap>.2;overlaps.append(overlap)
render=json.loads((D/'after/after_render.json').read_text('utf-8'));assert render['sha256']==sha(D/'candidate.na')
out=dict(passed=True,input_sha256=sha(D/'input.na'),sha256=sha(D/'candidate.na'),input_parts=len(old),output_parts=len(new),new_parts=len(added),new_native_type_0=len(added),deleted_existing_ids=sorted(removed),original_parts_xml_exact=len(old)-len(removed),new_group='Propulsion shafts',hotkey=ng[-1].get('hotkey'),groups=len(ng),maximum_endpoint_serialization_error_m=maxendpoint,maximum_radius_serialization_error_m=maxradius,maximum_mirror_mesh_error_m=symmetry,maximum_shared_sleeve_ring_gap_m=max(gaps),minimum_shaft_hull_axis_overlap_m=min(overlaps),minimum_native_volume_m3=minimum,source_obj_sha256=r['source_obj_sha256'],source_scale=15,new_geometry_decimal_places=5,only_shafts_no_propellers_or_independent_struts=True,colors_from_source_UV=True,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
