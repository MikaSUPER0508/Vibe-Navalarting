from fair import *
from orth_verify import actual_section,polygons
from validate import sampling_deck
from verify import surface_nearest
from shapely.geometry import Polygon
from study import raster
from PIL import Image, ImageDraw, ImageFont


def edge_fit(g):
    back=np.array([g[i] for i in REAR])
    nose=np.array([g[i] for i in NOSE])
    prev=np.array([g[i] for i in PREVIOUS])
    ref=references(back[:,[4,6]],prev)
    a,b=joint_normals(back,nose,side_normals(prev[ref],'front'))
    entry=np.array([g[i] for i in ANCHOR_TOUCH])
    keep=np.array([g[i] for i in ANCHOR])
    r=references(entry[:,[4,6]],keep)
    aft=angle(side_normals(keep[r],'front'),side_normals(entry,'back'))
    mid=angle(side_normals(prev[-14:-7],'front'),side_normals(prev[-7:],'back'))
    return report(a,b)|{'side_only_max_deg':float(max(a[:-1])),
                         'back_fade_max_deg':float(max(aft)),'mid_former_max_deg':float(max(mid))}


def compare_seams(g):
    back=np.array([g[i] for i in REAR])
    nose=np.array([g[i] for i in NOSE])
    toe={}
    toe['main_join_701_corner_m']=float(np.max(np.linalg.norm(frame(back)-frame(nose,False),axis=1)))
    # Extra vertices in the older fine bands sit on the longer new faces.
    points=np.vstack([g[i][[0,2,1,3]] for i in range(2591,2598)]+[g[2441][[0,2,1,3]]])
    toe['old_fine_bands_to_faired_forebody_m']=surface_nearest(back[:,F].reshape(-1,3,3),points)['max_m']
    t_points=np.array([g[2584][2],g[2590][0]]) 
    t_points=np.r_[t_points,t_points*[-1,1,1]]
    toe['fine_band_midpoint_to_long_rails_m']=surface_nearest(
        np.array([g[i] for i in [2440,2441]])[:,F].reshape(-1,3,3),t_points)['max_m']
    # The narrower metal rim still meets the preceding subdivided crown.
    tops=np.array([g[i] for i in range(2442,2446)])[:,:2].reshape(-1,3)
    toe['aft_crown_split_to_faired_crown_m']=surface_nearest(
        np.array([g[2749],g[2750]])[:,F].reshape(-1,3,3),tops)['max_m']
    return toe


def verify():
    original,desired,updated,marked,_,_=build()
    p,v,c=load(OUT)
    w={int(e.get('instanceId')):q for e,q in zip(p,v)}
    assert len(w)==len(p)==1184==len(original)
    assert 'FF0000' not in c
    original_parts={int(e.get('instanceId')):e for e in ET.parse(INPUT).findall('./ship/part')}
    for part in p:
        i=int(part.get('instanceId'))
        assert part.get('id')=='701'
        if i not in updated:
            assert ET.tostring(part)==ET.tostring(original_parts[i])
    assert ET.tostring(ET.parse(OUT).find('./ship/partGroups'))==ET.tostring(ET.parse(INPUT).find('./ship/partGroups'))
    forward=normals(v[:,F[:2]]).sum(1)[:,2]
    delta=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert np.all(forward>0)&np.all(delta>0)
    assert all(native.volume(q,F)>0 for q in v)
    assert np.linalg.norm(np.array([native.mesh(e)[0] for e in p])-v,axis=2).max()<.001
    patch=np.array([w[i] for i in updated])
    b3=np.linalg.det(JAC @ patch[:,None])*JAC_SIGN
    assert b3.min()>0
    old_seam=edge_fit(original)
    new_seam=edge_fit(w)
    print('Angles',new_seam)
    assert new_seam['side_only_max_deg']<2.2 and new_seam['max_deg']<5.4
    assert new_seam['aft_max_deg']<5.5 and new_seam['back_fade_max_deg']<5.2
    joins=compare_seams(w)
    print('Seams',joins)
    assert max(joins.values())<.001
    steel=v[np.array(c)!='675B4A']
    sections=[]
    for z in np.linspace(96.35,106.85,105):
        raw,_,_=actual_section(steel,float(z))
        poly=sorted(polygons(raw.buffer(.00050).buffer(-.00050)),key=lambda x:-x.area)
        hole=max([Polygon(p).area for s in poly for p in s.interiors],default=0.)
        shards=sum(s.area for s in poly[1:])
        sections.append([float(z),hole,shards])
    assert max(s[1] for s in sections)<1e-5 and max(s[2] for s in sections)<1e-5
    wood={i:('Main deck',w[i],float((w[i][[0,1,4,5],1]-w[i][[2,3,6,7],1]).mean()))
          for i in [2821,2824,2825,2826]}
    deck_data,tip=sampling_deck(steel,w,wood)
    print('Local deck',deck_data,tip)
    assert all(a['min_top_relief_m']>=-.0007 and a['max_top_relief_m']<a['plate_thickness_m']+.0007
               and a['underlay_missing_samples']==0 for a in deck_data.values())
    intended=np.array([desired.get(int(q.get('instanceId')),grid) for q,grid in zip(p,v)])
    pairs=cKDTree(intended.reshape(-1,3)).query_pairs(.00012,output_type='ndarray')
    pairs=pairs[pairs[:,0]//8!=pairs[:,1]//8]
    pts=v.reshape(-1,3)
    drift=float(np.max(np.linalg.norm(pts[pairs[:,0]]-pts[pairs[:,1]],axis=1)))
    assert drift<.001
    band=v[np.array(c)=='101112']
    assert np.allclose([band[:,:,1].min(),band[:,:,1].max()],[0,.75],atol=1e-6)
    status={'parts':1184,'updated':sorted(updated),'red_marks_repainted':sorted(marked),'abcd_forward_count':1184,
            'input_sha256':sha(INPUT),'candidate_sha256':sha(OUT),'angles_before':old_seam,'angles_after':new_seam,
            'joining_world_distances':joins,'max_shared_corner_delta_m':drift,'cross_sections':sections,
            'tested_deck_patch':deck_data,'tip_deck':tip,'game_load_verified':False}
    (D/'Verification.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
    return p,v,c


def preview(p,v,c):
    old_p,old_v,old_c=load(INPUT)
    colors_by_id={e.get('instanceId'):s for e,s in zip(p,c)}
    old_palette=[colors_by_id[e.get('instanceId')] if s=='FF0000' else s for e,s in zip(old_p,old_c)]
    stages=[('V5',old_v,old_palette),('V6',v,c)]
    bg=(24,32,43)
    views=[([1,.08,.06],[0,2.,102.],[8.75,9.75],41,'Bow profile'),
           ([1,.57,.40],[0,5.0,101.9],[8.75,7.7],41,'Bow and deck edge')]
    canvas=Image.new('RGB',(1458,1560),bg)
    titles=ImageDraw.Draw(canvas)
    ft=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',24)
    titles.text((12,10),'GW96  /  Bow transition comparison',font=bold,fill='#f1f1f1')
    sy=52
    for eye,center,hi,px,label in views:
        h=0
        for j,(rev,q,col) in enumerate(stages):
            s=8+j*724
            rgb=np.repeat([[int(word[k:k+2],16) for k in (0,2,4)] for word in col],12,axis=0)
            tile,_=raster(q[:,F].reshape(-1,3,3),rgb,eye,center,hi,px)
            titles.text((s+4,sy+5),f'{rev}  /  {label}',font=ft,fill='#dbe4ee')
            canvas.paste(tile,(s,sy+30))
            h=tile.height
        sy+=30+h+8
    canvas.crop((0,0,1458,sy)).save(D/'Preview.png')


if __name__=='__main__':
    preview(*verify())
