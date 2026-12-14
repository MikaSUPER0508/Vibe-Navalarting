from pathlib import Path

import numpy as np

from coamings import unity_angles,unit
from core import world
from details import Surface
from traces import Strokes


GLYPHS=Path.home()/'Documents/Codex/2026-11-28/new-chat-2/work/los_angeles_glyphs.npz'
WHITE='DDDBD0'


def faces_samples(face):
    edges=(face+np.roll(face,1,axis=1))/2
    return np.concatenate((face.reshape(-1,3),face.mean(1),edges.reshape(-1,3)))


def glyph_position(glyph,skin,y,z,h,width):
    verts=np.unique(glyph.reshape(-1,3),axis=0)
    depth=verts[:,2].max()
    face=glyph[(abs(glyph[:,:,2]-depth)<.00002).all(1)]
    floor=glyph[(abs(glyph[:,:,2]-verts[:,2].min())<.00002).all(1)]
    assert len(face) and len(floor)
    cy=y+h/2
    yy,zz=np.meshgrid(np.linspace(-h*.45,h*.45,5),np.linspace(-width*.47,width*.47,5))
    trial=np.c_[yy.ravel(),zz.ravel(),np.ones(yy.size)]
    target=[skin.outward(z+b,cy+a) for a,b,_ in trial]
    dy,dz,_=np.linalg.lstsq(trial,target,rcond=None)[0]
    normal=unit(np.array([skin.sign,-dy,-dz]))
    up=unit(np.array([skin.sign*dy,1.,0.]))
    along=unit(np.cross(up,normal))
    basis=np.c_[along,up,normal]
    size=np.ptp(verts,axis=0)
    scale=np.array([width/(size[0]*abs(along[2])),h/(size[1]*up[1]),.65])
    for _ in range(3):
        top=faces_samples((face*scale)@basis.T)
        origin=np.array([skin.sign*skin.outward(z,cy),
                         y-top[:,1].min(),z-(top[:,2].min()+top[:,2].max())/2])
        top+=origin
        d=np.array([skin.sign*x-skin.outward(zz,yy) for x,yy,zz in top])
        origin[0]+=skin.sign*(.0014-d.min())
        bot=faces_samples((floor*scale)@basis.T+origin)
        base=np.array([skin.sign*x-skin.outward(zz,yy) for x,yy,zz in bot])
        if base.max()<=-.0011:
            return origin,unity_angles(basis),scale,float(np.ptp(d)+.0014),float(-base.max())
        scale[2]+=float((base.max()+.0016)*abs(normal[0])/size[2])
    raise ValueError((skin.sign,y,z))


def assemble(ship,parts,sail,rudder,keel):
    glyphs=np.load(GLYPHS)
    rows=[]
    for name,body,labels,mid,h in (
        ('Sail draft scales',sail,(16,17,18),31.70,.235),
        ('Stern rudder draft scales',rudder,(12,13,14,15,16),-73.82,.215),
    ):
        for sign in (-1,1):
            skin=Surface(body,0,sign)
            strokes=Strokes(ship,skin)
            for level in labels:
                label=str(level)
                y=keel+level
                digits=[]
                for k,(ch,offset) in enumerate(zip(label,(-.088,.067))):
                    kind=1157+int(ch)
                    glyph=glyphs[str(kind)]
                    width=.065 if ch=='1' else .162
                    pos,rot,scale,relief,seat=glyph_position(glyph,skin,y,mid+sign*offset,h,width)
                    assert relief<.011,(name,level,sign,k,relief)
                    ident=ship.stock(name,kind,pos,rot,scale,WHITE,physical=False)
                    p=ship.ship.findall('part')[-1]
                    p.find('color').set('gloss','45')
                    p.find('armor').set('value','92')
                    parts[ident]=p
                    digits.append((ident,relief,seat))
                tick=strokes.path(name,sorted([(y,mid+sign*.175),(y,mid+sign*.315)]),
                                  .024,WHITE,relief=.005,error=.012)
                byid={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
                for ident in tick:
                    p=byid[ident]
                    parts[ident]=p
                    p.find('color').set('gloss','45')
                    p.find('armor').set('value','92')
                rows.append({'group':name,'side':sign,'label':label,'y_world_m':y,
                             'digits':[i for i,_,_ in digits],'ticks':tick,
                             'front_radial_max_mm':1000*max(d for _,d,_ in digits),
                             'back_min_embedded_mm':1000*min(d for _,_,d in digits)})
    return rows
