import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from survey_rebuild import ROOT, np
from build_rebuild import HERE, OUTPUT, FINAL
from check_v6 import resolved
from mesh_patch import source
from sections import source_arrays
from delivery import faces, raster
from render_v7 import compare, FONT
from orbit_v7 import local_mesh, orbit_raster


def render():
    p,g,m=resolved(FINAL,True)
    n,c=faces(p,p,m)
    v,o,pr=source_arrays();arrays=[v[j] for (name,mat),j in o.items() if name.startswith('gsb038')]
    ref=np.concatenate(arrays);rc=np.repeat([[111,118,125]],len(ref),axis=0)
    from survey_rebuild import INPUT
    u,_,um=resolved(INPUT,True);b,bc=faces(u,u,um)
    views=[('FOREBODY / THREE QUARTERS',[0,5,130],[.80,.13,.6],[0,0,-1],20),
           ('AFTERBODY / THREE QUARTERS',[0,3,-128],[.75,.23,-.60],[0,0,1],17),
           ('DECKHOUSES AND FUNNELS',[0,13,0],[.90,.30,.15],[0,0,1],4.7)]
    cols=[('SOURCE OBJ ×15',ref,rc),('HAND-EDITED BASELINE',b,bc),('V8 REBUILT',n,c)]
    compare(OUTPUT/'V8_形体对照.png','SCHLIEFFEN V8 / HULL ENDS AND SUPERSTRUCTURE',cols,views)
    build=json.loads((HERE/'Build.json').read_bytes());three=[]
    for stage,fit in build['apertures'].items():
        v=dict(fit);v['circular_mouth']=fit['lip'];e=np.mean(fit['exit'],axis=0).tolist()
        v['circular_deck_rim']=dict(instance='x',endpoints_m=[e,e]);
        mesh=local_mesh(stage,v,p,m)
        for label,type_id in [('anchor_body',4),('shank',5)]:
            vv,ff=m[fit[label]];keys={tuple(t.ravel()) for t in vv[ff].round(5)}
            mesh['k'][[tuple(t.ravel()) in keys for t in mesh['t']]]=type_id
        three.append(mesh)
    template=(ROOT/'work/schlieffen_v7/orbit_view.html').read_text(encoding='utf8')
    data=json.dumps([v|{y:v[y].tolist() for y in ('t','c','k')} for v in three],separators=(',',':'))
    template=template.replace('甲板链口</option>','甲板链口</option><option value="4">仅锚体</option><option value="5">仅锚干</option>')
    template=template.replace('if (mode==2 && id<0.5) discard;',
        'if (mode==2 && (id<0.5 || id>3.5)) discard;\n  if (mode==4 && abs(id-4.)>.4) discard;\n  if (mode==5 && abs(id-5.)>.4) discard;')
    template=template.replace('const center=m===0?entry.mouth','const center=m===0||m>=4?entry.mouth')
    (OUTPUT/'V8_锚区3D.html').write_text(template.replace('/*MODEL*/[]',data).replace('MODEL_SHA',build['final']).replace('施里芬 V7 · 锚洞 3D 检查','施里芬 V8 · 锚区 3D 检查'),encoding='utf8')
    font=ImageFont.truetype(FONT,18)
    result=Image.new('RGB',(1236,680),'#15222e');out=ImageDraw.Draw(result)
    for i,(region,title) in enumerate(zip(three,['STARBOARD','PORT','STERN'])):
        x=12+i*409;c=np.array(region['mouth']);out.text((x,7),title,fill='white',font=font)
        for row,(yaw,pitch) in enumerate(((.26,.14),(-.47,.41))):
            image=orbit_raster(region,c,region['start']+yaw,region['front']+pitch,4.8 if i<2 else 3.75,size=(397,305))
            result.paste(image,(x,34+row*322))
    result.save(OUTPUT/'V8_锚区环绕采样.png')


if __name__=='__main__':
    render()
