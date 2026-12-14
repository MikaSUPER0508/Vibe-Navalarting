from collections import Counter, defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from build_v6 import HERE, digest
from check_v2 import F, check_hexes, unity_vertices, volume
from coamings import COMPONENTS
from core import mesh, world
from details import Surface
from geometry import read
from white_line import front,section


def visible_wrap(stock,seated,skin,iid):
    which=seated[:,1]>.99
    lo,hi=stock[~which],stock[which]
    # Sample the visible wall and foot against the retained actual shell.
    def diff(rows):
        return [x*skin.sign-skin.outward(z,y) for x,y,z in rows]
    floor,rim=diff(lo),diff(hi)
    assert max(floor)<.002 and min(rim)>.005,(iid,min(rim),max(floor))
    return {'rim_radial_m':[float(min(rim)),float(max(rim))],
            'minimum_foot_seating_m':float(-max(floor))}


def stripe_visibility(parts,ids,skins,quantity):
    rows=[]
    weights=np.array([[.5,.25,.25],[.25,.5,.25],[.25,.25,.5],[1/3,1/3,1/3]])
    for i in ids:
        v,f=mesh(parts[i])
        if quantity=='white_waterline' and v[:,2].max()>84.20:
            continue
        sign=np.sign(v[:,0].mean())
        skin=skins[sign]
        def outward(points):
            d=[]
            for x,y,z in points:
                r=skin.outward(z,y)
                if r is None:
                    nearby=[skin.outward(z+e,y) for e in (-.00003,.00003)]
                    r=max(v for v in nearby if v is not None)
                d.append(sign*x-r)
            return np.asarray(d)
        side=f[np.all(outward(v)[f]>.003,axis=1)]
        assert len(side)>=2,i
        samples=np.concatenate([weights@v[face] for face in side])
        d=outward(samples)
        assert min(d)>0,(quantity,i,d)
        rows.extend(d)
    return {'sample_count':len(rows),'minimum_visible_radial_m':float(min(rows))}


def check():
    b=json.loads((HERE/'Build.json').read_text('utf-8'))
    candidate=HERE/'955A_V6.na'
    base=Path(b['baseline'])
    assert digest(candidate)==b['candidate_sha256'] and digest(base)==b['baseline_sha256']
    assert digest(Path(b['reference']))==b['reference_sha256']
    prev,old=read(base)
    parts,groups=read(candidate)
    assert len(parts)==len(ET.parse(candidate).findall('./ship/part'))<=3000
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    assert set(p.get('id') for p in parts.values())=={'0','701','717','1148','1669','834','838'}
    unchanged=set(prev)-set(b['removed'])
    assert all(ET.tostring(prev[i])==ET.tostring(parts[i]) for i in unchanged)
    assert all(i not in parts for i in b['frame_replaced'])
    assert groups['Sail']==old['Sail']
    assert {str(k) for k in COMPONENTS}==set(b['stock_frames'])
    assert set(groups['Stock hull frames'])=={r['instance'] for r in b['stock_frames'].values()}
    h=[]
    for i in groups['Main hull']+groups['Round hull']:
        v,f=mesh(parts[i])
        h.append(v[f])
    hull=np.concatenate(h)
    surfaces={s:Surface(hull,0,s) for s in (-1,1)}
    stock=np.load(HERE/'Coamings.npz')
    frames={}
    for k,rec in b['stock_frames'].items():
        i=rec['instance']
        part=parts[i]
        assert int(part.get('id'))==rec['part'] and part.get('ignorePhysics')=='true'
        raw=stock[f'{rec["part"]}_v']
        v=world(part,raw)
        frames[k]=visible_wrap(v,raw,surfaces[np.sign(v[:,0].mean())],i)
    all_borders=[]
    all_diagonals=[]
    for run in b['grille_runs']:
        diag=run['diagonal_ids']
        ends=run['end_ids']
        rails=run['rail_ids']
        assert len(diag)==len(run['diagonal_uv_centers']) and len(ends)==2
        assert len(rails)==2
        assert all(i in parts for i in diag)
        all_borders+=sum(rails,[])+ends
        all_diagonals+=diag
    assert len(b['grille_runs'])==10
    assert sorted(all_borders)==sorted(groups['Walkway borders'])
    assert sorted(all_diagonals)==sorted(groups['Walkway diagonals'])
    paint=all_borders+all_diagonals+groups['White waterline']
    assert all(parts[i].get('ignorePhysics')=='true' for i in paint)
    verts={i:unity_vertices(p) for i,p in parts.items() if p.get('id')=='701'}
    v=np.array(list(verts.values()))
    f=v[:,F[:2]]
    march=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    normal=np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0])[:,:,2]
    jac=check_hexes(v)
    errors=[(i,float(d),float(n.min()),float(j)) for i,d,n,j in zip(verts,march,normal,jac)
            if d<=0 or n.min()<=0 or j<=0]
    assert not errors,errors
    assert all(volume(block,F)>1e-10 for block in v)
    plan=np.load(HERE/'Planned701.npz')
    expected=dict(zip(plan['ids'],plan['vertices']))
    nodes=defaultdict(list)
    for i,actual in verts.items():
        target=expected[i] if i in expected else mesh(prev[i])[0]
        assert np.linalg.norm(target-actual,axis=1).max()<.001
        for p,s in zip(target,actual):
            nodes[tuple(p.round(6))].append(s)
    shared=[np.asarray(c) for c in nodes.values() if len(c)>1]
    delta=max(np.linalg.norm(c[:,None]-c[None,:],axis=2).max() for c in shared)
    assert delta<.001
    measurements={k:stripe_visibility(parts,ids,surfaces,k)
                  for k,ids in [('rails',all_borders),('diagonals',all_diagonals),
                                ('white_waterline',groups['White waterline'])]}
    stripe=np.concatenate([v[f] for i in groups['White waterline'] for v,f in [mesh(parts[i])]])
    bow_clearance=[]
    for level in b['white_line']['height_m']+np.linspace(-.026,.026,7):
        host,paint=[section(m,1,level,[0,2]) for m in (hull,stripe)]
        bow_clearance.extend(front(paint,x)-front(host,x) for x in np.linspace(-2.17,2.17,187))
    assert min(bow_clearance)>.001,min(bow_clearance)
    measurements['bow_waterline']={'sample_count':len(bow_clearance),
                                  'minimum_visible_forward_m':float(min(bow_clearance))}
    lengths=np.concatenate([r['rail_span_lengths_m'] for r in b['grille_runs']])
    report={'candidate_sha256':digest(candidate),'baseline_sha256':digest(base),
            'reference_sha256':b['reference_sha256'],'parts':len(parts),'retained_parts':len(unchanged),
            'part_types':dict(Counter(p.get('id') for p in parts.values())),
            'closed_stock_frames':frames,'checked_701':len(v),'shared_701_max_mm':float(delta*1000),
            'grille_runs':len(b['grille_runs']),'diagonal_strokes':len(all_diagonals),
            'walkway_borders':len(all_borders),'stock_replaced_parts':len(b['frame_replaced']),
            'visibility_measurements':measurements,'longest_rail_span_m':float(lengths.max()),
            'longest_white_line_span_m':max(b['white_line']['span_lengths_m']),
            'white_waterline_parts':len(groups['White waterline']),'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),'utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    check()
