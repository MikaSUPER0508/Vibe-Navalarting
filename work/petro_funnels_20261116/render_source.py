from pathlib import Path
import sys,json,math
import bpy
from mathutils import Vector
import numpy as np
D=Path(__file__).resolve().parent
s=np.load(D/'source.npz'); v=s['v']; f=s['f']; comp=np.load(D/'components.npz'); ix=comp['indices']; fl=comp['labels']; order=comp['order']
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
palette=['8D9CA4','B5C1C6','CEB28B','C4A1B7','97B5A8','8CA8C1','C0BB91','AFA5CB']
for rank,lab in enumerate(order):
    ff=f[ix[fl==lab]]; pts=v[ff].reshape(-1,3)
    if pts[:,1].max()<6:continue
    if len(ff)<15:continue
    ids,inv=np.unique(ff,return_inverse=True)
    vv=v[ids][:,[0,2,1]]*np.array([1,-1,1]);me=bpy.data.meshes.new(str(rank));me.from_pydata(vv,[],inv.reshape(-1,3));me.update()
    ob=bpy.data.objects.new(str(rank),me);bpy.context.collection.objects.link(ob)
    h=palette[rank%len(palette)];mat=bpy.data.materials.new(str(rank));mat.diffuse_color=(*[int(h[i:i+2],16)/255 for i in (0,2,4)],1);me.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000
views={'side':((180,12,16),(0,12,16),90,1800,850),'perspective':((65,85,65),(0,12,17),90,1600,1100),'top':((0,12,180),(0,12,10),86,1200,1300)}
(D/'source_previews').mkdir(exist_ok=True)
for name,(pos,target,size,w,h) in views.items():
    cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(D/'source_previews'/f'{name}.png');bpy.ops.render.render(write_still=True)
