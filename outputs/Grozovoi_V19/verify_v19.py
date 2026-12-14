from pathlib import Path
from collections import Counter
import json

import numpy as np

from refit_v19 import (
    A, B, BASE, D, MODEL, N, PREVIOUS, Q, MARK, TOL, area, geom, read,
)
from deck_overlap import scan

def mesh(parts,ids):
    return np.concatenate([v[f] for v,f in (geom(parts[i]) for i in ids)])

def local_distance(pts,tri):
    tri=tri[np.all((tri.min(1)<=pts.max(0)+.12)&(tri.max(1)>=pts.min(0)-.12),axis=1)]
    return A.H.distance(pts,tri)

def report_line(pts,tri):
    d=local_distance(pts,tri)
    return {'sample_count':len(d),'max_m':float(d.max())}

def union_edges(parts,groups,build):
    green=build['green']
    data={}
    for field,group in [('deck_seam_world_m','Deck'),('side_seam_world_m','Stern Hull')]:
        fa=mesh(parts,green['new_fascias'])
        skin=mesh(parts,groups[group])
        for sign in (-1,1):
            a,b=np.array(green[field])*[sign,1,1]
            d=np.linspace(a,b,159)
            e1=report_line(d,fa);e2=report_line(d,skin)
            if max(e1['max_m'],e2['max_m'])>TOL:raise ValueError((field,sign,e1,e2))
            data[f'{field}_{sign}']={'fascia':e1,'adjacent':e2}
    for entry in build['red']:
        points=np.asarray(entry['crest'])[:4]
        samples=np.vstack([points[:-1]+(points[1:]-points[:-1])*w
                           for w in np.linspace(.002,.998,53)])
        a=report_line(samples,mesh(parts,entry['screens']))
        b=report_line(samples,mesh(parts,entry['fascia']))
        if max(a['max_m'],b['max_m'])>TOL:raise ValueError(('Upper screen',entry['side'],a,b))
        data[f'screen_seam_{entry["side"]}']={'wall':a,'fascia':b}
    return data

def station_differences(group,parts,parameters):
    t=mesh(parts,group)[:,:,[1,0,2]]
    out={}
    for z,b in parameters:
        tr=t[(t[:,:,2].min(1)<z+.002)&(t[:,:,2].max(1)>z-.002)]
        x=np.linspace(-b,b,501)
        aft=Q.exterior(np.c_[x,np.full_like(x,z-.00005)],tr,1.)
        fore=Q.exterior(np.c_[x,np.full_like(x,z+.00005)],tr,1.)
        valid=np.isfinite(aft)&np.isfinite(fore)
        if not valid.all():raise ValueError(('Uncovered weather deck',z,int(valid.sum())))
        out[str(z)]={'samples':int(valid.sum()),'max_height_step_m':float(abs(aft-fore).max())}
    return out

def report_solids(parts,build):
    ids=([k['id'] for k in build['full_width_stern']]+build['green']['new_side_bands']+
         build['stern_shoulder']['full_width_ids'])
    entries=[]
    for i in ids:
        v,f=geom(parts[i])
        mir=v*[-1,1,1]
        gap=float(np.linalg.norm(v[:,None]-mir[None],axis=2).min(0).max())
        assert np.max(v[:,0])>.12 and np.min(v[:,0])<-.12 and gap<TOL
        assert N.volume(v,f)>1.e-6
        entries.append({'id':i,'volume_m3':float(N.volume(v,f)),
                        'mirror_gap_m':gap,'z_bounds_m':[float(v[:,2].min()),float(v[:,2].max())]})
    return entries

def main():
    build=json.loads((D/'Build.json').read_text(encoding='utf-8'))
    assert A.digest(MODEL)==build['output_sha256']
    assert A.digest(BASE)==build['marked_input_sha256']
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    _,parts,groups=read(MODEL)
    _,old,old_groups=read(BASE)
    assert len(parts)==build['parts_after']
    assert not any(p.find('color').get('hex','').upper() in MARK for p in parts.values())
    protected=set(old_groups['Bow Anchors']+old_groups['Shafts and Rudder'])
    assert all(A.canonical(parts[i])==A.canonical(old[i]) for i in protected)
    deckj=[(47.,5.02),(50.5,4.75),(53.,4.56),(55.47,4.16)]
    yellow_before=station_differences(old_groups['Deck'],old,deckj)
    yellow_after=station_differences(groups['Deck'],parts,deckj)
    assert max(d['max_height_step_m'] for d in yellow_after.values())<TOL
    seam=union_edges(parts,groups,build)
    initial_co,initial_cross=scan(old,old_groups)
    final_co,final_cross=scan(parts,groups)
    assert not final_co and not final_cross,(final_co,final_cross)
    solids=report_solids(parts,build)
    h=json.loads((PREVIOUS.parent/'Verification.json').read_text(encoding='utf-8'))
    for name in ('bow_panels','stern_panels'):
        h[name]=[i for i in h[name] if i in parts]
    for d in h['ducts'].values():
        for i in [d['id']]+[i for a in d['collars'] for i in a['parts']]:
            assert A.canonical(parts[i])==A.canonical(old[i])
    bores=Q.duct_checks(parts,h,Q.shell_meshes(parts,groups),groups)
    report={
        'name':MODEL.name,'model_sha256':A.digest(MODEL),'marked_v18_sha256':A.digest(BASE),
        'obj_sha256':A.SOURCE_HASH,'obj_uniform_scale':15,
        'parts_before':len(old),'parts_after':len(parts),
        'native_701_checked':build['types']['701'],'native_701_forward_min_m':build['701_min_forward_m'],
        'merged_longitudinal_blue_pairs':len(build['blue']),
        'max_removed_blue_station_change_m':max(x['removed_station_max_m'] for x in build['blue']),
        'yellow_deck_before':yellow_before,'yellow_deck_after':yellow_after,
        'coincident_deck_face_pairs_before':len(initial_co),
        'coincident_deck_face_pairs_after':len(final_co),
        'crossing_deck_face_pairs_before':len(initial_cross),
        'crossing_deck_face_pairs_after':len(final_cross),
        'deck_pair_check_projected_area_threshold_m2':.00002,
        'joint_readback':seam,'new_full_width_stern_solids':solids,
        'bores':bores,'game_runtime_test':False,
    }
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('parts_after','yellow_deck_before','yellow_deck_after',
        'coincident_deck_face_pairs_after','crossing_deck_face_pairs_after')},ensure_ascii=False))
    print('full width',len(solids),'total volume',sum(q['volume_m3'] for q in solids),'bore clear',
          {k:v['blocked_by_ship_or_liner'] for k,v in bores.items()})
if __name__=='__main__':
    main()

