from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent

if '--render' in sys.argv:
    import bpy
    from mathutils import Matrix,Vector
    sys.path.insert(0,str(HERE.parent/'955A_v5'))
    from render_blender import imported,light,setup

    scene,camera=setup()
    scene.cycles.samples=32
    scene.render.resolution_x=900
    scene.render.resolution_y=900
    objects=imported(HERE/'955A_V10_Render.obj')
    assert any(o.name.startswith('Sail_draft_scales') for o in objects)
    assert any(o.name.startswith('Stern_rudder_draft_scales') for o in objects)
    lamp=light(scene,'Draft scale light',(0,0,0),710,8)
    for name,point,direction,width in (
        ('Sail_Draft_Scale',(1.46,9.91,31.70),(1,.02,.10),3.15),
        ('Rudder_Draft_Scale',(.19,6.92,-73.85),(1,.025,.035),5.16),
    ):
        for side in (-1,1):
            center=Vector((-side*point[0],*point[1:]))
            aim=Vector((-side*direction[0],*direction[1:])).normalized()
            camera.location=center+aim*22
            right=Vector((0,1,0)).cross(aim).normalized()
            up=aim.cross(right)
            camera.rotation_euler=Matrix((right,up,aim)).transposed().to_euler()
            camera.data.ortho_scale=width
            lamp.location=center+aim*5+up*3+right
            lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(HERE/f'{name}_{side}.png')
            bpy.ops.render.render(write_still=True)
else:
    import numpy as np
    from build_v10 import CANDIDATE,V8,mesh_read
    from export_view import export

    iid,v,f,n=mesh_read(HERE/'Sail.txt')
    np.savez_compressed(HERE/'Sail.npz',iid=iid,v=v,f=f,n=n)
    stock=dict(np.load(V8/'Stock.npz'))
    stock.update(dict(np.load(HERE/'Digits.npz')))
    np.savez_compressed(HERE/'Stock.npz',**stock)
    obj=HERE/'955A_V10_Render.obj'
    export(obj,model=CANDIDATE,coamings=HERE/'Stock.npz',sail_mesh=HERE/'Sail.npz')
    # Reflect Unity's X axis for Blender's right-handed view and keep outward faces.
    lines=[]
    for row in obj.read_text('ascii').splitlines():
        if row.startswith(('v ','vn ')):
            tag,x,y,z=row.split()
            row=f'{tag} {-float(x):.8f} {y} {z}'
        elif row.startswith('f '):
            tag,a,b,c=row.split()
            row=f'{tag} {a} {c} {b}'
        lines.append(row)
    obj.write_text('\n'.join(lines)+'\n',encoding='ascii')
