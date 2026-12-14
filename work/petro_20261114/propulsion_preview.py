import bpy,sys,json,xml.etree.ElementTree as E,numpy as np
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
mode=sys.argv[sys.argv.index('--')+1];bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def put(name,v,f):
 me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in v],[],f);me.update();ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);mat=bpy.data.materials.get('grey') or bpy.data.materials.new('grey');mat.diffuse_color=(.55,.61,.64,1);me.materials.append(mat)
if mode=='source':
 d=np.load(D/'source.npz');v=d['v'];f=d['f'];C={r['id']:r for r in json.loads((D/'components.json').read_text('utf8'))}
 for cid in [93775,97874,92438,96322,93108]:
  ff=f[C[cid]['ix']];ids,ix=np.unique(ff,return_inverse=True);put(str(cid),v[ids],ix.reshape(-1,3).tolist())
else:
 P=json.loads((D/'parts.json').read_text('utf8'));xml={int(e.get('instanceId')):e for e in E.parse(D/'candidate.na').findall('./ship/part')}
 for p in P:
  if p['group']!='Propulsion shafts and supports':continue
  v,f=mesh(xml[p['instanceId']])
  if v[:,0].mean()<=0:continue
  put(str(p['instanceId']),v,f.tolist())
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False;scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast';scene.render.resolution_x=1800;scene.render.resolution_y=650;scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=1000;cd.ortho_scale=35
for name,pos,target in [('side',(50,84,-3.5),(3.5,84,-3.5)),('angle',(22,112,6),(3.5,84,-4.5))]:
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();scene.render.filepath=str(D/'previews'/f'propulsion_{mode}_{name}.png');bpy.ops.render.render(write_still=True)
