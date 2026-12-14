import bpy
import numpy as np
import sys
from pathlib import Path
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_geometry import hull_and_groups, HULL_COMPONENTS, HERE

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
hull, groups, parts = hull_and_groups()

def mat(color, name):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    return m

def make(name, triangles, material):
    vertices, inverse = np.unique(np.round(triangles.reshape(-1,3),4), axis=0, return_inverse=True)
    data = bpy.data.meshes.new(name)
    data.from_pydata((vertices[:,[0,2,1]] * [1,-1,1]).tolist(), [], inverse.reshape(-1,3).tolist())
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)

make('Hull',hull,mat((0.38,0.43,0.48),'shell'))
colors = ((.70,.64,.54),(.54,.67,.73),(.62,.67,.59),(.64,.57,.63))
for i,(key,tri) in enumerate(groups.items()):
    body = HULL_COMPONENTS.get(key)
    if body is not None:
        tri = np.concatenate([t for j,t in enumerate(parts[key]) if j != body])
    make(key,tri,mat(colors[i%len(colors)],key))

scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'MATERIAL'
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = 'BOTH'
scene.display.shading.background_type = 'WORLD'
scene.world.color = (.12,.15,.18)
scene.view_settings.view_transform = 'Standard'
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_percentage = 100
cam = bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'))
bpy.context.collection.objects.link(cam)
scene.camera = cam
cam.data.type = 'ORTHO'
for name, pos, target, size, width, height in [
    ('side',(200,0,18),(0,0,18),175,1550,610),
    ('top',(0,0,175),(0,0,0),173,680,1480),
    ('structures',(70,-63,53),(0,-4,14),91,1440,780),
    ('stern',(-48,122,27),(0,63,0),52,1150,710),
    ('bow',(56,-128,36),(0,-62,0),58,1150,710),
]:
    if name in ('stern','bow'):
        for obj in bpy.context.scene.objects:
            if obj.type == 'MESH':
                obj.hide_render = obj.name != 'Hull'
    cam.location = pos
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale = size
    cam.data.clip_end = 500
    scene.render.resolution_x, scene.render.resolution_y = width,height
    scene.render.filepath = str(HERE / ('source_'+name+'.png'))
    bpy.ops.render.render(write_still=True)
