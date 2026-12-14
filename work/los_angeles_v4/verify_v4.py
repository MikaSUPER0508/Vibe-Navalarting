from collections import Counter
import json
from pathlib import Path

import numpy as np

from build_v4 import *
from verify_v2 import shared_interfaces
from build_v2 import volume


def triangles(part_map, ids):
    return np.array([decode(part_map[i]) for i in ids])[:,F].reshape(-1,3,3)


def bboxes(mesh):
    return dict(min=mesh.min((0,1)).tolist(),max=mesh.max((0,1)).tolist())


def intervals(tri, axis, span, dim, coords):
    region=section(tri,axis,float(span),dim)
    edges=region[:,:,0]
    extent=(edges.min(), edges.max())
    z0,z1=extent
    ys=[]
    for z in coords:
        h=crossing(region,0,float(z))
        ys.append((min(h),max(h)) if len(h) else (np.nan,np.nan))
    return extent,np.array(ys)


def characterize_hull(source, before, after):
    error_data=[[],[]]; rails=[[],[]]
    for z in np.r_[np.linspace(source.zmin+.004,source.zmin+1,15),
                   np.linspace(source.zmin+1,source.zmax-1,201),
                   np.linspace(source.zmax-1,source.zmax-.006,26)]:
        strips=[section(t,2,float(z),(1,0)) for t in [source.hull,before,after]]
        extrema=[(s[:,:,0].min(),s[:,:,0].max(),abs(s[:,:,1]).max()) for s in strips]
        for i in range(2):rails[i].extend(abs(np.subtract(extrema[0],extrema[i+1])))
        yset=np.unique(np.r_[np.linspace(extrema[0][0]+.007,extrema[0][1]-.007,42),0.])
        for y in yset:
            if 34.55<z<38.95 and -2.65<y<-.25:
                continue
            x=[crossing(s,0,float(y)) for s in strips]
            if not all(len(v) for v in x):continue
            for j,xx in enumerate(x[1:]):
                error_data[j].extend(abs(np.subtract([min(x[0]),max(x[0])],[min(xx),max(xx)])))
    stats=lambda a:dict(samples=len(a),median_mm=float(np.median(a)*1000),p95_mm=float(np.quantile(a,.95)*1000),max_mm=float(np.max(a)*1000))
    return {k:dict(side_width=stats(e),hull_envelope=stats(r)) for k,e,r in zip(('V3','V4'),error_data,rails)}


def plane_fit(src, before, after):
    stat=lambda a:dict(samples=len(a),p95_mm=float(np.percentile(a,95)*1000),max_mm=float(np.max(a)*1000))
    out={}
    for sign in (-1,1):
        obj=next(t for t in src.groups['sailplanes_8'] if np.sign(t[:,:,0].mean())==sign)
        t=[a.copy()*[sign,1,1] for a in (obj,before,after)]
        t[0][:,:,0] -= sign*.0034404695552849055
        repro=[]
        for version in (1,2):
            plan, skin = [], []
            for x in np.r_[np.linspace(1.08,4.40,65),np.linspace(4.413,4.557,35)]:
                srcsec=section(t[0],0,float(x),(2,1))
                cut=section(t[version],0,float(x),(2,1))
                boundary=[np.array([row[:,:,0].min(),row[:,:,0].max()]) for row in (srcsec,cut)]
                plan.extend(abs(boundary[0]-boundary[1]))
                low=max(b[0] for b in boundary)
                high=min(b[1] for b in boundary)
                for z in np.linspace(low+.006,high-.006,13):
                    a,b=[crossing(s,0,float(z)) for s in (srcsec,cut)]
                    if len(a) and len(b):skin.extend(abs(np.subtract([min(a),max(a)],[min(b),max(b)])))
            repro.append(dict(planform=stat(plan),vertical_skin=stat(skin)))
        out['starboard' if sign>0 else 'port']=dict(zip(('V3','V4'),repro))
    return out


def connection(a,b,axis,sample):
    x=np.asarray(sample)
    mb=np.array([lo for lo in range(3) if lo!=axis])
    tris=[section(t,axis,float(x0),mb) for x0,t in zip(x,(a,b))]
    y0=max(t[:,:,0].min() for t in tris)
    y1=min(t[:,:,0].max() for t in tris)
    overlaps=[]
    for y in np.linspace(y0+.0002,y1-.0002,180):
        l,r=[crossing(t,0,float(y)) for t in tris]
        if len(l) and len(r):
            d=min(max(l),max(r))-max(min(l),min(r))
            if d>0:overlaps.append(float(d))
    assert len(overlaps)>30, (axis,sample,overlaps)
    return dict(overlapping_rays=len(overlaps),max_overlap_m=max(overlaps),median_overlap_m=float(np.median(overlaps)))


def main():
    metadata=json.loads((D/'build.json').read_text())
    source=Source(SOURCE)
    s,t=[ET.parse(path).find('ship') for path in (BASE,MODEL)]
    old,new=[{int(part.get('instanceId')):part for part in ship.findall('part')} for ship in (s,t)]
    ids,deleted=metadata['new_ids'],set(metadata['removed_ids'])
    assert set(old)-set(new)==deleted
    kept=set(old)&set(new)
    def canonical(p):
        return [(n.tag,dict(n.attrib), n.text.strip() if n.text else '') for n in p.iter()]
    assert all(canonical(old[i])==canonical(new[i]) for i in kept)
    assert not any(n.get('name')=='Flag' for n in t.findall('./partGroups/group'))
    all_ids=[i for n in groups(t).values() for i in as_ids(n)]
    assert set(all_ids)==set(new) and len(all_ids)==len(new)
    assert all(int(g.get('primary')) in as_ids(g) for g in groups(t).values())
    world={i:decode(p) for i,p in new.items()}
    vertices=np.array(list(world.values()))
    forward=vertices[:,:4,2].mean(1)-vertices[:,4:,2].mean(1)
    tf=vertices[:,F]
    normals=np.cross(tf[:,:,1]-tf[:,:,0],tf[:,:,2]-tf[:,:,0])
    volumes=np.array([volume(i,F) for i in vertices])
    J=jacobians(vertices)
    assert (forward>0).all() and (normals[:,:2,2].sum(axis=1)>0).all() and (volumes>1e-10).all()
    assert np.linalg.norm(normals,axis=2).min()>1e-10
    folds=[(k,float(j.min())) for k,j in zip(world,J) if j.min()<=0.]
    print('folds',folds[:20],len(folds),flush=True)
    assert not folds
    target=np.load(D/'built.npz')['native']
    sequence=sorted(set(new)-set(old))
    readback=np.array([world[i] for i in sequence])
    join=shared_interfaces(target,readback)
    assert join['max_snap_m']<=.001 and join['coincident_multi_faces']==0
    badfaces=[a for a in join['unequal_diagonal_faces'] if a[2]>.001]
    print('seams',join['max_snap_m'],len(badfaces),flush=True)
    assert not badfaces,badfaces[:10]
    mirrors={}
    for name,(positive,negative) in metadata['mirror_pairs'].items():
        errors=[]
        for i,j in zip(positive,negative):
            l,r=world[i]*[-1,1,1],world[j]
            delta=np.linalg.norm(l[:,None]-r[None,:],axis=2)
            nearest=delta.argmin(axis=1)
            errors.append(delta.min(axis=1).max())
            assert {tuple(sorted(k)) for k in nearest[F]}=={tuple(sorted(k)) for k in F}
        assert max(errors)<.001
        mirrors[name]=dict(pairs=len(errors),max_mm=float(max(errors)*1000))
    h0=triangles(old,[i for n in HULL_GROUPS for i in as_ids(groups(s)[n])])
    h1=triangles(new,[i for n in HULL_GROUPS for i in ids[n]])
    sail_mesh=triangles(new,ids['Sail'])
    shoulder=triangles(new,ids['Sail plane roots'])
    planes=[triangles(old,metadata['old_sail_planes']),triangles(new,ids['Sail plane leaves'])]
    attachment={
        'sail_to_hull':connection(h1,sail_mesh,1,[5.47,5.47]),
        'starboard_sail_to_root':connection(sail_mesh,shoulder,0,[.65,.65]),
        'port_sail_to_root':connection(sail_mesh,shoulder,0,[-.65,-.65]),
        'starboard_root_to_leaf':connection(shoulder,planes[1],0,[1.03,1.03]),
        'port_root_to_leaf':connection(shoulder,planes[1],0,[-1.03,-1.03]),
    }
    sys.path.append(str(D.parent/'los_angeles_v3'))
    from raised_fairing import HullSurface, readback_part_checks
    original_v3=json.loads((D.parent/'los_angeles_v3'/'verification.json').read_text())
    surface=HullSurface([new[i] for g in HULL_GROUPS for i in ids[g]])
    for name, area in original_v3['areas'].items():
        result=readback_part_checks(np.array([world[i] for i in area['instances']]),surface)
        assert result['contacts_above_hull']==0
        attachment['retained_starboard_fairing_'+name]=result
    checks=dict(hull=characterize_hull(source,h0,h1),sail_planes=plane_fit(source,*planes))
    assert checks['hull']['V4']['side_width']['p95_mm']<checks['hull']['V3']['side_width']['p95_mm']
    assert all(t['V4']['planform']['p95_mm']<t['V3']['planform']['p95_mm'] for t in checks['sail_planes'].values())
    data=dict(sha256=digest(MODEL),base_sha256=digest(BASE),obj_sha256=source.obj_hash,
              total_parts=len(vertices),unchanged_parts=len(kept),new_part_counts={k:len(v) for k,v in ids.items()},
              bow='+Z',forward_701_count=len(vertices),minimum_ABCD_forward_m=float(forward.min()),
              maximum_shared_snap_mm=join['max_snap_m']*1000,mirrors=mirrors,attachment=attachment,
              geometry_fit=checks,hull_extent=bboxes(h1),tip_bound=bboxes(planes[1]),
              game_runtime_verified=False)
    assert metadata['sha256']==data['sha256']
    (OUT/'Los_Angeles_I_V4_Verification.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(json.dumps(data,indent=2),flush=True)


if __name__=='__main__':
    main()
