from itertools import product
from pathlib import Path
import sys

import bpy
from mathutils import Matrix,Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v5'))
from render_blender import imported,light,setup


views=[
    ('Marked',(1,.8,.23),([3.67,7.32,8.22],[4.98,8.26,8.84])),
    ('Deck',(.34,1,.27),([-5.1,7.0,5.45],[5.1,8.6,11.85])),
]


def render(folder,regions,counts=None):
    scene,cam=setup()
    before=imported(folder/'Before.obj')
    after=imported(folder/'After.obj')
    if counts is not None:
        assert (len(before),len(after))==counts
    lamp=light(scene,'Softbox',(3,5,1),760,11)
    for name,direction,(lo,hi) in regions:
        forward=Vector(direction).normalized()
        right=Vector((0,1,0)).cross(forward).normalized()
        up=forward.cross(right)
        basis=Matrix((right,up,forward))
        frame=[basis@Vector(q) for q in product(*zip(lo,hi))]
        ranges=[(min(v[i] for v in frame),max(v[i] for v in frame)) for i in range(3)]
        center=basis.transposed()@Vector([(a+b)/2 for a,b in ranges])
        cam.rotation_euler=basis.transposed().to_euler()
        cam.location=center+forward*40
        cam.data.ortho_scale=max(ranges[0][1]-ranges[0][0],
                                 (ranges[1][1]-ranges[1][0])*1480/690)*1.12
        lamp.location=center+up*7+right*2+forward*8
        lamp.rotation_euler=(center-lamp.location).to_track_quat('-Z','Y').to_euler()
        for label,visible,hidden in [('Before',before,after),('After',after,before)]:
            for obj in visible:
                obj.hide_render=False
            for obj in hidden:
                obj.hide_render=True
            scene.render.filepath=str(folder/f'{name}_{label}.png')
            bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    render(HERE,views,counts=(19,19))
