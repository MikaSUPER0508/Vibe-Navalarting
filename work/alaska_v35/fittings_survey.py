from collections import Counter

from survey_v35 import D, geometry, np, texture, Image, ImageDraw, unit
from survey_v34 import render_view
from study import uv_colors


def inventory(objs):
    for key in (6,7,50,53):
        o=objs[key]; t=o.vertices[o.faces]; c=o.components()
        print(key,len(c),Counter(len(s) for s in c).most_common(30))
        with (D/f'Object_{key}.txt').open('w',encoding='utf-8') as out:
            for i,s in enumerate(c):
                u=np.unique(t[s].reshape(-1,3),axis=0)
                lo,hi=u.min(0),u.max(0)
                print(f'{i:4} {len(s):4}',' '.join(f'{x:8.4f}' for x in (lo+hi)/2),
                      '/',' '.join(f'{x:7.4f}' for x in hi-lo),file=out)


def preview(objs):
    upper=objs[2]
    t=upper.vertices[upper.faces]
    upper_rgb=uv_colors(upper,'usn_cgn_alaska_tx.jpg')*.62
    fittings=objs[7]; ft=fittings.vertices[fittings.faces]
    comps=fittings.components()
    fc=uv_colors(fittings,'usn_parts_tx.jpg')*.70+[30,31,23]
    colors=(251,216,126)
    for j,(name,eye,center,half,px) in enumerate([
        ('fore_top',[0,1,0],[0,0,78],[29.5,12],18),
        ('aft_top',[0,1,0],[0,0,-80],[28.5,12],18),
        ('center_top',[0,1,0],[0,0,-5],[41,12],19),
        ('middle_elevation',[1,.19,.18],[0,17,-7],[39,11],19),
    ]):
        scene=np.concatenate([t,ft])
        img=render_view(scene,np.concatenate([upper_rgb,fc]),eye,center,half,px)
        dr=ImageDraw.Draw(img)
        eye=unit(eye)
        right=unit(np.cross([0,1,0],eye)) if abs(eye[1])<.999 else np.array([0,0,-1.])
        up=np.cross(eye,right)
        for i,s in enumerate(comps):
            tri=ft[s]
            q=tri.reshape(-1,3)
            d=np.ptp(q,axis=0)
            p=(q.max(0)+q.min(0))*.5
            if len(s)<14 or d.max()<.44 or p[1]<5.25:
                continue
            x=((p-center)@right+half[0])*px
            y=(half[1]-(p-center)@up)*px
            if 5<x<img.width-15 and 5<y<img.height-11:
                dr.text((x,y),str(i),fill=colors,stroke_width=1,stroke_fill=(24,32,43))
        img.save(D/f'Fittings_{name}.png')


if __name__=='__main__':
    objs,*_=geometry()
    inventory(objs)
    preview(objs)
