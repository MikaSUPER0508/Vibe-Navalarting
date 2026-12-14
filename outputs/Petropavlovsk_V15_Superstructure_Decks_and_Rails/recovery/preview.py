from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as ET
import bpy,numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v12_openings_fair_20261121'))
import render_check as show
from render import draw,vals,ng
show.D=D
scene,camera=show.setup()
parts=ET.parse(D/'candidate.na').findall('./ship/part')
z=np.load(D.parent/'petro_v14_full_audit_20261121/local_prefabs.npz')
data={k[1:]:(z[k],z['f'+k[1:]]) for k in z.files if k.startswith('v')}
with np.load(D/'extra.npz') as extra:
    data.update({k[1:]:(extra[k],extra['f'+k[1:]]) for k in extra.files if k.startswith('v')})
skipped=[]
# Omit parts entirely below the waterline from these above-deck views.
for e in parts:
    kind=e.get('id');xyz=vals(e,'position')
    if xyz[1]<1 or xyz[2]<-86 or xyz[2]>77:continue
    if kind in ('701','0'):v,f=ng.mesh(e)
    elif kind in data:
        vs,fs=data[kind];v=xyz+(vs*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
        f=fs[:,[0,2,1]] if np.prod(vals(e,'scale'))<0 else fs
    else:
        skipped.append(kind);continue
    draw(e,v,f,{'701':'vertex','0':'type0'}.get(kind,'prop'))
views={'front_funnel':[[4,3,34],[0,0,20.9],8.2,1080,820],
       'rear_funnel':[[-4,25.5,34],[0,22.5,20.3],8.5,1080,820],
       'green_deck':[[10,-17,34],[0,-8.8,17.55],12,1080,820],
       'wave':[[10,-43,17],[0,-58.5,5.0],24,1220,820],
       'hatch':[[11,17,15],[4.8,12.65,6.25],5.6,1000,790],
       'purple_deck':[[-9,4,13],[-2,8.1,8.6],7,1000,790]}
tags=json.loads((D.parent/'petro_superstructure_v11_20261116/build_manifest.json').read_text('utf8'))['tag_by_id']
frames=json.loads((D/'build.json').read_text('utf8'))['frames']
for name,setup in views.items():
    if name in ('front_funnel','rear_funnel'):
        label=name.split('_')[0]
        shown={str(i) for row in frames if row['funnel']==label for i in row['parts']}
        shown.update(i for i,tag in tags.items() if tag.startswith('funnel_'+label+'_'))
        for ob in bpy.data.objects:
            if ob.type=='MESH':ob.hide_render=ob.name not in shown
    else:
        for ob in bpy.data.objects:
            if ob.type=='MESH':ob.hide_render=False
    show.render(scene,camera,name,setup)
(D/'renders/manifest.json').write_text(json.dumps(dict(sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),views=views,omitted_types=sorted(set(skipped)),above_deck_local_views=True),indent=2),'utf8')

