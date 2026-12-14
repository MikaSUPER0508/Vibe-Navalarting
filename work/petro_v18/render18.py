from pathlib import Path
import sys, xml.etree.ElementTree as ET
import bpy
import numpy as np

D=Path(__file__).resolve().parent
B=D.parent
sys.path.insert(0,str(B/'petro_v12_openings_fair_20261121'))
import render_check as base
from render import draw, vals, ng
base.D=D
scene,camera=base.setup()
prefabs={}
for file in [B/'petro_v11_refine_20261121/local_native_preview_mesh.npz',
             B/'petro_v14_full_audit_20261121/local_prefabs.npz',
             B/'petro_v15_marked/extra.npz', B/'petro_v16_platforms/rails.npz']:
    with np.load(file) as data:
        prefabs.update({k[1:]:(data[k],data['f'+k[1:]]) for k in data.files if k.startswith('v')})
views = {
    'bridge':([[-7,-24,17.2],[0,-16.3,14.65],8,900,680],[[-5,9.6,9],[5,20,22]]),
    'ring_tail':([[11,32,10.5],[4.6,39.22,6.8],9,900,680],[[-11,3.8,-46],[11,12,-33]]),
    'ring_middle':([[-13,11.2,10.7],[-5.9,20.6,6.7],9,900,680],[[-12,3.8,-28],[11,12,-17]]),
}
def clear_meshes():
    for o in list(bpy.context.scene.objects):
        if o.type=='MESH':
            bpy.data.objects.remove(o,do_unlink=True)
def get_mesh(p):
    k=p.get('id')
    if k in ('701','0'):
        return ng.mesh(p)
    if k not in prefabs:
        return None
    v,f=prefabs[k]
    v=vals(p,'position')+(v*vals(p,'scale'))@ng.rotation(p.find('rotation')).T
    if np.prod(vals(p,'scale'))<0:
        f=f[:,[0,2,1]]
    return v,f
for key,filename in [('before', Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V17_Bridge_and_Marked_Decks.na'),
                     ('after',B.parent/'outputs/V18_AA_Bulwarks_and_Bridge.na')]:
    parts=[]
    for p in ET.parse(filename).findall('./ship/part'):
        if vals(p,'position')[1]<2.8:
            continue
        mesh=get_mesh(p)
        if mesh is not None:
            v,f=mesh
            parts.append((p,v,f,v.min(0),v.max(0)))
    for name,(view,(lo,hi)) in views.items():
        clear_meshes()
        for p,v,f,a,b in parts:
            if np.all(a<=hi) and np.all(b>=lo):
                mode={'701':'vertex','0':'type0'}.get(p.get('id'),'prop')
                draw(p,v,f,mode)
        base.render(scene,camera,key+'_'+name,view)

src=np.load(B/'petro_funnels_20261116/source.npz')
t=src['v'][src['f']]
view,(lo,hi)=views['bridge']
t=t[np.all(t.min(1)<hi,axis=1)&np.all(t.max(1)>lo,axis=1)]
clear_meshes()
mock=ET.fromstring('<part instanceId="0"><scale x="1" y="1" z="1"/><color hex="9EABAF"/></part>')
draw(mock,t.reshape(-1,3),np.arange(t.size//3).reshape(-1,3),'prop')
base.render(scene,camera,'obj_bridge',view)
