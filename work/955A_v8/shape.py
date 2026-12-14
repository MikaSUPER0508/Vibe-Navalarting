from collections import defaultdict
from copy import deepcopy
import json
import xml.etree.ElementTree as ET

import numpy as np

from core import F, mesh, volume
from coamings import fit
from details import Surface
from geometry import read
from contact import ProjectedSurface,extrusion
from fit_skin import bounds,samples
from build_v7 import placement


def regroup(live, reference, output):
    p,g=read(live)
    authored,groups=read(reference)
    tree=ET.parse(live)
    ship=tree.find('./ship')
    existing=ship.find('partGroups')
    assert all(set(ids)<=set(groups[name]) for name,ids in g.items())
    ship.remove(existing)
    gg=ET.SubElement(ship,'partGroups')
    held=set()
    for i,(name,ids) in enumerate(groups.items()):
        keep=[j for j in ids if j in p]
        held.update(keep)
        ET.SubElement(gg,'group',name=name,primary=str(keep[0]),hotkey=str(i) if i<10 else '-1',
                      ids=','.join(map(str,keep)))
    other=set(p)-held
    for group,keys in [('Propulsion',[i for i in sorted(other) if p[i].get('id')=='49']),
                        ('Pump guide vanes',[i for i in sorted(other) if p[i].get('id')=='701'])]:
        if keys:
            ET.SubElement(gg,'group',name=group,primary=str(keys[0]),hotkey='-1',
                          ids=','.join(map(str,keys)))
            other.difference_update(keys)
    assert not other
    tree.write(output,encoding='utf-8',xml_declaration=True)


def redraw_shell(ship, parts):
    ids=[i for i in ship.groups['Main hull'] if parts[i].find('color').get('hex')=='FF0000']
    assert len(ids)==4
    rows={i:mesh(parts[i])[0] for i in ids}
    pairs=[]
    for i in sorted(ids)[:2]:
        k=min((j for j in ids if j>i and rows[j][:4,2].mean()>60),
              key=lambda j:np.linalg.norm(rows[j][4:]-rows[i][:4]))
        assert np.linalg.norm(rows[k][4:]-rows[i][:4],axis=1).max()<.00003
        pairs.append((i,k))
    assert len(set(k for i,k in pairs))==2
    middle=[]
    for i,k in pairs:
        aft=rows[i][4:]
        fore=rows[k][:4]
        old=(rows[k][4:]+rows[i][:4])/2
        offset=(old[:,2]-aft[:,2])/(fore[:,2]-aft[:,2])
        interp=aft+offset[:,None]*(fore-aft)
        middle.extend(zip(old,interp))
        placement(parts[i],np.r_[fore,aft])
        parts[i].find('color').set('hex','292D30')
        ship.ship.remove(parts[k])
        ship.groups['Main hull'].remove(k)
        del parts[k]
    touched=[]
    for i in ship.groups['Main hull']:
        if i in ids:
            continue
        verts=mesh(parts[i])[0]
        if not (59.57999<verts[:,2].max()<59.58002 or
                59.57999<verts[:,2].min()<59.58002):
            continue
        before=verts.copy()
        for src,dst in middle:
            match=np.linalg.norm(before-src,axis=1)<.00002
            verts[match]=dst
        if np.any(verts!=before):
            placement(parts[i],verts)
            touched.append(i)
    return ids,pairs,touched


def reseat(ship,src,hull,parts,stock):
    before=set(ship.groups['Stock hull frames'])
    result=fit(ship,src,hull,stock,components=(56,58))
    for item in result.values():
        n=item['instance']
        node=ship.ship.findall('part')[-1] if n==ship.next-1 else next(
            p for p in ship.ship.findall('part') if p.get('instanceId')==str(n))
        sign=np.sign(float(node.find('position').get('x')))
        i=next(i for i in before if np.sign(float(parts[i].find('position').get('x')))==sign
               and 58<float(parts[i].find('position').get('z'))<61)
        for tag in ('position','rotation','scale'):
            parts[i].find(tag).attrib.update(node.find(tag).attrib)
        ship.ship.remove(node)
        ship.groups['Stock hull frames'].remove(n)
        item['instance']=i
    return result


def normalize_vanes(ship,parts):
    for i in ship.groups['Pump guide vanes']:
        p=parts[i]
        v,_=mesh(p)
        if v[:4,2].mean()<v[4:,2].mean():
            # Rotate the native indexing by half a turn around its local Y axis.
            v=v[[5,4,7,6,1,0,3,2]]
        for axis in 'xyz':
            p.find('scale').set(axis,'1')
            p.find('rotation').set(axis,'0')
        placement(p,v)


PAINT=('Deck cover outlines','Bow cover outlines','Draft marks','Walkway borders',
       'Walkway diagonals','White waterline')


def compact(ship,parts,hull):
    merges=[]
    skins={}
    for group in PAINT:
        ids=ship.groups[group]
        lookup=defaultdict(list)
        verts={i:mesh(parts[i])[0] for i in ids}
        finished=set()
        ends=np.arange(8)
        for i,v in verts.items():
            for bit in (1,2,4):
                for end in (0,bit):
                    f=ends[ends&bit==end]
                    key=tuple(sorted(map(tuple,v[f].round(4))))
                    lookup[key].append((i,bit,end,f))
        for values in lookup.values():
            if len(values)!=2:
                continue
            (i,d,a,fa),(j,e,b,fb)=values
            if i==j or i not in verts or j not in verts or i in finished or j in finished:
                continue
            v,u=verts[i],verts[j]
            if min(np.ptp(v,axis=0).max(),np.ptp(u,axis=0).max())>.205:
                continue
            if parts[i].find('color').attrib!=parts[j].find('color').attrib or parts[i].attrib.get('ignorePhysics')!=parts[j].attrib.get('ignorePhysics'):
                continue
            dist=np.linalg.norm(v[fa,None]-u[None,fb],axis=2)
            matched=fb[dist.argmin(1)]
            if dist.min(1).max()>.00002 or len(set(matched))!=4:
                continue
            va,ub=v[fa^d],u[matched^e]
            direction=ub-va
            length=(direction**2).sum(1)
            mid=v[fa]
            ratio=((mid-va)*direction).sum(1)/np.maximum(length,1e-20)
            difference=np.linalg.norm(va+ratio[:,None]*direction-mid,axis=1).max()
            if difference>.0065 or (ratio<=0).any() or (ratio>=1).any():
                continue
            new=v.copy()
            new[fa]=ub
            if volume(new,F)<=0:
                continue
            cap=new[F[:2]]
            if (np.cross(cap[:,1]-cap[:,0],cap[:,2]-cap[:,0])[:,2]<=0).any():
                continue
            basis=extrusion(new)
            if basis is None:
                continue
            depth,sign,inside=basis
            key=(depth,sign)
            if key not in skins:
                body=hull[hull[:,:,2].max(1)>77] if depth==2 else hull
                skins[key]=ProjectedSurface(body,depth,sign)
            skin=skins[key]
            upper,lower=bounds(new,skin,samples(new,skin,inside))
            lift=max(0.,.0034-float(min(upper)))
            if lift>.0045 or max(upper)+lift>.046 or max(lower)>-.003:
                continue
            seats={}
            if lift:
                old_corners=new[~inside].copy()
                new[~inside,depth]+=sign*lift
                for k,coordinates in verts.items():
                    if k in (i,j):
                        continue
                    closeness=np.linalg.norm(coordinates[:,None]-old_corners[None,:],axis=2)
                    flags=closeness.min(1)<.00002
                    if not flags.any():
                        continue
                    adjusted=coordinates.copy()
                    adjusted[flags]=new[~inside][closeness.argmin(1)[flags]]
                    modes=extrusion(adjusted)
                    if modes is None or modes[:2]!=(depth,sign):
                        break
                    ou,il=bounds(adjusted,skin,samples(adjusted,skin,modes[-1]))
                    if min(ou)<.0025 or max(ou)>.046 or max(il)>-.0025:
                        break
                    seats[k]=adjusted
                else:
                    for k,adjusted in seats.items():
                        placement(parts[k],adjusted)
                        verts[k]=adjusted
                    finished.update(seats)
                    seats=None
                if seats is not None:
                    continue
            placement(parts[i],new)
            ship.ship.remove(parts[j])
            ids.remove(j)
            del parts[j]
            del verts[j]
            verts[i]=new
            finished.add(i)
            merges.append({'kept':i,'removed':j,'deviation_mm':1000*float(difference),
                           'shared_end_lift_mm':1000*lift})
    return merges
