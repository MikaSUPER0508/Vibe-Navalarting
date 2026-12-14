from pathlib import Path
import sys,json,hashlib,math
import xml.etree.ElementTree as ET
import bpy,bmesh
import numpy as np
from mathutils import Vector
D=Path(__file__).resolve().parent;sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng
mode=sys.argv[sys.argv.index('--')+1]
build=json.loads((D/(mode+'_build.json')).read_text(encoding='utf-8'));asset=Path(build['path']);parts=ET.parse(asset).findall('./customPart/part')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def put(name,v,faces,color,normals=None):
    v=np.array(v)[:,[0,2,1]]*np.array([1,-1,1]);me=bpy.data.meshes.new(name);me.from_pydata(v.tolist(),[],faces.tolist());me.update()
    if normals is not None:
        for p in me.polygons:p.use_smooth=True
        normals=normals[:,[0,2,1]]*np.array([1,-1,1]);me.normals_split_custom_set_from_vertices(normals.tolist())
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.get(color) or bpy.data.materials.new(color);mat.diffuse_color=(*[int(color[i:i+2],16)/255 for i in [0,2,4]],1);me.materials.append(mat)
for p in parts:
    v,f=ng.mesh(p);n=None
    if p.get('id')=='701':v,f,n=ng.native701_sides(v)
    put('native-'+p.get('instanceId'),v,f,p.find('color').get('hex'),n)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.09,.105,.125);scene.view_settings.view_transform='Standard';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_start=.01;cd.clip_end=2000
if mode=='front':
    views={'perspective':([20,-25,17],[0,0,0],22,1200,1500),'side':([55,0,0],[0,0,0],22,1400,1100),'mouth':([12,-17,24],[0,0,4.4],10,1200,1200),'thumbnail':([20,-25,17],[0,0,0],19,512,512)}
else:
    views={'perspective':([30,40,27],[0,0,0],35,1700,1250),'side':([70,0,0],[0,0,0],32,1700,1150),'reverse':([-35,-45,27],[0,0,0],35,1700,1250),'thumbnail':([30,40,27],[0,0,0],32,512,512)}
out=D/'final_previews';out.mkdir(exist_ok=True);renders=[]
for name,(pos,target,scale,w,h) in views.items():
    cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=scale;scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.render.film_transparent=name=='thumbnail';path=asset.with_suffix('.png') if name=='thumbnail' else out/(mode+'_'+name+'.png');scene.render.filepath=str(path);bpy.ops.render.render(write_still=True);renders.append(dict(view=name,path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
(D/(mode+'_render_manifest.json')).write_text(json.dumps(dict(asset=str(asset),sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),parts=len(parts),native701_normals='Six independent sides, no smoothing between parts',native0_normals='Flat conservative preview; geometry is the actual 24-point native ring',game_runtime_test=False,images=renders),ensure_ascii=False,indent=2),encoding='utf-8')
