from pathlib import Path
from itertools import chain
from copy import deepcopy
from collections import Counter
import hashlib, json, sys, xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon, Point
from shapely.strtree import STRtree

HERE=Path(__file__).resolve().parent
PROJ=HERE.parents[2]
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh,rotation,fmt
STOCK=np.load(PROJ/'work/schlieffen_v17_upper/stock.npz')
AFT=json.loads((PROJ/'work/工作07_5000/aft/manifest.json').read_text('utf-8'))['parts']
SPAN={1293:2,1294:4,1295:10,1299:2,1300:4,1301:10}

def vec(p,tag):return np.array([float(p.find(tag).get(k)) for k in 'xyz'])
def setvec(p,tag,v):
 for k,val in zip('xyz',v): p.find(tag).set(k,fmt(val,8))
def axes(p):return rotation(p.find('rotation')) @ np.diag(vec(p,'scale'))
def ends(p):
 t=int(p.get('id'));c=vec(p,'position');v=axes(p)[:,2]*SPAN[t]/2;return np.array([c-v,c+v])
def flip(p):
 a=vec(p,'rotation');setvec(p,'rotation',[-a[0],(a[1]+180)%360,-a[2]])

def deck_index(parts):
 tris=[];polys=[]
 for p in parts.values():
  v=mesh(p)
  if v is None:continue
  pts,faces=v
  if pts[:,1].max()<3.0:continue
  for tri in pts[faces]:
   n=np.cross(tri[1]-tri[0],tri[2]-tri[0]);
   if n[1]<=.4*np.linalg.norm(n) or n[1]<1e-9:continue
   poly=Polygon(tri[:,[0,2]]);
   if poly.area>1e-8:polys.append(poly);tris.append(tri)
 return STRtree(polys),np.array(tris)

def choose_direction(p,tree,surface,force=None):
 c=vec(p,'position');m=axes(p);half=SPAN[int(p.get('id'))]/2
 # On long exposed walkways the inward brace should remain over the deck even at a turn.
 def score(s):
  hits=[];clear=[]
  for z in np.linspace(-half,half,5):
   for x in (.22,.38,.65):
    pos=c+m@[-x*s,0,z];ids=tree.query(Point(pos[0],pos[2]),predicate='intersects');d=4.
    if len(ids):
     t=surface[ids];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);y=t[:,0,1]-(n[:,0]*(pos[0]-t[:,0,0])+n[:,2]*(pos[2]-t[:,0,2]))/n[:,1];d=float(abs(y-pos[1]).min())
    hits.append(d<.18);clear.append(max(0,1-d/.8))
  return (sum(hits),round(sum(clear),1))
 a,b=score(1),score(-1)
 if force is not None:
  reverse=np.dot(-m[:,0],force)<0
 elif a[0]!=b[0]:reverse=b[0]>a[0]
 elif abs(a[1]-b[1])>.4:reverse=b[1]>a[1]
 else:
  # Deck centroids for athwartship fore/aft rail ends, measured between the adjoining native runs.
  if c[1]>20:z0=-20.45
  elif 18<c[1]<19:z0=-16.7 if c[2]<-12 else -7.4
  elif c[2]>20:z0=27.8
  else:z0=-13.6
  reference=np.array([-c[0],0,z0-c[2]])
  if abs(m[0,0])>.6:reference=np.array([-c[0],0,0])
  reverse=np.dot(-m[:,0],reference)<0
 if reverse:flip(p)
 return bool(reverse),[list(a),list(b)]

def apply(input_path,output_path):
 tree=E.parse(input_path);ship=tree.find('ship');parts={int(p.get('instanceId')):p for p in ship.findall('part')};pg=ship.find('partGroups');groups={g:set(map(int,g.get('ids').split(','))) for g in pg.findall('group')};source_count=len(parts);review=[];mismatch=[];converted={};newids=[];removed=[];plans=[]
 index,ts=deck_index(parts);max_endpoint=0.
 for i,p in parts.items():
  t=int(p.get('id'))
  if t not in (1299,1300,1301):continue
  if not converted:sample=deepcopy(p)
  old=ends(p);p.set('id',str(t-6));c=vec(p,'position');force=np.array([-np.sign(c[0]),0.,0.]) if 10179<=i<=10238 or 11867<=i<=11910 else None
  reversed_,scores=choose_direction(p,index,ts,force);new=ends(p);expected=new[::-1] if reversed_ else new;err=float(np.linalg.norm(expected-old,axis=1).max());max_endpoint=max(max_endpoint,err);assert err<.00001,(i,err)
  converted[i]=[t,t-6,reversed_];review.append([i,*scores]);
 if not converted:sample=deepcopy(next(p for p in parts.values() if p.get('id')=='1293'))
 def round_ends(i):
  v=mesh(parts[i])[0];return np.array([v[:24].mean(0),v[24:].mean(0)])
 def emit(a,b,height,reference,force):
  nonlocal newids
  p=deepcopy(sample);i=68000+len(newids);assert i not in parts;newids.append(i);p.set('instanceId',str(i));p.set('id','1293');p.find('color').attrib=parts[reference].find('color').attrib.copy();p.find('armor').attrib=parts[reference].find('armor').attrib.copy();d=b-a;L=np.linalg.norm(d);heading=np.degrees(np.arctan2(d[0],d[2]));pitch=-np.degrees(np.arctan2(d[1],np.hypot(d[0],d[2])));setvec(p,'position',(a+b)/2);setvec(p,'rotation',[pitch,heading,0]);setvec(p,'scale',[1,height/1.0435,L/2]);
  if np.dot(-axes(p)[:,0],force)<0:flip(p)
  ship.insert(list(ship).index(pg),p);parts[i]=p;plans.append([i,a.tolist(),b.tolist()]);
  for group,ids in groups.items():
   if reference in ids:ids.add(i)
 # On sloping stairs, place the two posts onto the actual first and last tread and scale the braces across its width.
 for side in (-1,1):
  for level,(left,right) in enumerate(((42087,42088),(42091,42092))):
   treadids=[i for i in AFT['stair_tread'] if side*np.mean(mesh(parts[i])[0][:,0])>0 and ((np.mean(mesh(parts[i])[0][:,2])<-31)==(level==0))];treads=sorted([mesh(parts[i])[0] for i in treadids],key=lambda v:v[:,1].max());assert len(treads)==8
   for boundary in (0,1):
    x=side*(np.abs(treads[0][:,0]).min()+.025 if boundary==0 else np.abs(treads[0][:,0]).max()-.025);a,b=[np.array([x,v[:,1].max()-.003,v[:,2].mean()]) for v in (treads[0],treads[-1])];reference=(42134,42146,42144,42156)[2*level+boundary]-(side<0);emit(a,b,.89,reference,np.array([(1-2*boundary)*side,0,0]));
  # The two independent landing levels have six straight runs per side, including returns at the stair mouth.
  for i in (42164,42166,42172,42174,42206,42210):
   j=i-(side<0);a,b=round_ends(j);substrate=10.368 if i not in (42172,42174) else 12.768;a[1]=substrate;b[1]=substrate
   if abs(a[0]-b[0])>2*abs(a[2]-b[2]):force=np.array([0,0,-1 if i in (42172,42206) else 1])
   else:force=np.array([-side,0,0]);
   emit(a,b,.80,j,force)
 for i in AFT['stair_handrail']:
  assert i in parts;ship.remove(parts.pop(i));removed.append(i)
 for group,ids in groups.items():
  before=[int(e) for e in group.get('ids').split(',')];ids.difference_update(removed);group.set('ids',','.join(map(str,[i for i in before if i in ids]+sorted(ids-set(before)))));
 E.indent(tree,space='  ');tree.write(output_path,encoding='utf-8',xml_declaration=True);read={int(p.get('instanceId')):p for p in E.parse(output_path).findall('ship/part')};assert len(read)==source_count-len(removed)+len(newids);assert not any(p.get('id') in ('1296','1297','1298','1299','1300','1301','1304','1305','1306','1307','1309','1311') for p in read.values());after={i:ends(p) for i,p in read.items() if int(p.get('id')) in (1293,1294,1295)};
 for i,a,b in plans:
  calc=after[i];target=np.array([a,b]);max_endpoint=max(max_endpoint,min(np.linalg.norm(calc-target,axis=1).max(),np.linalg.norm(calc[::-1]-target,axis=1).max()));
 assert max_endpoint<.00001
 return dict(input_sha256=hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),sha256=hashlib.sha256(Path(output_path).read_bytes()).hexdigest(),total=len(read),converted=converted,new=newids,removed=removed,proof_endpoint_max_m=max_endpoint,supported_rail_counts=dict(Counter(p.get('id') for p in read.values() if int(p.get('id')) in (1293,1294,1295))),asset_support_foot_x_m={k:float(STOCK[str(k)].reshape(-1,3)[:,0].min()) for k in (1293,1294,1295)},landings_stairs=plans,deck_direction_scores=review)

if __name__=='__main__':
 inp,out=(Path(sys.argv[1]),Path(sys.argv[2])) if len(sys.argv)>2 else (HERE.parent/'upper/upper.na',HERE/'branch.na');r=apply(inp,out);(HERE/'report.json').write_text(json.dumps(r,indent=2),'utf-8');print({k:v for k,v in r.items() if k not in ('converted','new','removed','landings_stairs','deck_direction_scores')})

