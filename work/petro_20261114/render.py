import bpy,bmesh,sys,math,json,xml.etree.ElementTree as E
from pathlib import Path
from mathutils import Vector,Euler
import numpy as np
import hashlib
D=Path(__file__).parent
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'source'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
F=[[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],[4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]]
def put(name,v,f,color):
 me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in v],[],f);me.update()
 ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
 mat=bpy.data.materials.get(color) or bpy.data.materials.new(color);mat.diffuse_color=(*[int(color[i:i+2],16)/255 for i in [0,2,4]],1);me.materials.append(mat)
if mode=='source':
 d=np.load(D/'source.npz');v=d['v'];f=d['f'];T=v[f]
 for name,mask,col in [('under',T[:,:,1].mean(1)<-.35,'793D3B'),('upper',T[:,:,1].mean(1)>=-.35,'89949B')]:
  ff=f[mask];ids,ix=np.unique(ff,return_inverse=True);put(name,v[ids],ix.reshape(-1,3).tolist(),col)
else:
 sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
 for e in E.parse(D/'candidate.na').findall('./ship/part'):
  v,f=mesh(e);put(e.get('instanceId'),v,f.tolist(),e.find('color').get('hex'))
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO'
scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False
scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09);scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast'
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000
views={'perspective':((155,-220,115),(0,0,7),260,1800,1050),'side':((400,0,10),(0,0,10),254,2000,650),'top':((0,0,400),(0,0,0),254,600,2000),'stern':((32,142,12),(0,94,-2),65,1400,1000),'superstructure':((65,-72,58),(0,3,18),95,1500,1150),'bottom':((70,155,-75),(0,70,-4),120,1600,950)}
views.update({'bow':((24,-129,16),(0,-108,3),34,1600,1100),'bow_side':((70,-106,7),(0,-106,7),30,1600,1100)})
views['shaft_close']=((18,108,0),(3.4,87,-5),27,1500,1100)
if len(sys.argv)>sys.argv.index('--')+2:views={k:v for k,v in views.items() if k in sys.argv[sys.argv.index('--')+2].split(',')}
out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size,rx,ry) in views.items():
 cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry;scene.render.filepath=str(out/f'{mode}_{name}.png');bpy.ops.render.render(write_still=True)
if mode!='source':(out/'generated_render.json').write_text(json.dumps(dict(file=str(D/'candidate.na'),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),geometry_from_actual_XML=True,views=list(views),game_runtime_test=False),indent=2),'utf8')
