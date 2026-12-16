"""Run with Blender -b --python render_na.py -- --file model.na --out previews.

0/701 native geometry only; unsupported parts are reported, never edited.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import bpy
import bmesh
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import native_geometry as native


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--file',required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--views-json',help='Map of view name to [position,target,ortho_scale,width,height]')
    ap.add_argument('--prefix',default='view')
    ap.add_argument('--save-blend',action='store_true')
    ap.add_argument('--normal-mode',choices=['native701','flat'],default='native701',help='Locally verified independent 701 side normals, or raw flat-triangle diagnostic')
    a = ap.parse_args(args)
    if not re.fullmatch(r'[A-Za-z0-9_-]+',a.prefix):
        ap.error('prefix must be a simple file label')
    path,out = Path(a.file).resolve(),Path(a.out).resolve()
    out.mkdir(parents=True,exist_ok=True)
    raw = path.read_bytes()
    root = ET.fromstring(raw)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    skipped,bounds = [],[]
    count = 0
    reflected_701 = 0
    maximum_float_error = 0.
    for part in root.findall('./ship/part'):
        result = native.mesh(part)
        if result is None:
            skipped.append(dict(instanceId=part.get('instanceId'),id=part.get('id'),modname=part.get('modname')))
            continue
        v,faces = result
        side_normals = None
        if part.get('id')=='701' and a.normal_mode=='native701':
            v,faces,side_normals = native.native701_sides(v)
            scale_node = part.find('scale')
            if scale_node is not None and np.prod([float(scale_node.get(k,1)) for k in 'xyz'])<0:
                # Unity computes normals in local space before inverse-transpose
                # transformation. World-space cross products invert under reflection.
                side_normals = -side_normals
                # Workbench is double-sided; align preview winding with the
                # corrected outward normals so it does not flip them again.
                faces = faces[:,[0,2,1]]
                reflected_701 += 1
            side_normals = side_normals[:,[0,2,1]]*np.array([1,-1,1])
        coords = v[:,[0,2,1]]*np.array([1,-1,1])
        maximum_float_error = max(maximum_float_error,float(np.linalg.norm(coords.astype(np.float32).astype(float)-coords,axis=1).max()))
        bounds.extend([coords.min(0),coords.max(0)])
        data = bpy.data.meshes.new('native-'+str(part.get('instanceId')))
        data.from_pydata(coords.tolist(),[],faces.tolist())
        data.update()
        if side_normals is not None:
            # Do not weld the six sides: Unity keeps their edges independent.
            for polygon in data.polygons:
                polygon.use_smooth=True
            data.normals_split_custom_set_from_vertices(side_normals.tolist())
        else:
            bm = bmesh.new();bm.from_mesh(data)
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
            bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=1e-10)
            bm.to_mesh(data);bm.free();data.update()
        ob = bpy.data.objects.new(str(part.get('instanceId')),data)
        bpy.context.collection.objects.link(ob)
        node = part.find('color')
        raw_hex = node.get('hex','808080') if node is not None else '808080'
        m_hex = re.fullmatch(r'([0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?)!?',raw_hex)
        if not m_hex:
            raise ValueError('Unsupported color hex for '+str(part.get('instanceId')))
        h = m_hex.group(1)
        mat = bpy.data.materials.get(h) or bpy.data.materials.new(h)
        mat.diffuse_color = (*[int(h[i:i+2],16)/255 for i in (0,2,4)],1)
        ob.data.materials.append(mat)
        count += 1
    report = dict(file=str(path),sha256=hashlib.sha256(raw).hexdigest(),supported_parts=count,
                  omitted_parts=skipped,geometry_from_actual_XML=True,
                  maximum_float32_coordinate_error_m=maximum_float_error,
                  preview_only_cleanup='0/flat preview welds within each part; native701 preserves independent sides; source XML untouched',
                  normal_mode=a.normal_mode,
                  native701_normal_model='Six independent sides, area-weighted normals shared only within each side; no cross-part smoothing' if a.normal_mode=='native701' else 'Raw flat triangle diagnostic',
                  reflected_701_preview_winding_adjusted=reflected_701,
                  material_limit='Solid base colors only; no game wood textures, alpha, gloss shaders or mod geometry',
                  game_runtime_test=False)
    if not bounds:
        report['error'] = 'No supported 0/701 geometry to render'
        (out/(a.prefix+'_render.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
        raise RuntimeError(report['error'])
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = 'BOTH'
    scene.display.shading.show_object_outline = False
    scene.display.shading.background_type = 'WORLD'
    scene.world.color = (.055,.07,.09)
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'Medium High Contrast'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    cd = bpy.data.cameras.new('Native QA')
    cam = bpy.data.objects.new('Native QA',cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cd.type = 'ORTHO'
    pts = np.array(bounds);lo,hi = pts.min(0),pts.max(0)
    center = (lo+hi)/2
    span = max(float((hi-lo).max()),1.)
    cd.clip_start = .01;cd.clip_end = span*30+100
    if a.views_json:
        views = json.loads(Path(a.views_json).read_text('utf-8'))
    else:
        views = {
            'perspective':[(center+span*np.array([.8,-1,.6])).tolist(),center.tolist(),span*1.2,1600,1100],
            'side':[(center+span*np.array([2,0,0])).tolist(),center.tolist(),span*1.1,1800,1000],
            'top':[(center+span*np.array([0,0,2])).tolist(),center.tolist(),span*1.1,1000,1800]}
    outputs=[]
    for name,values in views.items():
        if not re.fullmatch(r'[A-Za-z0-9_-]+',name):
            raise ValueError('Unsafe view name')
        pos,target,size,width,height = values
        if not (0<float(size) and 1<=int(width)<=8000 and 1<=int(height)<=8000):
            raise ValueError('Invalid view size/resolution')
        cam.location = pos
        direction = Vector(target)-cam.location
        if direction.length<=0:
            raise ValueError('Camera equals target')
        cam.rotation_euler = direction.to_track_quat('-Z','Y').to_euler()
        cd.ortho_scale = float(size)
        scene.render.resolution_x,scene.render.resolution_y = int(width),int(height)
        filename = out/(a.prefix+'_'+name+'.png')
        scene.render.filepath = str(filename)
        bpy.ops.render.render(write_still=True)
        outputs.append(dict(name=name,file=str(filename)))
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(out/(a.prefix+'.blend')))
    report['views'] = outputs
    (out/(a.prefix+'_render.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ['omitted_parts','views']},ensure_ascii=False))


if __name__=='__main__':
    main()
