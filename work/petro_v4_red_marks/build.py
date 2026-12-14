from geometry import *
import xml.etree.ElementTree as E,hashlib
HP,DP,TOPS,AX,HISTORY=build_geometry();newparts=HP+DP
root=E.parse(D/'input.na').getroot();ship=root.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')}
oldmeta={p['instanceId']:p for p in json.loads((D.parent/'petro_v3_fair_ends'/'parts.json').read_text('utf8'))};remove=set(oldmeta)&original.keys();protected={i:e for i,e in original.items() if i not in remove};assert len(protected)==870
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
assert len(pg)<=10 and len(ship.findall('part'))==3000
ship.set('description','Petropavlovsk V4 | 3000 | coherent full-beam hexahedral hull | smooth blue transition and bow | large single deck panels | hull-blue outer deck edge | one-piece anchor centre');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
for p in newparts:p['v']=np.array(p['v']).tolist()
(D/'parts.json').write_text(json.dumps(newparts,ensure_ascii=False),'utf8')
audit=json.loads((D/'input_audit.json').read_text('utf8'))
report=dict(parts=3000,input_parts=len(original),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts=len(protected),protected_ids=sorted(protected),removed_ids=sorted(remove),hull_parts=len(HP),wooden_deck_parts=sum(p['group']=='Single main deck' for p in DP),blue_perimeter_parts=sum(p['group']=='Deck perimeter' for p in DP),anchor_centre_parts=sum(p.get('anchor_center',False) for p in DP),deck_thickness_m=THICK,deck_border_color=HULL,wood_color=WOOD,maximum_coordinate_adjustment_m=maximum,propulsion_parts=384,game_runtime_test=False,waterline_bands=BANDS.tolist(),waterline_colors=PAL,station_grids={k:v.tolist() for k,v in AX.items()},lower_levels=LOW.tolist(),upper_height_fractions=UP.tolist(),refinement=HISTORY,red_marked_ids=[p['id'] for p in audit['red']],green_marked_ids=[p['id'] for p in audit['green']],blue_marked_ids=[p['id'] for p in audit['blue']],local_underwater_refinements=sum(p.get('local_underwater_refinement',False) for p in HP),method='Structured full-beam closed hexahedra; height-dependent fair end stations; source-fitted smooth transverse widths; no triangular extrusion or artificial deck subdivision. Deck exterior uses the hull blue; wood top has independent native material/color.')
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');(D/'deck_reference.json').write_text(json.dumps(dict(top_stations=TOPS.tolist(),single_layer=True,outer_color=HULL,wood=WOOD)),'utf8')
print(json.dumps({k:v for k,v in report.items() if k in ['parts','hull_parts','wooden_deck_parts','blue_perimeter_parts','anchor_centre_parts','local_underwater_refinements']},indent=2))
