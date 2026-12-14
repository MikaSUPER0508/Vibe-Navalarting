from pathlib import Path
import bpy
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import numpy as np
from mathutils import Vector

D=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng


def vals(e,tag):
    return np.array([float(e.find(tag).get(k)) for k in 'xyz'])


def freeform_native():
    lines=(D/'candidate_freeform_mesh.txt').read_text('utf-8-sig').splitlines()
    entries={}
    cursor=0
    while cursor<len(lines):
        mark,ident,nv,nf=lines[cursor].split()
        cursor+=1;nv,nf=int(nv),int(nf)
        v=np.array([list(map(float,q.split()[1:])) for q in lines[cursor:cursor+nv]])
        cursor+=nv
        f=np.array([list(map(int,q.split()[1:4])) for q in lines[cursor:cursor+nf]])
        cursor+=nf
        entries[ident]=(v,f)
    normals=(D/'candidate_freeform_mesh.txt.normals').read_text('utf-8-sig').splitlines()
    cursor=0
    while cursor<len(normals):
        ident,count=normals[cursor].split();count=int(count);cursor+=1
        nn=np.array([list(map(float,q.split())) for q in normals[cursor:cursor+count]])
        cursor+=count
        entries[ident]=(*entries[ident],nn)
    return entries


def material(hexadecimal,view):
    mat=bpy.data.materials.get(hexadecimal)
    if not mat:
        mat=bpy.data.materials.new(hexadecimal)
        rgb=[int(hexadecimal[n:n+2],16)/255 for n in (0,2,4)]
        mat.diffuse_color=(*rgb,1)
    return mat


def draw(part, v, f, mode, corner_normals=None):
    h=part.find('color').get('hex','81919A')
    reflected=np.prod(vals(part,'scale'))<0
    custom_n=None
    if mode=='vertex':
        v,f,custom_n=ng.native701_sides(v)
        if reflected:
            f=f[:,[0,2,1]]
            custom_n=-custom_n
        custom_n=custom_n[:,[0,2,1]]*np.array([1,-1,1])
    coords=v[:,[0,2,1]]*np.array([1,-1,1])
    ident=part.get('instanceId')
    me=bpy.data.meshes.new('native_'+ident)
    me.from_pydata(coords.tolist(),[],f.tolist())
    me.update()
    ob=bpy.data.objects.new(ident,me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(material(h,mode))
    if custom_n is not None:
        for q in me.polygons:q.use_smooth=True
        me.normals_split_custom_set_from_vertices(custom_n.tolist())
    elif corner_normals is not None and len(corner_normals)==len(me.loops):
        for q in me.polygons:q.use_smooth=True
        me.normals_split_custom_set((corner_normals[:,[0,2,1]]*[1,-1,1]).tolist())
    elif mode in ('prop','freeform'):
        for q in me.polygons:q.use_smooth=True


def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['after']
    stage=args[0]
    focus=args[1] if len(args)>1 else 'all'
    preview=D/('after' if stage=='after' else 'before_extended')
    preview.mkdir(exist_ok=True)
    filename=D/('candidate.na' if stage=='after' else 'input.na')
    parts=ET.parse(filename).findall('./ship/part')
    native=np.load(D/'local_native_preview_mesh.npz')
    freeform=freeform_native() if stage=='after' else {}
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    skipped=[];drawn=[]
    for e in parts:
        kind=e.get('id');i=e.get('instanceId')
        xyz=vals(e,'position')
        if focus=='anchor' and (xyz[2]<89 or xyz[2]>119 or xyz[1]<1.):
            continue
        if kind in ['701','0']:
            v,f=ng.mesh(e)
            draw(e,v,f,'vertex' if kind=='701' else 'type0')
        elif 'v'+kind in native:
            v=xyz+(native['v'+kind]*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
            f=native['f'+kind]
            if np.prod(vals(e,'scale'))<0:f=f[:,[0,2,1]]
            draw(e,v,f,'prop')
        elif kind=='1669' and i in freeform:
            v,f,normals=freeform[i]
            v=xyz+(v*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
            draw(e,v,f,'freeform',normals@ng.rotation(e.find('rotation')).T)
        else:
            skipped.append(dict(id=i,type=kind))
            continue
        drawn.append(i)
    scene=bpy.context.scene
    scene.render.engine='BLENDER_WORKBENCH'
    scene.display.shading.light='STUDIO'
    scene.display.shading.color_type='MATERIAL'
    scene.display.shading.show_shadows=True
    scene.display.shading.show_cavity=True
    scene.display.shading.cavity_type='BOTH'
    scene.display.shading.show_object_outline=False
    scene.display.shading.background_type='WORLD'
    scene.world.color=(.055,.07,.09)
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='Medium High Contrast'
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    cd=bpy.data.cameras.new('Verification')
    camera=bpy.data.objects.new('Verification',cd);scene.collection.objects.link(camera);scene.camera=camera
    cd.type='ORTHO';cd.clip_start=.01;cd.clip_end=2000
    views={
        'superstructure':[[68,-68,78],[0,4,13],82,1550,1100],
        'forward_platforms':[[29,-39,35],[0,-9,12],38,1520,1120],
        'aft_platforms':[[30,10,31],[0,23,11],38,1520,1100],
        'fore_deflector':[[22,-44,17],[0,-60,5],25,1450,960],
        'mid_deflector':[[22,-15,16],[0,-29,4.8],27,1450,960],
        'aft_deflector':[[22,92,16],[0,75,4.8],27,1450,960],
        'anchor_starboard':[[14,-97,13],[1.9,-104.8,6.4],12,1600,1070],
        'anchor_port': [[-14,-97,13],[-1.9,-104.8,6.4],12,1600,1070],
        'anchor_side':[[22,-102,7.5],[2,-104.8,6.4],8.2,1500,930],
        'anchor_top':[[.5,-105,28],[0,-104.5,6],10.7,1500,1150],
    }
    if focus=='anchor':
        views={k:v for k,v in views.items() if k.startswith('anchor_')}
    for name,(loc,target,scale,w,h) in views.items():
        camera.location=loc;camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
        cd.ortho_scale=scale
        scene.render.resolution_x=w;scene.render.resolution_y=h
        scene.render.filepath=str(preview/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    (preview/(focus+'_render.json')).write_text(json.dumps(dict(
        candidate_sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),views=list(views),drawn=len(drawn),
        unsupported=skipped,game_runtime=False,freeform_from_installed_spline_evaluator=bool(freeform),
        native_rail_and_anchor_geometry_from_local_prefabs=True),indent=2),'utf8')


if __name__=='__main__':
    main()
