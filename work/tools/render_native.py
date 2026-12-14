"""Offline actual-.na previews, including the local game's adjustable-hull law."""
from pathlib import Path
import bpy,bmesh,math,json,hashlib,argparse,sys,xml.etree.ElementTree as ET
from mathutils import Vector,Euler
args=sys.argv[sys.argv.index('--')+1:]
ap=argparse.ArgumentParser();ap.add_argument('--kind',choices=['hull','bridge'],required=True)
ap.add_argument('--file',required=True);ap.add_argument('--out',required=True)
ap.add_argument('--prefix',default='after');ap.add_argument('--summary');ap.add_argument('--views');ap.add_argument('--views-json')
ap.add_argument('--rays',action='store_true')
a=ap.parse_args(args);path=Path(a.file).resolve();out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
F=[[0,1,2],[2,1,3],[5,4,6],[6,7,5],[1,7,3],[7,1,5],[4,0,6],[6,0,2],[1,0,5],[5,0,4],[7,2,3],[7,6,2]]
for e in ET.parse(path).findall('./ship/part'):
    pos=Vector([float(e.find('position').get(k)) for k in 'xyz'])
    rot=Euler([math.radians(float(e.find('rotation').get(k))) for k in 'xyz'],'ZXY').to_matrix()
    scale=[float(e.find('scale').get(k)) for k in 'xyz']
    if e.get('id')=='701':
        d=e.find('vertexData');v=[Vector([float(d.get(pre+k))*scale[j] for j,k in enumerate('xyz')]) for pre in ['a','b','c','d','i','ii','iii','iv']];faces=F
    else:
        assert e.get('id')=='0',e.get('id')
        d=e.find('data');f=lambda k,default:float(d.get(k,default))
        L,H,fw,bw=f('length',1),f('height',1),f('frontWidth',1),f('backWidth',1)
        uc,dc,hs,ho=f('upCurve',1),f('downCurve',1),f('heightScale',1),f('heightOffset',0)
        fs,bs=f('frontSpread',0),f('backSpread',0);v=[]
        for front in [True,False]:
            for i in range(24):
                u,w=math.sin(i*math.pi/12),math.cos(i*math.pi/12)
                if (0<i<6) or (18<i<24):c=uc
                elif 6<i<18 and i!=12:c=dc
                else:c=1
                m=max(abs(u),abs(w));u,w=(u/m)*(1-c)+u*c,(w/m)*(1-c)+w*c
                x=u*(fw if front else bw)/2+(w+1)*.5*(fs if front else bs)/2*u
                y=max(-H/2,min(H/2,w*H/2*hs+ho*H)) if front else w*H/2
                v.append(Vector([x*scale[0],y*scale[1],(L/2 if front else -L/2)*scale[2]]))
        faces=[]
        for i in range(24):j=(i+1)%24;faces.extend([[i,j,24+i],[24+i,j,24+j]])
        for i in range(1,23):faces.extend([[0,i+1,i],[24,24+i,24+i+1]])
    coords=[rot@q+pos for q in v]
    mesh=bpy.data.meshes.new(e.get('instanceId'));mesh.from_pydata([(q.x,-q.z,q.y) for q in coords],[],faces);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7);bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=1e-10);bm.to_mesh(mesh);bm.free();mesh.update()
    ob=bpy.data.objects.new(e.get('instanceId'),mesh);bpy.context.collection.objects.link(ob)
    h=e.find('color').get('hex');mat=bpy.data.materials.get(h) or bpy.data.materials.new(h)
    mat.diffuse_color=(*[int(h[i:i+2],16)/255 for i in (0,2,4)],1);ob.data.materials.append(mat)
scene=bpy.context.scene;scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=True
scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH';scene.display.shading.show_object_outline=False
scene.display.shading.background_type='WORLD';scene.world.color=(.055,.07,.09)
scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast'
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
cd=bpy.data.cameras.new('QA');cam=bpy.data.objects.new('QA',cd);scene.collection.objects.link(cam);scene.camera=cam;cd.type='ORTHO';cd.clip_end=3000
if a.kind=='hull':
    views={'perspective':((180,-235,145),(0,0,12),290,2000,1100),
           'side':((400,0,12),(0,0,12),305,2400,1000),'top':((0,0,400),(0,0,0),305,1000,2400),
           'bow_angle':((43,-165,23),(0,-119,1),70,1800,1300),
           'bow_side':((180,-113,-.8),(0,-113,-.8),65,2000,1100),
           'edging':((30,-84,24),(9,-77,6.3),18,1800,1200),
           'side_mid':((190,8,6),(0,8,1),150,2200,1000),
           'stern_join':((27,166,19),(0,134,6),34,1800,1200)}
else:
    shift=[0,0,0]
    if a.summary:shift=json.loads(Path(a.summary).read_text('utf8')).get('translation_from_ship_m',[0,0,0])
    d=Vector((shift[0],-shift[2],shift[1]))
    source={'side_sill_close':((22,-24,27),(0,-25,24),16,1800,1600),
            'bridge_front':((0,-65,26.5),(0,-27,26.5),20,1800,1400),
            'bridge_profile':((60,-26,27),(0,-26,27),21,1800,1400),
            'roof_platform':((19,-40,36),(0,-24,29),15,1800,1600),
            'highest_platform':((17,-38,43),(0,-22,37.6),12,1800,1600),
            'aft_ledge':((10,0,30),(0,-17,26),16,1800,1500),
            'wall_seam':((23,-43,19),(0,-28,17),13,1800,1500),
            'lower_support_underside':((15,-48,10),(0,-34,15.8),13,1800,1500)}
    views={name:(Vector(pos)+d,Vector(target)+d,size,rx,ry) for name,(pos,target,size,rx,ry) in source.items()}
    views['perspective']=((70,-70,47),(0,0,22),58,1600,1900)
if a.views_json:views.update(json.loads(Path(a.views_json).read_text('utf-8')))
if a.views:views={k:v for k,v in views.items() if k in a.views.split(',')}
for name,(pos,target,size,rx,ry) in views.items():
    cam.location=pos;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cd.ortho_scale=size;scene.render.resolution_x=rx;scene.render.resolution_y=ry
    scene.render.filepath=str(out/f'{a.prefix}_{name}.png');bpy.ops.render.render(write_still=True)
if a.rays:
    frame=cd.view_frame(scene=scene);xmin,xmax=min(q.x for q in frame),max(q.x for q in frame);ymin,ymax=min(q.y for q in frame),max(q.y for q in frame)
    quat=cam.rotation_euler.to_quaternion();ray=[];deps=bpy.context.evaluated_depsgraph_get()
    for x in range(650,1401,50):
        for y in range(1235,1246):
            origin=cam.location+quat@Vector((xmin+(x/rx)*(xmax-xmin),ymax-(y/ry)*(ymax-ymin),0))
            hit,loc,normal,index,ob,matrix=scene.ray_cast(deps,origin,quat@Vector((0,0,-1)))
            if hit:ray.append(dict(pixel=[x,y],part=ob.name,position=[loc.x,loc.z,-loc.y]))
    (out/'ray_probe.json').write_text(json.dumps(ray,indent=2),'utf8')
(out/f'{a.prefix}_render.json').write_text(json.dumps(dict(file=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),views=list(views),geometry_from_actual_XML=True,adjustable_hull_model='Local AdjustableHull.cs ring, spread, curve, heightScale and heightOffset rules',render_only_cleanup='Weld coincident preview vertices and remove zero-area triangles; saved model unchanged',game_runtime_test=False),ensure_ascii=False,indent=2),'utf8')
