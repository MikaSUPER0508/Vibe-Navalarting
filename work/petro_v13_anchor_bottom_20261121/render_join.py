from pathlib import Path
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

import bpy
import numpy as np


D=Path(__file__).resolve().parent
LAST=D.parent/'petro_v12_openings_fair_20261121'
sys.path.insert(0,str(LAST))
import render_check as render
from render import material
render.D=D

SURROUND=[[-7,2.9,100.4],[7,9.0,109.2]]
VIEWS={
    'starboard': [[13.2,-97.4,11.75],[2.55,-104.67,6.1],7.9,1450,950],
    'port': [[-13.2,-97.4,11.75],[-2.55,-104.67,6.1],7.9,1450,950],
    'low': [[17,-102.3,6.3],[2.85,-104.65,5.84],5.95,1540,725],
    'inside': [[7.8,-101.8,11.6],[1.91,-104.68,6.36],5.5,1320,980],
}


def highlight_supports():
    for ident in (58,59,60,61):
        obj=bpy.data.objects.get(str(ident))
        if obj:
            obj.hide_render=True
    for ident in (62,63,64,65):
        obj=bpy.data.objects.get(str(ident))
        if obj:
            obj.data.materials[0]=material('C79645','prop')


def source_reference(scene,camera):
    archive=np.load(D.parent/'petro_funnels_20261116'/'source.npz')
    v=archive['v'];f=archive['f'];labels=archive['objects'];mat=archive['materials']
    tri=v[f]
    lo=[-4.9,4.7,101.0];hi=[4.9,8.8,108.8]
    m=np.all(tri.min(1)<=hi,axis=1)&np.all(tri.max(1)>=lo,axis=1)
    h={
        'rsc043_':'687C88',
        'cm137_':'434444',
        'cm138_':'373B3C',
    }
    for j,(name,color) in enumerate(h.items()):
        z=tri[m & np.char.startswith(labels,name)]
        if len(z):
            e=ET.Element('part',id='source',instanceId=str(749000+j))
            ET.SubElement(e,'scale',x='1',y='1',z='1');ET.SubElement(e,'color',hex=color)
            render.draw(e,z.reshape((-1,3)),np.arange(len(z)*3).reshape(-1,3),'reference')
    render.render(scene,camera,'obj_reference',VIEWS['inside'])


def main():
    label,*flags=sys.argv[sys.argv.index('--')+1:]
    scene,camera=render.setup()
    if label=='obj':
        source_reference(scene,camera)
        return
    p=D/('input.na' if label=='before' else label+'.na')
    mesh=D/f'{label}_mesh.txt'
    render.parts_of(p,SURROUND);render.liner(p,mesh)
    keys=['starboard','low'] if label!='candidate' else ['starboard','port','low']
    for tag in keys:
        render.render(scene,camera,f'{label}_{tag}',VIEWS[tag])
    if 'inspect' in flags:
        highlight_supports()
        render.render(scene,camera,f'{label}_support',VIEWS['inside'])
    checks=dict(input_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),native_mesh_sha256=hashlib.sha256(mesh.read_bytes()).hexdigest(),
                local_native_parts=True,views=keys,game_loaded=False)
    (D/'renders'/f'{label}.json').write_text(json.dumps(checks,indent=2),'utf8')


if __name__=='__main__':
    main()
