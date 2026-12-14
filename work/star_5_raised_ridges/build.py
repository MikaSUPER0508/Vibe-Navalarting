from pathlib import Path
import sys,json,copy,shutil,hashlib,xml.etree.ElementTree as E,numpy as np
D=Path(__file__).parent;D.mkdir(exist_ok=True);NAME='五角星_原生5件';live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts')/NAME;inputs=D/'input';inputs.mkdir(exist_ok=True);digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
if not (inputs/'manifest.json').exists():
 manifest={}
 for suffix in ['.napart','.png']:
  p=live/(NAME+suffix);shutil.copy2(p,inputs/p.name);manifest[p.name]=dict(source=str(p),sha256=digest(p))
 ship=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V9_Railings_Centered.na');manifest['protected_ship']=dict(source=str(ship),sha256=digest(ship));(inputs/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
sys.path.insert(0,str(D.parent/'tools'));import native_io as N
root=E.parse(inputs/(NAME+'.napart')).getroot();cp=root.find('customPart');parts=cp.findall('part');assert len(parts)==5 and all(e.get('id')=='701' for e in parts)
apex=np.array([0.,0.,.12]);meshes=[];mapping=[]
for e in parts:
 old=N.read701(e);foot=old[[0,2,6,4]].copy();foot[:,2]=0.
 assert np.linalg.norm(foot[0,:2])<1e-6
 # Each point is ONE pyramid-shaped 701. The four apex corners coincide.
 # Its two visible roof triangles are different native faces and therefore
 # retain a genuinely sharp center-to-tip ridge under the game's normals.
 v=np.array([apex,foot[0],apex,foot[1],apex,foot[3],apex,foot[2]])
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 assert N.volume(v)>1e-9
 vd=e.find('vertexData')
 for j,pre in enumerate(N.PRE):
  for k,a in enumerate('xyz'):vd.set(pre+a,format(float(v[j,k]),'.9g'))
 vd.set('sym','None')
 for a in 'xyz':e.find('position').set(a,'0');e.find('rotation').set(a,'0');e.find('scale').set(a,'1')
 e.find('color').set('hex','FF0000');e.find('color').set('gloss','0');meshes.append(N.read701(e));mapping.append(dict(instanceId=int(e.get('instanceId')),outer_tip=foot[2].tolist(),inner_before=foot[1].tolist(),inner_after=foot[3].tolist(),apex=apex.tolist()))
v=np.vstack(meshes);lo,hi=v.min(0),v.max(0)
for k,a in enumerate('XYZ'):cp.set('Size'+a,format(float(hi[k]-lo[k]),'.9g'));cp.set('Center'+a,format(float((hi[k]+lo[k])/2),'.9g'))
cp.set('Parts','5');cp.set('description','立体五棱五角星；5件，高1米，中心凸起0.12米，平背，可整体缩放和旋转。');folder=D/'candidate'/NAME;folder.mkdir(parents=True,exist_ok=True);E.indent(root,space='  ');path=folder/(NAME+'.napart');E.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
report=dict(name=NAME,parts=5,part_type='701',height_m=float(hi[1]-lo[1]),width_m=float(hi[0]-lo[0]),relief_height_m=float(hi[2]-lo[2]),flat_back_z=0.,color='FF0000',true_native_roof_ridges=5,construction='Five closed pyramid-shaped native vertex parts; two separate native roof faces per point',geometry_mapping=mapping,input_sha256=digest(inputs/(NAME+'.napart')),output_sha256=digest(path),candidate=str(path),target=str(live/(NAME+'.napart')),game_runtime_test=False)
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if k!='geometry_mapping'},ensure_ascii=True,indent=2))
