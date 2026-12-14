from pathlib import Path
import sys,json,pickle,collections,math,copy,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,box,LineString
from shapely.ops import unary_union,triangulate
from topology import D,S,T,N,polys,simplify_ring,envelope,deck_profile
BANDS=np.array([-.1,.2,.5,.8,1.1,1.4]);PALETTE=['765D43','7B6B50','7A7764','748079','6D7E84'];UNDER='70513A';HULL='687C88';WOOD='675B4A';METAL='838383'
zdeck,ydeck=deck_profile();deck=lambda z:np.interp(z,zdeck,ydeck)
below=lambda offset:Polygon([(-20,zdeck[0]-1),(-20,zdeck[-1]+1)]+[(y-offset,z) for y,z in zip(ydeck[::-1],zdeck[::-1])])
domain=below(0);core=below(.30)
raw=pickle.load(open(D/'envelope.pkl','rb')) if (D/'envelope.pkl').exists() else envelope()
pieces=[]
for r in raw:
 p=r['poly'].intersection(domain)
 for lo,hi,label,color in [(-20,-.1,'Hull below waterline',UNDER)]+[(a,b,'Waterline 5 layers',c) for a,b,c in zip(BANDS,BANDS[1:],PALETTE)]+[(1.4,20,'Hull above waterline',HULL)]:
  p2=p.intersection(box(lo,-120,hi,125))
  if p2.is_empty:continue
  for zone,g in [('core',p2.intersection(core)),('deck',p2.difference(core))]:
   for q in polys(g):pieces.append(dict(poly=q,plane=r['plane'],source=r['source'],zone=zone,group=label,color=color))
print('Clipped source panels',len(pieces),flush=True)

# A true plan-view inset also wraps around the rounded stern. Merely
# subtracting .4 from X leaves exposed wooden ends on a transom.
footprints=[]
for p in pieces:
 if p['zone']!='deck':continue
 for a,b in zip(np.array(p['poly'].exterior.coords)[:-1],np.array(p['poly'].exterior.coords)[1:]):
  if max(abs(a[0]-deck(a[1])),abs(b[0]-deck(b[1])))>.00001:continue
  xa,xb=np.maximum(0,np.c_[[a,b],np.ones(2)]@p['plane']);f=Polygon([[xa,a[1]],[-xa,a[1]],[-xb,b[1]],[xb,b[1]]])
  if f.area>1e-10:footprints.append(f)
outline=unary_union(footprints).buffer(0)
if outline.geom_type!='Polygon':outline=max(outline.geoms,key=lambda p:p.area)
inset=outline.buffer(-.4,join_style=2);assert inset.geom_type=='Polygon'
deckcuts=[inset.bounds[1],inset.bounds[3]];newpieces=[]
for p in pieces:
 if p['zone']!='deck':newpieces.append(p);continue
 za,zb=p['poly'].bounds[1],p['poly'].bounds[3];zz=[za]+[z for z in deckcuts if za+1e-7<z<zb-1e-7]+[zb]
 for a,b in zip(zz,zz[1:]):
  for q in polys(p['poly'].intersection(box(-20,a,20,b))):r=copy.copy(p);r['poly']=q;newpieces.append(r)
pieces=newpieces
def inner_width(z):
 line=inset.intersection(LineString([(-30,z),(30,z)]))
 return max(0,line.bounds[2]) if not line.is_empty else 0

# Merge exactly coplanar neighbours first; this removes redundant source cuts
# without erasing a crease or replacing the original triangular surface.
planar=collections.defaultdict(list)
for p in pieces:planar[(p['zone'],p['group'],p['color'],tuple(np.round(p['plane'],5)))].append(p)
cells=[]
for key,pp in planar.items():
 merged=unary_union([p['poly'] for p in pp]);plane=pp[0]['plane']
 for p in polys(merged):
  ring=simplify_ring(np.array(p.exterior.coords)[:-1],1e-7)
  if len(ring)<=4 and not p.interiors and Polygon(ring).convex_hull.area-Polygon(ring).area<1e-8:
   cells.append(dict(q=ring,planes=[plane],sources=sorted(set(x['source'] for x in pp)),zone=key[0],group=key[1],color=key[2]))
  else:
   for tri in triangulate(p):
    if p.covers(tri.representative_point()) and tri.intersection(p).area>tri.area-1e-8:
     cells.append(dict(q=np.array(tri.exterior.coords)[:3],planes=[plane],sources=sorted(set(x['source'] for x in pp)),zone=key[0],group=key[1],color=key[2]))

edges=collections.defaultdict(list)
for i,p in enumerate(cells):
 if len(p['q'])!=3:continue
 q=p['q']
 for a,b in zip(q,np.roll(q,-1,axis=0)):edges[(p['zone'],p['color'],tuple(sorted((tuple(np.round(a,7)),tuple(np.round(b,7))))))].append(i)
candidates=[]
for key,ids in edges.items():
 if len(ids)!=2:continue
 i,j=ids;a,c=map(np.array,key[-1]);qa=cells[i]['q'];qb=cells[j]['q'];b=max(qa,key=lambda q:min(np.linalg.norm(q-a),np.linalg.norm(q-c)));d=max(qb,key=lambda q:min(np.linalg.norm(q-a),np.linalg.norm(q-c)));q=np.array([a,b,c,d]);poly=Polygon(q)
 if not poly.is_valid or poly.area<1e-9 or poly.convex_hull.area-poly.area>1e-8:continue
 pa,pb=cells[i]['planes'][0],cells[j]['planes'][0];na=np.r_[1,-pa[:2]];nb=np.r_[1,-pb[:2]];cos=na@nb/np.linalg.norm(na)/np.linalg.norm(nb)
 # Projected edges can coincide across an overhang while their X positions
 # differ. Such faces must keep their own closed ends, never average them.
 if max(abs(np.c_[[a,c],np.ones(2)]@(pa-pb)))>.00005:continue
 if cos<.1:continue
 candidates.append((cos,np.linalg.norm(a-c),i,j,q))
used=set();quads=[]
for cos,length,i,j,q in sorted(candidates,key=lambda x:(x[0],x[1]),reverse=True):
 if i in used or j in used:continue
 p=copy.deepcopy(cells[i]);p['q']=q;p['planes']+=cells[j]['planes'];p['sources']+=cells[j]['sources'];used|={i,j};quads.append(p)
for i,p in enumerate(cells):
 if i in used:continue
 if len(p['q'])==4:quads.append(p);continue
 # One true eight-corner, full-beam solid per remaining source triangle.
 # The fourth side point lies on an original edge, so the visible surface
 # stays exactly triangular without three unnecessary smaller solids.
 q=p['q'];p2=copy.deepcopy(p);p2['q']=np.vstack((q,(q[2]+q[0])/2));quads.append(p2)
print('Source-faithful full-beam quads',len(quads),'deck',sum(p['zone']=='deck' for p in quads),flush=True)

def xat(p,q):
 # Paired triangles retain their source diagonal q0-q2.
 if len(p['planes'])==1:return np.c_[q,np.ones(len(q))]@p['planes'][0]
 vals=np.c_[q,np.ones(4)]@np.array(p['planes']).T
 return np.array([vals[0].mean(),vals[1,0],vals[2].mean(),vals[3,1]])

HP=[];DP=[]
def native(q,inner=None):
 q=np.asarray(q);a=q.copy();b=q.copy();b[:,0]=-q[:,0] if inner is None else inner
 v=np.array([a[0],b[0],a[1],b[1],a[3],b[3],a[2],b[2]])
 if N.volume(v)<0:v=v[[6,7,2,3,4,5,0,1]]
 return v
def add(out,v,label,group,color,**kw):
 if abs(N.volume(v))<1e-7 or N.volume(np.round(v,5))<1e-7:return
 assert N.volume(v)>0
 out.append(dict(v=v,label=label,group=group,color=color,physics=True,**kw))
for k,p in enumerate(quads):
 yzpoly=Polygon(p['q'])
 if yzpoly.area/max(yzpoly.length,1e-12)<.00005:continue
 q=np.c_[np.maximum(0,xat(p,p['q'])),p['q']];meta=dict(source_indices=sorted(set(p['sources'])),source_panel=k,zone=p['zone'])
 if p['zone']=='core':add(HP,native(q),'OBJ side panel','Hull below waterline' if p['color']==UNDER else p['group'],p['color'],**meta)
 else:
  inner=np.minimum([inner_width(z) for z in q[:,2]],np.maximum(q[:,0]-.02,0))
  if inner.max()<1e-7:add(DP,native(q),'Source-fitted metal end cap','Deck perimeter',METAL,cap=True,**meta)
  else:
   w=q.copy();w[:,0]=inner;add(DP,native(w),'Single wooden main deck','Single main deck',WOOD,deckType='Wooden',**meta)
   add(DP,native(q,inner),'Source-fitted metal perimeter','Deck perimeter',METAL,side=1,**meta)
   vn=native(q,inner)*[-1,1,1];vn=vn[[6,7,2,3,4,5,0,1]];add(DP,vn,'Source-fitted metal perimeter','Deck perimeter',METAL,side=-1,**meta)
print('Hull',len(HP),'Deck',len(DP),'total incl protected',len(HP)+len(DP)+870,flush=True)
with open(D/'geometry.pkl','wb') as f:pickle.dump(dict(hull=HP,deck=DP,quads=quads,profile=[zdeck,ydeck]),f)

root=E.parse(D/'input.na').getroot();ship=root.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')}
oldmeta={p['instanceId']:p for p in json.loads((D.parent/'petro_v2_3000'/'parts.json').read_text('utf8'))}
remove={i for i,p in oldmeta.items() if p['label'].startswith('Hull station') or p['group'] in ['Deck perimeter','Single main deck']}
protected={i:e for i,e in original.items() if i not in remove};assert len(protected)==870

# Keep all propulsion and user edits; use the remaining budget for editable
# lengths of the largest planar wooden deck panels, with no extra layer.
splits=[]
while len(protected)+len(HP)+len(DP)<3000:
 choices=[]
 for i,p in enumerate(DP):
  if p['group']!='Single main deck':continue
  v=p['v'];q=v[[0,2,6,4]];normal=np.cross(q[1]-q[0],q[2]-q[0]);ln=np.linalg.norm(normal)
  if ln<1e-10 or abs((q[3]-q[0])@normal)/ln>.000001:continue
  if N.volume(v)>.01:choices.append((N.volume(v),i))
 assert choices
 _,i=max(choices);p=DP.pop(i);v=p['v'];mid=(v[:4]+v[4:])/2;pa=copy.deepcopy(p);pb=copy.deepcopy(p);pa['v']=np.vstack((v[:4],mid));pb['v']=np.vstack((mid,v[4:]));pa['deck_edit_length_split']=True;pb['deck_edit_length_split']=True
 assert min(N.volume(pa['v']),N.volume(pb['v']))>1e-9
 DP.extend([pa,pb]);splits.append(p['source_panel'])
newparts=HP+DP;assert len(protected)+len(newparts)==3000

# Solve shared coordinates on the same native float grid at every seam.
centers=[];origins=collections.defaultdict(set)
for p in newparts:
 v=np.round(p['v'],5);c=np.round(v.mean(0)*32)/32;centers.append(c)
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1;origins[(ax,round(float(q[ax]*sign),5))].add(float(c[ax]*sign))
solved={};maximum=0
for key,oo in origins.items():
 value=key[1];cc=np.array(sorted(oo));extent=max(float(np.max(abs(cc))),float(np.max(abs(value-cc))),abs(value),.03125);step=2.**(math.frexp(extent)[1]-24);answer=round(value/step)*step;nativevalues=(answer-cc).astype(np.float32)+cc.astype(np.float32)
 assert np.all(nativevalues.view(np.uint32)==nativevalues.view(np.uint32)[0]),key
 solved[key]=answer;maximum=max(maximum,abs(answer-value))
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in remove:ship.remove(e)
nextid=max(original)+1;bygroup=collections.defaultdict(list)
for p,c in zip(newparts,centers):
 v=np.round(p['v'],5)
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1;q[ax]=sign*solved[(ax,round(float(q[ax]*sign),5))]
 assert N.volume(v)>1e-10,(p['label'],N.volume(v),p.get('source_panel'),v.tolist())
 fmt=lambda x:format(float(np.float32(x)),'.9g')
 local=(v-c).astype(np.float32);e=E.Element('part',id='701',instanceId=str(nextid));E.SubElement(e,'vertexData',**{pre+ax:fmt(local[j,t]) for j,pre in enumerate(N.PRE) for t,ax in enumerate('xyz')},sym='None');E.SubElement(e,'position',**{ax:fmt(c[j]) for j,ax in enumerate('xyz')});E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=p['color'],gloss='0',**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}));E.SubElement(e,'armor',value='32')
 ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=nextid,v=N.read701(e).tolist());bygroup[p['group']].append(nextid);nextid+=1
pg=ship.find('partGroups')
for g in list(pg):
 ids=[int(x) for x in g.get('ids','').split(',') if x and int(x) not in remove];ids+=bygroup.pop(g.get('name'),[]);ids=list(dict.fromkeys(ids))
 if not ids:pg.remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) not in ids:g.set('primary',str(ids[0]))
for name,ids in bygroup.items():
 hotkey=next(str(i) for i in range(10) if str(i) not in {g.get('hotkey') for g in pg});E.SubElement(pg,'group',name=name,hotkey=hotkey,primary=str(ids[0]),ids=','.join(map(str,ids)))
assert len(pg)<=10
ship.set('description','Petropavlovsk V3 | 3000 parts | source-triangulated full-beam hull | diagonal bow/stern joins | integrated flush deck edge | user edits and propulsion preserved');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(newparts,ensure_ascii=False),'utf8')
report=dict(parts=3000,input_parts=len(original),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts=len(protected),protected_ids=sorted(protected),removed_ids=sorted(remove),hull_parts=len(HP),wooden_deck_parts=sum(p['group']=='Single main deck' for p in DP),metal_perimeter_parts=sum(p['group']=='Deck perimeter' for p in DP),deck_width_m=.40,deck_border_depth_m=.30,wood_color=WOOD,metal_color=METAL,deck_edit_length_splits=len(splits),maximum_coordinate_adjustment_m=maximum,propulsion_parts=384,propulsion_unchanged=True,game_runtime_test=False,source_geometry_sha256=hashlib.sha256(Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗船体.obj').read_bytes()).hexdigest(),waterline_bands=BANDS.tolist(),waterline_colors=PALETTE,deck_profile=list(zip(zdeck.tolist(),ydeck.tolist())),method='Positive-X OBJ surface envelope clipped into five horizontal paint bands; adjacent source triangles paired along original diagonals; unpaired triangles retain an edge midpoint in one closed eight-corner full-beam solid. Native deck perimeter is part of the same source skin, not an intersecting overlay.')
(D/'deck_reference.json').write_text(json.dumps(dict(outline=list(outline.exterior.coords),inset=list(inset.exterior.coords),critical_inset_end_cuts=deckcuts,skin_integrated=True),ensure_ascii=False),'utf8')
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print(json.dumps({k:v for k,v in report.items() if k in ['parts','protected_parts','hull_parts','wooden_deck_parts','metal_perimeter_parts','deck_edit_length_splits']},indent=2))
