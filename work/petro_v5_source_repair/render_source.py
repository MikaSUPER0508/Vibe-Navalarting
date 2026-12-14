from pathlib import Path
import bpy,numpy as np,json
from mathutils import Vector
D=Path(__file__).parent;S=D.parent/'petro_20261114';d=np.load(S/'source.npz');c=json.loads((S/'components.json').read_text('utf8'));T=d['v'][d['f'][c[0]['ix']]]
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
v=T.reshape(-1,3);f=np.arange(len(v)).reshape(-1,3);me=bpy.data.meshes.new('OBJ original hull');me.from_pydata([(x,-z,y) for x,y,z in v],[],f.tolist());me.update();ob=bpy.data.objects.new('Original OBJ',me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.new('687C88');mat.diffuse_color=(.40,.49,.54,1);me.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_shadows=True;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_percentage=100
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000
views={'bow':((18,-132,12),(0,-115,4),22),'bow_side':((80,-110,8),(0,-110,3),31),'bow_tip':((5,-125,11),(0,-118.8,7.2),6),'stern':((22,139,12),(0,108,2),34),'stern_low':((20,139,-1),(0,109,-1),30),'mid':((45,-40,14),(9,-39,2.8),45)}
out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=1600;scene.render.resolution_y=1100;scene.render.filepath=str(out/f'source_{name}.png');bpy.ops.render.render(write_still=True)
