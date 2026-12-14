from pathlib import Path
import sys,json,collections,itertools,numpy as np,xml.etree.ElementTree as E
from shapely.geometry import Polygon,LineString,Point,box
from shapely.strtree import STRtree
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
import source as S
P=json.loads((D/'parts.json').read_text('utf8'));report=json.loads((D/'build_report.json').read_text('utf8'));current={int(e.get('instanceId')):e for e in E.parse(D/'candidate.na').findall('./ship/part')};old=json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'))
for p in old:
 if p['instanceId'] in current:
  p['v']=N.read701(current[p['instanceId']]).tolist();P.append(p)
tri=[];edges=[];warps=[];folds=[];corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1]
for p in P:
 if p['group'] in ['Deck perimeter','Single main deck']:continue
 v=np.array(p['v']);idx=[6,7] if v[[0,2,4,6],0].mean()>0 else [4,5];tt=v[N.F[idx]];vals=[]
 for point in itertools.product([.05,.5,.95],repeat=3):
  jac=[]
  for k in range(3):
   weights=np.prod([np.where(corners[:,j]==1,point[j],1-point[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(weights@v)
  vals.append(np.linalg.det(jac))
 if min(vals)<-1e-6 and max(vals)>1e-6:folds.append(dict(id=p['instanceId'],zone=p.get('zone'),det=[min(vals),max(vals)]))
 nn=np.cross(tt[:,1]-tt[:,0],tt[:,2]-tt[:,0]);ll=np.linalg.norm(nn,axis=1)
 if min(ll)>max(ll)*.01:warps.append(dict(id=p['instanceId'],angle=float(np.degrees(np.arccos(np.clip(nn[0]@nn[1]/max(np.prod(ll),1e-14),-1,1)))),bounds=[v.min(0).tolist(),v.max(0).tolist()],zone=p.get('zone')))
 for t in tt:
  poly=Polygon(t[:,1:])
  if poly.area<1e-9:continue
  tri.append(poly)
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   line=LineString([a[1:],b[1:]])
   if line.length>.001:edges.append(dict(line=line,xyz=np.array([a,b]),id=p['instanceId']))
tree=STRtree([r['line'] for r in edges]);gaps=[]
for i,a in enumerate(edges):
 for j in tree.query(a['line'].buffer(.00013)):
  if j<=i or a['id']==edges[j]['id']:continue
  b=edges[j];hit=a['line'].intersection(b['line'])
  if hit.length<.001:
   # Quantized points may be slightly off the common line.
   h=b['line'].intersection(a['line'].buffer(.00006,cap_style='flat'))
   if h.length<.003:continue
   hit=h
  if hit.geom_type!='LineString':continue
  gap=0.
  for yz in hit.coords:
   pt=Point(yz);t=a['line'].project(pt)/a['line'].length;u=b['line'].project(pt)/b['line'].length;x=np.interp(t,[0,1],a['xyz'][:,0]);xx=np.interp(u,[0,1],b['xyz'][:,0]);gap=max(gap,abs(x-xx))
  if gap>.002:gaps.append(dict(ids=[a['id'],b['id']],gap_m=gap,yz=list(hit.coords),length=hit.length))
new_ids={p['instanceId'] for p in json.loads((D/'parts.json').read_text('utf8'))};ng=[g for g in gaps if any(i in new_ids for i in g['ids'])];nw=[w for w in warps if w['id'] in new_ids]
u=unary_union(tri);dom=S.CORE.intersection(box(-20,-78.744003,20,120));new=u.intersection(box(-20,-78.744003,20,120));out=dict(folds=folds,projection_overlap_area=sum(t.area for t in tri)-u.area,missing_projection_area=dom.difference(new).area,excess_projection_area=new.difference(dom).area,worst_warp=sorted(warps,key=lambda r:r['angle'],reverse=True)[:30],worst_seams=sorted(gaps,key=lambda r:r['gap_m'],reverse=True)[:30],seams_over_2mm=len(gaps),new_scope_seams_over_2mm=sorted(ng,key=lambda r:r['gap_m'],reverse=True),new_scope_worst_warp=sorted(nw,key=lambda r:r['angle'],reverse=True)[:12])
(D/'mesh_audit.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps(dict(folds=len(folds),new_scope_seams=out['new_scope_seams_over_2mm'],new_warp_max=max(w['angle'] for w in nw),missing=out['missing_projection_area'],excess=out['excess_projection_area']),indent=2))
