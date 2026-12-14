import bpy,sys,json,hashlib,xml.etree.ElementTree as E,numpy as np
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent
sys.path.insert(0,str(D.parent/'shaft_20261114'))
from native_geometry import mesh,rotation
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)

def put(name,v,f,color,native701=False):
    if native701:
        vv=[];ff=[]
        for k in range(0,len(f),2):
            ids=list(dict.fromkeys(f[k]+f[k+1]));offset=len(vv);vv.extend(v[ids])
            ff.extend([[offset+ids.index(i) for i in face] for face in f[k:k+2]])
        v=np.array(vv);f=ff
    me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in v],[],f);me.update()
    if native701:
        for p in me.polygons:p.use_smooth=True
        points=np.array([p.co[:] for p in me.vertices]);normals=np.zeros_like(points)
        for face in f:
            a,b,c=points[face];n=np.cross(b-a,c-a)
            for i in face:normals[i]+=n
        normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-20)
        me.normals_split_custom_set_from_vertices(normals.tolist())
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
    mat=bpy.data.materials.get(color) or bpy.data.materials.new(color)
    mat.diffuse_color=(*[int(color[k:k+2],16)/255 for k in [0,2,4]],1);me.materials.append(mat)

path=D/'candidate.na';root=E.parse(path);skipped=[]
byid={int(e.get('instanceId')):e for e in root.findall('./ship/part')}
for i,e in byid.items():
    q=mesh(e)
    if q is None:skipped.append(dict(instanceId=i,type=e.get('id')));continue
    v,f=q;put(str(i),v,f.tolist(),e.find('color').get('hex'),e.get('id')=='701')
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False
scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09)
scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast'
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam)
scene.camera=cam;cd.type='ORTHO';cd.clip_end=2000;cd.clip_start=.001
def to_b(q):return Vector((q[0],-q[2],q[1]))
views={}
for label,i in [('starboard',26),('port',14698)]:
    e=byid[i];o=np.array([float(e.find('position').get(k)) for k in 'xyz'])
    r=rotation(e.find('rotation'));n=r[:,2];h=r[:,0];up=r[:,1]
    views[label+'_face']=(o+n*5,o+up*.05,1.7,1500,1500)
    views[label+'_oblique']=(o+n*4+h*2+up*1.2,o+up*.05,1.9,1500,1300)
    views[label+'_rim_close']=(o+n*1.2-h*3.2+up*.4,o+up*.1,1.55,1800,1500)
views['bow_both']=([18,17,137],[0,5,111],25,1800,1200)
views['bow_head_on']=([0,5.8,145],[0,5.8,112],8,1800,1200)
out=D/'previews';out.mkdir(exist_ok=True)
for name,(pos,target,size,rx,ry) in views.items():
    cam.location=to_b(pos);cam.rotation_euler=(to_b(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry
    scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
(out/'render_manifest.json').write_text(json.dumps(dict(candidate_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    actual_native_XML_mesh=True,native701_face_group_normals=True,views=list(views),skipped=skipped,
    note='CustomPart 250 wrappers have no visible mesh; their five 701 children are rendered. Three mod turret meshes are unavailable offline.',
    game_runtime_test=False),indent=2),'utf8')
