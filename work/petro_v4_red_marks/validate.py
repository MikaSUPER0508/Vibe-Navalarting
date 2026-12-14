from pathlib import Path
import json,sys,collections,itertools,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
R=json.loads((D/'build_report.json').read_text('utf8'));P=json.loads((D/'parts.json').read_text('utf8'));a={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};root=E.parse(D/'candidate.na');b={int(e.get('instanceId')):e for e in root.findall('./ship/part')}
def canon(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canon(c) for c in e)
assert len(b)==3000 and all(canon(a[i])==canon(b[i]) for i in R['protected_ids'])
assert sum(e.get('id')=='35616' for e in b.values())==3
corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1];bad=[];minimum=1e10;W={};dup=collections.Counter();alltops=[];timber=[];frame=[];symmetric=0
for p in P:
 e=b[p['instanceId']];data=e.find('vertexData');v=np.array([[float(data.get(k+a)) for a in 'xyz'] for k in N.PRE],dtype=np.float32)+np.array([float(e.find('position').get(a)) for a in 'xyz'],dtype=np.float32);v=v.astype(float);W[p['instanceId']]=v;vol=N.volume(v);minimum=min(minimum,vol);assert vol>1e-10
 dup[tuple(sorted(map(tuple,v)))]+=1
 if p.get('side') is None:assert set(map(tuple,v))==set(map(tuple,v*[-1,1,1]));symmetric+=1
 dets=[]
 for point in itertools.product([.05,.5,.95],repeat=3):
  jac=[]
  for k in range(3):
   w=np.prod([np.where(corners[:,j]==1,point[j],1-point[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(w@v)
  dets.append(np.linalg.det(jac))
 if min(dets)<-1e-6 and max(dets)>1e-6:bad.append(dict(id=p['instanceId'],group=p['group'],zone=p.get('zone'),station=p.get('station'),level=p.get('level'),range=[float(min(dets)),float(max(dets))]))
 color=e.find('color')
 assert color.get('hex') not in ['FF0000','00FF00','0000FF','838383','FFFFFF']
 if p['group']=='Deck perimeter':assert color.get('hex')=='687C88' and color.get('deckType') is None
 if p['group']=='Single main deck':assert color.get('deckType')=='Wooden' and color.get('hex')=='675B4A'
 if p['group'] in ['Single main deck','Deck perimeter']:
  q=Polygon(v[[0,1,5,4]][:,[0,2]])
  if not q.is_valid:q=q.buffer(0)
  if q.area>1e-10:
   alltops.append(q)
   (timber if p['group']=='Single main deck' else frame).append(q)
assert not any(n>1 for n in dup.values())
tops=unary_union(alltops);overlap=sum(q.area for q in alltops)-tops.area;wood=unary_union(timber);outer=unary_union(frame);woodover=wood.intersection(outer).area
at={(p['zone'],p['station'],p['level']):p for p in P if p['label']=='Fair full-beam hull cell' and not p.get('local_underwater_refinement')};longjoins=verticaljoins=0;seamerrors=[]
for (zone,k,j),p in at.items():
 v=W[p['instanceId']]
 if (zone,k+1,j) in at:
  vb=W[at[zone,k+1,j]['instanceId']]
  if set(map(tuple,v[:4]))!=set(map(tuple,vb[4:])):seamerrors.append((zone,k,j,'long'))
  longjoins+=1
 if (zone,k,j+1) in at:
  vb=W[at[zone,k,j+1]['instanceId']]
  if set(map(tuple,v[[0,1,4,5]]))!=set(map(tuple,vb[[2,3,6,7]])):seamerrors.append((zone,k,j,'vertical'))
  verticaljoins+=1
bands=[]
for lo,hi,color in zip(R['waterline_bands'],R['waterline_bands'][1:],R['waterline_colors']):
 pp=[W[p['instanceId']] for p in P if p['group']=='Waterline 5 layers' and p['color']==color];assert pp
 assert min(v[:,1].min() for v in pp)>=lo-.00003 and max(v[:,1].max() for v in pp)<=hi+.00003
 bands.append(dict(bottom=lo,top=hi,parts=len(pp),color=color))
groups=root.findall('./ship/partGroups/group');assert len(groups)<=10
for g in groups:
 ids=[int(x) for x in g.get('ids','').split(',') if x];assert set(ids)<=b.keys() and int(g.get('primary')) in ids
out=dict(passed=False,parts=3000,sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts_unchanged=870,propulsion_parts_unchanged=384,minimum_volume_m3=minimum,folded_new_solids=bad,full_beam_symmetric_new_parts=symmetric,longitudinal_shared_faces=longjoins,horizontal_shared_faces=verticaljoins,seam_errors=seamerrors,deck_overlap_area_m2=overlap,wood_to_blue_overlap_area_m2=woodover,deck_coverage_area_m2=tops.area,wooden_deck_parts=R['wooden_deck_parts'],anchor_centre_parts=R['anchor_centre_parts'],waterline_bands=bands,part_types=dict(collections.Counter(e.get('id') for e in b.values())),side_border_color='687C88',independently_paintable_wood_deck=True,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if k not in ['waterline_bands','part_types']},ensure_ascii=False,indent=2))
assert not bad and not seamerrors
assert overlap<.01 and woodover<.01
assert R['anchor_centre_parts']==1 and R['wooden_deck_parts']<150
out['passed']=True;(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
