import sys,json,math
from pathlib import Path
import bpy,numpy as np
from mathutils import Vector
D=Path(__file__).resolve().parent
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
d=np.load(D/'components.npz');t=d['triangles'];c=d['components']
for k in np.unique(c):
    q=t[c==k];vv,ix=np.unique(q.reshape(-1,3),axis=0,return_inverse=True)
    me=bpy.data.meshes.new(str(k));me.from_pydata((vv[:,[0,2,1]]*[1,-1,1]).tolist(),[],ix.reshape(-1,3).tolist());me.update()
    ob=bpy.data.objects.new(str(k),me);bpy.context.collection.objects.link(ob)
    mat=bpy.data.materials.new(str(k));rng=np.random.default_rng(int(k));mat.diffuse_color=(*(.25+rng.random(3)*.6),1);me.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.06,.07,.09);scene.view_settings.view_transform='Standard'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=1000
views={'side':((150,0,1),(0,0,1),102,2200,600),'perspective':((70,-105,65),(0,0,1),110,2000,950),'top':((0,0,150),(0,0,0),103,650,2200)}
out=D/'previews';out.mkdir(exist_ok=True)
for name,(p,target,size,rx,ry) in views.items():
    cam.location=p;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.resolution_percentage=100;scene.render.filepath=str(out/f'source_{name}.png');bpy.ops.render.render(write_still=True)
