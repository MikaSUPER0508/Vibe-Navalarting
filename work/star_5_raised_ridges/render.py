import bpy,sys,json,hashlib,xml.etree.ElementTree as E,numpy as np
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;NAME='五角星_原生5件';sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
path=D/'candidate'/NAME/(NAME+'.napart');bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for e in E.parse(path).findall('./customPart/part'):
 v,f=mesh(e);vv=[];ff=[]
 for k in range(0,len(f),2):
  ids=list(dict.fromkeys(f[k].tolist()+f[k+1].tolist()));o=len(vv);vv.extend(v[ids]);ff.extend([[o+ids.index(int(j)) for j in t] for t in f[k:k+2]])
 me=bpy.data.meshes.new(e.get('instanceId'));me.from_pydata([(x,-z,y) for x,y,z in vv],[],ff);me.update();points=np.array([p.co[:] for p in me.vertices]);normals=np.zeros_like(points)
 for face in ff:
  a,b,c=points[face];n=np.cross(b-a,c-a)
  for i in face:normals[i]+=n
 normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-20)
 for p in me.polygons:p.use_smooth=True
 me.normals_split_custom_set_from_vertices(normals.tolist());ob=bpy.data.objects.new(e.get('instanceId'),me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.get('Star red') or bpy.data.materials.new('Star red');mat.diffuse_color=(1,0,0,1);me.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=False;scene.display.shading.show_cavity=False;scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.render.film_transparent=True;scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=100
views={'thumbnail':((0,-3,.0527864),(0,-.06,.0527864),1.2,512,512),'front':((0,-3,.0527864),(0,-.06,.0527864),1.2,1100,1100),'angle':((1.3,-3,1.0),(0,-.06,.0527864),1.3,1100,1100),'side':((3,-1,.35),(0,-.06,.0527864),1.3,1000,1000)};out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size,rx,ry) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
(out/'render.json').write_text(json.dumps(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),actual_native_XML_geometry=True,independent_native_face_normals=True,painted_shading=False,views=list(views),game_runtime_test=False),indent=2),'utf8')
