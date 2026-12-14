from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
import bpy
import numpy as np
from mathutils import Vector
D=Path(__file__).resolve().parent;sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng
B=json.loads((D/'build_manifest.json').read_text(encoding='utf-8'));asset=Path(B['custom_part']);assert hashlib.sha256(asset.read_bytes()).hexdigest()==B['custom_sha256']
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for p in E.parse(asset).findall('./customPart/part'):
    v,f=ng.mesh(p);normal=None
    if p.get('id')=='701':v,f,normal=ng.native701_sides(v)
    coords=v[:,[0,2,1]]*np.array([1,-1,1]);me=bpy.data.meshes.new(p.get('instanceId'));me.from_pydata(coords.tolist(),[],f.tolist());me.update()
    if normal is not None:
        for poly in me.polygons:poly.use_smooth=True
        normal=normal[:,[0,2,1]]*np.array([1,-1,1]);me.normals_split_custom_set_from_vertices(normal.tolist())
    ob=bpy.data.objects.new(p.get('instanceId'),me);bpy.context.collection.objects.link(ob);h=p.find('color').get('hex');mat=bpy.data.materials.get(h) or bpy.data.materials.new(h);mat.diffuse_color=(*[int(h[i:i+2],16)/255 for i in [0,2,4]],1);me.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.view_settings.view_transform='Standard';scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.film_transparent=True;scene.render.resolution_x=scene.render.resolution_y=512;scene.render.resolution_percentage=100
cd=bpy.data.cameras.new('Custom part');cam=bpy.data.objects.new('Custom part',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.ortho_scale=83;cd.clip_end=1000;cam.location=(65,85,70);cam.rotation_euler=(Vector((0,0,-1))-cam.location).to_track_quat('-Z','Y').to_euler()
png=asset.with_suffix('.png');scene.render.filepath=str(png);bpy.ops.render.render(write_still=True)
(D/'thumbnail_manifest.json').write_text(json.dumps(dict(custom_sha256=B['custom_sha256'],png=str(png),png_sha256=hashlib.sha256(png.read_bytes()).hexdigest(),size=[512,512],transparent=True,actual_XML_geometry=True,game_runtime_test=False),ensure_ascii=False,indent=2),encoding='utf-8')
