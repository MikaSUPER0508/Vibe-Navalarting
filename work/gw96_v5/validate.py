import json
from PIL import Image, ImageDraw, ImageFont
from rework import *
from study import raster
from orth_verify import actual_section, polygons


def bary_grid(n):
    return np.array([(i/n,j/n,(n-i-j)/n) for i in range(n+1) for j in range(n-i+1)])


def on_edge(pts,n=10):
    s=np.linspace(0.,1.,n).reshape(1,-1,1)
    return ((1-s)*pts[:-1,None,:]+s*pts[1:,None,:]).reshape(-1,3)


def sampling_deck(vshell,world,info):
    finished_roof=deck_triangles(vshell)
    sv=vshell[:,F].reshape(-1,3,3)
    records={}
    for name in sorted({name for name,_,d in info.values() if d}):
        idx=[i for i,(label,_,d) in info.items() if label==name]
        exact=[]
        for i in idx:
            p=world[i]
            thick=max(p[:,1])-min(p[:,1]) if name.endswith('platform') else info[i][2]
            pts=(bary_grid(30)@p[F[8:10]]).reshape(-1,3)
            zlo,zhi=p[:,2].min(),p[:,2].max()
            sky=finished_roof[(finished_roof[:,:,2].max(1)>=zlo)&(finished_roof[:,:,2].min(1)<=zhi)]
            if name=='Quarterdeck':
                local=roof_zone(sky,4.94,5.90)
            elif name=='Aft shoulder':
                local=roof_zone(sky,7.77,8.3)
            elif name=='Lower platform':
                local=roof_zone(sky,9.76,9.82)
            elif name=='Upper platform':
                local=roof_zone(sky,10.98,11.0)
            else:
                local=sky
            support=v4.roof_heights(local,pts)
            above=v4.roof_heights(sky,pts)
            exposed=above < pts[:,1]+.35
            # Shared boundaries inherit float32 precision from the actual XML.
            use=exposed&np.isfinite(support)
            interior=exposed&~np.isfinite(support)
            delta=pts[use,1]-support[use]
            if len(delta):
                exact.append([int(use.sum()),float(delta.min()),float(delta.max()),float(thick),int(interior.sum())])
        records[name]={'pieces':len(idx),'tested_exposed_points':int(sum(d[0] for d in exact)),
                       'min_top_relief_m':min(d[1] for d in exact),
                       'max_top_relief_m':max(d[2] for d in exact),
                       'plate_thickness_m':max(d[3] for d in exact),
                       'underlay_missing_samples':sum(d[4] for d in exact)}
    nose_ids=[i for i,d in info.items() if d[2] and world[i][:,2].min()>103.1]
    assert len(nose_ids)==2
    bottom=np.concatenate([(bary_grid(45)@world[i][F[10:12]]).reshape(-1,3) for i in nose_ids])
    hull=sv[(sv[:,:,2].max(1)>103.2)&(sv[:,:,1].max(1)>10.2)]
    w=np.concatenate([v4.roof_heights(hull[:,:,[1,0,2]],b[:,[1,0,2]]) for b in np.array_split(bottom,16)])
    x_margin=w-abs(bottom[:,0])
    assert np.min(x_margin)>.001,(x_margin.min(),bottom[x_margin.argmin()])
    print('Deck nose setback and lateral clearance',vshell[:,:,2].max()-bottom[:,2].max(),x_margin.min())
    return records, {'plate_count':len(nose_ids),'min_lateral_clearance_at_board_bottom_m':float(x_margin.min()),
                     'nose_setback_m':float(vshell[:,:,2].max()-bottom[:,2].max())}


def checks(info,deleted,marked,skin,cap):
    p,v,c=load(OUTPUT)
    old,old_v,old_paint=load(INPUT)
    world={int(q.get('instanceId')):w for q,w in zip(p,v)}
    merged={int(q.get('instanceId')):q for q in p}
    part_ids=set(merged)
    before={int(q.get('instanceId')):q for q in old}
    assert before.keys()-part_ids==deleted
    assert all(ET.tostring(e)==ET.tostring(merged[i]) for i,e in before.items() if i not in deleted)
    assert len(v)==len(world)<=1200
    assert 'FF0000' not in c
    assert all(q.get('id')=='701' for q in p)
    groups=ET.parse(OUTPUT).find('./ship/partGroups')
    assert all(int(g.get('primary')) in list(map(int,g.get('ids').split(','))) for g in groups)
    assert {int(i) for g in groups for i in g.get('ids').split(',')}==part_ids
    fwd=normals(v[:,F[:2]]).sum(1)[:,2]
    sep=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert min(fwd)>0 and min(sep)>0
    assert np.linalg.norm(np.array([native.mesh(q)[0] for q in p])-v,axis=2).max()<.001
    signed=[native.volume(w,F) for w in v]
    assert min(signed)>0
    new=np.array([world[i] for i in info])
    model=np.array([w for _,w,_ in info.values()])
    dre=np.linalg.norm(new-model,axis=2).max()
    samples=np.linalg.det(JAC @ new[:,None])*JAC_SIGN
    assert samples.min()>0
    versions=np.array([info[i][1] if i in info else world[i] for i in merged])
    flat=v.reshape(-1,3)
    matches=cKDTree(versions.reshape(-1,3)).query_pairs(.0001,output_type='ndarray')
    matches=matches[matches[:,0]//8!=matches[:,1]//8]
    diffs=np.linalg.norm(flat[matches[:,0]]-flat[matches[:,1]],axis=1)
    assert diffs.max()<=.001
    positive=skin[0,15:24]
    aft_patch=np.array([world[i] for i in set(range(2591,2598))|{2441} if i in world])
    fixed_cap=np.array([world[i] for i in range(2442,2446)])
    joining={}
    new_side=np.array([world[i] for i,d in info.items() if d[0]=='Bow side'][:4])
    new_cap=np.array([world[i] for i,d in info.items() if d[0]=='Bow crown'][:2])
    for name,rail,shell,replacement in [('bow side aft seam',positive,aft_patch,new_side),
                                        ('bow crown aft seam',cap[0],fixed_cap,new_cap)]:
        test=on_edge(rail)
        pts=np.r_[test,test*MIRROR]
        joining[name]={}
        for label,body in [('retained',shell),('new',replacement)]:
            result=surface_nearest(body[:,F].reshape(-1,3,3),pts)
            joining[name][label]=result
            assert result['max_m']<.001,(name,label,result)
    steel=v[np.array(c)!=WOOD]
    slices=[]
    for z in np.linspace(99.6,106.86,77):
        raw,_,_=actual_section(steel,z)
        section=sorted(polygons(raw.buffer(.0005).buffer(-.0005)),key=lambda s:-s.area)
        holes=max([Polygon(r).area for s in section for r in s.interiors],default=0.)
        extra=sum(s.area for s in section[1:])
        slices.append((float(z),holes,extra))
    assert max(s[1] for s in slices)<.00001
    assert max(s[2] for s in slices)<.00001
    decks,nose=sampling_deck(steel,world,info)
    print(json.dumps(decks,ensure_ascii=False,indent=2))
    assert all(a['min_top_relief_m']>=-.001 and a['max_top_relief_m']<a['plate_thickness_m']+.001
               for a in decks.values())
    assert all(a['underlay_missing_samples']==0 for a in decks.values())
    final={'count':len(v),'input_sha256':sha(INPUT),'candidate_sha256':sha(OUTPUT),'obj_sha256':sha(SOURCE),
           'forward_abcd_count':len(v),'retained_parts':len(before)-len(deleted),'red_marked_removed':sorted(marked),
           'changed_hull_count_before':len(NEW_CHINE|NEW_CROWN),'changed_hull_count_after':12,
           'new_deck_count':sum(d['pieces'] for d in decks.values()),'removed_instance_ids':sorted(deleted),
           'shared_node_delta_max_m':float(diffs.max()),'serialization_delta_max_m':float(dre),'join_edges':joining,
           'nose_below_deck':nose,'plate_contact':decks,'bow_sections':slices,
           'minimum_new_sampled_jacobian':float(samples.min()),'in_game_loaded':False}
    (D/'Verification.json').write_text(json.dumps(final,indent=2),encoding='utf8')
    return p,v,c


def preview(p,v,c):
    scenes=[]
    for label,points,colors in [('V4 marked',*load(INPUT)[1:]),('V5',v,c)]:
        palette=np.repeat([[int(x[k:k+2],16) for k in (0,2,4)] for x in colors],12,axis=0)
        scenes.append((label,points[:,F].reshape(-1,3,3),palette))
    bg=(24,32,43)
    size=(1528,830)
    canvas=Image.new('RGB',size,bg)
    draw=ImageDraw.Draw(canvas)
    regular=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    title=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',25)
    draw.text((12,8),f'GW96 V5  /  {len(p):,} native parts',font=title,fill='#eef2f5')
    label,t,palette=scenes[-1]
    im,_=raster(t,palette,[0,1,0],[0,0,2],[108,13],7)
    draw.text((12,48),'Thin trapezoidal decking',font=regular,fill='#d4dce3')
    canvas.paste(im,(8,71))
    for row,(view,direction,center,half,scale) in enumerate([
            ('Bow stem and sheer',[1,.28,.33],[0,6,103],[7.5,4.3],49),
            ('Deck edge and tip',[1,.72,.42],[0,7,103],[7.5,4.3],49)]):
        for col,(label,t,palette) in enumerate(scenes):
            x=8+col*752
            y=258+row*284
            draw.text((x+5,y+6),f'{label} / {view}',font=regular,fill='#d4dce3')
            im,_=raster(t,palette,direction,center,half,scale)
            im=im.crop((0,32,im.width,284))
            canvas.paste(im,(x,y+28))
    canvas.save(D/'Preview.png')


if __name__=='__main__':
    params=build()
    preview(*checks(*params))
