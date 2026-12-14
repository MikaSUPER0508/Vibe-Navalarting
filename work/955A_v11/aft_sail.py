import json

import numpy as np

from measure_input import HERE,MANAGED,Surface,evaluate,mesh_read,world
from core import vector
from front import ring
from geometry import mesh
from contact import ProjectedSurface,extrusion
from fit_skin import bounds,samples
from build_v7 import placement
from gauges import GLYPHS,glyph_position
from trim import write_vector


def reform(part,source,main_hull):
    payload=part.find('advancedHullDesign/payload')
    cfg=json.loads(payload.text)
    shape=cfg['shape']
    center=vector(part,'position')
    scale=np.array([shape['axisScale'][a] for a in 'xyz'])
    skin=Surface(source,0,1)
    deck=Surface(main_hull)
    changed=[]
    for row in shape['rings']:
        positions=[p['modelPosition'] for p in row['points']]
        old=np.array([[p[a] for a in 'xyz'] for p in positions])*scale+center
        z=old[:,2].mean()
        if z>34.31:
            break
        poly=skin.cut(z)
        high=poly[:,:,0].max()
        low=min(high-.075,deck.outward(z,0)-.34)
        if z<26:
            anchors=np.array([low,8.14,8.26,8.51,9.07,9.43,9.66,9.89,10.17,
                              min(10.64,high-.162),high-.067,high])
        else:
            anchors=np.array([low,8.14,8.27,8.48,8.91,9.46,10.03,10.59,11.10,
                              high-.207,high-.063,high])
        assert np.all(np.diff(anchors)>.006),(z,anchors)
        w=np.array([skin.outward(z,h,default=.001) for h in np.minimum(anchors,high-1e-7)])
        w[-1]=.001
        profile=ring(w,anchors,np.full(12,z))
        blend=np.interp(z,[27.25,34.3],[1.,0.])
        if blend==0:
            continue
        planned=(profile*blend+old*(1-blend)-center)/scale
        for node,point in zip(positions,planned):
            node.update(zip('xyz',point.round(10).tolist()))
        changed.append(float(z))
    payload.text=json.dumps(cfg,separators=(',',':'))
    return changed


def evaluate_sail(model,part,label):
    path=HERE/f'{label}Sail.txt'
    evaluate(model,path,MANAGED)
    i,v,f,n=mesh_read(path)
    assert int(part.get('instanceId'))==i
    return world(part,v[f])


def refit_fittings(parts,groups,mesh_before,mesh_after):
    skins={(a,s):ProjectedSurface(b,a,s)
           for a,s in ((0,1),(0,-1),(1,1)) for b in [mesh_after]}
    prior={key:ProjectedSurface(mesh_before,*key) for key in skins}
    fitted={}
    for i in groups['Sail fittings']:
        part=parts[i]
        block=mesh(part)[0].copy()
        if block[:,2].min()>34.31:
            continue
        basis=extrusion(block)
        assert basis is not None,i
        axis,sign,inner=basis
        skin=skins[axis,sign]
        old=prior[axis,sign]
        original,_=bounds(block,old,samples(block,old,inner))
        for index,pos in enumerate(block):
            ground=skin.height(pos[skin.plane])
            block[index,axis]=sign*(ground+(-.011 if inner[index] else .0050))
        check=samples(block,skin,inner)
        front,back=bounds(block,skin,check)
        block[~inner,axis]+=sign*max(0,.0018-float(front.min()))
        block[inner,axis]-=sign*max(0,float(back.max())+.004)
        front,back=bounds(block,skin,check)
        assert max(front)<.037 and max(back)<=-.0039,(i,front.min(),front.max(),back.max())
        placement(part,block)
        part.set('ignorePhysics','true')
        fitted[i]=[float(original.max()),float(front.min()),float(front.max()),float(-back.max())]
    return fitted


def reseat_digits(parts,groups,sail):
    glyphs=np.load(GLYPHS)
    changed=[]
    skins={side:Surface(sail,0,side) for side in (-1,1)}
    for i in groups['Sail draft scales']:
        p=parts[i]
        if p.get('id')=='701':
            continue
        g=glyphs[p.get('id')]
        depth=g[:,:,2].max()
        original=world(p,g[(abs(g[:,:,2]-depth)<.00002).all(1)]).reshape(-1,3)
        low=original.min(0)
        high=original.max(0)
        side=int(np.sign(original[:,0].mean()))
        y=low[1]
        z=(low[2]+high[2])/2
        pos,rot,scale,relief,seat=glyph_position(g,skins[side],y,z,high[1]-y,high[2]-low[2])
        assert relief<.009
        for name,value in zip(('position','rotation','scale'),(pos,rot,scale)):
            write_vector(p,name,value)
        changed.append(i)
    for i in groups['Sail draft scales']:
        p=parts[i]
        if p.get('id')!='701':
            continue
        block=mesh(p)[0].copy()
        basis=extrusion(block)
        assert basis and basis[0]==0,(i,basis)
        axis,side,inner=basis
        skin=skins[side]
        for k,(_,y,z) in enumerate(block):
            block[k,0]=side*(skin.outward(z,y)+(-.006 if inner[k] else .003))
        placement(p,block)
        changed.append(i)
    return changed
