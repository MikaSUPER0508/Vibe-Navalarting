import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v9 import ANCHOR, ANCHOR_BODY, BASE, FILE, FLOOR, HULL, OUT, RIM, SHANK, WATER
from audit_na import compare_na, inspect_na
from check_v6 import clearance
from check_v7 import nearest, sample_edge, stacks, summary
from delivery import faces, raster
from mesh_patch import source
from orbit_v7 import orbit_raster
from survey_rebuild import ROOT, ng, resolved, sha
from survey_v7 import gauge
from validate import read_geometry_audit, series


def subset(t, c, center, radius):
    mask=np.all(np.abs(t.mean(1)-center)<radius,axis=1)
    return t[mask],c[mask]


def render(p,g,m, plan):
    before,groups,old=resolved(BASE,True)
    h,d,s,a,l=source()
    ref=np.r_[h,d,s,a,l];refc=np.tile([121,133,144],(len(ref),1))
    ids=set(p)-set(g[ANCHOR_BODY])-set(g[SHANK])
    oldids=set(before)-set(groups[ANCHOR_BODY])-set(groups[SHANK])
    n,nc=faces(ids,p,m); b,bc=faces(oldids,before,old)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    views=(('BOW RECESS | OBLIQUE',[2.8,6.4,133.7],[.91,.17,.39],50),
           ('BOW RECESS | HIGH AFT',[2.7,6.7,133.2],[.58,.55,-.60],47),
           ('BOW STEM | HIGH FORWARD',[0,7.9,139.8],[.61,.57,.55],26),
           ('STERN RECESS | AFT',[0,2.66,-137.65],[.20,.15,-.96],72),
           ('COUNTER | HIGH AFT',[0,3.3,-136.5],[.55,.45,-.71],41),
           ('COUNTER | PORT QUARTER',[0,2.7,-134.0],[-.76,.20,-.62],31))
    w,h0=415,269
    board=Image.new('RGB',(w*3,h0*len(views)+32),'#15222e');draw=ImageDraw.Draw(board)
    for j,title in enumerate(('15× SOURCE OBJ','V8','V9')):
        draw.text((w*j+11,5),title,fill='white',font=font)
    for i,(title,center,view,scale) in enumerate(views):
        center=np.array(center);view=np.array(view);view/=np.linalg.norm(view)
        right=np.cross([0,1.,0],view);right/=np.linalg.norm(right)
        for j,(t,c) in enumerate(((ref,refc),(b,bc),(n,nc))):
            local,colors=subset(t,c,center,23.)
            img=raster(local,colors,center,view,right,(w,h0-25),float(scale))
            board.paste(img,(w*j,32+i*h0+25))
        draw.text((9,34+i*h0),title,fill='white',font=small)
    board.save(OUT/'V9_艏艉多角度对照.png')


def verify(p,g,m,plan):
    before,groups,_=resolved(BASE)
    print('AUDIT',len(p),sha(FILE),flush=True)
    ids={i for stage in plan['added'].values() for _,i in stage}
    diff=compare_na(BASE,FILE,allow_removed=list(map(int,plan['removed'])),max_parts=3000,new_decimals=5)
    structure=inspect_na(FILE)
    geom=read_geometry_audit(p,g,m,ids)
    print('geometry',geom, 'diff',diff['passed'],flush=True)
    new_701=[i for i in ids if p[i].get('id')=='701']
    geom['new_701_min_volume_m3']=min(ng.volume(*m[i]) for i in new_701)
    geom['new_701_min_thickness_m']=min(gauge(*m[i]) for i in new_701)
    geom['count_701']=sum(e.get('id')=='701' for e in p.values())
    joins={}
    for direction, item in plan['borders'].items():
        z=item['z']; rows=np.asarray(item['rows']); end='Bow' if direction=='1' else 'Stern'
        prev=stacks(m,item['retained']);now=stacks(m,[i for group,i in plan['added'][end] if group in (HULL,WATER)])
        points=np.r_[sample_edge(np.c_[rows[:,1],rows[:,0],rows[:,0]*0+z],.12),
                     sample_edge(np.c_[rows[:,2],rows[:,0],rows[:,0]*0+z],.12)]
        joins[end]=summary(nearest(points,prev)+nearest(points,now))
    print('joins',joins,flush=True)
    bare={i:q for i,q in m.items() if i not in g[ANCHOR_BODY] and i not in g[SHANK]}
    apertures={}
    for name, fit in plan['apertures'].items():
        center=(np.asarray(fit['p'])+np.asarray(fit['pipe']['endpoints_m'])[0])*.5
        local={i:q for i,q in bare.items() if q is not None and np.linalg.norm(q[0].mean(0)-center)<10.}
        item=clearance(fit,p,g,local)
        a,b=np.asarray(fit['pipe']['endpoints_m']);u=(b-a)/np.linalg.norm(b-a)
        v,_=m[fit['pipe']['instance']];projection=(v-a)@u
        item['shaft_start_center_offset_m']=float(np.linalg.norm(v[projection<.0001].mean(0)-a))
        item['shaft_end_center_offset_m']=float(np.linalg.norm(v[projection>projection.max()-.0001].mean(0)-b))
        item['visible_round_lip_inner_diameter_m']=fit['lip']['diameter_m']*.90
        item['under_deck_clearance_m']=float(np.asarray(fit['exit'])[:,1].min()-v[:,1].max())
        item['source_mouth_center_xyz']=np.asarray(fit['mouth']).mean(0).tolist()
        apertures[name]=item
        print(name,item['visible_round_lip_inner_diameter_m'],[(q['radius_m'],q['blocked_rays'],[(r['hit'][0]['instance'],r['hit'][0]['distances']) for r in q['collisions'][:2]]) for q in item['probes']],flush=True)
    h,_,s,_,_=source()
    contour={}
    raw_by_end={'Bow':h,'Stern':s}
    for end, bounds in [('Bow',(116.01,143.6)),('Stern',(-138.3,-114.01))]:
        shell=stacks(m,[i for group,i in plan['added'][end] if group in (HULL,WATER,ANCHOR) and p[i].get('id')=='701'])
        ref=raw_by_end[end]; diff_x=[]
        for y in (-6.52,-3.24,-1.04,0.,1.54,3.0775,4.28,4.915,5.5):
            z=np.linspace(*bounds,160);src=series(ref,y,z,1);got=series(shell,y,z,1)
            good=np.isfinite(src)&np.isfinite(got);diff_x.extend(abs(src[good]-got[good]))
        contour[end]=summary(diff_x)
    report=dict(file=FILE.name,sha=sha(FILE),parts=len(p),geometry=geom,format_audit=structure,
                allowlisted_changes=diff['passed'],joins=joins,apertures=apertures,contours=contour,
                groups={k:[len(groups.get(k,[])),len(v)] for k,v in g.items()},
                clipped_facets={k:len(v) for k,v in plan['details'].get('small_source_facets',{}).items()})
    (OUT/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    plan=json.loads((OUT/'Build.json').read_bytes());p,g,m=resolved(FILE,True)
    if 'render' in sys.argv:
        render(p,g,m,plan)
    else:
        verify(p,g,m,plan)
