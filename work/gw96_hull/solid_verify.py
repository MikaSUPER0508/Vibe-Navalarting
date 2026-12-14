from collections import Counter
import json
import math
import xml.etree.ElementTree as ET

from preview import montage
from PIL import Image, ImageDraw, ImageFont
from shapely import MultiLineString, LineString, set_precision
from shapely.ops import polygonize, unary_union

from build import JAC, JAC_SIGN
from envelope import polygons
from solid import D, F, INNER_RATIO, MODEL, OUT, SOURCE, exterior_data, f32_world, native, normals, np, process_input, sha, unit
from solid_band import BAND_NAME, BAND_TOP, COLORS, angular
from verify import samples, surface_nearest

SEGMENTS = np.array([[0,1],[1,2],[2,0]])
NATIVE_EDGES, EDGE_FOR_TRIANGLE = np.unique(np.sort(F[:,SEGMENTS],axis=2).reshape(-1,2),axis=0,return_inverse=True)
EDGE_FOR_TRIANGLE = EDGE_FOR_TRIANGLE.reshape(-1,3)
SNAP = .00005
STATIONS = [-102.61,-97.11,-87.07,-76.23,-71.21,-69.05,-66.67,-54.37,-33.21,-.13,26.39,54.77,
            81.07,94.11,99.39,101.49,103.57,104.71,105.61,106.31,106.71]


def slice_lines(vertices, z):
    a,b = vertices[NATIVE_EDGES].transpose(1,0,2)
    cross = (a[:,2]<z)!=(b[:,2]<z)
    if not cross.any():
        return np.empty((0,2,2))
    pos = np.zeros((len(a),2))
    d=(z-a[cross,2])/(b[cross,2]-a[cross,2])
    pos[cross]=a[cross,:2]+d[:,None]*(b[cross]-a[cross])[:,:2]
    q=pos[EDGE_FOR_TRIANGLE[cross[EDGE_FOR_TRIANGLE]]].reshape(-1,2,2)
    return q[np.linalg.norm(q[:,0]-q[:,1],axis=1)>1e-12]


def actual_section(worlds,z):
    v=worlds[(worlds[:,:,2].min(1)<z)&(worlds[:,:,2].max(1)>z)]
    pieces=[]
    missing=0
    for pts in v:
        lines=slice_lines(pts,z)
        if len(lines)==0:
            continue
        segments=[LineString(q) for q in lines]
        closed=list(polygonize(segments))
        if not closed:
            closed=list(polygonize(unary_union(segments)))
        if not closed:
            missing+=1
            continue
        pieces.extend(closed)
    geo = unary_union([set_precision(p,SNAP) for p in pieces])
    return geo,len(pieces),missing


def open_ring_areas(geom):
    sizes=[]
    for p in polygons(geom):
        for loop in p.interiors:
            from shapely import Polygon
            sizes.append(Polygon(loop).area)
    return sizes


def cross_section_proof(base,final):
    rows=[]
    width,height=1200,850
    im=Image.new('RGB',(width,height),'#18202B')
    draw=ImageDraw.Draw(im)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 18)
    main=ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 27)
    draw.text((32,20),'GW96 hull  |  Sections from the saved 701 meshes',font=main,fill='#E5EEF4')
    draw.text((35,62),'Original hollow hull',font=font,fill='#C6D8E4')
    draw.text((620,62),'Solid hull with 0.75 m black waterline',font=font,fill='#C6D8E4')
    shown = {2:0,4:1,9:2,12:3,15:4}
    for i,z in enumerate(STATIONS):
        original,_,_ = actual_section(base,z)
        hull,n,missing = actual_section(final,z)
        # Close only meshes' sub-millimetre float/readback fringes when computing
        # the void diagnostic; keep both raw and normalized quantities.
        normalized=hull.buffer(.00025).buffer(-.00025)
        holes=open_ring_areas(hull)
        n_holes=open_ring_areas(normalized)
        rows.append({'z_m':z,'input_shell_area_m2':original.area,'solid_area_m2':hull.area,
                     'solids_intersected':n,'tiny_sections_not_resolved_on_50um_grid':missing,
                     'max_raw_enclosed_gap_area_m2':max(holes,default=0),
                     'max_normalized_enclosed_void_area_m2':max(n_holes,default=0)})
        if i not in shown:
            continue
        yc=160+145*shown[i]
        for x, footprint in ((293, original),(884,normalized)):
            draw.text((x-230,yc-55),f'Z {z:+.2f} m',font=font,fill='#C6D8E4')
            draw.line([(x-165,yc+10),(x+165,yc+10)],fill='#587081')
            for poly in polygons(footprint):
                def screen(ring):
                    return [(x+u*7.6,yc+10-v*7.6) for u,v in ring.coords]
                draw.polygon(screen(poly.exterior),fill='#6C8DA1')
                for hole in poly.interiors:
                    draw.polygon(screen(hole),fill='#18202B')
    draw.text((35,821),'Section plots close readback seams using the 0.25 mm analysis buffer.',font=font,fill='#C6D8E4')
    im.save(OUT/'GW96_Hull_Solid_Sections.png')
    return rows


def radial_samples(tris, center):
    i=np.arange(32768)
    y=1-2*(i+.5)/len(i)
    r=np.sqrt(1-y*y)
    angle=i*(math.pi*(3-math.sqrt(5)))
    directions=np.c_[r*np.cos(angle),y,r*np.sin(angle)]
    u,v=np.meshgrid(np.linspace(-1.42,1.42,101),np.linspace(-1.23,.23,83))
    aft=np.c_[u.ravel(),np.ones(u.size),v.ravel()]
    u,v=np.meshgrid(np.linspace(-.241,.241,97),np.linspace(.03199,.03234,20))
    aft_slit=np.c_[u.ravel(),np.ones(u.size),v.ravel()]
    directions=np.r_[directions,unit(aft),unit(aft_slit)]
    rel=unit(tris-center)
    planes=unit(np.cross(rel,np.roll(rel,-1,axis=1)))
    result=[]
    boundary=[]
    for p in range(0,len(directions),360):
        d=directions[p:p+360]
        half=(d@planes.reshape(-1,3).T).reshape(len(d),len(tris),3)
        signed=half.min(2)
        result.extend((signed>-1e-11).sum(1))
        boundary.extend(signed.max(1))
    result=np.array(result)
    boundary=np.array(boundary)
    return {'directions':len(directions),'raw_ray_counts':dict(sorted(Counter(result.tolist()).items())),
            'uncovered_outside_angular_numerical_margin':int(((result==0)&(boundary < -5e-6)).sum()),
            'worst_angular_halfspace_gap':float(max(0,-boundary.min()))}


def main():
    metadata=json.loads((D/'solid_band_build.json').read_text(encoding='utf-8'))
    assert sha(MODEL)==metadata['model_sha256'] and sha(SOURCE)==metadata['source_sha256']
    _,_,old,base_info = process_input()
    base = exterior_data(old,base_info['records'])
    baseline_worlds=np.array([v for _,v,_,_ in base])
    baseline = np.concatenate([v[f] for _,v,f,_ in base])
    s = ET.parse(MODEL).find('ship')
    p = s.findall('part')
    ids=[int(e.get('instanceId')) for e in p]
    assert len(ids)==len(set(ids))==metadata['parts']<=1200
    groups=[g.get('ids').split(',') for g in s.findall('partGroups/group')]
    assert sorted(x for g in groups for x in map(int,g))==sorted(ids)
    v = np.array([f32_world(e) for e in p])
    assert np.isfinite(v).all() and all(e.get('id')=='701' for e in p)
    assert np.max(np.linalg.norm(v-np.array([r['expected_world'] for r in metadata['records']]),axis=2))<.001
    outward = unit(normals(v[:,F[:2]]).sum(1))[:,2]
    forward = v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    jac = np.linalg.det(JAC@v[:,None,:,:])*JAC_SIGN
    if jac.min()<=0:
        raise ValueError(('Readback Jacobian nonpositive',[(i+1,jac[i].min()) for i in np.flatnonzero(jac.min(1)<=0)][:20]))
    volumes = np.array([native.volume(q,F) for q in v])
    assert outward.min()>0 and forward.min()>0 and volumes.min()>0
    outer = []
    band = []
    inner_error=[]
    center = np.array(metadata['core_center_xyz_m'])
    core = v[-1]
    for part, verts, row in zip(p,v,metadata['records']):
        assert int(part.get('instanceId'))==row['id']
        assert part.find('color').get('hex')==COLORS[row['group']]
        if not row['outer_triangles']:
            assert row['group']=='Internal center'
            continue
        f=F[row['outer_triangles']]
        ext=np.unique(f)
        inner=verts[np.setdiff1d(np.arange(8),ext)]
        assert len(ext)==len(inner)==4
        assert (inner>=core.min(0)).all() and (inner<=core.max(0)).all()
        projected = center+(verts[ext]-center)*INNER_RATIO
        err=np.linalg.norm(inner[:,None,:]-projected[None,:,:],axis=2).min(1).max()
        inner_error.append(float(err))
        outer.extend(verts[f])
        if row['group']==BAND_NAME:
            band.extend(verts[f])
        else:
            assert (verts[ext,1].max()<=1e-5 or verts[ext,1].min()>=BAND_TOP-1e-5)
    assert max(inner_error)<.001
    outer=np.array(outer)
    band=np.array(band)
    band_range = [float(band[:,:,1].min()),float(band[:,:,1].max())]
    assert np.allclose(band_range,[0,BAND_TOP],atol=1e-6)
    total_ang = float(angular(outer,center).sum())
    assert abs(total_ang-4*math.pi)<1e-4
    radial=radial_samples(outer,center)
    assert radial['uncovered_outside_angular_numerical_margin']==0
    sections=cross_section_proof(baseline_worlds,v)
    max_void=max(row['max_normalized_enclosed_void_area_m2'] for row in sections)
    assert max_void<.0001, [row for row in sections if row['max_normalized_enclosed_void_area_m2']>=.0001]
    colors=np.repeat([[int(part.find('color').get('hex')[i:i+2],16) for i in (0,2,4)] for part in p],len(F),axis=0)
    old_colors=np.repeat([[int(pa.find('color').get('hex')[i:i+2],16) for i in (0,2,4)] for pa,_,_,_ in base],len(F),axis=0)
    views=montage([('Original GW96',baseline_worlds[:,F].reshape(-1,3,3),old_colors),
                   ('Solid + 0.75 m waterline',v[:,F].reshape(-1,3,3),colors)],OUT/'GW96_Hull_Solid_Comparison.png')
    report={k:metadata[k] for k in ('baseline_sha256','source_sha256','model_sha256','parts','groups','trim','discarded_numerical_slivers_m')}
    report.update({'abcd_min_forward_normal':float(outward.min()),'abcd_min_forward_standoff_m':float(forward.min()),
                   'min_sampled_jacobian':float(jac.min()),'min_part_volume_m3':float(volumes.min()),
                   'volume_of_all_701_before_m3':float(sum(native.volume(q,F) for q in baseline_worlds)),
                   'volume_of_all_701_after_m3':float(volumes.sum()),'max_inner_corner_error_m':max(inner_error),
                   'waterline_band_y_m':band_range,'waterline_height_m':band_range[1]-band_range[0],
                   'solid_angle_steradians':total_ang,'ray_coverage':radial,'sections':sections,
                   'max_enclosed_void_area_m2_after_submillimetre_fringe_filter':max_void,
                   'silhouette_intersection_over_union':views,'game_runtime_test':False,
                   'original_outer_to_final_outer':surface_nearest(outer,samples(baseline)),
                   'final_outer_to_original_outer':surface_nearest(baseline,samples(outer))})
    (OUT/'GW96_Hull_Solid_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='sections'},indent=2),flush=True)


if __name__=='__main__':
    main()
