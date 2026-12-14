from pathlib import Path
import sys,json,xml.etree.ElementTree as ET,numpy as np
from shapely.geometry import MultiPoint,Point,Polygon
sys.path.insert(0,'C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts');import native_geometry as ng
D=Path(__file__).parent;d=json.loads((D/'geometry.json').read_text(encoding='utf8'));s=ET.parse(D/'funnels_candidate.na').find('ship');p={int(i.get('instanceId')):i for i in s.findall('part')};cache=dict(np.load(D/'stock.npz'));cache.update({j:np.load(D/('stock'+j+'.npy')) for j in ['1148','1530','1515']}); areas={}
def stock(t):
 tri=cache[t.get('id')];pos=np.array([float(t.find('position').get(k)) for k in 'xyz']);sc=np.array([float(t.find('scale').get(k)) for k in 'xyz']);return tri*sc@ng.rotation(t.find('rotation')).T+pos
def geo(t):
 if t.get('id') in cache:return stock(t)
 mesh=ng.mesh(t)
 if mesh is not None:q,f=mesh;return q[f]
for label,start in [('fore',9474),('aft',9520)]:
 tri=np.concatenate([m for k,t in p.items() if (start<=k<start+46 or d['types'].get(str(k),'').startswith(label+' ')) and (m:=geo(t)) is not None]); cells=[q for q in d['cells'] if q[0]==label];clear=[]
 for _,x,z in cells:
  for dx,dz in [(0,0),(.06,-.04),(-.07,.03)]:
   h=26.65-ng.ray_hits([x+dx,26.65,z+dz],[0,-1,0],tri);clear.append(not np.any((h<25.575)&(h>22.66)))
 assert all(clear),(label,clear)
 shelf=np.concatenate([geo(p[int(i)]) for i,r in d['types'].items() if r==label+' vent shelf']);outer=MultiPoint(shelf[:,:,[0,2]].reshape(-1,2)).convex_hull;vents=[p[int(i)] for i,r in d['types'].items() if r==label+' hollow vent']; margins=[]
 for t in vents:
  v=geo(t);q=v.reshape(-1,3);center=q.min(0)*.5+q.max(0)*.5
  assert len(ng.ray_hits([center[0],24,center[2]],[0,-1,0],v))==0
  assert abs(q[:,1].min()-shelf[:,:,1].max())<.001 and abs(q[:,1].max()-23.682)<.001
  assert outer.covers(MultiPoint(q[:,[0,2]]));margins.append(outer.boundary.distance(MultiPoint(q[:,[0,2]])))
 print(label,len(vents),'throughbores',len(margins),'minimum_ledge_edge_clearance',round(min(margins),6),'open_cap_probes',sum(clear),'of',len(clear))
 for id,z,side,lab in d['lamps']:
  if lab==label:
   t=p[id];v=geo(t).reshape(-1,3);floor=[geo(pp) for ix,pp in p.items() if 9930<=ix<=10040 and pp.get('id')=='701'];top=np.concatenate(floor);x=float(t.find('position').get('x'));hits=ng.ray_hits([x,18.5,z],[0,-1,0],top);assert hits.size and abs(18.5-hits.min()-18.334)<.001;print(' lamp',id,'pedestal',round(v[:,1].min(),4),'lens x',round(v[:,0].max() if side>0 else v[:,0].min(),4))
