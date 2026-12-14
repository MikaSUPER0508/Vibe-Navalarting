import bpy,sys,json,hashlib,xml.etree.ElementTree as E,numpy as np
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'hull'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
meta={p['instanceId']:p for p in json.loads((D/'parts.json').read_text('utf8'))};old={p['instanceId']:p for p in json.loads((S/'parts.json').read_text('utf8'))};skipped=[]
old.update({p['instanceId']:p for p in json.loads((D.parent/'petro_v2_3000'/'parts.json').read_text('utf8'))})
old.update({p['instanceId']:p for p in json.loads((D.parent/'petro_v3_fair_ends'/'parts.json').read_text('utf8'))})
old.update({p['instanceId']:p for p in json.loads((D.parent/'petro_v4_red_marks'/'parts.json').read_text('utf8'))})
current_root=E.parse(D/'candidate.na');hardware=set()
for g in current_root.findall('./ship/partGroups/group'):
 if g.get('name') in ['Propulsion shafts and supports','Gun foundations type 0','Hull above waterline','Hull below waterline','Waterline 5 layers','Single main deck','Deck perimeter']:
  hardware.update(int(i) for i in g.get('ids').split(',') if i)
def put(name,v,f,color,native701=False):
 # Match VertexEditHull.UpdateMeshGeometry: each side has four separate
 # vertices and RecalculateNormals smooths its two triangles only.
 if native701:
  vv=[];ff=[]
  for k in range(0,len(f),2):
   ids=list(dict.fromkeys(f[k]+f[k+1]));offset=len(vv);vv.extend(v[ids]);ff.extend([[offset+ids.index(i) for i in face] for face in f[k:k+2]])
  v=np.array(vv);f=ff
 me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in v],[],f);me.update()
 if native701:
  for p in me.polygons:p.use_smooth=True
  # Unity accumulates area-weighted triangle normals on each face.
  points=np.array([p.co[:] for p in me.vertices]);normals=np.zeros_like(points)
  for face in f:
   a,b,c=points[face];n=np.cross(b-a,c-a)
   for i in face:normals[i]+=n
  lengths=np.linalg.norm(normals,axis=1);normals/=np.maximum(lengths[:,None],1e-20)
  me.normals_split_custom_set_from_vertices(normals.tolist())
 ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.get(color) or bpy.data.materials.new(color);mat.diffuse_color=(*[int(color[i:i+2],16)/255 for i in [0,2,4]],1);me.materials.append(mat)
if mode=='source':
 data=np.load(D/'source_mesh.npz');v=data['v'];f=data['f'];colors=data['colors']
 for k,color in enumerate(['70513A','687C88']):put('original OBJ '+color,v,f[colors==k].tolist(),color)
for e in E.parse(D/'candidate.na').findall('./ship/part'):
 i=int(e.get('instanceId'));p=meta.get(i,old.get(i,{}));q=mesh(e)
 if q is None:skipped.append(i);continue
 v,f=q
 if mode=='source' and p.get('group') not in ['Single main deck','Deck perimeter']:continue
 if mode=='propulsion':
  if p.get('group')!='Propulsion shafts and supports' or v[:,0].mean()<=0:continue
  color='8D9CA3'
 elif mode=='hull':
  if i not in meta and i not in hardware and not (abs(v[:,0]).max()<16 and v[:,1].max()<4 and v[:,2].mean()<-60):continue
  color=e.find('color').get('hex')
 else:color=e.find('color').get('hex')
 put(str(i),v,f.tolist(),color,e.get('id')=='701')
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000
if mode=='propulsion':views={'side':((50,84,-3.5),(3.5,84,-3.5),35,1800,650),'angle':((22,112,6),(3.5,84,-4.5),35,1800,850)}
else:
 views={'perspective':((155,-220,115),(0,0,4),260,2000,1100),'side':((400,0,7),(0,0,7),254,2200,700),'top':((0,0,400),(0,0,0),254,700,2200),'bow':((24,-129,16),(0,-108,3),34,1700,1200),'bow_cheek':((18,-132,12),(0,-115,4),22,1800,1200),'bow_waterline':((12,-130,1),(0,-112,0),22,1700,1200),'stern':((22,139,12),(0,108,2),34,1700,1200),'red_side':((45,-40,14),(9,-39,2.8),45,1900,1100),'blue_transition':((35,-44,15),(8,-48,4.3),28,1800,1100),'green_deck':((24,-73,25),(0,-73,5),23,1800,1200),'anchor_center':((8,-105,19),(0,-104.8,6),13,1800,1200),'deck_mid':((33,7,30),(7,0,4.1),28,1700,1150)}
 views.update({'underwater_close':((45,-50,-3),(8,-49,-4.8),55,2000,1000),'yellow_seam':((40,-53,7),(8,-53,3),14,1800,1100),'tip_close':((9,-125,12),(0,-118,6.7),8,1600,1200),'fore_side':((35,-88,10),(4,-88,3.5),35,1900,1000)})
 views.update({'aft_side':((50,95,6),(5,95,0),48,1900,1000),'shaft_root':((25,78,-.5),(3,78,-4.5),26,1900,1100)})
 if mode=='layout':views={'editing_layout':((170,-210,130),(23,0,9),290,2100,1250)}
 if len(sys.argv)>sys.argv.index('--')+2:
  requested=set(sys.argv[sys.argv.index('--')+2].split(','));views={k:v for k,v in views.items() if k in requested}
out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size,rx,ry) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.filepath=str(out/f'{mode}_{name}.png');bpy.ops.render.render(write_still=True)
(out/f'{mode}_render.json').write_text(json.dumps(dict(file=str(D/'candidate.na'),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),geometry_from_actual_XML=True,scope=mode,unknown_mod_meshes_not_rendered=skipped,views=list(views),native_wood_material_preview='flat diffuse color; native deckType Wooden preserved in XML',game_runtime_test=False),indent=2),'utf8')
