import json
import xml.etree.ElementTree as ET

from inspect_ends import VIEWS,draw_pair
from orthogonal import F,PAINT,SourceHull,native,normals,np,sha
from orth_verify import actual_section,polygons
from rebuild_ends import AFTER,BASE,FORE,MODEL,O,OUT,horizontal
from verify import f32_world
from shapely.geometry import Polygon
from scipy.spatial import cKDTree
from build import JAC,JAC_SIGN
from preview import raster


def section_report(v):
    rows=[]
    stations=np.unique(np.r_[np.linspace(-103.01,-99.6,28),np.linspace(99.8,106.88,38),
                              np.linspace(-95,-66.8,39),[-100.0001,-99.9999,FORE-.0001,FORE+.0001]])
    for z in stations:
        raw,n,missing=actual_section(v,z)
        areas=sorted(p.area for p in polygons(raw.buffer(.00025).buffer(-.00025)))
        border=[Polygon(r).area for p in polygons(raw.buffer(.00025).buffer(-.00025)) for r in p.interiors]
        rows.append({'z_m':float(z),'section_area_m2':raw.area,'max_void_area_m2':max(border,default=0),
                     'smaller_components_m2':sum(areas[:-1]),'unresolved_degenerate_sections':missing})
    return rows


def matching_nodes(v,planned):
    p=planned.reshape(-1,3)
    q=v.reshape(-1,3)
    pairs=cKDTree(p).query_pairs(2e-5,output_type='ndarray')
    pairs=pairs[pairs[:,0]//8!=pairs[:,1]//8]
    gap=np.linalg.norm(q[pairs[:,0]]-q[pairs[:,1]],axis=1)
    assert gap.max()<.001
    return {'paired_world_corners':len(gap),'max_corner_gap_m':float(gap.max())}


def boundary_distance(points,segments):
    a,b=segments.transpose(1,0,2)
    d=b-a
    q=points[:,None]-a
    tau=np.clip((q*d).sum(2)/np.maximum((d*d).sum(1),1e-15),0,1)
    return np.linalg.norm(q-tau[:,:,None]*d,axis=2).min(1)


def waterline_error(source,v,records):
    out={}
    for y in [0.,.75]:
        segments=[]
        for p,r in zip(v,records):
            if r['group']!='Black waterline band':
                continue
            a=np.flatnonzero(abs(p[:4,1]-y)<1e-6)
            b=np.flatnonzero(abs(p[4:,1]-y)<1e-6)+4
            if len(a)!=2 or len(b)!=2:
                continue
            k=[*sorted(a,key=lambda i:-p[i,0]),*sorted(b,key=lambda i:-p[i,0])]
            # The caps themselves close the small transverse end of the line.
            segments.extend([p[[k[0],k[2]]][:,[0,2]],p[[k[1],k[3]]][:,[0,2]]])
            if r['zone']=='Transom' or (r['zone']=='Stem and forefoot' and abs(p[k[0],0])<=.006):
                at_end=k[2:] if r['zone']=='Transom' else k[:2]
                segments.append(p[at_end][:,[0,2]])
        t=np.array(segments)
        sampling=np.linspace(0,1,17)
        a,b=t.transpose(1,0,2)
        points=(a[:,None]+sampling[None,:,None]*(b-a)[:,None]).reshape(-1,2)
        dist=boundary_distance(points,horizontal(source,y))
        out[str(y)]={'samples':len(dist),'p95_m':float(np.percentile(dist,95)),
                     'max_m':float(dist.max()),'max_at_xz_m':points[dist.argmax()].tolist()}
    return out


def projected_views(source,baseline,new):
    output={}
    for name,eye,origin,size,scale in VIEWS:
        frames=[]
        for t in (source.tris,baseline[:,F].reshape(-1,3,3),new[:,F].reshape(-1,3,3)):
            dummy=np.tile([128,128,128],(len(t),1))
            _,depth=raster(t,dummy,eye,origin,size,scale)
            frames.append(depth)
        a=np.isfinite(frames[0])
        series={}
        for label,b in zip(('previous','rebuilt'),frames[1:]):
            valid=np.isfinite(b)
            common=a&valid
            dist=np.abs(frames[0][common]-b[common])
            series[label]={'silhouette_iou':float(common.sum()/(a|valid).sum()),
                           'p95_visible_depth_error_m':float(np.percentile(dist,95)),
                           'median_visible_depth_error_m':float(np.median(dist))}
        output[name]=series
    return output


def main():
    src=SourceHull()
    data=json.loads((OUT/'ends_build.json').read_text(encoding='utf-8'))
    assert sha(MODEL)==data['model_sha256'] and sha(BASE)==data['baseline_sha256']
    rec=data['records']
    ship=ET.parse(MODEL).find('ship')
    parts=ship.findall('part')
    v=np.array([f32_world(p) for p in parts])
    intended=np.array([r['world'] for r in rec])
    assert len(parts)==len(set(p.get('instanceId') for p in parts))==len(rec)<=1200
    assert all(p.get('id')=='701' for p in parts)
    cap=normals(v[:,F[:2]]).sum(1)
    delta=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    jac=np.linalg.det(JAC@v[:,None,:,:])*JAC_SIGN
    volumes=np.array([native.volume(row,F) for row in v])
    forward=(cap[:,2]>0)&(delta>0)
    print('forward failures',np.flatnonzero(~forward),'volume minimum',volumes.min(),flush=True)
    assert forward.all() and volumes.min()>0
    bad=np.flatnonzero(jac.min(1)<=0)
    print('fold checks',[(int(i)+1,rec[i]['zone'],float(jac[i].min()),v[i].mean(0).round(4).tolist()) for i in bad[:20]],flush=True)
    assert not len(bad)
    assert np.linalg.norm(v-intended,axis=2).max()<.001
    seams=matching_nodes(v,intended)
    water=np.array([row for r,row in zip(rec,v) if r['group']=='Black waterline band'])
    assert np.allclose([water[:,:,1].min(),water[:,:,1].max()],[0,.75],atol=1e-6)
    water_check=waterline_error(src,v,rec)
    print('water line',water_check,flush=True)
    sections=section_report(v)
    for field in ('max_void_area_m2','smaller_components_m2'):
        print(field,sorted(sections,key=lambda s:-s[field])[:5],flush=True)
    assert max(r['max_void_area_m2'] for r in sections)<1e-5 and max(r['smaller_components_m2'] for r in sections)<1e-5
    reference={int(p.get('instanceId')):p for p in ET.parse(BASE).findall('./ship/part')}
    unchanged=sum(ET.tostring(p)==ET.tostring(reference[r['old_id']]) for p,r in zip(parts,rec) if r['zone']=='Kept')
    assert unchanged==sum(r['zone']=='Kept' for r in rec)
    projected=projected_views(src,np.array([f32_world(p) for p in reference.values()]),v)
    print('end views',projected,flush=True)
    palette=np.array([[int(p.find('color').get('hex')[i:i+2],16) for i in (0,2,4)] for p in parts])
    draw_pair(src,[('OBJ',src.tris,np.tile([113,140,154],(len(src.tris),1))),
                   ('Rebuilt',v[:,F].reshape(-1,3,3),np.repeat(palette,12,0))],OUT)
    report={'model':MODEL.name,'model_sha256':sha(MODEL),'source_sha256':sha(O.SOURCE),'base_sha256':sha(BASE),
            'parts':len(parts),'groups':data['groups'],'forward_abcd_passed':int(forward.sum()),
            'largest_world_coordinate_difference_from_build_m':float(np.linalg.norm(v-intended,axis=2).max()),
            'min_sampled_jacobian':float(jac.min()),'min_part_volume_m3':float(volumes.min()),
            'waterline_band_y_m':[0.,.75],'waterline_checks':water_check,'section_checks':sections,
            'unchanged_701_xml':unchanged,'shared_corner_checks':seams,'projected_geometry':projected,
            'game_runtime_test':False}
    (OUT/'GW96_Hull_Ends_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
