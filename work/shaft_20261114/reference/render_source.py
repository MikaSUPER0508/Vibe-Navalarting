from pathlib import Path
import json,math
import bpy
from mathutils import Vector
D=Path(__file__).parent
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for item in json.loads((D/'preview_meshes.json').read_text('utf-8')):
 mesh=bpy.data.meshes.new(item['name']);mesh.from_pydata([(x,-z,y) for x,y,z in item['vertices']],[],item['faces']);mesh.update()
 ob=bpy.data.objects.new(item['name'],mesh);bpy.context.collection.objects.link(ob)
 mat=bpy.data.materials.new(item['name']);mat.diffuse_color=tuple(item['color'])+(1,);ob.data.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False
scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=1000
views={'source_underside_angle':((27,147,-32),(0,113,-6.5),48,1700,1200),'source_bottom':((0,111,-80),(0,111,-6.5),48,1300,1700),'source_starboard':((50,117,-14),(0,111,-6.5),46,1800,1100)}
for name,(pos,target,scale,rx,ry) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=scale;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.filepath=str(D/f'{name}.png');bpy.ops.render.render(write_still=True)
