import bpy,sys,json,hashlib,xml.etree.ElementTree as E,numpy as np
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'ship';bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def put(name,v,f,color,native701=False):
 if native701:
  vv=[];ff=[]
  for k in range(0,len(f),2):
   ids=list(dict.fromkeys(f[k]+f[k+1]));offset=len(vv);vv.extend(v[ids]);ff.extend([[offset+ids.index(i) for i in face] for face in f[k:k+2]])
  v=np.array(vv);f=ff
 me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in v],[],f);me.update()
 if native701:
  for p in me.polygons:p.use_smooth=True
  points=np.array([p.co[:] for p in me.vertices]);normals=np.zeros_like(points)
  for face in f:
   a,b,c=points[face];n=np.cross(b-a,c-a)
   for i in face:normals[i]+=n
  normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-20);me.normals_split_custom_set_from_vertices(normals.tolist())
 ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.get(color) or bpy.data.materials.new(color);mat.diffuse_color=(*[int(color[k:k+2],16)/255 for k in [0,2,4]],1);me.materials.append(mat)
path=D/'candidate.na' if mode=='ship' else D/'五角星_原生5件'/'五角星_原生5件.napart';r=E.parse(path);elements=r.findall('./ship/part') if mode=='ship' else r.findall('./customPart/part');skipped=[]
for e in elements:
 q=mesh(e)
 if q is None:skipped.append(int(e.get('instanceId')));continue
 v,f=q;put(e.get('instanceId'),v,f.tolist(),e.find('color').get('hex'),e.get('id')=='701')
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000
if mode=='ship':
 views={'overall':((155,-220,115),(0,0,10),260,2200,1300),'side':((400,0,14),(0,0,14),254,2400,850),'top_centered':((0,0,400),(0,0,0),254,850,2400),'rail_close':((32,-44,13),(9,-43,4.7),26,1800,1100),'bow_rails':((22,-132,18),(0,-108,5),38,1800,1200),'stern_rails':((25,136,14),(0,107,2.5),38,1800,1200)}
else:
 scene.render.film_transparent=True;scene.display.shading.show_shadows=False;scene.display.shading.show_cavity=False;scene.display.shading.light='FLAT';views={'thumbnail':((0,-3,.0527864),(0,0,.0527864),1.2,512,512),'angle':((1.1,-3,1.1),(0,0,.0527864),1.3,1000,1000)}
out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size,rx,ry) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.filepath=str(out/f'{mode}_{name}.png');bpy.ops.render.render(write_still=True)
(out/f'{mode}_render.json').write_text(json.dumps(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),actual_native_XML_geometry=True,views=list(views),unavailable_mod_meshes=skipped,game_runtime_test=False),indent=2),'utf8')
