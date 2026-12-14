import bpy,numpy as np,mathutils
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
data=np.load('actual.npz')
allv=[]
for key in data:
 t=data[key];v=t.reshape(-1,3)[:,[0,2,1]];v[:,1]*=-1;allv.append(v)
 m=bpy.data.meshes.new(key);m.from_pydata(v.tolist(),[],np.arange(len(v)).reshape(-1,3).tolist());m.update()
 ob=bpy.data.objects.new(key,m);scene.collection.objects.link(ob)
 c=bytes.fromhex(key.split('_')[1]);ob.color=[(i/255)**2.0 for i in c]+[1]
cam=bpy.data.cameras.new('Camera');co=bpy.data.objects.new('Camera',cam);scene.collection.objects.link(co);scene.camera=co;cam.type='ORTHO'
scene.render.engine='BLENDER_WORKBENCH'
sh=scene.display.shading;sh.light='STUDIO';sh.studio_light='paint.sl';sh.color_type='OBJECT';sh.show_cavity=True;sh.cavity_type='BOTH';sh.curvature_ridge_factor=1.4;sh.curvature_valley_factor=1.5;sh.show_specular_highlight=False
scene.display.render_aa='16';scene.render.film_transparent=True;scene.view_settings.view_transform='Standard'
scene.render.resolution_percentage=100
def render(name,d,w,h,limit=None):
 v=np.concatenate(allv);v=v if limit is None else v[v[:,1]>-limit]
 q=mathutils.Vector(d).to_track_quat('Z','Y');R=np.array(q.to_matrix());u=v@R
 cen=(u.max(0)+u.min(0))/2;cen[2]+=50;co.location=R@cen;co.rotation_euler=q.to_euler()
 cam.ortho_scale=max(np.ptp(u[:,0]),np.ptp(u[:,1])*w/h)*1.09
 scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.filepath=str(Path(name+'.png').resolve());bpy.ops.render.render(write_still=True)
render('side',(-1,0,.03),2000,1050)
render('hero',(1,-.61,.38),2000,1340)
render('base',(1,.58,.39),1280,1030,4.7)
render('thumb',(1,-.89,.46),512,512)
render('forward',(-1,-.54,.32),1800,1180)
