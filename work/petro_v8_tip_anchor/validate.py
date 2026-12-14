from pathlib import Path
import sys,json,xml.etree.ElementTree as E,collections,itertools,hashlib,numpy as np
from shapely.geometry import Polygon,LineString,Point
from shapely.strtree import STRtree
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
base={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};out=E.parse(D/'candidate.na');parts={int(e.get('instanceId')):e for e in out.findall('./ship/part')};P=json.loads((D/'parts.json').read_text('utf8'));report=json.loads((D/'build_report.json').read_text('utf8'));new={p['instanceId'] for p in P};removed=set(report['removed_ids']);keep=set(base)-removed;signature=lambda e:[(n.tag,sorted(n.attrib.items())) for n in e.iter()]
assert len(parts)==len(out.findall('./ship/part'))<=3000
assert set(parts)==keep|new and all(signature(base[i])==signature(parts[i]) for i in keep)
assert signature(base[10331])==signature(parts[10331])
for p in P:assert signature(base[p['source_id']].find('color'))==signature(parts[p['instanceId']].find('color'))
for g in out.findall('./ship/partGroups/group'):
 ids=[int(i) for i in g.get('ids').split(',') if i];assert set(ids)<=set(parts) and int(g.get('primary')) in ids
corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1];fold=[];warps=[];vol=[]
for p in P:
 v=N.read701(parts[p['instanceId']]);assert np.isfinite(v).all();volume=N.volume(v);vol.append(volume);assert volume>1e-9
 if p['zone']!='tip_deck_join':assert np.max(abs(v[::2]*[-1,1,1]-v[1::2]))<1e-6
 values=[]
 for point in itertools.product([.1,.5,.9],repeat=3):
  jac=[]
  for k in range(3):
   weights=np.prod([np.where(corners[:,j]==1,point[j],1-point[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(weights@v)
  values.append(np.linalg.det(jac))
 if min(values)<-1e-7 and max(values)>1e-7:fold.append(dict(id=p['instanceId'],zone=p['zone'],values=[min(values),max(values)]))
 if p['zone']=='tip_deck_join':continue
 tt=v[N.F[[6,7]] if v[[0,2,4,6],0].mean()>0 else N.F[[4,5]]];norm=np.cross(tt[:,1]-tt[:,0],tt[:,2]-tt[:,0]);ll=np.linalg.norm(norm,axis=1)
 if min(ll)>max(ll)*.01:warps.append(dict(id=p['instanceId'],zone=p['zone'],angle=float(np.degrees(np.arccos(np.clip(norm[0]@norm[1]/max(np.prod(ll),1e-14),-1,1))))))
groups={int(i) for g in out.findall('./ship/partGroups/group') if g.get('name') in ['Hull above waterline','Waterline 5 layers'] for i in g.get('ids').split(',') if i};edges=[]
for i in groups:
 e=parts[i]
 if e.get('id')!='701':continue
 v=N.read701(e)
 if v[:,2].max()<101.:continue
 tt=v[N.F[[6,7]] if v[[0,2,4,6],0].mean()>0 else N.F[[4,5]]]
 for t in tt:
  if Polygon(t[:,1:]).area<1e-9:continue
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   line=LineString([a[1:],b[1:]])
   if line.length>.001:edges.append(dict(line=line,xyz=np.array([a,b]),id=i))
tree=STRtree([r['line'] for r in edges]);gaps=[]
for i,a in enumerate(edges):
 for j in tree.query(a['line'].buffer(.00015)):
  if j<=i or a['id']==edges[j]['id'] or not({a['id'],edges[j]['id']}&new):continue
  b=edges[j];hit=a['line'].intersection(b['line'])
  if hit.length<.001:
   hit=b['line'].intersection(a['line'].buffer(.0001,cap_style='flat'))
   if hit.length<.003:continue
  if hit.geom_type!='LineString':continue
  gap=0.
  for yz in hit.coords:
   pt=Point(yz);t=a['line'].project(pt)/a['line'].length;u=b['line'].project(pt)/b['line'].length;x=np.interp(t,[0,1],a['xyz'][:,0]);xx=np.interp(u,[0,1],b['xyz'][:,0]);gap=max(gap,abs(x-xx))
  if gap>.002:gaps.append(dict(ids=[a['id'],b['id']],gap_m=gap,yz=list(hit.coords)))
assert not fold,fold
assert not gaps,gaps
qa=dict(passed=True,parts=len(parts),unchanged_existing_parts=len(keep),removed_parts=len(removed),new_parts=len(new),scope_only='Foremost bow join, associated local blue deck rim, and six anchor pocket inner faces',all_stern_propulsion_superstructure_unchanged=True,user_blue_deck_paint_preserved=True,new_anchor_pocket_total=report['anchor_pocket_total_parts'],minimum_new_part_volume=min(vol),folds=fold,new_seams_over_2mm=gaps,maximum_new_quad_warp=max(w['angle'] for w in warps),worst_quad_warps=sorted(warps,key=lambda w:w['angle'],reverse=True)[:8],input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),output_sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(qa,indent=2),'utf8');print(json.dumps(qa,indent=2))
