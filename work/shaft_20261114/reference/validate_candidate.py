from pathlib import Path
import json,hashlib,math,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;W=D.parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
refs=json.loads((D/'shaft_profiles.json').read_text('utf-8'))
build=json.loads((W/'build_report.json').read_text('utf-8'))
oldroot=E.parse(W/'input.na');newroot=E.parse(W/'candidate.na')
old={int(e.get('instanceId')):e for e in oldroot.findall('./ship/part')};new={int(e.get('instanceId')):e for e in newroot.findall('./ship/part')}
def content(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(content(c) for c in e)
assert set(old)-set(new)=={4581,4583}
assert old[4581].get('id')=='49' and old[4583].get('id')=='87'
added=set(new)-set(old);assert len(added)==20 and len(new)==4602
assert all(content(old[i])==content(new[i]) for i in old.keys()&new.keys())
assert len(old.keys()&new.keys())==4582
def rotation(e):
 x,y,z=[math.radians(float(e.find('rotation').get(k))) for k in 'xyz']
 rx=np.array([[1,0,0],[0,math.cos(x),-math.sin(x)],[0,math.sin(x),math.cos(x)]])
 ry=np.array([[math.cos(y),0,math.sin(y)],[0,1,0],[-math.sin(y),0,math.cos(y)]])
 rz=np.array([[math.cos(z),-math.sin(z),0],[math.sin(z),math.cos(z),0],[0,0,1]])
 return ry@rx@rz
def actual(e):
 d=e.find('data');f=lambda k:float(d.get(k));L,H,fw,bw=f('length'),f('height'),f('frontWidth'),f('backWidth')
 assert min(L,H,fw,bw)>0
 assert f('frontSpread')==f('backSpread')==f('heightOffset')==0
 assert f('upCurve')==f('downCurve')==1 and 0<f('heightScale')<=1
 assert all(float(e.find('scale').get(k))==1 for k in 'xyz')
 r=rotation(e);c=np.array([float(e.find('position').get(k)) for k in 'xyz'])
 centers=[c+r@np.array([0,0,L/2]),c+r@np.array([0,0,-L/2])]
 radii=[fw/2,bw/2];yradii=[H*f('heightScale')/2,H/2]
 assert max(abs(np.array(radii)-yradii))<6e-6
 ring=[]
 for front in [True,False]:
  for i in range(24):
   t=i*math.pi/12;ring.append(c+r@np.array([math.sin(t)*(fw if front else bw)/2,math.cos(t)*H/2*(f('heightScale') if front else 1),(L/2 if front else -L/2)]))
 return np.array(centers),np.array(radii),np.array(ring)
details=[];mesh={};maxend=maxradius=maxaxis=0.
for assembly in build['assemblies']:
 family,side=assembly['family'],assembly['side'];s=refs['families'][family]['symmetric_positive'];mirror=np.array([side,1,1]);axis=np.array(s['toward_bow_axis'])*mirror;front=np.array(s['thin_front_center'])*mirror
 def project(v):
  v=np.array(v)*mirror;return front+axis*np.dot(v-front,axis)
 rings=[(project(r['center']),r['radius_mean']) for r in s['fairing_rings_aft_to_front']]
 end=project(s['bare_shaft_end_at_screw_plane']);radius=s['thin_radius_m']
 expected=[([rings[3][0]-axis*.02,front],[radius,radius]),([rings[0][0],rings[1][0]],[rings[0][1],rings[1][1]]),([rings[2][0],rings[1][0]],[rings[2][1],rings[1][1]]),([rings[3][0],rings[2][0]],[rings[3][1],rings[2][1]]),([end,rings[0][0]+axis*.02],[radius,radius])]
 assert len(assembly['ids'])==5
 for j,(i,(expc,expr)) in enumerate(zip(assembly['ids'],expected)):
  e=new[i];assert i in added and e.get('id')=='0';c,r,v=actual(e)
  # Expected front/back here are built independently from source circle rings.
  enderr=float(np.linalg.norm(c-np.array(expc),axis=1).max());raderr=float(abs(r-np.array(expr)).max());off=float(np.linalg.norm((c-front)-np.outer((c-front)@axis,axis),axis=1).max())
  assert enderr<2e-5,(i,enderr,c,expc)
  assert raderr<4e-6,(i,raderr)
  assert off<2e-5,(i,off)
  maxend=max(maxend,enderr);maxradius=max(maxradius,raderr);maxaxis=max(maxaxis,off)
  assert e.find('color').get('hex') in ['5E513E','5A4C3A','635544','5D4F3E']
  for n in e:
   if n.tag not in ['data','position','rotation','scale']:continue
   for value in n.attrib.values():
    f=float(value);assert math.isfinite(f) and abs(f-round(f,5))<1e-10
  mesh[(family,side,j)]=v
  details.append(dict(instanceId=i,family=family,side=side,segment_index=j,maximum_source_projected_endpoint_error_m=enderr,maximum_source_radius_error_m=raderr,maximum_centerline_perpendicular_error_m=off))
symerr=0.
for family in ['outer','inner']:
 for j in range(5):
  a=mesh[(family,-1,j)]*np.array([-1,1,1]);b=mesh[(family,1,j)]
  distance=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2).min(1).max();symerr=max(symerr,float(distance))
assert symerr<2e-5,symerr
og=oldroot.findall('./ship/partGroups/group');ng=newroot.findall('./ship/partGroups/group');assert len(ng)==len(og)+1
for a,b in zip(og,ng):
 expected=[str(i) for i in map(int,a.get('ids').split(',')) if i not in {4581,4583}]
 assert b.get('ids').split(',')==expected
 assert {k:v for k,v in a.attrib.items() if k!='ids'}=={k:v for k,v in b.attrib.items() if k!='ids'}
assert set(map(int,ng[-1].get('ids').split(',')))==added
assert ng[-1].get('hotkey')=='8'
out=dict(passed=True,input_sha256=sha(W/'input.na'),candidate_sha256=sha(W/'candidate.na'),source_obj_sha256=refs['source_sha256'],source_scale=15,input_parts=len(old),output_parts=len(new),added_parts=20,added_all_native_type_0=True,removed_instances=[4581,4583],removed_types=['49','87'],retained_original_parts_xml_exact=4582,no_propeller_blades_or_independent_supports_added=True,maximum_source_projected_endpoint_error_m=maxend,maximum_source_radius_error_m=maxradius,maximum_centerline_perpendicular_error_m=maxaxis,maximum_mirrored_actual_native_surface_vertex_error_m=symerr,old_groups_preserved_with_removed_members_only=True,new_shaft_group_count=20,new_shaft_group_hotkey='8',all_new_geometry_five_decimal_places=True,details=details,game_runtime_test=False)
(D/'independent_validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps({k:v for k,v in out.items() if k!='details'},indent=2))
