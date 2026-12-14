from collections import Counter
import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v11 import *
from build_v10 import exterior, seam
from measure_joins import samples, closest, plant
from review_v8 import raster, scene, view

GROUPS = {'Bow Hull', 'Hull Midbody'}


def outer_on_grid(t, yz, side):
    y, z = t[:,:,1], t[:,:,2]
    t = t[(z.max(1)>=yz[:,1].min())&(z.min(1)<=yz[:,1].max()) &
          (y.max(1)>=yz[:,0].min())&(y.min(1)<=yz[:,0].max())]
    return np.concatenate([exterior(p,t,side) for p in np.array_split(yz, max(1,len(yz)//300))])


def errors(ref, model):
    valid=np.isfinite(ref)
    hit=valid & np.isfinite(model)
    d=np.abs(ref[hit]-model[hit])*1000
    return dict(samples=int(valid.sum()), missing=int(valid.sum()-hit.sum()),
                mean_mm=float(d.mean()), p95_mm=float(np.quantile(d,.95)), max_mm=float(d.max()))


def validate():
    _, original, og = read(previous.MODEL)
    _, revised, ng = read(MODEL)
    removed = set(MIDBODY+BOW+STEM_IDS)
    retained = original.keys() - removed
    assert original.keys()-revised.keys()==removed
    assert all(canonical(original[i])==canonical(revised[i]) for i in retained)
    new_ids = revised.keys()-original.keys()
    group_ids = [i for ids in ng.values() for i in ids]
    assert len(group_ids)==len(revised) and set(group_ids)==set(revised)
    ahead=[]
    for i,p in revised.items():
        if p.get('id')!='701': continue
        v,f=R.actual(p)
        d=v[:4,2].mean()-v[4:,2].mean()
        n=B.normal(v[f[:2]]).sum(0)[2]
        assert d>0 and n>0 and N.volume(v,f)>1e-9 and jacobian_min(v[:4],v[4:])>-1e-8, i
        ahead.append(float(d))
    with np.load(D/'loft.npz') as data:
        z, rows=data['stations'], data['rows']
    new_parts=[revised[i] for i in sorted(new_ids)]
    kept_parts=[revised[i] for g in GROUPS for i in ng[g] if i in retained]
    seams=dict(aft=seam('aft',2,AFT, rows[0], kept_parts, new_parts),
               forward=seam('forward',2,FORWARD, rows[-1], new_parts, kept_parts))
    def edges(parts):
        segments=[]
        for p in parts:
            v,f=R.actual(p)
            if v[:,2].max()<AFT-.001 or v[:,2].min()>FORWARD+.001: continue
            t=v[f]
            for a,b in [(0,1),(1,2),(2,0)]:segments.extend(t[:,[a,b]])
        a=np.array(segments)
        return a[np.linalg.norm(a[:,1]-a[:,0],axis=1)>1e-8]
    e0,e1=edges(kept_parts), edges(new_parts)
    for name,k in [('upper',-1),('lower',0)]:
        q=samples(rows[:,k], .065)
        q=np.r_[q,q*[-1,1,1]]
        gaps=[max(closest(p,e0).max(),closest(p,e1).max()) for p in np.array_split(q,10)]
        seams[name]=dict(samples=len(q),max_mm=float(max(gaps)*1000))
    def end_seam(z, row):
        # New cells have a common station. Require an explicit exterior vertex on each side.
        row=np.r_[row,row*[-1,1,1]]
        d=[]
        for side in (-1,1):
            candidates=[]
            for p in new_parts:
                v,f=R.actual(p)
                if not np.any((v[:,2]-z)*side>.0001): continue
                candidates.extend(v[abs(v[:,2]-z)<1e-5])
            d.append(float(np.linalg.norm(row[:,None]-np.array(candidates), axis=2).min(axis=1).max()*1000))
        return max(d)
    seams['internal']=dict(stations=len(z)-2,max_mm=max(end_seam(pos,row) for pos,row in zip(z[1:-1],rows[1:-1])))
    stem = [p for p in new_parts if R.actual(p)[0][:,2].min()>60.]
    stem_edges = np.concatenate([v[f][:, [a,b]] for p in stem for v,f in [R.actual(p)]
                                 for a,b in [(0,1),(1,2),(2,0)]])
    stem_edges=stem_edges[np.linalg.norm(stem_edges[:,1]-stem_edges[:,0],axis=1)>1e-8]
    stem_compare=[]
    for sense,(below,above) in STEM.items():
        for i,height in [(below,-.24),(above,.24)]:
            v,f=R.actual(original[i]); exterior_faces=v[f[:2]]
            q = np.concatenate([samples(row,.01) for row in B.cut(exterior_faces,height,axis=1)[0]])
            subset = [p for p in stem if np.mean(R.actual(p)[0][:,0])*sense>0]
            left,right=(plant(subset,1,height,True),plant(subset,1,height,False))
            stem_compare.append(float(max(closest(q,left).max(),closest(q,right).max())*1000))
            for j,k in [(0,1),(1,3),(3,2),(2,0)]:
                if max(abs(v[j,1]+.0015),abs(v[k,1]+.0015))<1e-5:
                    continue
                q=samples(v[[j,k]],.035)
                stem_compare.append(float(closest(q,stem_edges).max()*1000))
    seams['stem']=dict(max_mm=max(stem_compare))
    print('seams',seams,flush=True)
    assert max(k['max_mm'] for k in seams.values())<=1.,seams
    before, after = [scene(f,GROUPS)[0] for f in (previous.MODEL,MODEL)]
    comparison={}
    for title, yy, zz in [('waterline_y0', [0.], np.linspace(43.0001,55.4699,500)),
                         ('waterline_belt',np.linspace(-1.8,1.8,19),np.linspace(43.001,55.469,160)),
                         ('stem_to_belt_y0',[0.],np.r_[np.linspace(55.48,65.07,250),np.linspace(65.071,65.1397,100)])]:
        query=np.array([(y,z) for y in yy for z in zz])
        for sign in (-1,1):
            a,b,c=[outer_on_grid(t,query,sign) for t in (T,before,after)]
            comparison[f'{title}_{sign:+d}']=dict(V10=errors(a,b),V11=errors(a,c))
    print(json.dumps(comparison,indent=2),flush=True)
    for label,vals in comparison.items():
        assert not vals['V11']['missing']
        assert vals['V11']['p95_mm']<vals['V10']['p95_mm'],(label,vals)
        if label.startswith('stem_to_belt'):
            assert vals['V11']['max_mm']<1.,(label,vals)
    report=dict(final_sha256=R.digest(MODEL),source_sha256=R.digest(D.parent/'thunder_stage1'/'雷暴.obj'),
                total_parts=len(revised),retained_parts=len(retained),replaced_parts=len(removed),
                new_parts=len(new_ids),checked_701=len(ahead),minimum_ABCD_forward_m=min(ahead),
                snapping_mm=1.,seams=seams,comparison=comparison,in_game_verified=False)
    (OUT/'Grozovoi_V11_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return before,after


def color_for_source():
    _, src, rgb=B.preview.source_mesh()
    return src,rgb


def preview(before,after):
    labels=('OBJ','V10','V11')
    material=[color_for_source(),scene(previous.MODEL),scene(MODEL)]
    layout=[('Bow waterline band',[1.,.05,.22],[0.,.2,55.2],[13.5,3.05],30),
            ('Bow and stem',[.71,.12,.70],[0.,1.3,58.5],[10.1,5.4],39)]
    title=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',25)
    text=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    panels=[]
    for label,eye,center,span,res in layout:
        camera=view(eye,center,span)
        panels.append((label,[raster(m,camera,res)[0] for m in material]))
    maxw=max(p.width for _,v in panels for p in v)
    w=3*maxw+76
    plot_h=270
    height=sum(p[0].height+57 for _,p in panels)+plot_h+89
    img=Image.new('RGB',(w,height),(19,27,37)); draw=ImageDraw.Draw(img)
    draw.text((20,14),'Grozovoi V11 / bow waterline refit',font=title,fill='white')
    y=57
    for label,images in panels:
        draw.text((20,y),label,font=text,fill=(186,207,220)); y+=25
        for j,(name,pic) in enumerate(zip(labels,images)):
            x=20+j*(maxw+18)
            draw.text((x+8,y),name,font=text,fill='white')
            img.paste(pic,(x,y+23))
        y+=images[0].height+32
    x0,x1=72,w-65
    low,high=y+plot_h-37,y+53
    zv=np.linspace(43.001,55.469,350)
    query=np.c_[np.zeros(len(zv)),zv]
    ref=outer_on_grid(T,query,1)
    series=[(outer_on_grid(t,query,1)-ref)*1000 for t in (before,after)]
    r=max(10,int(np.ceil(max(np.abs(s).max() for s in series)/10)*10))
    draw.text((20,y+4),'Waterline offset from the OBJ at Y = 0 m',font=text,fill='white')
    for mm in np.linspace(-r,r,5):
        yy=high+(r-mm)/(2*r)*(low-high)
        draw.line((x0,yy,x1,yy),fill=(92,109,129) if mm==0 else (49,63,80))
        draw.text((21,yy-8),f'{mm:g}',font=text,fill=(186,207,220))
    for z in [43,45,47,49,51,53,55.47]:
        xx=x0+(z-AFT)/(FORWARD-AFT)*(x1-x0)
        draw.line((xx,high,xx,low),fill=(42,54,68))
        draw.text((xx-9,low+8),f'{z:g}',font=text,fill=(186,207,220))
    for i,(s,c) in enumerate(zip(series,[(247,176,105),(98,221,208)])):
        xx=x0+(zv-AFT)/(FORWARD-AFT)*(x1-x0)
        yy=high+(r-s)/(2*r)*(low-high)
        draw.line(list(zip(xx,yy)),fill=c,width=3)
        draw.text((x1-161+i*69,y+5),labels[i+1],font=text,fill=c)
    draw.text((20,y+27),'mm',font=text,fill=(186,207,220))
    draw.text((x1-21,low+32),'Z (m)',font=text,fill=(186,207,220))
    img.save(OUT/'Grozovoi_V11_Comparison.png',optimize=True)


if __name__=='__main__':
    preview(*validate())
