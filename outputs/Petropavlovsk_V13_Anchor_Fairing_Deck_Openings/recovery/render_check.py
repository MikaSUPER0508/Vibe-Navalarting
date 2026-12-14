from pathlib import Path
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

import bpy
import numpy as np
from mathutils import Vector

D=Path(__file__).resolve().parent
PRIOR=D.parent/'petro_v11_refine_20261121'
sys.path.insert(0,str(PRIOR))
from render import draw, vals, ng


def setup():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    scene.render.engine='BLENDER_WORKBENCH'
    shade=scene.display.shading
    shade.light='STUDIO';shade.color_type='MATERIAL';shade.show_shadows=True
    shade.show_cavity=True;shade.cavity_type='BOTH';shade.show_object_outline=False
    shade.background_type='WORLD';scene.world.color=(.055,.07,.09)
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='Medium High Contrast'
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    cd=bpy.data.cameras.new('Check');cd.type='ORTHO';cd.clip_start=.01;cd.clip_end=2000
    camera=bpy.data.objects.new('Check',cd);scene.collection.objects.link(camera);scene.camera=camera
    return scene,camera


def native1669(mesh):
    lines=Path(mesh).read_text('utf-8-sig').splitlines()
    _,ident,nv,nf=lines[0].split();nv=int(nv);nf=int(nf)
    v=np.array([list(map(float,q.split()[1:])) for q in lines[1:1+nv]])
    f=np.array([list(map(int,q.split()[1:4])) for q in lines[1+nv:]])
    normals=Path(str(mesh)+'.normals').read_text('utf-8-sig').splitlines()
    n=np.array([list(map(float,q.split())) for q in normals[1:]])
    assert len(f)==nf and len(n)==nf*3
    return ident,v,f,n


def parts_of(path,bounds):
    native=np.load(PRIOR/'local_native_preview_mesh.npz')
    prefabs={q[1:]:(native[q],native['f'+q[1:]]) for q in native.files if q.startswith('v')}
    lo,hi=np.array(bounds)
    for e in ET.parse(path).findall('./ship/part'):
        kind=e.get('id')
        xyz=vals(e,'position')
        if kind=='1669':
            continue
        if kind in ['0','701']:
            v,f=ng.mesh(e)
        elif kind in prefabs:
            vs,fs=prefabs[kind]
            v=xyz+(vs*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
            f=fs[:,[0,2,1]] if np.prod(vals(e,'scale'))<0 else fs
        else:
            continue
        if np.all(v.max(0)>=lo) and np.all(v.min(0)<=hi):
            draw(e,v,f,{'701':'vertex','0':'type0'}.get(kind,'prop'))


def liner(path,mesh):
    ident,v,f,n=native1669(mesh)
    e=ET.parse(path).find(f'./ship/part[@instanceId="{ident}"]')
    rotation=ng.rotation(e.find('rotation'))
    v=vals(e,'position')+(v*vals(e,'scale'))@rotation.T
    draw(e,v,f,'freeform',n@rotation.T)
    return bpy.data.objects.get(ident)


def render(scene,camera,name,view):
    loc,target,scale,w,h=view
    camera.location=loc
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=scale
    scene.render.resolution_x=w;scene.render.resolution_y=h
    folder=D/'renders';folder.mkdir(exist_ok=True)
    scene.render.filepath=str(folder/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def main():
    mode,*args=sys.argv[sys.argv.index('--')+1:]
    scene,camera=setup()
    before=D/'input.na'
    after=D/'candidate.na'
    anchor_view=[[14,-97,13],[1.9,-104.8,6.4],12,1600,1070]
    if mode.startswith('anchor'):
        parts_of(before,[[-9,-.3,93],[9,10,118]])
        for variant in args:
            if variant=='before':
                part=liner(before,PRIOR/'candidate_freeform_mesh.txt')
            elif mode=='anchor_final':
                part=liner(after,D/'candidate_mesh.txt')
            else:
                part=liner(D/f'anchor_{variant}.na',D/f'mesh_{variant}.txt')
            render(scene,camera,'anchor_'+variant,anchor_view)
            if mode=='anchor_final' and variant!='before':
                render(scene,camera,'anchor_port',[[-14,-97,13],[-1.9,-104.8,6.4],12,1600,1070])
            bpy.data.objects.remove(part,do_unlink=True)
    elif mode in ('deck','deck_before'):
        views={
            'stairwells_example': ([[10.3,16.8,14.2],[4.83,12.7,6.13],5.35,1350,1040],
                                   [[.5,2,-19],[10,11,-7]]),
            'stairwells_port': ([[-10.3,17.55,14.2],[-4.83,13.45,6.13],5.35,1350,1040],
                                [[-10,2,-20],[-.5,11,-7]]),
            'stairwells_forward': ([[5,-9,17.7],[.45,-4.88,10.42],6.7,1450,1090],
                                   [[-6,7,.8],[6,16,9.3]]),
            'stairwell_bridge': ([[-3,-9.9,27.1],[0,-7.13,21.8],4.4,1320,1000],
                                 [[-4,18,3],[4,26,11]]),
            'round_platform_hatch': ([[1.1,26.6,25],[0,26.31,16.21],3.0,1160,900],
                                     [[-3.5,12,-30],[3.5,19,-23.5]]),
        }
        if mode=='deck_before':
            views={'stairwells_example_before':views['stairwells_example']}
        for name, (view,bounds) in views.items():
            parts_of(after if mode=='deck' else before,bounds)
            render(scene,camera,name,view)
            for o in list(bpy.data.objects):
                if o.type=='MESH':
                    bpy.data.objects.remove(o,do_unlink=True)
    if mode in ('anchor_final','deck'):
        status=dict(candidate_sha256=hashlib.sha256(after.read_bytes()).hexdigest(), mode=mode,
                    native_game_mesh_for_1669=mode=='anchor_final', native_rails=True, in_game_tested=False)
        (D/'renders'/f'{mode}.json').write_text(json.dumps(status,indent=2),'utf8')


if __name__=='__main__':
    main()
