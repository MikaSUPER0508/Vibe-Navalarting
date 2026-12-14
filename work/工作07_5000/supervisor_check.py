from pathlib import Path
import sys, xml.etree.ElementTree as E, json, hashlib
import numpy as np
from shapely.geometry import Polygon,MultiPoint,Point
from shapely.ops import unary_union
from shapely.strtree import STRtree
from collections import defaultdict,Counter
w=Path(__file__).resolve().parent
sys.path.insert(0,'NavalArt_Agent_Kit/navalart-native-shipwright/scripts');from native_geometry import mesh,rotation,volume,ray_hits,F
stock={};
for path in [Path('work/schlieffen_v17_upper/stock.npz'),w/'funnels/stock.npz']:
 z=np.load(path);stock.update({k:z[k] for k in z.files})
for f in (w/'funnels').glob('stock*.npy'):stock[f.stem[5:]]=np.load(f)
def tr(p):
 g=mesh(p)
 if g is not None:return g[0][g[1]]
 if p.get('id') not in stock:return None
 arr=stock[p.get('id')];sv=lambda t:np.array([float(p.find(t).get(k)) for k in 'xyz']);return (arr*sv('scale'))@rotation(p.find('rotation')).T+sv('position')
def polys(t):return unary_union([p for a in t if (p:=Polygon(a[:,[0,2]])).area>1e-10])
def parts(path):return {int(p.get('instanceId')):p for p in E.parse(path).findall('./ship/part')}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
orig=parts(next((w/'input').glob('Sch*.na'))); manifest=json.loads((w/'aft/manifest.json').read_text()); am=manifest['parts']; fum=json.loads((w/'funnels/geometry.json').read_text()); fm={int(k):v for k,v in fum['types'].items()};roles=json.loads((w/'forward/roles.json').read_text());roles={int(k):v for k,v in roles.items()}; data=np.load('work/schlieffen_v17_upper/reference.npz')

def forward_check(parts):
 top=defaultdict(list)
 for i,p in parts.items():
  pos=p.find('position'); z=float(pos.get('z')); y=float(pos.get('y'))
  if not (13<z<57 and y>7):continue
  if p.get('id') not in ('0','701'):continue
  tris=tr(p); flat=tris[np.ptp(tris[:,:,1],axis=1)<.000001];
  for h in np.unique(np.round(flat[:,0,1],5)):
   ts=flat[abs(flat[:,0,1]-h)<.00001]; ts=ts[np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0])[:,1]>1e-9]
   if len(ts):top[round(h,4)].append((i,polys(ts)))
 overlaps=[]
 for h,it in top.items():
  tree=STRtree([p for i,p in it]);
  for j,(i,p) in enumerate(it):
   for k in tree.query(p,predicate='intersects'):
    if j>=k:continue
    m,q=it[k];a=p.intersection(q).area
    if a>.002 and (i>=30000 or m>=30000):overlaps.append((i,m,h,round(a,5)))
 print('new upward-facing coincident surfaces >.002m2', sorted(overlaps,key=lambda t:-t[3])[:40], 'sum',sum(x[3] for x in overlaps)); print('forward role counts', Counter(roles.values()));

def aft_check(parts):
 ref=data['gsb038_schlieffen_1944_midback_59__26'];ts=ref[(abs(ref[:,:,1]-12.7785)<.000001).all(1)];ts=ts[(ts[:,:,2].max(1)<-20.)&(ts[:,:,2].min(1)>-35)&(np.abs(ts[:,:,0]).max(1)<7)];reference=polys(ts)
 floor=unary_union([MultiPoint(tr(parts[i])[:,:,[0,2]].reshape(-1,2)).convex_hull for i in am['wood_walkway']]);wall=unary_union([MultiPoint(tr(parts[i])[:,:,[0,2]].reshape(-1,2)).convex_hull for i in am['bulwark']]);print('aft deck',round(floor.area,4),round(reference.area,4),'outboard / missing',round(floor.difference(reference).area,6),round(reference.difference(floor).area,6),'wall overlap',round(floor.intersection(wall).area,6))
 for side in (-1,1):
  # Bodies at one meter over each of the 16 treads must not occupy any of the stair walking area.
  cnt=0;hits=[]
  for i in am['stair_tread']:
   t=tr(parts[i]);ctr=t.reshape(-1,3).min(0)*.5+t.reshape(-1,3).max(0)*.5
   if side*ctr[0]<0:continue
   for dx in (-.2,0,.2):
    pt=ctr+[dx,0,0]; y=pt[1]+1.28;pto=Point(pt[0],pt[2]);cnt+=1
    for j in am['aft_deckhouse']+am['bulwark']+am['platform_substrate']+am['wood_walkway']:
     cv=tr(parts[j]).reshape(-1,3)
     if cv[:,1].min()<y<cv[:,1].max() and MultiPoint(cv[:,[0,2]]).convex_hull.covers(pto):hits.append([i,j]);
  print('aft stair clearance',side,cnt,'blocked',hits)

def fun_check(parts):
 for s in ('fore','aft'):
  shelf=np.concatenate([tr(parts[i]) for i,r in fm.items() if r==s+' vent shelf']);top=shelf[shelf[:,:,1].min(1)>23.0379];region=polys(top);clear=[];stands=[];over=[]
  for i,r in fm.items():
   if r!=s+' hollow vent':continue
   t=tr(parts[i]);vs=t.reshape(-1,3);ctr=(vs.min(0)+vs.max(0))*.5; shape=polys(t); hit=ray_hits([ctr[0],24,ctr[2]],[0,-1,0],t);clear.append(not len(hit));stands.append(vs[:,1].min()-23.038);over.append(shape.difference(region).area)
  print(s,'vents',len(clear),'open',sum(clear),'feet on shelf level max m',max(abs(x) for x in stands),'inward unsupported plan area max m2',max(over),'sum',sum(over))
if __name__=='__main__':
 for stage,fn,func in [('aft',w/'aft/candidate.na',aft_check),('funnels',w/'funnels/candidate.na',fun_check),('forward',w/'forward/candidate.na',forward_check)]:
  path=Path(sys.argv[1]) if len(sys.argv)>1 else fn;print(stage,sha(path));func(parts(path))

