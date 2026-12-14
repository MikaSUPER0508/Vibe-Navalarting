from pathlib import Path
import sys,json,math,copy,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,Point,LineString,box
from shapely.ops import linemerge
from scipy.spatial import ConvexHull
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
root=E.parse(D/'input.na').getroot();ship=root.find('ship');parts={int(e.get('instanceId')):e for e in ship.findall('part')};members=collections.defaultdict(set)
for g in ship.findall('./partGroups/group'):
 for i in g.get('ids').split(','):
  if i:members[g.get('name')].add(int(i))
def fmt(x):
 if abs(x)<.00000005:return '0'
 return format(float(x),'.9g')

# Move the offset assembly as a unit; change X positions only, once per ID
# even where the user's custom selection group overlaps the named groups.
assembly=members['Superstructure']|members['Funnels'];offsets=np.array([float(parts[i].find('position').get('x')) for i in assembly]);shift=float(np.median(offsets));assert max(abs(offsets-shift))<.0001
for i in assembly:
 e=parts[i];p=e.find('position');p.set('x',fmt(float(p.get('x'))-shift))

# Read the actual finished deck, including the faired V8 bow and accepted
# stern. The stanchion baseline is inset .18 m as in St Vincent V4.
deck_ids=members['Single main deck']|members['Deck perimeter'];deck_mesh=[];rows=[]
for i in deck_ids:
 v,f=mesh(parts[i]);deck_mesh.append(v[f]);rows.extend(v.tolist())
rows=np.array(rows);order=rows[np.argsort(rows[:,2])];clusters=[]
for p in order:
 if not clusters or p[2]-np.mean(np.array(clusters[-1])[:,2])>.00018:clusters.append([p])
 else:clusters[-1].append(p)
nodes=[]
for c in clusters:
 c=np.array(c);z=float(np.mean(c[:,2]));w=float(max(abs(c[:,0])));y=float(c[:,1].max());nodes.append((z,w,y))
nodes=np.array(nodes);zs=nodes[:,0];widths=nodes[:,1];ys=nodes[:,2]
outline=Polygon([(w,z) for z,w,y in nodes]+[(-w,z) for z,w,y in nodes[::-1]]).buffer(0)
assert outline.geom_type=='Polygon' and outline.is_valid
guide=outline.buffer(-.18,join_style=2);right=guide.boundary.intersection(box(0.,-130.,100.,130.))
if right.geom_type=='MultiLineString':right=linemerge(right)
assert right.geom_type=='LineString'
if right.coords[0][1]>right.coords[-1][1]:right=LineString(list(right.coords)[::-1])
cuts=box(-100,102.4,100,107.1).union(box(-100,118.4,100,130.));open_guide=right.difference(cuts)
runs=[open_guide] if open_guide.geom_type=='LineString' else list(open_guide.geoms);runs=sorted(runs,key=lambda r:r.bounds[1]);tri=np.concatenate(deck_mesh);xz=tri[:,:,[0,2]];tlo=xz.min(1);thi=xz.max(1)
def deck_y(x,z):
 ids=np.flatnonzero(((tlo-[.00001,.00001]<=[x,z])&(thi+[.00001,.00001]>=[x,z])).all(1));hits=[]
 for i in ids:
  a,b,c=xz[i];matrix=np.stack((b-a,c-a),axis=1)
  if abs(np.linalg.det(matrix))<1e-10:continue
  u,v=np.linalg.solve(matrix,np.array([x,z])-a)
  if u>=-.00001 and v>=-.00001 and u+v<=1.00001:hits.append(float((1-u-v)*tri[i,0,1]+u*tri[i,1,1]+v*tri[i,2,1]))
 if not hits:raise ValueError(('Railing foot has no deck',x,z))
 return max(hits)
def rdp(points,tol):
 points=np.array(points)
 if len(points)<=2:return points
 delta=points[-1]-points[0];length=delta@delta
 t=np.clip((points-points[0])@delta/max(length,1e-20),0,1);distance=np.linalg.norm(points-points[0]-t[:,None]*delta,axis=1);k=int(np.argmax(distance))
 if distance[k]<=tol:return points[[0,-1]]
 return np.vstack((rdp(points[:k+1],tol)[:-1],rdp(points[k:],tol)))
raw=[]
for run in runs:
 coords=np.array(run.coords)
 if coords[0,1]>coords[-1,1]:coords=coords[::-1]
 # Preserve the deck sheer in the same 3-D fit as its horizontal outline.
 dense=[]
 for a,b in zip(coords,coords[1:]):
  n=max(1,int(math.ceil(np.linalg.norm(b-a)/2.)))
  for t in np.linspace(0,1,n+1)[:-1]:
   x,z=(1-t)*a+t*b;dense.append([x,deck_y(x,z),z])
 x,z=coords[-1];dense.append([x,deck_y(x,z),z]);raw.append(np.array(dense))
def subdivide(points,limit=12.):
 result=[]
 for a,b in zip(points,points[1:]):
  n=max(1,int(math.ceil(np.linalg.norm(b-a)/limit)))
  result.extend((1-t)*a+t*b for t in np.linspace(0,1,n+1)[:-1])
 return np.vstack((result,points[-1]))
def sample_polyline(p,spacing=3.):
 lengths=np.linalg.norm(np.diff(p,axis=0),axis=1);s=np.r_[0,np.cumsum(lengths)];n=max(1,round(s[-1]/spacing));d=np.linspace(0,s[-1],n+1);return np.array([[np.interp(t,s,p[:,k]) for k in range(3)] for t in d]),float(s[-1]/n)
budget=3000-len(parts);choice=None
for tolerance in [.01,.015,.02,.025,.03,.04,.05,.06,.075,.09]:
 simplified=[subdivide(rdp(p,tolerance)) for p in raw];post_lists=[sample_polyline(p) for p in simplified];posts=sum(2*len(q) for q,s in post_lists);bars=sum(6*(len(p)-1) for p in simplified)
 if posts+bars<=budget:choice=(tolerance,simplified,post_lists,posts,bars);break
assert choice is not None,('Insufficient rail budget',budget)
tolerance,simplified,post_lists,planned_posts,planned_bars=choice

# Match St Vincent's continuous convex-body clearance check against the
# recentered original structure and gun pedestals, not a few point probes.
obstacles=[]
for i in assembly|members['Gun foundations type 0']:
 m=mesh(parts[i])
 if m is None:continue
 v,f=m
 try:equations=ConvexHull(v).equations
 except Exception:continue
 obstacles.append((i,v.min(0),v.max(0),equations))
def clashes(a,b,radius):
 lo=np.minimum(a,b);hi=np.maximum(a,b)
 for i,ol,oh,eq in obstacles:
  if np.any(oh+radius<lo) or np.any(ol-radius>hi):continue
  slopes=eq[:,:3]@(b-a);offset=eq[:,:3]@a+eq[:,3]-radius;t0,t1=0.,1.;valid=True
  for slope,value in zip(slopes,offset):
   if abs(slope)<1e-12:
    if value>0:valid=False;break
   elif slope>0:t1=min(t1,-value/slope)
   else:t0=max(t0,-value/slope)
  if valid and t0<=t1+1e-8:return i
 return None
new=[];skipped=[];post_samples=[];startid=max(parts)+1
def cylinder(a,b,diameter,kind,**meta):
 a,b=np.array(a,float),np.array(b,float);direction=b-a;length=np.linalg.norm(direction)
 if length<1e-6:return
 unit=direction/length;x=-math.degrees(math.asin(float(np.clip(unit[1],-1,1))));y=math.degrees(math.atan2(unit[0],unit[2]));i=startid+len(new);e=E.Element('part',id='0',instanceId=str(i),ignorePhysics='true');E.SubElement(e,'data',length=fmt(length),height=fmt(diameter),frontWidth=fmt(diameter),backWidth=fmt(diameter),frontSpread='0',backSpread='0',upCurve='1',downCurve='1',heightScale='1',heightOffset='0');E.SubElement(e,'position',**{k:fmt(v) for k,v in zip('xyz',(a+b)/2)});E.SubElement(e,'rotation',x=fmt(x%360),y=fmt(y%360),z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex='5E6161',gloss='20');E.SubElement(e,'armor',value='5');ship.insert(list(ship).index(ship.find('partGroups')),e);new.append(dict(instanceId=i,kind=kind,a=a.tolist(),b=b.tolist(),diameter=diameter,**meta))
for r,(line,(samples,spacing)) in enumerate(zip(simplified,post_lists)):
 for j,p in enumerate(samples):
  x,base_y,z=p;y=deck_y(x,z)
  for side in [-1,1]:
   if side==-1 and abs(x)<.001:continue
   a=np.array([side*x,y-.025,z]);b=np.array([side*x,base_y+1.075,z]);hit=clashes(a+[0,.04,0],b,.0175)
   if hit is not None:skipped.append(dict(kind='post',point=p.tolist(),side=side,structure=hit));continue
   cylinder(a,b,.035,'railing_post',run=r,side=side,deck_y=y,nominal_spacing=spacing);post_samples.append([side*x,y,z])
 for j,(a,b) in enumerate(zip(line,line[1:])):
  for height in [.35,.7,1.075]:
   for side in [-1,1]:
    aa=a*[side,1,1]+[0,height,0];bb=b*[side,1,1]+[0,height,0];hit=clashes(aa,bb,.009)
    if hit is not None:skipped.append(dict(kind='rail',run=r,segment=j,height=height,side=side,structure=hit));continue
    cylinder(aa,bb,.018,'railing_bar',run=r,side=side,rail_height=height)
deck_group=next(g for g in ship.findall('./partGroups/group') if g.get('name')=='Deck perimeter');deck_group.set('ids',deck_group.get('ids')+','+','.join(str(p['instanceId']) for p in new))
ship.set('description','Petropavlovsk V9 | centered original superstructure | St Vincent style deck railings | V8 hull preserved');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'railings.json').write_text(json.dumps(new,ensure_ascii=False),'utf8');np.savez_compressed(D/'deck_outline.npz',nodes=nodes,outline=np.array(outline.exterior.coords),guide=np.array(guide.exterior.coords));report=dict(parts=len(parts)+len(new),input_parts=len(parts),recentered_parts=len(assembly),recentered_ids=sorted(assembly),shift_x=-shift,rail_posts=sum(p['kind']=='railing_post' for p in new),rail_bars=sum(p['kind']=='railing_bar' for p in new),rail_total=len(new),rail_ids=[p['instanceId'] for p in new],railing_guide_tolerance_m=tolerance,post_height_nominal=1.1,post_spacing_m=[s for q,s in post_lists],post_diameter=.035,bar_diameter=.018,rail_heights=[.35,.7,1.075],anchor_openings_clear_z=[102.4,107.1],bow_clear_z=118.4,skipped_for_structure=skipped,post_samples=post_samples,input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),output_sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),game_runtime_test=False)
assert report['parts']<=3000
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if not k.endswith('_ids') and k not in ['post_samples','skipped_for_structure']},indent=2));print('Skipped',len(skipped))
