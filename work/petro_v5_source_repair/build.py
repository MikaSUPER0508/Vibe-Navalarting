from geometry import *
import xml.etree.ElementTree as E,hashlib
HP,DP,TOPS=build_geometry()
approved_root=E.parse(D/'approved_stern.na');approved_xml={int(e.get('instanceId')):e for e in approved_root.findall('./ship/part')};approved_meta=json.loads((D/'approved_stern_parts.json').read_text('utf8'));locked=[p for p in approved_meta if np.array(p['v'])[:,2].min()<-85]
locked_deck=[copy.deepcopy(p) for p in locked if p['group'] in ['Single main deck','Deck perimeter']]
for p in locked_deck:p['v']=np.array(p['v'])
locked_hull=[copy.deepcopy(p) for p in locked if p['group'] not in ['Single main deck','Deck perimeter']]
for p in locked_hull:p['v']=np.array(p['v'])
HP=[p for p in HP if np.array(p['v'])[:,2].min()>=-85]+locked_hull
deck_new=[];handled=set()
for group,side in [('Single main deck',None),('Deck perimeter',1),('Deck perimeter',-1)]:
 old=[p for p in locked_deck if p['group']==group and p.get('side')==side]
 if not old:continue
 end=max(old,key=lambda p:p['v'][:,2].max());boundary=end['v'][:,2].max();pp=[p for p in DP if p['group']==group and p.get('side')==side];handled.update(id(p) for p in pp);pp=sorted([copy.deepcopy(p) for p in pp if p['v'][:,2].max()>boundary+.00001],key=lambda p:p['v'][:,2].min())
 if pp:pp[0]['v'][4:]=end['v'][:4]
 deck_new+=pp
deck_new+=[p for p in DP if id(p) not in handled and p['v'][:,2].min()>=-85];DP=locked_deck+deck_new;newparts=HP+DP
lock_by_index={};matched=set()
for n,p in enumerate(newparts):
 if np.array(p['v'])[:,2].min()>=-85:continue
 v=np.array(p['v']);centre=v.mean(0);candidates=[]
 for old in locked:
  if old['instanceId'] in matched or old['group']!=p['group']:continue
  ov=np.array(old['v'])
  if np.linalg.norm(centre-ov.mean(0))>.00015:continue
  error=np.linalg.norm(v[:,None,:]-ov[None,:,:],axis=2).min(1).max()
  if error<.00015:candidates.append((error,old['instanceId']))
 assert candidates,('New stern geometry would change approved stern',p['label'],v.min(0).tolist(),v.max(0).tolist())
 _,sid=min(candidates);lock_by_index[n]=sid;matched.add(sid)
assert matched=={p['instanceId'] for p in locked},('Approved stern parts missing',len(matched),len(locked));print('Approved stern frozen:',len(locked),flush=True)
root=E.parse(D/'input.na').getroot();ship=root.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')}
oldmeta={p['instanceId']:p for p in json.loads((D.parent/'petro_v4_red_marks'/'parts.json').read_text('utf8'))};remove=set(oldmeta)&original.keys();protected={i:e for i,e in original.items() if i not in remove};assert len(protected)==870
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
nextid=max(approved_xml)+1;bygroup=collections.defaultdict(list)
for n,(p,c) in enumerate(zip(newparts,centers)):
 if n in lock_by_index:
  sid=lock_by_index[n];e=copy.deepcopy(approved_xml[sid]);ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=sid,v=N.read701(e).tolist(),stern_frozen=True);bygroup[p['group']].append(sid);continue
 v=np.round(p['v'],5)
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1;q[ax]=sign*solved[(ax,round(float(q[ax]*sign),5))]
 assert N.volume(v)>1e-10,(p['label'],N.volume(v),p)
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
assert len(pg)<=10 and len(ship.findall('part'))<=3000
ship.set('description','Petropavlovsk V5 | reduced source-aligned hull | original straight bow side restored | OBJ stern rebuilt | no budget-padding subdivision | hull-blue deck edge and independent wood top');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
for p in newparts:p['v']=np.array(p['v']).tolist()
(D/'parts.json').write_text(json.dumps(newparts,ensure_ascii=False),'utf8')
audit=json.loads((D/'input_audit.json').read_text('utf8'))
report=dict(parts=len(original)-len(remove)+len(newparts),input_parts=len(original),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts=len(protected),protected_ids=sorted(protected),removed_ids=sorted(remove),hull_parts=len(HP),wooden_deck_parts=sum(p['group']=='Single main deck' for p in DP),blue_perimeter_parts=sum(p['group']=='Deck perimeter' for p in DP),anchor_centre_parts=sum(p.get('anchor_center',False) for p in DP),anchor_recess_parts=sum(p.get('zone')=='anchor_simple' for p in HP),approved_stern_parts=len(locked),approved_stern_ids=sorted(matched),approved_stern_sha256=hashlib.sha256((D/'approved_stern.na').read_bytes()).hexdigest(),deck_thickness_m=THICK,deck_border_color=HULL,wood_color=WOOD,maximum_coordinate_adjustment_m=maximum,propulsion_parts=384,game_runtime_test=False,waterline_bands=BANDS.tolist(),waterline_colors=PAL,green_marked_ids=[p['id'] for p in audit['green']],source_exact_core_parts=sum(p.get('zone')=='core' for p in HP),restored_bow_side_parts=sum(p.get('zone')=='bow_side' for p in HP),mid_front_hull_parts=sum(p['group']=='Hull above waterline' and 14<=np.mean(np.array(p['v'])[:,2])<=72 for p in HP),budget_padding_parts=0,method='V3-derived source hull with simplified smooth mid-forebody. Approved stern copied byte-for-byte. Flush bow side, plain flat tip without ring. Closed low-part-count anchor recess; independently colored wood deck.')
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,default=lambda x:x.item()),'utf8');(D/'deck_reference.json').write_text(json.dumps(dict(top_stations=TOPS.tolist(),single_layer=True,outer_color=HULL,wood=WOOD)),'utf8')
print(json.dumps({k:v for k,v in report.items() if k in ['parts','hull_parts','wooden_deck_parts','blue_perimeter_parts','anchor_centre_parts','local_underwater_refinements']},indent=2))
