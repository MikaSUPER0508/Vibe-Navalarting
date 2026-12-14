from collections import defaultdict
import json

from PIL import Image, ImageDraw, ImageFont
from shapely import LineString, Polygon, set_precision
from shapely.ops import polygonize, unary_union

from build import JAC, JAC_SIGN
from orth_probe import load,side_outer
from orthogonal import BASE, DECK_INDEX, F, MODEL, OUT, PAINT, SKEG_BAND, SKEG_SUB_BANDS, SOURCE, YS, SourceHull, cut, native, normals, np, sha
from verify import surface_nearest


EDGE_LIST=np.array([[0,1],[1,2],[2,0]])
EDGES, EDGE_MAP=np.unique(np.sort(F[:,EDGE_LIST],axis=2).reshape(-1,2),axis=0,return_inverse=True)
EDGE_MAP=EDGE_MAP.reshape(-1,3)
SNAP=.00005


def polygons(g):
    if g.geom_type=='Polygon':
        if g.area>0:
            yield g
    elif hasattr(g,'geoms'):
        for child in g.geoms:
            yield from polygons(child)


def actual_section(parts,z):
    active=parts[(parts[:,:,2].min(1)<z)&(parts[:,:,2].max(1)>z)]
    pieces=[]
    missing=0
    for vertices in active:
        a,b=vertices[EDGES].transpose(1,0,2)
        mask=(a[:,2]<z)!=(b[:,2]<z)
        pos=np.zeros((len(a),2))
        t=(z-a[mask,2])/(b[mask,2]-a[mask,2])
        pos[mask]=a[mask,:2]+t[:,None]*(b[mask,:2]-a[mask,:2])
        q=pos[EDGE_MAP[mask[EDGE_MAP]]].reshape(-1,2,2)
        lines=[LineString(q) for q in q if np.linalg.norm(q[0]-q[1])>1e-12]
        cells=list(polygonize(lines)) or list(polygonize(unary_union(lines)))
        missing+=int(not cells)
        pieces.extend(set_precision(p,SNAP) for p in cells)
    return unary_union(pieces),len(pieces),missing


def seam_report(parts,records):
    groups=defaultdict(list)
    for p,r in zip(parts,records):
        groups[r['band']].append(p)
    axial_gaps=[]
    for cells in groups.values():
        cells.sort(key=lambda a:a[4,2])
        for a,b in zip(cells,cells[1:]):
            if b[4,2]-a[0,2]>.00023:
                continue
            axial_gaps.extend(np.linalg.norm(a[:4]-b[4:],axis=1).tolist())
    width_errors=[]
    pairs=[(i,i+1,h) for i,h in enumerate(YS[1:-1])]
    s0,s1=SKEG_SUB_BANDS
    pairs.extend([(SKEG_BAND-1,s0,YS[SKEG_BAND]),(s0,s1,-3.12),(s1,SKEG_BAND+1,YS[SKEG_BAND+1])])
    for i,j,h in pairs:
        below=[p for p in groups[i] if np.max(abs(p[[0,1,4,5],1]-h))<1e-6]
        above=[p for p in groups[j] if np.max(abs(p[[2,3,6,7],1]-h))<1e-6]
        for a in below:
            for b in above:
                u=max(a[4,2],b[4,2])
                v=min(a[0,2],b[0,2])
                if v-u<.00001:
                    continue
                x=np.interp([u,v],a[[4,0],2],a[[4,0],0])
                y=np.interp([u,v],b[[6,2],2],b[[6,2],0])
                width_errors.extend(abs(x-y).tolist())
    for closed,ids in ((False,[0,1,2,3]),(True,[4,5,6,7])):
        offset=0 if closed else 4
        v=(groups[s0][0] if not closed else groups[s0][-1])
        z=v[offset,2]
        adjacent=next(p for p in groups[SKEG_BAND] if abs(p[ids[0],2]-z)<1e-6)
        a,b=adjacent[ids[0]],adjacent[ids[2]]
        t=(v[offset,1]-b[1])/(a[1]-b[1])
        for sign in (1,-1):
            target=(b+t*(a-b))*[sign,1,1]
            axial_gaps.append(float(np.linalg.norm(v[offset+int(sign<0)]-target)))
    return {'axial_pairs':len(axial_gaps),'max_axial_corner_gap_m':max(axial_gaps,default=0),
            'horizontal_samples':len(width_errors),'max_horizontal_shoulder_gap_m':max(width_errors,default=0)}


def waterline(source,parts,records):
    errors=[]
    contour=[]
    for v,r in zip(parts,records):
        if r['group']!='Black waterline band':
            continue
        assert v[:,1].min()>=-1e-7 and v[:,1].max()<=.7500001
        if not np.allclose(v[[2,6],1],0,atol=1e-7):
            continue
        z=np.linspace(v[6,2],v[2,2],21)
        x=np.interp(z,v[[6,2],2],v[[6,2],0])
        contour.extend(np.c_[x,z].tolist())
        ref=np.array([source.width(source.section(float(k))[0],[0])[0] for k in z])
        errors.extend(abs(x[z>=-102.70]-ref[z>=-102.70]).tolist())
    seg=cut(source.tris[:,:,[0,2,1]],2e-7)
    a,b=seg.transpose(1,0,2)
    v=b-a
    d=np.array(contour)[:,None,:]-a
    k=np.clip((d*v).sum(2)/np.maximum((v*v).sum(1),1e-15),0.,1.)
    perpendicular=np.linalg.norm(d-v*k[:,:,None],axis=2).min(1)
    assert max(perpendicular)<.05
    return {'band_boundaries_y_m':[0,.75],'waterline_half_beam_sample_count':len(errors),
            'waterline_max_half_beam_difference_outside_raked_transom_m':max(errors),
            'waterline_horizontal_profile_max_2d_difference_m':float(max(perpendicular)),
            'waterline_p95_half_beam_difference_m':float(np.percentile(errors,95))}


def sections(worlds):
    st=[-102.5,-99.2,-95.7,-89.9,-86.3,-79.1,-76.4,-74.5,-72.0,-69.5,-67.95,-67.48,-65.2,-61.47,
        -49.57,-37.1,-28,-16.6,-.13,17.3,38.7,58.3,69.7,80.1,89.9,94.8,100.1,102.4,104.6,105.9,106.65]
    st.extend(np.linspace(-102.97,106.87,109).tolist())
    results=[]
    pictures={}
    labels=[-99.2,-74.5,-.13,80.1,102.4]
    for z in sorted(set(st)):
        hull,n,missing=actual_section(worlds,z)
        fixed=hull.buffer(.00025).buffer(-.00025)
        cavities=[Polygon(ring).area for p in polygons(fixed) for ring in p.interiors]
        pieces=[p.area for p in polygons(fixed)]
        results.append({'z_m':z,'area_m2':fixed.area,'largest_void_m2':max(cavities,default=0),
                       'largest_disconnected_fragment_m2':max(sorted(pieces)[:-1],default=0),
                       'unresolved_tiny_sections': missing})
        if z in labels:
            pictures[z]=fixed
    im=Image.new('RGB',(1120,760),'#18202B')
    draw=ImageDraw.Draw(im)
    p='C:/Windows/Fonts/arial.ttf'
    font=ImageFont.truetype(p,19)
    title=ImageFont.truetype(p,28)
    draw.text((40,22),'GW96  |  Solid transverse sections from the saved 701s',font=title,fill='#E5EEF4')
    for j,z in enumerate(labels):
        g=pictures[z]
        x=280 if j%2==0 else 830
        y=210+210*(j//2)
        draw.text((x-173,y-120),f'Z = {z:+.2f} m',font=font,fill='#C6D8E4')
        for poly in polygons(g):
            def points(ring):return [(x+u*11,y-v*9) for u,v in ring.coords]
            draw.polygon(points(poly.exterior),fill='#7798AD')
            for ring in poly.interiors:
                draw.polygon(points(ring),fill='#18202B')
        draw.line((x-165,y,x+165,y),fill='#637780',width=1)
    im.save(OUT/'GW96_Hull_Stationed_Sections.png')
    return results


def main():
    info=json.loads((OUT/'station_build.json').read_text(encoding='utf-8'))
    assert info['model_sha256']==sha(MODEL) and info['source_sha256']==sha(SOURCE) and info['baseline_sha256']==sha(BASE)
    parts,v,records=load()
    assert len(parts)==len(records)==len({p.get('instanceId') for p in parts})<=1200
    assert all(p.get('id')=='701' and p.find('color').get('hex')==PAINT[r['group']] for p,r in zip(parts,records))
    front_z=v[:,:4,2]
    aft_z=v[:,4:,2]
    assert (np.ptp(front_z,axis=1)==0).all() and (np.ptp(aft_z,axis=1)==0).all()
    assert (front_z[:,0]>aft_z[:,0]).all()
    z_normals=normals(v[:,F[:2]]).sum(1)
    assert (z_normals[:,2]>0).all() and (z_normals[:,:2]==0).all()
    assert (v[:,0,1]>=v[:,2,1]).all() and (v[:,4,1]>=v[:,6,1]).all()
    jac=np.linalg.det(JAC@v[:,None,:,:])*JAC_SIGN
    volume=np.array([native.volume(w,F) for w in v]); assert volume.min()>0
    suspect=np.flatnonzero(jac.min(1)<=0)
    print('fold checks',[(int(i)+1,float(jac[i].min()),records[i]['band'],v[i].mean(0).tolist()) for i in suspect[:25]],flush=True)
    assert not len(suspect)
    seams=seam_report(v,records)
    print('seams',seams,flush=True)
    assert max(seams['max_axial_corner_gap_m'],seams['max_horizontal_shoulder_gap_m'])<=.001
    src=SourceHull()
    water=waterline(src,v,records)
    print('waterline',water,flush=True)
    cs=sections(v)
    max_void=max(r['largest_void_m2'] for r in cs)
    print('sections',len(cs),'max void',max_void,'disconnected',max(r['largest_disconnected_fragment_m2'] for r in cs),flush=True)
    assert max_void<.0001, sorted(cs,key=lambda r:-r['largest_void_m2'])[:10]
    t,_=side_outer(parts,v,records)
    bary=np.array([[1,0,0],[0,1,0],[0,0,1],[.5,.5,0],[.5,0,.5],[0,.5,.5],[1/3,1/3,1/3]])
    distances=surface_nearest(src.tris,(bary@t).reshape(-1,3))
    report={k:info[k] for k in ['model_sha256','baseline_sha256','source_sha256','part_count','groups']}
    report.update({'vertical_station_face_error_m':0,'all_701_abcd_forward':True,
                   'total_distinct_station_planes':len(set(v[:,:,2].ravel())), 'min_part_volume_m3':float(volume.min()),
                   'min_sampled_jacobian':float(jac.min()),'sum_part_volume_m3':float(volume.sum()),
                   'seams':seams,'waterline':water,'solid_sections':cs,'max_enclosed_section_void_m2':max_void,
                   'outer_profile_sample_to_obj':distances,'game_runtime_test':False})
    (OUT/'GW96_Hull_Stationed_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='solid_sections'},indent=2),flush=True)


if __name__=='__main__':
    main()
