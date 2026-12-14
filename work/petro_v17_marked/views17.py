from pathlib import Path
import sys,hashlib,json,xml.etree.ElementTree as ET
import numpy as np
import bpy
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v12_openings_fair_20261121'))
import render_check as show
from render import draw, vals, ng
show.D=D
scene,camera=show.setup()
views={
 'profile': [[13,-5,18],[0,-9.5,17.5],26,1110,1220],
 'bridge': [[10,-20,25],[0,-11,20.5],15,1080,950],
 'lower': [[-10,-25,20],[-1,-14,12.3],14,1080,950],
 'aft': [[10,3,24],[0,13.7,17.8],12,1100,920],
 'recess': [[-7,-2,18.8],[0,-6.4,17.95],6.8,1080,870],
 'director': [[-6,-20,21],[0,-17.5,15.55],6.8,1080,870],
 'landing': [[-9,-9,16],[0,-5.5,13.6],8.4,1080,870],
 'nose': [[-9,-24,14],[0,-17.7,11.1],8.5,1080,870],
}
mode=sys.argv[-1]
if mode=='obj':
    tris=np.load(D/'obj_bridge.npz')['tris']
    v=tris.reshape(-1,3)
    e=ET.fromstring('<part instanceId="0"><scale x="1" y="1" z="1"/><color hex="9EABAF"/></part>')
    draw(e,v,np.arange(len(v)).reshape(-1,3),'prop')
else:
    path=D/(mode+'.na')
    mesh={}
    for file in (D.parent/'petro_v14_full_audit_20261121/local_prefabs.npz',D.parent/'petro_v15_marked/extra.npz',D.parent/'petro_v16_platforms/rails.npz'):
        with np.load(file) as data:
            mesh.update({k[1:]:(data[k],data['f'+k[1:]]) for k in data.files if k.startswith('v')})
    for e in ET.parse(path).findall('./ship/part'):
        t=e.get('id');p=vals(e,'position')
        if not (-52<p[2]<34 and p[1]>3 and abs(p[0])<10):continue
        if t in ('0','701'):v,f=ng.mesh(e)
        elif t in mesh:
            v,f=mesh[t];v=p+(v*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
            if np.prod(vals(e,'scale'))<0:f=f[:,[0,2,1]]
        else:continue
        draw(e,v,f,{'701':'vertex','0':'type0'}.get(t,'prop'))
for name,view in views.items():show.render(scene,camera,mode+'_'+name,view)
if mode!='obj':
    (D/'renders'/f'{mode}_manifest.json').write_text(json.dumps(dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),views=list(views))),'utf8')

