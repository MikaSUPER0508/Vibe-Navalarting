from copy import deepcopy
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v6'))
from build_v6 import Ship, digest, triangles_for
from check_v2 import F, PRE, check_hexes, unity_vertices, volume
from geometry import read, mesh
from contact import DeckSurface


GROUP='Deck cover outlines'
MARK='00FF00'
TOP=F[[6,7]]
BOTTOM=F[[4,5]]
LIFT=.021
SEAT=.024
EPS=.00002


def baseline_with_groups(live,authored):
    original=ET.parse(live)
    past=ET.parse(authored)
    p,g=read(live)
    q,groups=read(authored)
    assert {i:r.get('id') for i,r in p.items()}=={i:r.get('id') for i,r in q.items()}
    assert all(k in groups and set(ids)==set(groups[k]) for k,ids in g.items())
    ship=original.find('./ship')
    ship.remove(ship.find('partGroups'))
    ship.append(deepcopy(past.find('./ship/partGroups')))
    dest=HERE/'Grouped_955A_V6.na'
    original.write(dest,encoding='utf-8',xml_declaration=True)
    return dest


def fitted_row(xz,skin):
    y=np.array([skin.height(p) for p in xz])
    return np.array([(x,d+h,z) for (x,z),h in zip(xz,y) for d in (LIFT,-SEAT)])


def evidence(block,skin,faces):
    points,deltas=[],[]
    for f in faces:
        w,hh=skin.samples(block[f])
        points.extend(w@block[f][:,[0,2]])
        deltas.extend(w@block[f,1]-hh)
    return np.asarray(points),np.asarray(deltas)


def score(block,skin):
    tp,hi=evidence(block,skin,TOP)
    bp,lo=evidence(block,skin,BOTTOM)
    penalty=max(.0027-hi.min(),hi.max()-.038,lo.max()+.0027)
    return float(penalty),np.r_[tp,bp]


def split_fit(a,b,skin,depth=0):
    block=np.r_[a,b]
    initial,witness=score(block,skin)
    if initial<=0:
        return [block]
    assert depth<4,(block.mean(0),initial)
    left,right=a[::2][:,[0,2]],b[::2][:,[0,2]]
    delta=right.mean(0)-left.mean(0)
    span=np.linalg.norm(delta)
    middle=(witness-left.mean(0))@delta/(span*span)
    options=np.unique(np.r_[.28,.5,.72,np.round(middle,4)])
    margin=max(.10,.033/span)
    options=options[(options>=margin)&(options<=1-margin)]
    assert len(options),(block.mean(0),initial)
    best=[]
    for t in options:
        r=fitted_row((1-t)*left+t*right,skin)
        left_cost,_=score(np.r_[a,r],skin)
        right_cost,_=score(np.r_[r,b],skin)
        best.append((max(left_cost,right_cost),abs(t-.5),r))
    _,_,middle=min(best,key=lambda x:x[:2])
    return split_fit(a,middle,skin,depth+1)+split_fit(middle,b,skin,depth+1)


def placement(part,block):
    if volume(block,F)<0:
        block=block[[1,0,3,2,5,4,7,6]]
    center=block.mean(0)
    pos=part.find('position')
    for axis,value in zip('xyz',center):
        pos.set(axis,f'{value:.8f}')
    data=part.find('vertexData')
    for k,vertex in zip(PRE,block-center):
        for axis,value in zip('xyz',vertex):
            data.set(k+axis,f'{value:.8f}')
    return block


def run():
    live=HERE/'Input_955A_V6.na'
    original=HERE.parent/'955A_v6'/'955A_V6.na'
    grouped=baseline_with_groups(live,original)
    ship=Ship(grouped,excluded=set(),description='955A V7 | deck marking fit')
    skin=DeckSurface(triangles_for(ship,'Main hull','Round hull'))
    part={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    selected=[i for i in ship.groups[GROUP] if part[i].find('color').get('hex')==MARK]
    assert selected and set(selected)=={i for i,p in part.items() if p.find('color').get('hex')==MARK}
    raw={i:mesh(part[i])[0] for i in ship.groups[GROUP]}
    fixed=np.concatenate([v for i,v in raw.items() if i not in selected])
    cache=[]
    pinned=[]

    def node(v):
        for corners,done in cache:
            if np.linalg.norm(v-corners,axis=1).max()<EPS:
                return done
            shuffled=v[[2,3,0,1]]
            if np.linalg.norm(shuffled-corners,axis=1).max()<EPS:
                return done[[2,3,0,1]]
        distance=np.linalg.norm(v[:,None]-fixed[None,:],axis=2)
        is_fixed=distance.min(1)<EPS
        out=fitted_row(v[::2][:,[0,2]],skin)
        out[is_fixed]=fixed[distance.argmin(1)][is_fixed]
        pinned.extend(out[is_fixed])
        cache.append((v,out))
        return out

    tracked={}
    authored={}
    before=[]
    for i in selected:
        v=raw[i]
        before.extend(evidence(v,skin,TOP)[1])
        blocks=split_fit(node(v[:4]),node(v[4:]),skin)
        ids=[i]
        for j,block in enumerate(blocks):
            if j:
                child=deepcopy(part[i])
                child.set('instanceId',str(ship.next))
                ids.append(ship.append(child,GROUP))
            else:
                child=part[i]
            authored[ids[-1]]=placement(child,block)
        tracked[i]=ids
    target=HERE/'955A_V7.na'
    ship.write(target,limit=3000)
    final,groups=read(target)
    original_parts,_=read(live)
    assert len(final)<=3000 and sorted(sum(groups.values(),[]))==sorted(final)
    assert all(ET.tostring(final[i])==ET.tostring(p) for i,p in original_parts.items() if i not in selected)
    checked={i:unity_vertices(p) for i,p in final.items() if p.get('id')=='701'}
    v=np.asarray(list(checked.values()))
    f=v[:,F[:2]]
    normals=np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0])[:,:,2]
    advance=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert (normals>0).all() and (advance>0).all() and (check_hexes(v)>0).all()
    assert all(volume(q,F)>1e-10 for q in v)
    tops, bottom=[],[]
    for i in authored:
        p=final[i]
        assert p.get('ignorePhysics')=='true' and p.find('color').get('hex')==MARK
        vv=checked[i]
        tops.extend(evidence(vv,skin,TOP)[1])
        bottom.extend(evidence(vv,skin,BOTTOM)[1])
    assert min(tops)>.0025 and max(tops)<.039 and max(bottom)<-.0025
    target_points=np.concatenate(list(authored.values()))
    actual=np.concatenate([checked[i] for i in authored])
    seams=[]
    for point in np.unique(target_points.round(7),axis=0):
        matched=actual[np.linalg.norm(target_points-point,axis=1)<1e-6]
        if len(matched)>1:
            seams.append(np.linalg.norm(matched[:,None]-matched[None,:],axis=2).max())
    errors=np.linalg.norm(np.asarray(pinned)[:,None]-actual[None,:],axis=2).min(1)
    assert max(seams+list(errors))<.001
    report={'candidate_sha256':digest(target),'baseline_sha256':digest(live),
            'parts_before':len(original_parts),'parts':len(final),'marked_original_ids':selected,
            'adjusted_ids_by_original':tracked,'unchanged_parts':len(original_parts)-len(selected),
            'checked_701':len(v),'marked_top_samples':len(tops),
            'before_max_buried_mm':float(-1000*min(before)),
            'after_surface_clearance_mm':[float(1000*min(tops)),float(1000*max(tops))],
            'after_minimum_bottom_seat_mm':float(-1000*max(bottom)),
            'marked_joins_max_mm':float(1000*max(seams+list(errors))),
            'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),'utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    run()
