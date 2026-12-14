from pathlib import Path
import sys,json,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'tools'));import native_io as N
sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh,volume
R=json.loads((D/'build_report.json').read_text('utf8'));P=json.loads((D/'parts.json').read_text('utf8'));E0={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};root=E.parse(D/'candidate.na');E1={int(e.get('instanceId')):e for e in root.findall('./ship/part')};assert len(E1)==3000
def canonical(e):return (e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canonical(c) for c in e))
assert all(canonical(E0[i])==canonical(E1[i]) for i in R['protected_ids'])
assert all(i not in E1 for i in R['removed_ids']);assert sum(e.get('id')=='35616' for e in E1.values())==3
allids=set(E1);groups=root.findall('./ship/partGroups/group');assert len(groups)<=10
for g in groups:
 ids=[int(x) for x in g.get('ids','').split(',') if x];assert ids and set(ids)<=allids and len(ids)==len(set(ids)) and int(g.get('primary')) in ids
W={};WF={};minimum=1e10;duplicates=collections.Counter();types=collections.Counter()
for i,e in E1.items():
 types[e.get('id')]+=1;q=mesh(e)
 if q is None:assert i in R['protected_ids'];continue
 v,f=q;assert np.isfinite(v).all();vol=volume(v,f);assert vol>1e-10,(i,vol);minimum=min(minimum,vol)
 if e.get('id')=='701':
  W[i]=v;d=e.find('vertexData');local=np.array([[float(d.get(pre+a)) for a in 'xyz'] for pre in N.PRE],dtype=np.float32);pos=np.array([float(e.find('position').get(a)) for a in 'xyz'],dtype=np.float32);WF[i]=local+pos
  duplicates[tuple(sorted(map(tuple,np.round(v,6))))]+=1
assert not [k for k,v in duplicates.items() if v>1]
newids={p['instanceId'] for p in P};assert len(newids)+R['protected_parts']==3000
sym=0
for p in P:
 if p.get('side') is not None or p.get('shaft_side') is not None:continue
 v=WF[p['instanceId']];assert set(map(tuple,v))==set(map(tuple,v*[-1,1,1])),p['label'];sym+=1
at={(p['station'],p['level']):p for p in P if p['label'].startswith('Hull station')};joins=0;vertical=0
for (k,j),p in at.items():
 a=WF[p['instanceId']]
 if (k+1,j) in at:
  b=WF[at[k+1,j]['instanceId']];assert set(map(tuple,a[:4]))==set(map(tuple,b[4:])),('hull station seam',k,j);joins+=1
 if (k,j+1) in at:
  b=WF[at[k,j+1]['instanceId']];assert set(map(tuple,a[[0,1,4,5]]))==set(map(tuple,b[[2,3,6,7]])),('horizontal seam',k,j);vertical+=1
old=json.loads((S/'build_report.json').read_text('utf8'));bandproof=[]
for j,(lo,hi) in enumerate(zip(old['waterline_bands'],old['waterline_bands'][1:])):
 pp=[p for p in P if p['group']=='Waterline 5 layers' and p['color']==old['waterline_colors'][j]];assert pp
 assert all(W[p['instanceId']][:,1].min()>=lo-.00003 and W[p['instanceId']][:,1].max()<=hi+.00003 for p in pp)
 bandproof.append(dict(bottom=lo,top=hi,parts=len(pp),color=old['waterline_colors'][j]))
wood=[p for p in P if p['group']=='Single main deck'];rim=[p for p in P if p['group']=='Deck perimeter'];assert wood and rim
for p in wood:assert E1[p['instanceId']].find('color').get('deckType')=='Wooden' and p['color']=='675B4A'
for p in rim:assert E1[p['instanceId']].find('color').get('deckType') is None and p['color']=='838383'
deckproof=json.loads((D/'deck_reference.json').read_text('utf8'));poly=Polygon(deckproof['outline']);inset=Polygon(deckproof['inset']);tops=[];woodtops=[]
for p in wood+rim:
 v=W[p['instanceId']];q=Polygon(v[[0,1,5,4]][:,[0,2]])
 if not q.is_valid:q=q.buffer(0)
 if q.area>1e-9:tops.append(q)
 if p['group']=='Single main deck':woodtops.append(q)
covered=unary_union(tops);timber=unary_union(woodtops);gap=poly.difference(covered).area;over=covered.difference(poly).area;wooderror=timber.symmetric_difference(inset).area
assert gap<.08 and over<.08 and wooderror<.08,('deck coverage',gap,over,wooderror)

# Top interfaces must be flush and the buried outer lip must stay inside the
# actual hull, including triangle diagonals and the curved anchor returns.
T=np.concatenate([W[p['instanceId']][N.F] for p in at.values()]);tt=[];inv=[]
for t in T:
 if t[:,0].min()<-.00001:continue
 mat=np.c_[t[:,1:],np.ones(3)]
 if abs(np.linalg.det(mat))>1e-10:tt.append(t);inv.append(np.linalg.inv(mat))
tt=np.array(tt);inv=np.array(inv);tl=tt[:,:,1:].min(1);th=tt[:,:,1:].max(1)
def skin(y,z):
 pt=np.array([y,z]);ix=np.where(((tl<=pt+.00003)&(th>=pt-.00003)).all(1))[0]
 if not len(ix):return None
 bary=np.einsum('i,nij->nj',np.r_[pt,1],inv[ix]);ok=bary.min(1)>-.00004
 return float(np.max(np.einsum('ni,ni->n',bary[ok],tt[ix[ok],:,0]))) if ok.any() else None
maxover=0.;matches=0;lip_samples=0;unmatched=0
woodby=collections.defaultdict(list)
for p in wood:woodby[p['deck_segment']].append(p)
for p in rim:
 v=W[p['instanceId']]
 if not p.get('cap'):
  top=v[[0,1,4,5]];edge=[]
  for z in np.unique(np.round(top[:,2],5)):
   pts=top[abs(top[:,2]-z)<.00003];edge.append(pts[np.argmin(abs(pts[:,0]))])
  for pt in edge:
   candidates=[]
   for w in woodby[p['deck_segment']]:
    wv=W[w['instanceId']][[0,1,4,5]]
    for q in wv:candidates.append(np.linalg.norm(pt-q))
   assert min(candidates)<.00005,('wood/rim join',p['instanceId'],pt,min(candidates));matches+=1
 # Test the actual lower outer edge at dense points, not just its endpoints.
 low=v[[2,3,6,7]];a=low[:2][np.argmax(abs(low[:2,0]))];b=low[2:][np.argmax(abs(low[2:,0]))]
 for u in np.linspace(0,1,13):
  q=a+(b-a)*u;x=skin(q[1],q[2])
  if x is None:unmatched+=1;continue
  maxover=max(maxover,abs(q[0])-x);lip_samples+=1
assert maxover<.001,('perimeter lip outside hull',maxover)
propgroup=next(g for g in groups if g.get('name')=='Propulsion shafts and supports');propids=[int(i) for i in propgroup.get('ids').split(',')];assert len(propids)==R['propulsion_parts']
out=dict(passed=True,parts=3000,part_types=dict(types),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts_unchanged=R['protected_parts'],mod_turrets_preserved=3,group_count=len(groups),minimum_volume_m3=minimum,symmetric_new_full_beam_parts=sym,float32_longitudinal_hull_joins=joins,float32_horizontal_hull_joins=vertical,waterline_bands=bandproof,wood_deck_parts=len(wood),metal_perimeter_parts=len(rim),deck_gap_area_m2=gap,deck_overhang_area_m2=over,wood_inset_footprint_error_m2=wooderror,flush_wood_to_metal_joins=matches,perimeter_lip_samples=lip_samples,perimeter_maximum_outward_lip_m=maxover,perimeter_unmatched_skin_samples=unmatched,shaft_and_support_parts=len(propids),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps(out,indent=2))
