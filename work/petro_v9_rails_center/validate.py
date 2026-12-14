from pathlib import Path
import sys,json,collections,copy,hashlib,xml.etree.ElementTree as E,numpy as np
from scipy.spatial import ConvexHull
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh,volume
base_root=E.parse(D/'input.na');out=E.parse(D/'candidate.na');B={int(e.get('instanceId')):e for e in base_root.findall('./ship/part')};C={int(e.get('instanceId')):e for e in out.findall('./ship/part')};report=json.loads((D/'build_report.json').read_text('utf8'));rails=json.loads((D/'railings.json').read_text('utf8'));assembly=set(report['recentered_ids']);new={p['instanceId'] for p in rails};sig=lambda e:[(n.tag,sorted(n.attrib.items())) for n in e.iter()]
assert set(C)==set(B)|new and len(C)==len(out.findall('./ship/part'))<=3000
for i in B:
 expected=copy.deepcopy(B[i])
 if i in assembly:expected.find('position').set('x','0')
 assert sig(expected)==sig(C[i]),('Unexpected change to existing part',i)
assert all(abs(float(C[i].find('position').get('x')))<1e-8 for i in assembly)
groups=collections.defaultdict(set)
for g in out.findall('./ship/partGroups/group'):
 ids={int(i) for i in g.get('ids').split(',') if i};assert ids<=set(C) and int(g.get('primary')) in ids;groups[g.get('name')]|=ids
assert len(out.findall('./ship/partGroups/group'))==10
deckids=(groups['Single main deck']|groups['Deck perimeter'])-new;deck=[];blue=[];footprints=[]
for i in deckids:
 v,f=mesh(C[i]);deck.extend(v[f]);footprints.append(Polygon(v[:,[0,2]]).convex_hull)
 if C[i].find('color').get('hex')=='687C88':blue.append(Polygon(v[:,[0,2]]).convex_hull)
deck=np.array(deck);blue=unary_union(blue).buffer(.0002);footprint=unary_union(footprints).buffer(.0002);xz=deck[:,:,[0,2]];low=xz.min(1);high=xz.max(1)
def top_y(x,z):
 hits=[]
 for j in np.flatnonzero(((low-.00001<=[x,z])&(high+.00001>=[x,z])).all(1)):
  a,b,c=xz[j];m=np.stack((b-a,c-a),axis=1)
  if abs(np.linalg.det(m))<1e-10:continue
  u,v=np.linalg.solve(m,np.array([x,z])-a)
  if u>=-.00001 and v>=-.00001 and u+v<=1.00001:hits.append(float((1-u-v)*deck[j,0,1]+u*deck[j,1,1]+v*deck[j,2,1]))
 assert hits,('No deck below post',x,z)
 return max(hits)
obstacles=[]
for i in assembly|groups['Gun foundations type 0']:
 v,f=mesh(C[i]);obstacles.append((i,v.min(0),v.max(0),ConvexHull(v).equations))
def collide(a,b,r):
 for i,lo,hi,eq in obstacles:
  if np.any(hi+r<np.minimum(a,b)) or np.any(lo-r>np.maximum(a,b)):continue
  slopes=eq[:,:3]@(b-a);offsets=eq[:,:3]@a+eq[:,3]-r;t0,t1=0.,1.;valid=True
  for slope,value in zip(slopes,offsets):
   if abs(slope)<1e-12:
    if value>0:valid=False;break
   elif slope>0:t1=min(t1,-value/slope)
   else:t0=max(t0,-value/slope)
  if valid and t0<=t1+1e-8:return i
 return None
axes={};heights=[];burials=[];axis_errors=[];collisions=[];blue_feet=0
for p in rails:
 e=C[p['instanceId']];assert e.get('id')=='0' and e.get('ignorePhysics')=='true';assert e.find('color').get('hex')=='5E6161';v,f=mesh(e);assert np.isfinite(v).all();assert abs(volume(v,f))>1e-9
 a,b=v[24:].mean(0),v[:24].mean(0);axes[p['instanceId']]=(a,b);error=max(np.linalg.norm(a-np.array(p['a'])),np.linalg.norm(b-np.array(p['b'])));axis_errors.append(error);assert error<.00001
 assert not (max(a[2],b[2])>102.4001 and min(a[2],b[2])<107.0999),('Rail over anchor opening',p['instanceId'])
 assert max(a[2],b[2])<=118.4001
 aa=a.copy()
 if p['kind']=='railing_post':
  assert abs(a[0]-b[0])+abs(a[2]-b[2])<.00001;true_y=top_y(a[0],a[2]);burial=true_y-a[1];burials.append(burial);heights.append(b[1]-a[1]);assert abs(burial-.025)<.00002
  disk=Point(a[[0,2]]).buffer(.0175);assert footprint.covers(disk),('Post foot extends outside deck',p['instanceId']);blue_feet+=int(blue.covers(disk))
  aa[1]+=.04
 hit=collide(aa,b,p['diameter']/2)
 if hit is not None:collisions.append(dict(rail=p['instanceId'],structure=hit))
assert not collisions,collisions
contacts=[]
for p in rails:
 if p['kind']!='railing_post':continue
 a,b=axes[p['instanceId']];levels=set()
 for q in rails:
  if q['kind']!='railing_bar' or q['run']!=p['run'] or q['side']!=p['side']:continue
  c,d=axes[q['instanceId']];direction=d[[0,2]]-c[[0,2]];t=np.clip((a[[0,2]]-c[[0,2]])@direction/max(direction@direction,1e-20),0,1);v=c+t*(d-c)
  if np.linalg.norm(v[[0,2]]-a[[0,2]])<.00002 and a[1]-.00002<=v[1]<=b[1]+.00002:levels.add(q['rail_height'])
 assert levels=={.35,.7,1.075},('Disconnected post and bars',p['instanceId'],levels);contacts.append(p['instanceId'])
star=E.parse(D/'五角星_原生5件'/'五角星_原生5件.napart');cp=star.find('customPart');star_parts=cp.findall('part');assert int(cp.get('Parts'))==len(star_parts)==5;star_v=[];polys=[];volumes=[]
for e in star_parts:
 assert e.get('id')=='701' and e.find('color').get('hex')=='FF0000';v=N.read701(e);assert np.isfinite(v).all() and N.volume(v)>1e-9;star_v.extend(v);polys.append(Polygon(v[:,[0,1]]).convex_hull);volumes.append(N.volume(v))
sv=np.array(star_v);lo,hi=sv.min(0),sv.max(0);union=unary_union(polys);assert union.geom_type=='Polygon' and len(union.interiors)==0;assert abs(sum(p.area for p in polys)-union.area)<1e-8
for j,a in enumerate('XYZ'):assert abs(float(cp.get('Size'+a))-(hi[j]-lo[j]))<1e-7 and abs(float(cp.get('Center'+a))-(hi[j]+lo[j])/2)<1e-7
assert abs(sum(volumes)-union.area*.04)<1e-7
result=dict(passed=True,total_parts=len(C),input_parts=len(B),original_parts_preserved=len(B)-len(assembly),original_parts_recentered=len(assembly),assembly_shift_x_m=report['shift_x'],all_other_original_fields_unchanged=True,rail_posts=report['rail_posts'],rail_bars=report['rail_bars'],posts_on_deck_and_connected_to_three_bars=len(contacts),posts_entirely_on_existing_blue_paint=blue_feet,post_burial_range_m=[min(burials),max(burials)],post_height_range_m=[min(heights),max(heights)],maximum_native_cylinder_axis_error_m=max(axis_errors),structure_collisions=collisions,anchor_mouths_clear=True,tip_clear=True,groups=10,star_parts=5,star_closed_solid=True,star_height_m=float(hi[1]-lo[1]),star_thickness_m=float(hi[2]-lo[2]),output_sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(result,indent=2),'utf8');print(json.dumps(result,indent=2))
