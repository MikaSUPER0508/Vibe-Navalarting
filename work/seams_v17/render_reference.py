from pathlib import Path
import bpy,json
from mathutils import Vector
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;O=D/'source';O.mkdir(exist_ok=True)
verts=[];groups=[];faces=[]
for line in (R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines():
 q=line.split()
 if not q:continue
 if q[0]=='v':verts.append((float(q[1]),-float(q[3])-.7892512,float(q[2])-5.808002))
 elif q[0]=='usemtl':
  if faces:groups.append(faces);faces=[]
 elif q[0]=='f':
  ids=[int(v.split('/')[0])-1 for v in q[1:]]
  for i in range(1,len(ids)-1):faces.append([ids[0],ids[i],ids[i+1]])
if faces:groups.append(faces)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for i,faces in enumerate(groups):
 mesh=bpy.data.meshes.new('OBJ');mesh.from_pydata(verts,[],faces);mesh.update();obj=bpy.data.objects.new('OBJ',mesh);bpy.context.collection.objects.link(obj)
 mat=bpy.data.materials.new(str(i));mat.diffuse_color=(.53,.58,.61,1) if i!=3 else (.25,.27,.29,1);obj.data.materials.append(mat)
s=bpy.context.scene;s.render.engine='BLENDER_WORKBENCH';s.display.shading.light='STUDIO';s.display.shading.color_type='MATERIAL';s.display.shading.show_shadows=True;s.display.shading.show_cavity=True;s.display.shading.cavity_type='BOTH';s.display.shading.show_object_outline=False;s.display.shading.background_type='WORLD';s.world.color=(.055,.07,.09);s.view_settings.view_transform='Standard';s.view_settings.look='Medium High Contrast';s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG'
data=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',data);s.collection.objects.link(cam);s.camera=cam;data.type='ORTHO';data.clip_end=3000
for name,(pos,target,size,rx,ry) in json.loads((D/'views.json').read_text('utf-8')).items():
 if name not in ['upper_side','detached_base','detached_side']:continue
 for obj in bpy.data.objects:
  if obj.type=='MESH':obj.location.x=25 if name.startswith('detached') else 0
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();data.ortho_scale=size;s.render.resolution_x=rx;s.render.resolution_y=ry;s.render.filepath=str(O/(name+'.png'));bpy.ops.render.render(write_still=True)
