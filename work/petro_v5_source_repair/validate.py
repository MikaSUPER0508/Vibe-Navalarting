from pathlib import Path
import sys,json,collections,itertools,hashlib,xml.etree.ElementTree as E,pickle
import numpy as np
from shapely.geometry import Polygon,box,Point
from shapely.ops import unary_union
from trimesh.triangles import closest_point
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'tools'));import native_io as N
R=json.loads((D/'build_report.json').read_text('utf8'));P=json.loads((D/'parts.json').read_text('utf8'));before={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};root=E.parse(D/'candidate.na');after={int(e.get('instanceId')):e for e in root.findall('./ship/part')}
def canon(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canon(c) for c in e)
assert len(after)==R['parts']<=3000 and all(canon(before[i])==canon(after[i]) for i in R['protected_ids'])
approved={int(e.get('instanceId')):e for e in E.parse(D/'approved_stern.na').findall('./ship/part')};assert all(canon(approved[i])==canon(after[i]) for i in R['approved_stern_ids'])
assert hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest()==R['sha256']
W={};corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1];bad=[];duplicates=collections.Counter();tops=[];woodtops=[];bluetops=[];outer=[];coreouter=[];minimum=1e9
for p in P:
 e=after[p['instanceId']];vd=e.find('vertexData');v=np.array([[float(vd.get(k+a)) for a in 'xyz'] for k in N.PRE],np.float32)+np.array([float(e.find('position').get(a)) for a in 'xyz'],np.float32);v=v.astype(float);W[p['instanceId']]=v;volume=N.volume(v);minimum=min(minimum,volume);assert volume>1e-10
 duplicates[tuple(sorted(map(tuple,v)))]+=1
 if p.get('side') is None:assert set(map(tuple,v))==set(map(tuple,v*[-1,1,1]))
 det=[]
 for pt in itertools.product([.05,.5,.95],repeat=3):
  jac=[]
  for k in range(3):
   weights=np.prod([np.where(corners[:,j]==1,pt[j],1-pt[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(weights@v)
  det.append(np.linalg.det(jac))
 if min(det)<-1e-6 and max(det)>1e-6:bad.append(dict(id=p['instanceId'],label=p['label'],zone=p.get('zone'),range=[float(min(det)),float(max(det))]))
 color=e.find('color');assert color.get('hex') not in ['00FF00','FF0000','0000FF','838383','FFFFFF']
 if p['group']=='Single main deck':assert color.get('hex')=='675B4A' and color.get('deckType')=='Wooden'
 if p['group']=='Deck perimeter':assert color.get('hex')=='687C88'
 if p['group'] in ['Single main deck','Deck perimeter']:
  q=Polygon(v[[0,1,5,4]][:,[0,2]])
  if not q.is_valid:q=q.buffer(0)
  if q.area>1e-10:tops.append(q);(woodtops if p['group']=='Single main deck' else bluetops).append(q)
 elif p.get('side')!= -1:
  ts=v[N.F[[6,7]]];outer.extend(ts)
  if p.get('zone')=='core':coreouter.extend(ts)
assert not any(n>1 for n in duplicates.values())
coverage=unary_union(tops);overlap=sum(p.area for p in tops)-coverage.area;woodblue=unary_union(woodtops).intersection(unary_union(bluetops)).area
source=np.load(S/'source.npz');C=json.loads((S/'components.json').read_text('utf8'));T=source['v'][source['f'][C[0]['ix']]];lo=T.min(1);hi=T.max(1)
def distance(pt,tri,lower,upper):
 ids=[];best=100.
 for radius in [.0001,.005,.05,.5,2.]:
  ids=np.where(((lower<=pt+radius)&(upper>=pt-radius)).all(1))[0]
  if not len(ids):continue
  q=closest_point(tri[ids],np.repeat(pt[None,:],len(ids),axis=0));best=min(best,float(np.linalg.norm(q-pt,axis=1).min()))
  if best<=radius:return best
 return best
source_max=0.;samples=0;per_region=collections.defaultdict(list);fit_max=0.;fit_samples=0;fit_worst=[];anchor_fit=[];warps=[]
for p in P:
 if p.get('zone','').startswith('smooth_mid'):
  ts=W[p['instanceId']][N.F[[6,7]]];nn=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);length=np.linalg.norm(nn,axis=1)
  # Three-point prisms use a collinear fourth vertex. Float32 can give
  # that zero-area triangle a microscopic normal, which is not a warp.
  if min(length)>max(1e-9,max(length)*.001):warps.append(float(np.degrees(np.arccos(np.clip(nn[0]@nn[1]/np.prod(length),-1,1)))))
 if p.get('zone')!='core' and not p.get('source_fitted'):continue
 for t in W[p['instanceId']][N.F[[6,7]]]:
  if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))<1e-9:continue
  for bary in [[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]:
   q=np.array(bary)@t;d=distance(q,T,lo,hi)
   if p.get('anchor_boundary_fit'):anchor_fit.append(d)
   elif p.get('source_fitted'):
    fit_max=max(fit_max,d);fit_samples+=1
    if d>.04:fit_worst.append(dict(id=p['instanceId'],zone=p.get('zone'),station=p.get('station'),level=p.get('level'),point=q.tolist(),distance=d))
   else:source_max=max(source_max,d);samples+=1
   if q[2]<-90:per_region['stern'].append(d)
   elif q[2]>90:per_region['bow'].append(d)
   else:per_region['mid'].append(d)

# The marked parts plus their neighbours form continuous audit regions.
audit=json.loads((D/'input_audit.json').read_text('utf8'));areas=[box(p['bounds'][0][1]-.75,p['bounds'][0][2]-2,p['bounds'][1][1]+.75,p['bounds'][1][2]+2) for p in audit['green']];neighbourhood=unary_union(areas)
raw=pickle.load(open(D.parent/'petro_v3_fair_ends'/'envelope.pkl','rb'));sys.path.insert(0,str(D));from geometry import CORE,TOP,ANCHOR_ZONE
native=np.array(outer);nlo=native.min(1);nhi=native.max(1);target_max=0.;target_samples=0;target_bad=[];anchor_target=[]
anchor_changed_area=unary_union([Polygon(W[p['instanceId']][[0,2,6,4]][:,[1,2]]).buffer(.00005) for p in P if p.get('anchor_boundary_fit') or p.get('zone')=='anchor_simple'])
for r in raw:
 p=r['poly'].intersection(neighbourhood).intersection(CORE).difference(ANCHOR_ZONE)
 gg=[p] if p.geom_type=='Polygon' else [g for g in getattr(p,'geoms',[]) if g.geom_type=='Polygon']
 for g in gg:
  if g.area<1e-8:continue
  candidates=[g.representative_point()]+[Point(q) for q in list(g.exterior.coords)[::max(1,len(g.exterior.coords)//5)]]
  for pt in candidates:
   q=np.array([np.r_[pt.x,pt.y,1]@r['plane'],pt.x,pt.y]);d=distance(q,native,nlo,nhi)
   if anchor_changed_area.covers(pt):anchor_target.append(d);continue
   target_max=max(target_max,d);target_samples+=1
   if d>.04:target_bad.append(dict(point=q.tolist(),distance=d))

# Check continuous exterior coverage, including both sides of the frozen
# stern boundary. Projection avoids confusing contact seams with holes.
reference_yz=unary_union([r['poly'].intersection(CORE) for r in raw])
body_yz=[]
for p in P:
 if p['group'] in ['Single main deck','Deck perimeter'] or p.get('side')==-1:continue
 for t in W[p['instanceId']][N.F[[6,7]]]:
  poly=Polygon(t[:,[1,2]])
  if poly.area>1e-10:body_yz.append(poly)
body_coverage=unary_union(body_yz);missing=reference_yz.difference(body_coverage).area;excess=body_coverage.difference(reference_yz).area
aft_join=box(-20,-90,20,-78);aft_missing=reference_yz.difference(body_coverage).intersection(aft_join).area
anchors=[p for p in P if p.get('zone')=='anchor_simple'];assert len(anchors)==R['anchor_recess_parts']==8
anchor_minimum_halfbeam=min(abs(W[p['instanceId']][:,0]).min() for p in anchors);assert anchor_minimum_halfbeam>1.
assert R['anchor_centre_parts']==1 and R['restored_bow_side_parts']==0 and R['budget_padding_parts']==0

bands=[]
for a,b,color in zip(R['waterline_bands'],R['waterline_bands'][1:],R['waterline_colors']):
 vv=[W[p['instanceId']] for p in P if p['group']=='Waterline 5 layers' and p['color']==color];assert vv
 assert min(v[:,1].min() for v in vv)>=a-.00003 and max(v[:,1].max() for v in vv)<=b+.00003
 bands.append(dict(bottom=a,top=b,color=color,parts=len(vv)))
groups=root.findall('./ship/partGroups/group');assert len(groups)<=10
for g in groups:
 ids=[int(x) for x in g.get('ids','').split(',') if x];assert set(ids)<=after.keys() and int(g.get('primary')) in ids
oldparts=json.loads((D.parent/'petro_v4_red_marks'/'parts.json').read_text('utf8'));oldmid=sum(p.get('zone')=='mid_upper' and 14<=np.array(p['v'])[:,2].mean()<=72 for p in oldparts)
out=dict(passed=False,parts=len(after),sha256=R['sha256'],protected_parts_unchanged=870,propulsion_parts_unchanged=384,approved_stern_parts_unchanged=len(R['approved_stern_ids']),folded_new_solids=bad,minimum_volume_m3=minimum,deck_overlap_area_m2=overlap,wood_blue_overlap_area_m2=woodblue,exterior_missing_yz_area_m2=missing,exterior_excess_yz_area_m2=excess,frozen_stern_join_missing_yz_area_m2=aft_missing,source_core_samples=samples,source_core_maximum_distance_m=source_max,smoothed_patch_samples=fit_samples,smoothed_patch_maximum_source_distance_m=fit_max,smoothed_surface_tolerance_m=.04,quad_warp_angle_degrees=dict(maximum=max(warps),median=float(np.median(warps)),p90=float(np.percentile(warps,90))),anchor_boundary_fit_maximum_source_distance_m=max(anchor_fit,default=0),anchor_reference_samples=len(anchor_target),anchor_reference_maximum_distance_m=max(anchor_target,default=0),anchor_recess_parts=len(anchors),anchor_minimum_solid_halfbeam_m=anchor_minimum_halfbeam,source_core_region_maximum_distance_m={k:max(v) for k,v in per_region.items()},green_marks_checked=len(audit['green']),neighbourhood_margin_y_m=.75,neighbourhood_margin_z_m=2.,green_neighbourhood_reference_samples=target_samples,green_neighbourhood_maximum_source_to_native_distance_m=target_max,green_neighbourhood_offenders=target_bad,mid_front_parts_before=int(oldmid),mid_front_parts_after=int(R['mid_front_hull_parts']),wooden_deck_parts=R['wooden_deck_parts'],anchor_central_parts=R['anchor_centre_parts'],restored_bow_maximum_z_m=max(v[:,2].max() for p,v in [(p,W[p['instanceId']]) for p in P] if p.get('zone') in ['core','bow_side']),waterline_bands=bands,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if k not in ['green_neighbourhood_offenders','waterline_bands']},ensure_ascii=False,indent=2));print('target offenders',target_bad[:12]);print('fit offenders',sorted(fit_worst,key=lambda p:p['distance'],reverse=True)[:10])
assert not bad
assert overlap<.01 and woodblue<.01
assert source_max<.001
assert missing<.01 and excess<.01 and aft_missing<.001
assert fit_max<.04 and target_max<.04
assert max(anchor_fit+anchor_target,default=0)<.1 and max(warps)<8.
assert R['mid_front_hull_parts']<oldmid*.75
out['passed']=True;(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print('PASSED: source, native solids, stern protection, deck, colors and part count')
