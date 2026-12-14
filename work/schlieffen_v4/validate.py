from collections import Counter
import json
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
import numpy as np

from rebuild import HULL, WATER, FLOOR, DECK, RIM, ANCHOR, J_BOW, J_AFT, axis_normals, compatible_join, Build
from survey import WORK, PROJECT, ng, sha
from sections import cut, crossings


FINAL = WORK / '施里芬_船体阶段1_V4.na'
PERIOD = (HULL, WATER, FLOOR, DECK, RIM, ANCHOR)


def load(path):
    ship=ET.parse(path).getroot().find('ship')
    parts={p.get('instanceId'):p for p in ship.findall('part')}
    groups={g.get('name'):g.get('ids').split(',') for g in ship.findall('./partGroups/group')}
    meshes={i:ng.mesh(e) for i,e in parts.items()}
    return parts,groups,meshes


def triangles(groups, meshes, names=PERIOD):
    return np.concatenate([meshes[i][0][meshes[i][1]] for name in names for i in groups[name] if meshes[i]])


def series(t, y, zs, side=1):
    points=crossings(cut(t,1,y+1.e-7),2,zs,0)
    return np.array([max(p*side,default=np.nan) for p in points])


def deviation(source, prior, final, z_values, heights, quality_limit):
    result={}
    for y in heights:
        reference=series(source,y,z_values)
        summaries={}
        for name,t in (('before',prior),('after',final)):
            cand=series(t,y,z_values); match=np.isfinite(reference)&np.isfinite(cand)
            delta=np.abs(reference-cand)
            if match.any():
                maxid=int(np.nanargmax(delta))
                summaries[name]=dict(P95_mm=float(np.nanpercentile(delta,95)*1000),max_mm=float(delta[maxid]*1000),
                                     max_at_m=[float(reference[maxid]),y,float(z_values[maxid])],samples=int(match.sum()),
                                     missing=int((np.isfinite(reference)&~np.isfinite(cand)).sum()),
                                     outside=int((~np.isfinite(reference)&np.isfinite(cand)).sum()))
                if summaries[name]['P95_mm']>quality_limit:
                    summaries[name]['inspect_high_error']=True
        result[str(y)]=summaries
    return result


def read_geometry_audit(parts, groups, meshes, added):
    non_positive=[]; bad_front=[]; normals=[]; fold=[]; serious_fold=[]
    minima=[]; duplicates=[]; seen={}
    for i,p in parts.items():
        if p.get('id')!='701':
            continue
        v,f=meshes[i]
        volume=ng.volume(v,f)
        minima.append(volume)
        if volume<=1.e-10:
            non_positive.append(i)
        n=axis_normals(v)
        forward=float(v[:4,2].mean()-v[4:,2].mean())
        normals.append((forward,float(n[0].sum(0)[2])))
        if min(normals[-1])<=0:
            bad_front.append(i)
        cosine=np.einsum('ij,ij->i',n[:,0],n[:,1])/np.maximum(1.e-13,np.linalg.norm(n[:,0],axis=1)*np.linalg.norm(n[:,1],axis=1))
        if cosine.min()<-.005 and i in added:
            fold.append((i,float(cosine.min()),v.mean(0).tolist()))
            if cosine.min()<-.4:
                serious_fold.append(i)
        vertices=tuple(sorted(tuple(row) for row in np.round(v,5)))
        if vertices in seen:
            duplicates.append((i,seen[vertices]))
        seen[vertices]=i
    return dict(parts=len(parts),type_counts=Counter(e.get('id') for e in parts.values()),
                min_volume_m3=min(minima),nonpositive=non_positive,front_failed=bad_front,
                min_front_offset_m=min(v[0] for v in normals),twisted_new_faces=fold,serious_fold=serious_fold,
                duplicate_meshes=duplicates,group_memberships={k:len(v) for k,v in groups.items()},
                dangling_groups={k:[i for i in ids if i not in parts] for k,ids in groups.items()})


def clearance(t, data):
    a,b=(np.asarray(data[k]).mean(0) for k in ('side_back','deck_back'))
    a0,b0=np.asarray(data['centerline'])
    u=b0-a0; length=np.linalg.norm(u);u/=length
    n=np.cross(u,[0,1,0]);n/=np.linalg.norm(n); m=np.cross(u,n)
    results=[]
    for radius in (0.,.08,.10,.2,.30):
        intervals=[]
        for theta in np.linspace(0,2*np.pi,16,endpoint=False) if radius else [0]:
            start=a0-u*.25+radius*(n*np.cos(theta)+m*np.sin(theta))
            hits=ng.ray_hits(start,u,t)
            arr=hits[0] if isinstance(hits,tuple) else hits
            intervals += [float(x) for x in arr if 0 < x < length+.5]
        results.append(dict(radius_m=radius,collisions=len(intervals),nearest_hit_m=min(intervals,default=None)))
    return dict(centerline_length_m=float(length),probes=results)


def draw_wire(draw, t, horizontal, vertical, region, rect, color):
    a,b,c,d=region; left,top,right,bottom=rect
    scale=min((right-left)/(b-a),(bottom-top)/(d-c))
    tx=(left+right)/2 - (a+b)*scale/2
    ty=(top+bottom)/2 + (c+d)*scale/2
    p=t[:, :, [horizontal,vertical]]
    span=(p[:,:,0].max(1)>=a)&(p[:,:,0].min(1)<=b)&(p[:,:,1].max(1)>=c)&(p[:,:,1].min(1)<=d)
    p=p[span]*[scale,-scale]+[tx,ty]
    for loop in p:
        draw.line([tuple(q) for q in np.vstack([loop,loop[0]])],fill=color,width=1)


def draw_sections(source, native, prior, file, bow):
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
    small=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
    panel=Image.new('RGB',(1450,1060),'#0e1722');d=ImageDraw.Draw(panel)
    name='BOW' if bow else 'STERN'
    lim=(121,144.1) if bow else (-139,-119.5)
    d.text((30,17),'SCHLIEFFEN  /  '+name+'  /  SOURCE AND NATIVE GEOMETRY',font=font,fill='white')
    d.text((30,48),'OBJ ×15     teal: source     gray: V3     orange: V4',font=small,fill='#cdd8e1')
    lo,hi=lim
    for j,(h,v,region,label) in enumerate([(2,1,(lo,hi,-10,10),'SIDE'),(2,0,(lo,hi,-7,7),'TOP'),
                                          (0,1,(-7,7,-10,10),'END')]):
        x=22+j*476; box=(x,107,x+458,482)
        d.rectangle(box,fill='#162332'); d.text((x+8,81),label,font=small,fill='white')
        for t,col in ((prior,'#637386'),(source,'#42acb2'),(native,'#ffc478')):
            trim=t[(t[:,:,2].max(1)>=lo)&(t[:,:,2].min(1)<=hi)]
            draw_wire(d,trim,h,v,region,box,col)
    d.text((30,506),'CROSS SECTIONS  /  m',font=font,fill='white')
    zs=(124,128.45,132,135,138,141.5) if bow else (-121,-125,-130,-134,-136,-138)
    for i,z in enumerate(zs):
        left=24+(i%3)*473;top=548+(i//3)*249;width,height=456,236
        d.rectangle((left,top,left+width,top+height),fill='#162332')
        d.text((left+12,top+8),f'Z = {z:.2f} m',font=small,fill='white')
        scale=10.; x0=left+width/2;y0=top+122
        d.line((x0,top+26,x0,top+height-10),fill='#516376');d.line((left+15,y0,left+width-15,y0),fill='#516376')
        for t,col in ((prior,'#637386'),(source,'#42acb2'),(native,'#ffc478')):
            for line in cut(t,2,z+1.e-6):
                d.line([tuple(p) for p in line[:,:2]*[scale,-scale]+[x0,y0]],fill=col,width=2)
    panel.save(file)


def compare_nodes(actual, expected):
    rounded=np.round(actual,5)
    ref=np.round(expected,5)
    diffs=[]
    for p in ref:
        diffs.append(np.linalg.norm(rounded-p,axis=1).min())
    return dict(samples=len(diffs),max_mm=max(diffs)*1000,p95_mm=float(np.percentile(diffs,95)*1000))


def deck_conflicts(parts, meshes, build, stations):
    # Measure the entire exterior mesh of the liner and the actual prefabricated links
    # relative to the continuous deck plane sampled at their individual Z coordinates.
    result={}
    cache=np.load(PROJECT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
    for region,label in (('bow','Hawse'),('stern','Stern')):
        edge=stations[region][-1,:,0]
        edge=edge[np.argsort(edge[:,2])]

        def offsets(v):
            return v[:,1]-np.interp(v[:,2],edge[:,2],edge[:,1])-.11

        chain=[]
        for group,i in build['added'][label]:
            part=parts[i]
            if part.get('id')=='228':
                def xyz(tag):
                    return np.array([float(part.find(tag).get(x)) for x in 'xyz'])
                points=(cache['v228']*xyz('scale')) @ ng.rotation(part.find('rotation')).T+xyz('position')
                d=offsets(points)
                chain.append(dict(id=i,lowest_mm=float(d.min()*1000),highest_mm=float(d.max()*1000)))
        report={'chain_mounts':chain}
        if region=='stern':
            ids=build['audit']['hawse_stern']['ids']
            d=offsets(np.concatenate([meshes[i][0] for i in ids]))
            report['liner_highest_relative_to_deck_mm']=float(d.max()*1000)
            assert d.max()<0
        result[region]=report
    return result


if __name__=='__main__':
    base,bg,bm=load(WORK/'Input_V3.na')
    final,fg,fm=load(FINAL)
    build=json.loads((WORK/'Build.json').read_text(encoding='utf8'))
    added={i for values in build['added'].values() for _,i in values}
    removed=set(base)-set(final)
    original=set(final)&set(base)
    changed=[i for i in original if ET.tostring(base[i]) != ET.tostring(final[i])]
    t=np.load(WORK/'Stations.npz')
    base_t=triangles(bg,bm);final_t=triangles(fg,fm)
    report=read_geometry_audit(final,fg,fm,added)
    report.update(input_sha256=sha(WORK/'Input_V3.na'),final_sha256=sha(FINAL),retained=len(original),
                  removed=len(removed),added=len(added),changed_existing=changed,
                  coordinate_mapping={'scale':15,'translation':[0,0,0],'axes':['+X','+Y','+Z'],'waterline_y':0})
    audit=Build()
    report['attach_existing']={}
    for title,a,b in (('bow',J_BOW,143.68),('stern',-138.435,J_AFT)):
        heights=(-8,-6,-4,-2,-1.04,0,1.04,2,3.5,4.8,5.4,7.8) if title=='bow' else (-5,-4,-3,-2,-1.04,0,1.04,2,3.5,4.8,5.4)
        report[title]=deviation(t[f'source_{title}'],base_t,final_t,np.linspace(a+1.e-5,b-1.e-5,420),heights,100)
        rows=t[title]
        stage_keys=[title.capitalize()] + (['Hawse'] if title=='bow' else [])
        world=np.concatenate([fm[i][0] for key in stage_keys for _,i in build['added'][key] if fm[i] is not None])
        nodes=rows.reshape(-1,3)
        if title=='bow':
            # The inside of the Hawse aperture intentionally has no full-width closure.
            nodes=nodes[(nodes[:,1]<=3.07751)|(nodes[:,2]<=128.45001)|(nodes[:,2]>=137.09999)|
                        np.isclose(nodes[:,1],rows[-1].reshape(-1,3)[:,1,None],atol=1.e-6).any(axis=0)]
        else:
            end_hole=rows[((rows[:,0,0,1]>1.924)&(rows[:,0,0,1]<=2.81001)),-1].reshape(-1,3)
            nodes=nodes[~np.isclose(nodes[None,:,:],end_hole[:,None,:],atol=1.e-7,rtol=0).all(2).any(0)]
        report[f'{title}_node_readback']=compare_nodes(world,nodes)
        z=J_BOW if title=='bow' else J_AFT
        join=compatible_join(audit,z,1 if title=='bow' else -1)
        expected=np.array([[x,y,z] for y,xx in join.items() for x in xx])
        report['attach_existing'][title]=compare_nodes(world,expected)
        draw_sections(t[f'source_{title}'],final_t,base_t,WORK/f'{title.capitalize()}_Comparison.png',title=='bow')
    report['hawse']={k:clearance(final_t,v) for k,v in build['audit'].items()}
    report['deck_conflicts']=deck_conflicts(final,fm,build,t)
    report['untested']='Game loader, material lighting, runtime collisions and hydrodynamics'
    report['forecastle']={'inspection_span_z_m':[43.66,121.5],
                          'above_deck_groups':[k for k in fg if k not in PERIOD],
                          'baseline_superstructure_geometry':'V3 contains structural decks and raised native foundations. No bridge or mast group.',
                          'final_max_y_m':float(max(v[:,1].max() for v,f in fm.values() if v is not None)) if all(x is not None for x in fm.values()) else
                              float(max(m[0][:,1].max() for m in fm.values() if m is not None))}
    assert len(final)<=2500 and not (report['front_failed'] or report['changed_existing'] or report['serious_fold'] or report['nonpositive'])
    assert all(m['max_mm']<=1 for m in report['attach_existing'].values()),report['attach_existing']
    (WORK/'Verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print({k:report[k] for k in ('parts','front_failed','nonpositive','serious_fold','duplicate_meshes',
                                 'changed_existing','bow_node_readback','stern_node_readback','hawse')})
    for name in ('bow','stern'):
        print(name,[(y,[(k,round(a['P95_mm']),a['missing']) for k,a in t.items()]) for y,t in report[name].items()])
