from pathlib import Path
import sys,xml.etree.ElementTree as ET
import bpy
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v12_openings_fair_20261121'))
import render_check as show
from render import draw, ng
show.D=D
scene,camera=show.setup()
partpath=next((D/'custom').glob('*/*.napart'))
for p in ET.parse(partpath).findall('./customPart/part'):
    v,f=ng.mesh(p)
    draw(p,v,f,{'701':'vertex','0':'type0'}[p.get('id')])
scene.render.film_transparent=True
view=[[3.7,-7.2,5],[0,0,.57],8.1,512,512]
show.render(scene,camera,'custom',view)
for o in list(bpy.data.objects):
    if o.type=='MESH':bpy.data.objects.remove(o,do_unlink=True)
t=np.load(D/'custom_source.npz')['tris'];v=t.reshape(-1,3)
sample=ET.fromstring('<part instanceId="0"><scale x="1" y="1" z="1"/><color hex="81919A"/></part>')
draw(sample,v,np.arange(len(v)).reshape(-1,3),'prop')
show.render(scene,camera,'custom_obj',view)

