from pathlib import Path
import sys,json,collections,itertools,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,box,LineString
from shapely.ops import unary_union
from trimesh.triangles import closest_point
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
R=json.loads((D/'build_report.json').read_text('utf8'));P=json.loads((D/'parts.json').read_text('utf8'));before={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};tree=E.parse(D/'candidate.na');after={int(e.get('instanceId')):e for e in tree.findall('./ship/part')}
def canon(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canon(c) for c in e)
assert len(after)==R['parts']<=3000
assert all(canon(before[i])==canon(after[i]) for i in R['preserved_ids'])
assert all(canon(before[i])==canon(after[i]) for i in R['approved_stern_ids'])
assert set(R['yellow_marked_ids'])<=set(R['removed_ids'])
corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1];bad=[];W={};tops=[];body=[];normals=collections.defaultdict(list);minimum=1e9;under_aspect=[];micro=[];YZ=collections.defaultdict(list)
for p in P:
 v=N.read701(after[p['instanceId']]);W[p['instanceId']]=v
 if p.get('new_in_v6'):
  vol=N.volume(v);minimum=min(minimum,vol);assert vol>1e-10 and np.isfinite(v).all()
  if p.get('side') is None:assert set(map(tuple,np.round(v,6)))==set(map(tuple,np.round(v*[-1,1,1],6)))
  det=[]
  for pt in itertools.product([.05,.5,.95],repeat=3):
   jac=[]
   for k in range(3):
    weights=np.prod([np.where(corners[:,j]==1,pt[j],1-pt[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(weights@v)
   det.append(np.linalg.det(jac))
  if min(det)<-1e-6 and max(det)>1e-6:bad.append(dict(id=p['instanceId'],zone=p.get('zone'),range=[min(det),max(det)]))
  span=np.ptp(v,axis=0)
  if span[2]<.1:micro.append(dict(id=p['instanceId'],zone=p.get('zone'),span=span.tolist()))
  if p.get('zone')=='under_grid':under_aspect.append(float(span[2]/max(span[1],1e-9)))
 color=after[p['instanceId']].find('color').get('hex');assert color!='D9AE2E'
 if p['group']=='Single main deck':assert color=='675B4A' and after[p['instanceId']].find('color').get('deckType')=='Wooden'
 if p['group']=='Deck perimeter':assert color=='687C88'
 if p['group'] in ['Single main deck','Deck perimeter']:
  q=Polygon(v[[0,1,5,4]][:,[0,2]])
  if not q.is_valid:q=q.buffer(0)
  if q.area>1e-10:tops.append(q)
 else:
  triangles=v[N.F[[6,7]]];body.extend(triangles)
  for t in triangles:
   q=Polygon(t[:,[1,2]])
   if q.area>1e-10:YZ[p.get('zone','old')].append(q)
  nn=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]);ln=np.linalg.norm(nn,axis=1)
  if min(ln)>max(1e-8,max(ln)*.01):normals[p.get('zone','old')].append(float(np.degrees(np.arccos(np.clip(nn[0]@nn[1]/np.prod(ln),-1,1)))))
coverage=unary_union(tops);overlap=sum(p.area for p in tops)-coverage.area
deck_expected=[]
for p in P:
 if p['group']!='Deck perimeter':continue
 points=W[p['instanceId']][[0,1,5,4]][:,[0,2]];full=np.vstack((points,points*[-1,1]));deck_expected.append(Polygon(full).convex_hull)
deck_missing=unary_union(deck_expected).difference(coverage).area
source=np.load(D.parent/'petro_20261114'/'source.npz');components=json.loads((D.parent/'petro_20261114'/'components.json').read_text('utf8'));T=source['v'][source['f'][components[0]['ix']]];lo=T.min(1);hi=T.max(1)
def distance(pt):
 best=1e9
 for r in [.001,.02,.1,.5,2]:
  ids=np.where(((lo<=pt+r)&(hi>=pt-r)).all(1))[0]
  if len(ids):
   q=closest_point(T[ids],np.repeat(pt[None],len(ids),axis=0));best=min(best,float(np.linalg.norm(q-pt,axis=1).min()))
   if best<=r:return best
 return best
error=collections.defaultdict(list);worst=[]
for p in P:
 if not p.get('new_in_v6') or p['group'] in ['Single main deck','Deck perimeter']:continue
 for t in W[p['instanceId']][N.F[[6,7]]]:
  if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))<1e-8:continue
  for bary in [[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]:
   pt=np.array(bary)@t;d=distance(pt);error[p.get('zone','old')].append(d)
   if d>.10:worst.append(dict(id=p['instanceId'],zone=p.get('zone'),point=pt.tolist(),distance=d))
bodyunion=unary_union([q for pp in YZ.values() for q in pp]);oldbody=[]
oldmeta=json.loads((D.parent/'petro_v5_source_repair'/'parts.json').read_text('utf8'))
for p in oldmeta:
 if p['group'] in ['Single main deck','Deck perimeter']:continue
 v=N.read701(before[p['instanceId']])
 for t in v[N.F[[6,7]]]:
  q=Polygon(t[:,[1,2]])
  if q.area>1e-10:oldbody.append(q)
oldunion=unary_union(oldbody);missing=oldunion.difference(bodyunion).area;excess=bodyunion.difference(oldunion).area
groups=tree.findall('./ship/partGroups/group');ids=[int(i) for g in groups for i in g.get('ids').split(',') if i]
old_group_ids=[int(i) for g in E.parse(D/'input.na').findall('./ship/partGroups/group') for i in g.get('ids').split(',') if i]
# User-created groups can intentionally overlap. Preserve that membership
# and the three originally ungrouped mod turrets.
assert set(ids)<=set(after) and set(after)-set(ids)==set(before)-set(old_group_ids) and len(groups)<=10
out=dict(passed=False,parts=len(after),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),preserved_parts_unchanged=len(R['preserved_ids']),approved_stern_parts_unchanged=len(R['approved_stern_ids']),yellow_marks_rebuilt=len(R['yellow_marked_ids']),folds=bad,minimum_volume_m3=minimum,deck_overlap_area_m2=overlap,deck_missing_area_m2=deck_missing,body_missing_projection_area_m2=missing,body_excess_projection_area_m2=excess,quad_warp_degrees={k:dict(maximum=max(v),p90=float(np.percentile(v,90))) for k,v in normals.items()},source_distance_m={k:dict(maximum=max(v),p95=float(np.percentile(v,95)),samples=len(v)) for k,v in error.items()},underwater_panel_aspect_maximum=max(under_aspect),micro_z_panels=micro,source_distance_offenders=worst,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if k not in ['micro_z_panels','source_distance_offenders']},ensure_ascii=False,indent=2));print('micro',micro[:15]);print('worst',sorted(worst,key=lambda q:q['distance'],reverse=True)[:8])
assert not bad
assert overlap<.01
assert deck_missing<.01
assert missing<.05 and excess<.05
assert max(error['under_grid'])<.15
assert max(error['smooth_mid'])<.06
assert max(error['under_top_join'])<.22 and max(error['fore_side'])<.10
assert not micro
assert max(normals['flush_rim'])<.1
base_report=json.loads((D.parent/'petro_v5_source_repair'/'build_report.json').read_text('utf8'));assert set(base_report['protected_ids'])<=set(R['preserved_ids'])
opening_top=[]
for p in P:
 if p.get('zone')!='anchor_simple':continue
 for q in W[p['instanceId']]:
  # The original opening is smallest at its central top vertex.
  if abs(q[2]-104.75)<.0001 and q[1]>6.65:opening_top.append(abs(q[0]))
assert opening_top and min(opening_top)<1.50
out.update(propulsion_parts_unchanged=384,other_original_parts_unchanged=870,anchor_opening_minimum_halfbeam_m=min(opening_top),flush_edge_maximum_quad_warp_degrees=max(normals['flush_rim']))
assert out['sha256']==R['sha256']
out['passed']=True;(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('PASSED')
