from pathlib import Path
import math,copy,json,hashlib,xml.etree.ElementTree as E
import numpy as np
from native_geometry import mesh,volume
D=Path(__file__).parent
root=E.parse(D/'input.na');ship=root.find('ship');old=ship.findall('part');oldids={int(p.get('instanceId')) for p in old}
ref=json.loads((D/'reference/shaft_profiles.json').read_text('utf-8'))
assert ref['source_sha256']=='a121daeeae604aff1d8fd8404c991bd5274044a2ad1c1ef7cab985afddf02129' and ref['scale']==15
removed=[4581,4583]
assert {int(p.get('instanceId')):p.get('id') for p in old if int(p.get('instanceId')) in removed}=={4581:'49',4583:'87'}
for p in list(ship.findall('part')):
 if int(p.get('instanceId')) in removed:ship.remove(p)
for g in ship.findall('./partGroups/group'):
 ids=[int(i) for i in g.get('ids').split(',') if i and int(i) not in removed];g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary')) in removed:g.set('primary',str(ids[0]))
nextid=max(oldids)+1;made=[];assemblies=[]
def fmt(x):
 s=f'{float(x):.5f}'.rstrip('0').rstrip('.')
 return s if s not in ['','-0'] else '0'
def tube(p1,r1,p2,r2,label,color,side,family):
 global nextid
 a,b=np.array(p1,float),np.array(p2,float);ra,rb=float(r1),float(r2)
 # Native 0 keeps the backward ring full-height and compresses only the
 # forward ring. Orient each circular frustum from its larger to smaller end.
 if ra<rb:a,b,ra,rb=b,a,rb,ra
 delta=b-a;length=float(np.linalg.norm(delta));axis=delta/length
 pitch=-math.degrees(math.atan2(axis[1],math.hypot(axis[0],axis[2])));yaw=math.degrees(math.atan2(axis[0],axis[2]))
 center=(a+b)/2
 e=E.Element('part',id='0',instanceId=str(nextid));nextid+=1
 E.SubElement(e,'data',length=fmt(length),height=fmt(2*ra),frontWidth=fmt(2*rb),backWidth=fmt(2*ra),frontSpread='0',backSpread='0',upCurve='1',downCurve='1',heightScale=fmt(rb/ra),heightOffset='0')
 E.SubElement(e,'position',**{ax:fmt(center[t]) for t,ax in enumerate('xyz')})
 E.SubElement(e,'rotation',x=fmt(pitch%360),y=fmt(yaw%360),z='0')
 E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=color,gloss='20');E.SubElement(e,'armor',value='20')
 v,f=mesh(e);assert volume(v,f)>0
 made.append(dict(instanceId=int(e.get('instanceId')),family=family,side=side,label=label,color=color,back_center=a.tolist(),front_center=b.tolist(),back_radius=ra,front_radius=rb,volume_m3=volume(v,f)))
 index=list(ship).index(ship.find('partGroups'));ship.insert(index,e)
 return int(e.get('instanceId'))
for name,fam in ref['families'].items():
 s=fam['symmetric_positive'];axis=np.array(s['toward_bow_axis']);anchor=np.array(s['thin_aft_center']);front=np.array(s['thin_front_center']);end=np.array(s['bare_shaft_end_at_screw_plane']);r=float(s['thin_radius_m'])
 # The original mesh is quantized to millimetres. Project its section centres
 # onto one source-fitted shaft line for a clean continuous round assembly.
 project=lambda p:anchor+axis*np.dot(np.array(p)-anchor,axis)
 rings=[dict(center=project(q['center']),radius=q['radius_mean'],original_center=q['center']) for q in s['fairing_rings_aft_to_front']]
 end=project(end);front=project(front)
 shaftcolor='5E513E' if name=='outer' else '5A4C3A';fairingcolor='635544' if name=='outer' else '5D4F3E'
 for side in [-1,1]:
  mirror=np.array([side,1,1]);ids=[]
  # Twenty millimetres of hidden overlap avoids a numerical hairline between
  # the 24-sided native ring and the source-fitted bearing section.
  ids.append(tube(front*mirror,r,(rings[-1]['center']-axis*.02)*mirror,r,'forward shaft',shaftcolor,side,name))
  for j,(a,b) in enumerate(zip(rings,rings[1:])):
   ids.append(tube(a['center']*mirror,a['radius'],b['center']*mirror,b['radius'],f'bearing sleeve {j+1}',fairingcolor,side,name))
  ids.append(tube((rings[0]['center']+axis*.02)*mirror,r,end*mirror,r,'aft bare shaft',shaftcolor,side,name))
  assemblies.append(dict(family=name,side=side,ids=ids,source_axis=(axis*mirror).tolist(),source_front=(front*mirror).tolist(),source_aft=end.tolist() if side==1 else (end*mirror).tolist(),radius=r))
assert len(made)==20 and len(made)<=40
pg=ship.find('partGroups');used={g.get('hotkey') for g in pg};hotkey=next(str(i) for i in range(10) if str(i) not in used)
E.SubElement(pg,'group',name='Propulsion shafts',hotkey=hotkey,primary=str(made[0]['instanceId']),ids=','.join(str(x['instanceId']) for x in made))
assert len(pg)<=10
ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');root.write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
report=dict(file=str(D/'candidate.na'),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),input_parts=len(old),output_parts=len(ship.findall('part')),added=len(made),added_all_native_type_0=True,removed=removed,removed_types=['49','87'],source_obj_sha256=ref['source_sha256'],source_scale=15,group_name='Propulsion shafts',group_hotkey=hotkey,assemblies=assemblies,parts=made,game_runtime_test=False)
(D/'build_report.json').write_text(json.dumps(report,indent=2),'utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ['assemblies','parts']},indent=2))
