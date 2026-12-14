from collections import defaultdict
from copy import deepcopy
import json

import numpy as np

from build_v7 import (HERE, MARK, Ship, baseline_with_groups, check_hexes, digest,
                      mesh, placement, read, triangles_for, unity_vertices, volume)
from check_v2 import F
from contact import ProjectedSurface, extrusion
from core import world
from details import Surface
from fit_skin import MINIMUM, TOP_LIMIT, adjust, bounds, samples, split
from white_line import section, front


GROUPS=('Deck cover outlines','Bow cover outlines','Draft marks','White waterline',
        'Walkway borders','Walkway diagonals')


def shade(row):
    return row.find('color').get('hex')


def local_skin(hull,patches,axis,sign):
    plasma=np.concatenate([v for v,*_ in patches.values()])
    lo,hi=plasma[:,2].min(),plasma[:,2].max()
    if axis==2:
        use=hull[:,:,2].max(1)>=lo-1
    else:
        use=(hull[:,:,2].max(1)>=lo-.01)&(hull[:,:,2].min(1)<=hi+.01)
    return ProjectedSurface(hull[use],axis,sign)


def fmt_bounds(hi,lo):
    return (float(min(hi)),float(max(hi)),float(max(lo)))


def paint(ship,hull):
    by_id={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    proofs={}
    changes={}
    fit_groups={}
    transitions=[]
    for group in GROUPS:
        rows=defaultdict(dict)
        for i in ship.groups[group]:
            v,_=mesh(by_id[i])
            ex=extrusion(v)
            if ex is None and group=='White waterline':
                transitions.append(i)
                continue
            assert ex is not None,(group,i)
            axis,sign,inner=ex
            rows[axis,sign][i]=v,axis,sign,inner
        stage=[]
        for (axis,sign),records in rows.items():
            skin=local_skin(hull,records,axis,sign)
            observed={}
            for i,(v,_,_,inside) in records.items():
                try:
                    observed[i]=samples(v,skin,inside)
                except ValueError as error:
                    raise ValueError(f'{group} #{i}: {error}') from error
            base_before={i:fmt_bounds(*bounds(row[0],skin,observed[i])) for i,row in records.items()}
            needs=[i for i,(a,b,c) in base_before.items()
                   if a<MINIMUM or b>TOP_LIMIT or c>-MINIMUM]
            print(group,(axis,sign),len(records),'refit',len(needs),
                  'min/max/top-foot',np.asarray(list(base_before.values())).min(0),
                  np.asarray(list(base_before.values())).max(0),flush=True)
            if needs:
                candidate=adjust(records,skin,observed)
            else:
                candidate={i:row[0] for i,row in records.items()}
            laid={}
            for i,v in candidate.items():
                before=records[i]
                inside=before[-1]
                high,low=bounds(v,skin,observed[i])
                ready=(high.min()>=MINIMUM+.0001 and high.max()<=TOP_LIMIT-.0001
                       and low.max()<=-MINIMUM-.0001)
                pieces=split(v,skin,inside) if needs and not ready else [v]
                ids=[i]
                for k,vv in enumerate(pieces):
                    if k:
                        element=deepcopy(by_id[i])
                        element.set('instanceId',str(ship.next))
                        ids.append(ship.append(element,group))
                    else:
                        element=by_id[i]
                    i2=ids[-1]
                    if needs:
                        laid[i2]=placement(element,vv)
                    else:
                        laid[i2]=vv
                    proofs[i2]=(skin,inside)
                if needs:
                    changes[i]=ids
            stage.append({'axis':axis,'side':sign,'before':len(records),'after':len(laid),
                          'parts_initially_outside_tolerance':len(needs),
                          'max_original_penetration_m':max(0.,-min(v[0] for v in base_before.values()))})
            fit_groups.update(laid)
        print(group,stage,flush=True)
    return proofs,changes,fit_groups,transitions


def verify_ring_foot(parts,groups,hull):
    stock=np.load(HERE.parent/'955A_v6'/'Coamings.npz')
    surfaces={sign:Surface(hull,0,sign) for sign in (-1,1)}
    distances=[]
    for i in groups['Stock hull frames']:
        p=parts[i]
        raw=stock[p.get('id')+'_v']
        f=stock[p.get('id')+'_f']
        v=world(p,raw)
        sign=np.sign(v[:,0].mean())
        foot=v[f[(raw[f][:,:,1]<.01).all(1)]]
        sample=np.concatenate((foot.reshape(-1,3),foot.mean(1)))
        dist=[sign*x-surfaces[sign].outward(z,y) for x,y,z in sample]
        assert max(dist)<-.001,(i,max(dist))
        distances.extend(dist)
    return {'frames':len(groups['Stock hull frames']),'foot_samples':len(distances),
            'minimum_seating_mm':-1000*float(max(distances))}


def side_band(parts,groups,hull):
    stripe=np.concatenate([v[f] for i in groups['White waterline'] for v,f in [mesh(parts[i])]])
    paint=[]
    floor=[]
    for level in 3.221018085138967+np.linspace(-.026,.026,7):
        host,band=[section(m,1,level,[0,2]) for m in (hull,stripe)]
        for x in np.linspace(-2.17,2.17,187):
            ha=front(host,x)
            top=front(band,x)
            a,b=band[:,0],band[:,1]
            hit=(a[:,0]<x)!=(b[:,0]<x)
            a,b=a[hit],b[hit]
            inner=(a[:,1]+(x-a[:,0])*(b[:,1]-a[:,1])/(b[:,0]-a[:,0])).min()
            paint.append(top-ha)
            floor.append(ha-inner)
    assert min(paint)>.001 and min(floor)>.001,(min(paint),min(floor))
    return {'samples':len(paint),'minimum_visible_mm':1000*float(min(paint)),
            'minimum_seat_mm':1000*float(min(floor))}


def run():
    base=HERE/'Input_955A_V6.na'
    olds=HERE.parent/'955A_v6'/'955A_V6.na'
    ship=Ship(baseline_with_groups(base,olds),excluded=set(),
              description='955A V7 | close fitting hull markings')
    hull=triangles_for(ship,'Main hull','Round hull')
    proofs,changes,planned,special=paint(ship,hull)
    target=HERE/'955A_V7.na'
    print('total candidate parts:',len(ship.ship.findall('part')),flush=True)
    ship.write(target,limit=3000)
    parts,groups=read(target)
    old,_=read(base)
    assert all(parts[i].attrib==p.attrib for i,p in old.items())
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    checked={i:unity_vertices(p) for i,p in parts.items() if p.get('id')=='701'}
    all_v=np.array(list(checked.values()))
    tri=all_v[:,F[:2]]
    face=np.cross(tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0])[:,:,2]
    fore=all_v[:,:4,2].mean(1)-all_v[:,4:,2].mean(1)
    assert (face>0).all() and (fore>0).all() and (check_hexes(all_v)>0).all()
    assert all(volume(v,F)>1e-10 for v in all_v)
    measured={}
    marked=[]
    for group in GROUPS:
        sums=defaultdict(list)
        for i in groups[group]:
            assert parts[i].get('ignorePhysics')=='true'
            if i in special:
                continue
            v=checked[i]
            skin,inside=proofs[i]
            hi,lo=bounds(v,skin,samples(v,skin,inside))
            assert min(hi)>.0025 and max(hi)<TOP_LIMIT+.0001 and max(lo)<-.0025,(group,i,fmt_bounds(hi,lo))
            sums['hi'].extend(hi)
            sums['lo'].extend(lo)
            if shade(parts[i])==MARK:
                marked.extend(hi)
        measured[group]={'parts':len(groups[group]),'projected_witnesses':len(sums['hi']),
                         'min_visible_mm':1000*float(min(sums['hi'])),
                         'max_visible_mm':1000*float(max(sums['hi'])),
                         'min_seat_mm':-1000*float(max(sums['lo']))}
    expected=defaultdict(list)
    for i,v in checked.items():
        target_v=planned[i] if i in planned else mesh(old[i])[0]
        for p,s in zip(target_v,v):
            expected[tuple(p.round(6))].append(s)
    shared=[np.array(c) for c in expected.values() if len(c)>1]
    err=max(np.linalg.norm(c[:,None]-c[None,:],axis=2).max() for c in shared)
    assert err<.001
    primary=[i for i,p in old.items() if shade(p)==MARK]
    assert len(primary)==8 and all(i in changes for i in primary)
    report={'candidate_sha256':digest(target),'baseline_sha256':digest(base),
            'parts_before':len(old),'parts':len(parts),'checked_701':len(checked),
            'shared_701_max_mm':1000*float(err),'mark_original_ids':primary,
            'marked_top_clearance_mm':[1000*float(min(marked)),1000*float(max(marked))],
            'changed_original_ids':sorted(changes),'measured':measured,
            'bow_front_transition':side_band(parts,groups,hull),
            'stock':verify_ring_foot(parts,groups,hull),'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),'utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='changed_original_ids'},indent=2))


if __name__=='__main__':
    run()
