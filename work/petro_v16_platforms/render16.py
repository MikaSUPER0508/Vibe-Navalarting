from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as ET
import bpy,numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v12_openings_fair_20261121'))
import render_check as show
from render import draw,vals,ng
show.D=D
scene,camera=show.setup()
b=json.loads((D/'build.json').read_text('utf8'))
path=D/'candidate.na';allparts=ET.parse(path).findall('./ship/part')
data={}
for asset in [D.parent/'petro_v14_full_audit_20261121/local_prefabs.npz',D.parent/'petro_v15_marked/extra.npz',D/'rails.npz']:
 with np.load(asset) as z:data.update({k[1:]:(z[k],z['f'+k[1:]]) for k in z.files if k.startswith('v')})
info={};skipped=set()
for e in allparts:
 k=e.get('id');xyz=vals(e,'position');i=int(e.get('instanceId'))
 if xyz[2]<-32 or xyz[2]>76 or xyz[1]<2:continue
 if k in ('0','701'):v,f=ng.mesh(e)
 elif k in data:
    vs,f=data[k];v=xyz+(vs*vals(e,'scale'))@ng.rotation(e.find('rotation')).T
    if np.prod(vals(e,'scale'))<0:f=f[:,[0,2,1]]
 else:skipped.add(k);continue
 draw(e,v,f,{'701':'vertex','0':'type0'}.get(k,'prop'));info[i]=(xyz,k)
fl={s['y']:set(s['finish']+s['slab']) for s in b['floors']}
rails={s['id'] for s in b['walls'] if s['action']=='low_rail'}
wave={110,508,104,72,111,107,*range(16513,16519),*[s['id'] for s in b['braces']]}
views=[
 ('bridge',[[-28,-27,29],[0,-8.8,15.8],32,1280,900],lambda i,p,k: p[1]<26),
 ('low_rail',[[3,-12,37],[0,-7,33.45],6.2,1120,800],lambda i,p,k:p[1]<34.4 and (i in rails or i in fl[33.1395] or k in ('0','701','800','801','808','809'))),
 ('fore_braces',[[9,-44,20],[0,-60,5.0],23.6,1200,780],lambda i,p,k:i in wave or (p[1]<4.7 and k in ('701','0'))),
 ('funnel_foundation',[[6,5,22],[0,0,8.55],13,1120,850],lambda i,p,k:i in fl[8.5755] or p[1]<7.8),
 ('stairwell',[[-7,-1,21],[-2.4,-5.3,13.04],6.6,1120,850],lambda i,p,k:i in fl[13.0755] or p[1]<12.9),
 ('platforms',[[13,3,26],[0,-6.3,14.7],15,1200,850],lambda i,p,k:k in ('0','701','800','801','802','804','805','808','809','1277','1278') and p[1]<19.22)]
for title,cam,visible in views:
 for i,(p,k) in info.items():
    bpy.data.objects[str(i)].hide_render=not visible(i,p,k)
 show.render(scene,camera,title,cam)
(D/'renders/manifest.json').write_text(json.dumps(dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),views=[a for a,b,c in views],omitted=sorted(skipped),mode='Local and cutaway checks from final XML'),indent=2),'utf8')

