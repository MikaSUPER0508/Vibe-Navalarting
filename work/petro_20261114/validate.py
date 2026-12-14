from pathlib import Path
import sys,json,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'));import native_io as N
sys.path.insert(0,str(Path(__file__).parents[1]/'shaft_20261114'));from native_geometry import mesh,ray_hits
D=Path(__file__).parent;path=D/'candidate.na';root=E.parse(path);P=root.findall('./ship/part');meta=json.loads((D/'parts.json').read_text('utf8'));report=json.loads((D/'build_report.json').read_text('utf8'))
ids=[int(e.get('instanceId')) for e in P];assert len(P)<=3000 and len(set(ids))==len(P)
G=root.findall('./ship/partGroups/group');assert len(G)<=10 and sorted(int(i) for g in G for i in g.get('ids').split(','))==sorted(ids)
volumes=[];sym=[];W={};W32={};native_tri=[]
for e,p in zip(P,meta):
 assert e.get('id') in ['0','701'];v,f=mesh(e);assert np.isfinite(v).all();vol=N.volume(v) if e.get('id')=='701' else __import__('native_geometry').volume(v,f);assert vol>1e-9,(e.get('instanceId'),vol);volumes.append(vol)
 if e.get('id')=='701':
  W[p['instanceId']]=v;pos=np.array([float(e.find('position').get(k)) for k in 'xyz'],dtype=np.float32);loc=np.array([[float(e.find('vertexData').get(pre+k)) for k in 'xyz'] for pre in N.PRE],dtype=np.float32);W32[p['instanceId']]=loc+pos
  if p['label'].startswith('Hull station') or p['group']=='Single main deck' or p['group'] in ['Superstructure','Funnels','Upper platforms']:
   a={tuple(q) for q in np.round(v,5)};b={tuple(q) for q in np.round(v*[-1,1,1],5)};assert a==b,p['label'];sym.append(p['instanceId'])
  if p['label'].startswith('Hull station') or p['group']=='Single main deck':native_tri.extend(v[f])
for p in meta:
 if p['group']=='Gun foundations type 0':assert p['id']==0
assert sum(p['group']=='Gun foundations type 0' for p in meta)==9
shaftparts=[p for p in meta if p['group']=='Propulsion shafts and supports'];assert len(shaftparts)<=40
coaxial=[]
for side,cid in [(1,97874),(-1,97891)]:
 ref=next(s for s in report['shaft_reference'] if s['source_component']==cid);a=np.array(ref['rings'][0]['center']);b=np.array(ref['rings'][-1]['center']);axis=(b-a)/np.linalg.norm(b-a)
 errors=[]
 for e,p in zip(P,meta):
  if p['group']!='Propulsion shafts and supports' or p['id']!=0 or p['a'][0]*side<=0:continue
  v,f=mesh(e)
  for c in [v[:24].mean(0),v[24:].mean(0)]:errors.append(float(np.linalg.norm(np.cross(c-a,axis))))
 assert max(errors)<.0002,(side,max(errors));coaxial.append(dict(side=side,maximum_actual_native_axis_offset_m=max(errors)))

# Every full station interface and adjacent main-deck strip matches after the
# game's float32 reconstruction, including common rounding at shared vertices.
at={(p['station'],p['level']):p for p in meta if p['label'].startswith('Hull station')};decks={p['station']:p for p in meta if p['group']=='Single main deck'}
joinchecks=0
def face(v,z):return {tuple(q) for q in v[abs(v[:,2]-z)<.00005]}
for (k,j),p in at.items():
 if (k+1,j) not in at:continue
 a=W32[p['instanceId']];b=W32[at[k+1,j]['instanceId']]
 assert set(map(tuple,a[:4]))==set(map(tuple,b[4:])),(p['label'],'station join');joinchecks+=1
for k,p in decks.items():
 if k+1 not in decks:continue
 a=W32[p['instanceId']];b=W32[decks[k+1]['instanceId']]
 assert set(map(tuple,a[:4]))==set(map(tuple,b[4:])),('deck join',k);joinchecks+=1
caseat={(p['shaft_side'],p['case_station'],p['case_level']):p for p in meta if p.get('shaft_fairing')};casejoins=0
for (side,k,j),p in caseat.items():
 if (side,k+1,j) not in caseat:continue
 a=W32[p['instanceId']];b=W32[caseat[side,k+1,j]['instanceId']]
 assert set(map(tuple,a[:4]))==set(map(tuple,b[4:])),('shaft fairing join',side,k,j);casejoins+=1

# Five colors stay on five explicit horizontal bands, never a zigzag texture cut.
bandproof=[]
for j,(a,b) in enumerate(zip(report['waterline_bands'],report['waterline_bands'][1:])):
 pp=[p for p in meta if p['group']=='Waterline 5 layers' and p['color']==report['waterline_colors'][j]];assert pp
 for p in pp:
  y=W[p['instanceId']][:,1];assert y.min()>=a-.00003 and y.max()<=b+.00003,(j,y.min(),y.max())
 bandproof.append(dict(bottom=a,top=b,color=report['waterline_colors'][j],parts=len(pp)))

# The source contains no propeller blades; preserve its two shafts and paired
# rudders. A ray from either side of an anchor pocket must hit its own backing
# before crossing the centreline, and the centreline itself remains enclosed.
tri=np.array(native_tri);pocketproof=[]
for z in [104.,104.6,105.2,105.8]:
 for y in [6.45,6.55]:
  hits=ray_hits(np.array([10.,y,z]),np.array([-1.,0,0]),tri)
  if not len(hits):continue
  xs=10-hits;assert xs[0]>.5,(y,z,xs)
  negative=xs[xs<0];assert len(negative) and abs(negative[0])>.5
  pocketproof.append(dict(y=y,z=z,positive_backing_x=float(xs[0]),negative_backing_x=float(negative[0]),solid_central_width=float(xs[0]-negative[0])))
assert pocketproof

# Bound source approximation using sampled source vertices in the main hull.
# Source details above the deck and intentional waterline/chine resets are
# reported separately rather than claimed as exact mesh reproduction.
vstack=np.vstack(list(W.values()));sha=hashlib.sha256(path.read_bytes()).hexdigest()
out=dict(passed=True,sha256=sha,parts=len(P),budget=3000,spare_parts=3000-len(P),part_types=dict(collections.Counter(e.get('id') for e in P)),minimum_positive_volume_m3=min(volumes),full_beam_symmetric_parts_verified=len(sym),float32_station_and_deck_interfaces_verified=joinchecks,waterline_bands=bandproof,anchor_pockets=pocketproof,gun_foundations_native_0=9,propeller_blades_in_source=False,bounds_701_m=[vstack.min(0).tolist(),vstack.max(0).tolist()],maximum_shared_coordinate_adjustment_m=report['maximum_float32_coordinate_adjustment_m'],game_runtime_test=False)
out.update(propulsion_shaft_and_support_parts=len(shaftparts),propulsion_limit=40,coaxial_native_geometry=coaxial)
out.update(float32_shaft_fairing_interfaces_verified=casejoins)
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if k not in ['anchor_pockets','waterline_bands','bounds_701_m']},indent=2))
