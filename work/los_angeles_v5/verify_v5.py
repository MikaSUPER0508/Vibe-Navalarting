from collections import Counter
import json
from pathlib import Path

import numpy as np

from build_v5 import *
from build_v4 import jacobians
from build_v2 import volume
from verify_v2 import shared_interfaces


def map_parts(s):
    return {int(p.get('instanceId')):p for p in s.findall('part')}


def scene(parts, ids):
    return np.array([decode(parts[i]) for i in ids])[:,F].reshape(-1,3,3)


def canonical(p):
    return tuple((c.tag,dict(c.attrib),c.text.strip() if c.text else '') for c in p.iter())


def edge_dist(q,lines):
    a,b=lines[:,0],lines[:,1]
    d=b-a
    nz=np.linalg.norm(d,axis=1)>1e-9
    a,d=a[nz],d[nz]
    off=q[:,None]-a
    u=np.clip(np.einsum('rsi,si->rs',off,d)/np.einsum('ij,ij->i',d,d),0,1)
    return np.linalg.norm(off-u[:,:,None]*d,axis=2).min(1)


def bow_checks():
    m=json.loads((D/'build.json').read_text())
    before,after=[ET.parse(p).find('ship') for p in (BASE,MODEL)]
    o,n=map_parts(before),map_parts(after)
    assert o.keys()-n.keys()==set(m['removed'])
    assert n.keys()-o.keys()==set(m['created'])
    assert all(canonical(o[i])==canonical(n[i]) for i in o.keys()&n.keys())
    vertices=np.array([decode(p) for p in n.values()]); names=list(n)
    forward=vertices[:,:4,2].mean(1)-vertices[:,4:,2].mean(1)
    tf=vertices[:,F]; ns=np.cross(tf[:,:,1]-tf[:,:,0],tf[:,:,2]-tf[:,:,0])
    assert (forward>0).all() and (ns[:,:2,2].sum(1)>0).all()
    assert min(volume(v,F) for v in vertices)>1e-10 and np.linalg.norm(ns,axis=2).min()>1e-11
    j=jacobians(vertices).min(1)
    assert not any(j<=0.),[(k,float(a)) for k,a in zip(names,j) if a<=0.][:10]
    fil=np.load(D/'geometry.npz')
    v=np.array([decode(n[i]) for i in m['created']]); joints=shared_interfaces(fil['vertices'],v)
    assert joints['max_snap_m']<=.001
    assert not any(c[2]>.001 for c in joints['unequal_diagonal_faces'])
    src=Source(SOURCE)
    old_hull=[i for name in HULL for i in as_ids(groups(before)[name])]
    new_hull=[i for name in HULL for i in as_ids(groups(after)[name])]
    old_mesh,new_mesh=[scene(p,ids) for p,ids in [(o,old_hull),(n,new_hull)]]
    shared=fil['shared']; samples=np.concatenate([np.linspace(a,b,13) for a,b in zip(shared,shared[1:])])
    q=np.c_[samples,np.full(len(samples),START)]; q=np.r_[q,q*[-1,1,1]]
    def plane_edges(scene):
        out=np.concatenate([scene[:,[a,b]] for a,b in ((0,1),(1,2),(2,0))]); return out[(abs(out[:,:,2]-START)<1.e-5).all(axis=1)]
    joint=max(float(edge_dist(q,plane_edges(t)).max()) for t in (old_mesh, new_mesh))
    assert joint<=.001,joint
    stats={}
    for label,test in [('V4',old_mesh),('V5',new_mesh)]:
        errors=[]; missing=0
        for z in np.r_[np.linspace(FAIRED,53.8,170),np.linspace(53.81,54.025,55)]:
            ref,actual=[section(t,2,float(z),(1,0)) for t in (src.hull,test)]
            for y in [-.15,-.08,0.,.035,.10,.17]:
                rr=crossing(ref,0,y); ss=crossing(actual,0,y)
                if not len(rr):continue
                if not len(ss):missing+=1;continue
                errors.extend(np.abs(np.subtract([rr.min(),rr.max()],[ss.min(),ss.max()])))
        stats[label]={'samples':len(errors),'missing':missing,'p95_mm':float(np.quantile(errors,.95)*1000),
                      'max_mm':float(max(errors)*1000)}
    assert stats['V5']['p95_mm']<stats['V4']['p95_mm'] and stats['V5']['missing']==0,stats
    line={}
    for label,parts,section_ids in [('V4',o,old_hull),('V5',n,new_hull)]:
        red_edge=[i for i in section_ids if parts[i].find('color').get('hex')==REDS[2]]
        t=scene(parts,red_edge)
        values=[]
        for z in np.linspace(FAIRED+.01,54.0184,430):
            values.append(float(section(t,2,float(z),(1,0))[:,:,0].max()))
        line[label]={'minimum_y_m':min(values),'maximum_y_m':max(values),
                     'variation_mm':1000*(max(values)-min(values))}
    assert line['V5']['variation_mm']<=1
    newparts=[decode(n[i]) for i in m['created']]
    y0_tip=max(float(t[:,0].max()) for t in [section(src.hull,1,0.,(2,0))])
    y0_fit=float(section(new_mesh,1,0.,(2,0))[:,:,0].max())
    assert abs(y0_tip-y0_fit)<.001
    stats['termination']={'expected_waterline_tip_Z_m':y0_tip,'V5_waterline_tip_Z_m':y0_fit,
                          'difference_mm':abs(y0_tip-y0_fit)*1000}
    assert abs(np.array(newparts)[:,:,2].max()-src.zmax)<.001
    verification=dict(sha256=digest(MODEL),base_sha256=digest(BASE),source_obj_sha256=src.obj_hash,
                      total_parts=len(n),unchanged_parts=len(n.keys()&o.keys()),checked_forward_701=len(vertices),
                      min_abcd_forward_m=float(forward.min()), snaps_mm=1000*joints['max_snap_m'],joint_mm=joint*1000,
                      width_fit=stats,color_boundary=line,live_game_verified=False)
    assert verification['sha256']==m['sha256']
    (OUT/'Los_Angeles_I_V5_Verification.json').write_text(json.dumps(verification,indent=2),encoding='utf8')
    print(json.dumps(verification,indent=2),flush=True)


if __name__=='__main__':bow_checks()
