from itertools import product
from pathlib import Path
import sys

import bpy
from mathutils import Vector, Matrix


def imported(path):
    bpy.ops.wm.obj_import(filepath=str(path),forward_axis='Y',up_axis='Z',
                          use_split_objects=True)
    objects=list(bpy.context.selected_objects)
    return [o for o in objects if o.type=='MESH']


def light(scene,name,location,energy,size):
    source=bpy.data.lights.new(name,'AREA')
    source.energy=energy
    source.shape='DISK'
    source.size=size
    obj=bpy.data.objects.new(name,source)
    obj.location=location
    obj.rotation_euler=(-Vector(location)).to_track_quat('-Z','Y').to_euler()
    scene.collection.objects.link(obj)
    return obj


def collection(scene,name,objects):
    group=bpy.data.collections.new(name)
    scene.collection.children.link(group)
    for obj in objects:
        for existing in list(obj.users_collection):
            existing.objects.unlink(obj)
        group.objects.link(obj)
    return group


VIEWS=[
    ('Sail',(1,.65,.86),([-2.0,7.99,43.45],[2.0,10.75,46.12])),
    ('Deck',(.34,1,.27),([-5.25,7.04,5.4],[5.25,8.42,15.5])),
    ('Bow',(0,.45,.95),([-4.25,1.05,80.03],[4.25,6.10,85.01])),
    ('Walkway',(1,.48,.02),([5.92,2.98,-3.1],[6.84,4.78,4.10])),
]


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=48
    scene.cycles.use_denoising=False
    scene.render.resolution_x=1480
    scene.render.resolution_y=690
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA'
    scene.render.film_transparent=True
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=.60
    world=bpy.data.worlds.new('Soft studio')
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs['Color'].default_value=(.65,.69,.75,1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value=.80
    scene.world=world
    cam=bpy.data.objects.new('Compare camera',bpy.data.cameras.new('Compare camera'))
    scene.collection.objects.link(cam)
    cam.data.type='ORTHO'
    cam.data.clip_start=.005
    cam.data.clip_end=350
    scene.camera=cam
    return scene,cam


def render(source,current,output, *, views=VIEWS, scene_name='955A_V5_Review.blend',
           native_label='V5'):
    scene,cam=setup()
    references=imported(source)
    native=imported(current)
    original=collection(scene,'Submerged reference • original UV',references)
    current_model=collection(scene,'NavalArt save geometry',native)
    print('IMPORTED',len(references),len(native),flush=True)
    hull=next(o for o in references if o.name.startswith('Hull'))
    assert hull.data.uv_layers and len(hull.data.polygons)>100
    assert max(o.dimensions.z for o in references)>160 and max(o.dimensions.z for o in native)>140
    for mat in hull.data.materials:
        if mat is None: continue
        textures=[node for node in mat.node_tree.nodes if node.type=='TEX_IMAGE' and node.image]
        diffuse=next(t for t in textures if 'MainTex' in t.image.name)
        assert tuple(diffuse.image.size)==(4096,2048)
        diffuse.interpolation='Linear'
        normal_texture=next(t for t in textures if 'BumpMap' in t.image.name)
        normal_texture.image.colorspace_settings.name='Non-Color'
        for link in list(normal_texture.outputs['Color'].links):
            mat.node_tree.links.remove(link)
        normal=mat.node_tree.nodes.new('ShaderNodeNormalMap')
        normal.inputs['Strength'].default_value=.33
        shader=next(node for node in mat.node_tree.nodes if node.type=='BSDF_PRINCIPLED')
        mat.node_tree.links.new(normal_texture.outputs['Color'],normal.inputs['Color'])
        mat.node_tree.links.new(normal.outputs['Normal'],shader.inputs['Normal'])
    lamp=light(scene,'Large softbox',(3,5,1),760,11)
    for name,direction,(lo,hi) in views:
        aim=Vector(direction).normalized()
        right=Vector((0,1,0)).cross(aim).normalized()
        up=aim.cross(right)
        basis=Matrix((right,up,aim))
        projections=[basis@Vector(q) for q in product(*zip(lo,hi))]
        lows=[min(p[i] for p in projections) for i in range(3)]
        highs=[max(p[i] for p in projections) for i in range(3)]
        center=basis.transposed()@Vector([(a+b)/2 for a,b in zip(lows,highs)])
        cam.rotation_euler=basis.transposed().to_euler()
        cam.location=center+aim*40
        cam.data.ortho_scale=max(highs[0]-lows[0],(highs[1]-lows[1])*1480/690)*1.08
        lamp.location=center+up*7+right*2+aim*8
        lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
        for label,show,hide in [('OBJ',references,native),(native_label,native,references)]:
            for o in show: o.hide_render=False
            for o in hide: o.hide_render=True
            scene.render.filepath=str(output/f'{name}_{label}.png')
            bpy.ops.render.render(write_still=True)
    original.hide_viewport=True
    original.hide_render=True
    current_model.hide_viewport=False
    for obj in native: obj.hide_render=False
    for obj in references: obj.hide_render=False
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(output/scene_name))


if __name__=='__main__':
    render(*[Path(x) for x in sys.argv[sys.argv.index('--')+1:]])
