from collections import Counter, defaultdict
import copy
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

from survey_rebuild import HERE, ROOT, USER, INPUT, sha, resolved, source_arrays, ng
from sections import cut, crossings
from rebuild import Build, HULL, WATER, FLOOR, DECK, RIM, ANCHOR, ordered_cube, level_color, unit
from build_v7 import (Model as OldModel, UPPER, panel_vertices, quality, cap_poly, circular_points, source_deck_with_hole)
from build_v6 import pipe
from mesh_patch import source

OUTPUT=ROOT/'outputs/Schlieffen_V8_Rebuild'
FINAL=OUTPUT/'施里芬_船体阶段1_V8_艏艉重制.na'
SHELL='6F7275';STEEL='626B70';BLUE='0E2744';WOOD='AA9575'
ANCHOR_BODY='锚体（锚冠与锚爪）';SHANK='锚干'
LIMIT=3000


class Ship:
    def __init__(self):
        self.by_id,self.original_groups,self.meshes=resolved(INPUT)
        self.root=ET.parse(INPUT).getroot()
        self.instance=max(map(int,self.by_id))+1
        self.new=defaultdict(list);self.deleted=set();self.replaced={};self.details={}
        self.borders={};self.exposed=defaultdict(list);self.surface=self.exposed

    modify=OldModel.modify
    add_stock=Build.add_stock

    def add(self,stage,group,v,color=SHELL,*,wooden=False):
        v=np.round(v,5)
        if not quality(v):
            raise ValueError((stage,group,'invalid solid cell',v.tolist()))
        e=ng.make_vertex_hull(self.instance,v,color,armor=0)
        if wooden:
            e.find('color').set('deckType','Wooden')
        self.new[stage].append((group,e));self.instance+=1
        return e

    def stock_round(self,stage,group,a,b,r0,r1,color):
        e=ng.make_round_hull(self.instance,a,r0,b,r1,color,armor=0)
        self.new[stage].append((group,e));self.instance+=1
        return e.get('instanceId')

    def plate(self,stage,group,face,depth,color=SHELL,wooden=False):
        v=panel_vertices(np.asarray(face),np.asarray(depth));
        if v is None:
            raise ValueError((stage,group,'cannot close plate',np.asarray(face).round(5).tolist()))
        p=self.add(stage,group,v,color,wooden=wooden)
        self.exposed[stage].append((group,p.get('instanceId'),np.asarray(face).tolist()))
        return p.get('instanceId')

    def crop_end(self,z,direction):
        central=[]
        for group in (HULL,WATER,FLOOR,DECK,RIM):
            for i in self.original_groups.get(group,[]):
                v,f=self.meshes[i];s=(v[:,2]-z)*direction
                if s.max()<.00018:
                    if group in (HULL,WATER) and s.max()>-.00018:
                        central.append((i,v[np.abs(s)<.00018]))
                    continue
                if s.min()>=-.032:
                    self.deleted.add(i);continue
                if self.by_id[i].get('id')!='701':
                    raise ValueError(('unexpected end splice',i))
                a,b=v[:4],v[4:]
                weights=(z-b[:,2])/(a[:,2]-b[:,2])
                if np.any(weights<-.0002) or np.any(weights>1.0002):
                    raise ValueError(('end seam crosses a sloped terminal cell',i,s.tolist()))
                q=b+weights[:,None]*(a-b);q[:,2]=z
                n=np.r_[q,b] if direction>0 else np.r_[a,q]
                self.modify(i,n)
                if group in (HULL,WATER):
                    central.append((i,q))
        pts=np.concatenate([a for _,a in central]);rows=[]
        for y in np.unique(pts[:,1].round(4)):
            v=pts[abs(pts[:,1]-y)<.00014]
            if len(v)<2:
                continue
            x=v[:,0];rows.append([v[:,1].mean(),x.min(),x.max()])
        # Older adjacent courses can have independently rounded shelf widths.
        # Use their outer seam station on both sides of the joint.
        rim=np.array(rows)
        for i,edge in central:
            original=self.replaced.get(i,self.by_id[i]);v,_=ng.mesh(original)
            mask=abs(v[:,2]-z)<.00018
            change=v.copy()
            for j in np.where(mask)[0]:
                yy,xmin,xmax=rim[np.argmin(abs(rim[:,0]-v[j,1]))]
                if abs(v[j,1]-yy)<.00015:
                    change[j,0]=xmax if v[j,0]>0 else xmin
            if np.linalg.norm(change-v,axis=1).max()>.00018:
                self.modify(i,change)
        self.borders[str(direction)]={'z':z,'rows':rows,'retained':[i for i,_ in central]}
        return np.asarray(rows)

    def wood_boundary(self,z,sign):
        levels=[]
        for group in (FLOOR,DECK,RIM):
            for i in self.original_groups[group]:
                if i in self.deleted:
                    continue
                v,_=ng.mesh(self.replaced.get(i,self.by_id[i]))
                q=v[abs(v[:,2]-z)<.00017]
                if len(q):
                    levels.extend(q[:,1])
        return max(levels)

    def export(self):
        OUTPUT.mkdir(parents=True,exist_ok=True)
        ship=self.root.find('ship');container=ship.find('partGroups');ids=defaultdict(list)
        for p in ship.findall('part'):
            i=p.get('instanceId')
            if i in self.deleted:
                ship.remove(p)
            elif i in self.replaced:
                k=list(ship).index(p);ship.remove(p);ship.insert(k,self.replaced[i])
        for batch in self.new.values():
            for group,e in batch:
                ship.insert(list(ship).index(container),e);ids[group].append(e.get('instanceId'))
        names=set();used=set()
        for group in container:
            key=group.get('name');names.add(key);used.add(group.get('hotkey'))
            members=[i for i in group.get('ids','').split(',') if i and i not in self.deleted]
            members.extend(ids[key]);group.set('ids',','.join(members))
            if group.get('primary') not in members and members:
                group.set('primary',members[0])
        for key,items in ids.items():
            if key not in names:
                # Hotkeys are 0–9. Additional groups remain accessible in the
                # editor through the existing group list.
                free=next((str(n) for n in range(10) if str(n) not in used),None)
                attrs=dict(name=key,primary=items[0],ids=','.join(items))
                if free is not None:
                    used.add(free);attrs['hotkey']=free
                else:
                    attrs['hotkey']='-1'
                ET.SubElement(container,'group',attrs)
        count=len(ship.findall('part'));assert count<=LIMIT
        ship.set('description','施里芬 V8 · 艏艉与上层建筑重制')
        ET.indent(self.root,space='  ');ET.ElementTree(self.root).write(FINAL,encoding='utf-8',xml_declaration=True)
        return count

    def merge_straight_cells(self):
        merged=[]
        for stage in ('Bow','Stern'):
            pieces={e.get('instanceId'):(g,e,*ng.mesh(e)) for g,e in self.new[stage]
                    if g in (HULL,WATER) and e.get('id')=='701' and ng.mesh(e)[0][:,1].max()<1.04007}
            while True:
                fronts=defaultdict(list)
                for i,(g,e,v,f) in pieces.items():
                    key=g,e.find('color').get('hex'),tuple(v[:4].round(5).ravel())
                    fronts[key].append(i)
                changes=[];used=set()
                for i,(g,e,a,f) in pieces.items():
                    if i in used:
                        continue
                    color=e.find('color').get('hex');key=(g,color,tuple(a[4:].round(5).ravel()))
                    for j in fronts.get(key,[]):
                        if i==j or j in used:
                            continue
                        _,_,b,_=pieces[j]
                        match=np.linalg.norm(a[4:]-b[:4],axis=1).max()
                        v=np.r_[a[:4],b[4:]];delta=v[:4]-v[4:]
                        t=((a[4:]-v[4:])*delta).sum(1)/np.maximum(1.e-14,(delta*delta).sum(1))
                        remaining=np.linalg.norm(a[4:]-v[4:]-t[:,None]*delta,axis=1).max()
                        volume=ng.volume(a,ng.F)+ng.volume(b,ng.F)
                        if (remaining>.00044 or match>1.e-5 or abs(ng.volume(v,ng.F)-volume)>max(.0003,volume*.0015)
                                or not quality(v.round(5))):
                            continue
                        replacement=ng.make_vertex_hull(i,v.round(5),color,armor=0)
                        changes.append((i,j,(g,replacement,*ng.mesh(replacement)),remaining));used.update((i,j));break
                if not changes:
                    break
                for i,j,value,deviation in changes:
                    pieces[i]=value;pieces.pop(j);merged.append([stage,i,j,float(deviation)])
            former={e.get('instanceId') for g,e in self.new[stage] if g in (HULL,WATER) and e.get('id')=='701' and ng.mesh(e)[0][:,1].max()<1.04007}
            self.new[stage]=[(g,e) if e.get('instanceId') not in pieces else pieces[e.get('instanceId')][:2]
                             for g,e in self.new[stage] if e.get('instanceId') in pieces or e.get('instanceId') not in former]
        self.details['merged_cells']=merged


def houserow(q):
    lo,up=q
    return np.asarray([lo[0],lo[1],up[0],up[1]])


class End:
    def __init__(self,model,hull,deck,join,sign):
        self.model=model;self.hull=hull;self.deck=deck;self.join=join;self.sign=sign
        self.tag='Bow' if sign>0 else 'Stern'
        self.base=model.crop_end(join,sign)
        self.top=model.wood_boundary(join,sign)
        actual=self.base[-1,0]
        y=self.base[:,0]
        extra=[4.28,6.63] if sign>0 else [2.02,3.38]
        yy=np.unique(np.round(np.r_[y,extra],5))
        self.levels=yy[(yy>=y.min()-1.e-5)&(yy<=actual+.00001)]
        self.last=143.64 if sign>0 else -136.734
        self.rows=np.stack([self.ring(v,j==len(self.levels)-1) for j,v in enumerate(self.levels)])
        self.deck_nodes=self.rows[-1,:,1].copy()
        self.anchor_patches=[]

    def top_level(self,z):
        ref=([self.join,127.,131.5,136.,139.5,142.,self.last],[self.top,8.39,8.60,8.80,9.025,9.145,9.193]) if self.sign>0 else (
            [self.last,-135.5,-133.,-129.,-124.,self.join],[5.667,5.655,5.54,5.505,5.51,self.top])
        return float(np.interp(z,*ref))-.11

    def slice(self,y):
        q=cut(self.hull,1,y+3.e-6)
        return q[(q[:,:,2]*self.sign).max(1)>self.join*self.sign-.030]

    def width(self,z,y,edge=False):
        hits=crossings(cut(self.hull,2,z),1,[y],0)[0]
        if len(hits):
            return float(np.max(np.abs(hits)))
        verts=cut(self.hull,2,z).reshape(-1,3)
        if edge and len(verts):
            band=verts[abs(verts[:,1]-y)<.28]
            if len(band):
                return float(np.abs(band[:,0]).max())
        return .055

    def ring(self,y,top):
        q=self.slice(y);at=np.ravel(q[:,:,2])*self.sign
        dz=max(.18,float(at.max(initial=self.join*self.sign+.18)-self.join*self.sign))
        end_abs=self.last*self.sign if top else self.join*self.sign+dz
        terminal=.088 if top else .046
        if self.sign<0 and not top:
            # Carry the counter-stern shoulder in smoothly above and below
            # the anchor cap instead of jumping from a wide cap to the axis.
            t=min(1.,max(0.,(y-1.08)/.94),max(0.,(4.86-y)/1.48))
            terminal=.046+.514*t*t*(3.-2.*t)
        if len(q) and not top:
            out=crossings(q,0,[terminal],2)[0]*self.sign
            if len(out):
                end_abs=min(end_abs,float(out.max()))
        base=self.join*self.sign;distance=max(.18,end_abs-base)
        if self.sign>0:
            early=np.array([0.,5.2,10.9,15.5,19.85]); fractions=[.24,.47,.66,.80,.904,1.]
        else:
            early=np.array([0.,3.6,7.6,11.45,15.7]);fractions=[.23,.44,.63,.78,.885,1.]
        compressed=min(1.,distance*.77/early[-1])
        early*=compressed
        zz=(base+np.r_[early,early[-1]+(distance-early[-1])*np.array(fractions)])*self.sign
        if top:
            zz[-1]=self.last
        join_half=float(np.interp(y,self.base[:,0],self.base[:,2]))
        source_at=self.width(self.join,y,edge=top)
        blend=join_half-source_at
        row=[]
        for j,z in enumerate(zz):
            yy=self.top_level(z) if top else y
            if j==0:
                half=join_half;yy=y
            elif j==len(zz)-1:
                half=terminal
            else:
                half=self.width(z,yy,edge=top)+blend*max(0.,1.-abs(z-self.join)/3.40)
                half=max(.056,half)
            row.append([[-half,yy,z],[half,yy,z]])
        return np.round(row,5)

    def body(self):
        model=self.model;rows=self.rows;ys=self.levels
        for k in range(len(rows)-1):
            bottom,top=rows[k:k+2]
            group,color=level_color(ys[k],ys[k+1]);bare=ys[k]>=1.0399
            for j in range(len(bottom)-1):
                if not bare:
                    p,q=houserow((bottom[j],top[j])),houserow((bottom[j+1],top[j+1]))
                    if self.sign>0:q,p=p,q
                    model.add(self.tag,group,np.r_[p,q],color)
                    continue
                if self.sign>0 and 4.28-.0001<=ys[k]<6.63-.0001 and j==3:
                    continue
                for s,index in ((-1,0),(1,1)):
                    face=[bottom[j,index],bottom[j+1,index],top[j+1,index],top[j,index]]
                    model.plate(self.tag,group,face,[-s*.185,0.,0.],color)
            if bare and not (self.sign<0 and 2.02-.0001<=ys[k]<3.38-.0001):
                f=np.array([bottom[-1,0],bottom[-1,1],top[-1,1],top[-1,0]])
                model.plate(self.tag,HULL,f,[0.,0.,-self.sign*.14],SHELL)
        if self.sign>0:
            low=int(np.argmin(abs(ys-4.28)));high=int(np.argmin(abs(ys-6.63)))
            for side,index in ((1,1),(-1,0)):
                a,b=rows[low:high+1,3,index],rows[low:high+1,4,index]
                self.anchor_patches.append((side,np.r_[a,b[::-1]]))
        else:
            low=int(np.argmin(abs(ys-2.02)));high=int(np.argmin(abs(ys-3.38)))
            self.anchor_patches.append((0,np.r_[rows[low:high+1,-1,1],rows[low:high+1,-1,0][::-1]]))

    def deck_surface(self):
        # One thick panel serves as deck structure and visible surface.
        # The rounded aft wood edge is capped by a steel strip across the stern.
        model=self.model;bow=self.sign>0
        source_z=self.deck_nodes[:,2];height=lambda z:float(np.interp(z,source_z[::self.sign],self.deck_nodes[::self.sign,1]))+.11
        bow_planes=[(0.,128.9,0.),(0.,134.0,0.)] if bow else [(0.,-133.83,0.),(0.,-136.35,0.)]
        nodes=np.unique(np.round(np.r_[source_z,[x[1] for x in bow_planes]],5))[::self.sign]
        width=lambda z:float(np.interp(z,source_z[::self.sign],self.deck_nodes[::self.sign,0]))
        inner=lambda z:width(z)-min(.4,width(z)*.56)
        wood=lambda z:not bow or z<128.9-1.e-5
        if bow:
            deck_centers=[np.array([2.597,height(131.88),131.88]),np.array([-2.597,height(131.88),131.88])]
        else:
            deck_centers=[np.array([0.,height(-135.55),-135.55])]
        openings=[]
        for center in deck_centers:
            ring=circular_points(center,np.array([0.,1.,0.]),.375 if bow else .326,12)
            ring[:,1]=[height(p[2]) for p in ring]
            openings.append(ring)
        ends=sorted(x[1] for x in bow_planes)
        for za,zb in zip(nodes,nodes[1:]):
            for s in (-1.,1.):
                f=np.array([[s*inner(za),height(za),za],[s*inner(zb),height(zb),zb],
                            [s*width(zb),height(zb),zb],[s*width(za),height(za),za]])
                model.plate(self.tag,RIM,f,[0.,-.11,0.],SHELL)
            if ends[0]-1.e-5<=min(za,zb)<max(za,zb)<=ends[1]+1.e-5:
                continue
            f=np.array([[-inner(za),height(za),za],[-inner(zb),height(zb),zb],
                        [inner(zb),height(zb),zb],[inner(za),height(za),za]])
            use_wood=wood((za+zb)*.5);
            model.plate(self.tag,FLOOR,f,[0.,-.11,0.],WOOD if use_wood else STEEL,wooden=use_wood)
        region=np.sort(nodes[(nodes>=ends[0]-1.e-5)&(nodes<=ends[1]+1.e-5)])
        outline=np.array([[inner(z),height(z),z] for z in region]);
        if bow:
            for s,opening in zip((1.,-1.),openings):
                outer=np.r_[[[0.,height(ends[0]),ends[0]],[0.,height(ends[1]),ends[1]]],outline[::-1]*[s,1.,1.]]
                source_deck_with_hole(model,self.tag,outer,opening,height,FLOOR,STEEL)
        else:
            outer=np.r_[outline,outline[::-1]*[-1.,1.,1.]]
            source_deck_with_hole(model,self.tag,outer,openings[0],height,FLOOR,WOOD,wooden=True)
        return openings


def basis(axis):
    ref=np.array([1.,0.,0.]);u=unit(ref-axis*(ref@axis));return np.stack([u,np.cross(u,axis)],axis=1)


def param_ring(points,origin,frame):
    q=(np.asarray(points)-origin)@frame
    order=np.argsort(np.arctan2(q[:,1],q[:,0]));return np.asarray(points)[order],q[order]


def nearest_ray(local,theta):
    d=np.array([math.cos(theta),math.sin(theta)]);v=np.array([-d[1],d[0]])
    f=local[:,:2]@v;cross=[]
    for j,k in enumerate(np.roll(np.arange(len(f)),-1)):
        if abs(f[j])<1.e-7 and local[j,:2]@d>0:
            cross.append(local[j]);
        if f[j]*f[k]<-1.e-14:
            g=f[j]/(f[j]-f[k]);p=local[j]+g*(local[k]-local[j]);
            if p[:2]@d>0:
                cross.append(p)
    if not cross:
        raise ValueError('Ring center outside the plate footprint')
    return max(cross,key=lambda p:p[:2]@d)


def attach_annulus(model,stage,outer,center,axis,radius,depth,color,limit=48):
    axes=basis(axis);frame=np.column_stack([axes,axis]);outer,uv=param_ring(outer,center,axes)
    a=np.mod(np.arctan2(uv[:,1],uv[:,0]),2*np.pi);order=np.argsort(a);a=a[order]
    world=outer[order];data=(world-center)@frame
    # Keep the exact outer control vertices and place any subdivisions along
    # those existing shared edges. The bore edge is one coherent circle.
    marks=[]
    for j,ang in enumerate(a):
        end=a[j+1] if j+1<len(a) else a[0]+2*np.pi
        n=max(1,math.ceil((end-ang)/math.radians(limit)))
        marks.extend(np.linspace(ang,end,n,endpoint=False))
    const=np.array(marks);r=np.stack([np.cos(const),np.sin(const)],axis=1)
    outer2=np.stack([nearest_ray(data,t) for t in const])@frame.T+center
    ring=center+radius*r@axes.T
    addition=[]
    for j,k in enumerate(np.roll(np.arange(len(ring)),-1)):
        if np.linalg.norm(outer2[j]-outer2[k])<.008:
            continue
        face=np.array([outer2[j],outer2[k],ring[k],ring[j]])
        v=panel_vertices(face,depth)
        if v is None:
            for tri in (face[[0,1,2]],face[[0,2,3]]):
                solid=panel_vertices(tri,depth)
                if solid is None:
                    raise ValueError((stage,'recess edge too narrow',tri.round(5).tolist()))
                addition.append(model.add(stage,ANCHOR,solid,color).get('instanceId'))
        else:
            addition.append(model.add(stage,ANCHOR,v,color).get('instanceId'))
    return dict(outer=outer2.tolist(),inner=ring.tolist(),parts=addition)


def hollow_turn(model,stage,front,out_axis,outer_radius,back,in_axis,inner_radius):
    # Compact eight-sided lining under the round stock lip. These thick
    # sectors connect the two rings without duplicating their visible skins.
    n=8;factor=1./math.cos(math.pi/n)
    a=circular_points(front,out_axis,outer_radius*factor,n)
    b=circular_points(back,in_axis,inner_radius*factor,n)
    f=(a-front)/np.linalg.norm(a-front,axis=1)[:,None];g=(b-back)/np.linalg.norm(b-back,axis=1)[:,None]
    inds=np.arange(n);options=[np.roll(v,i) for v in (inds,inds[::-1]) for i in range(n)]
    order=max(options,key=lambda k:float((f*g[k]).sum()));b=b[order];g=g[order]
    ids=[]
    for j,k in enumerate(np.roll(inds,-1)):
        q=[a[j],a[k],b[k],b[j]];off=unit(f[j]+f[k]+g[j]+g[k])*.083
        v=panel_vertices(q,off)
        if v is not None:
            ids.append(model.add(stage,ANCHOR,v,BLUE).get('instanceId'))
        else:
            for ids3 in ([0,1,2],[0,2,3]):
                ids.append(model.plate(stage,ANCHOR,np.asarray(q)[ids3],off,BLUE))
    return ids


def aperture(model,end,side,outer,deck):
    stage=end.tag
    oe=np.mean(outer,axis=0)
    _,_,b=np.linalg.svd(outer-oe);normal=b[-1]
    facing=np.array([side,0.,0.]) if side else np.array([0.,0.,-1.])
    if normal@facing<0:
        normal=-normal
    # Put each circular lip just into the newly faired plate and locate its
    # y/z position from the 15x source apertures and preserved deck run.
    if side:
        p=np.array([oe[0],5.46,133.56]);p[0]=oe[0]-(normal@(p-oe))/normal[0]
        lip_r=.350;diam=.442
    else:
        p=np.array([0.,2.69,oe[2]]);p[2]=oe[2]-(normal@(p-oe))/normal[2]
        lip_r=.301;diam=.264
    surface=p.copy()
    p-=normal*(.057 if side else .038)
    bdeck=np.mean(deck,axis=0)
    u=unit(bdeck-p)
    inward=unit(-normal+u*.72)
    radius=diam*.5
    lip_length=.052
    tube_start=p+u*(.43 if side else .39)
    roof_n=np.array([0.,1.,0.]);projected=radius*np.linalg.norm(roof_n-(roof_n@u)*u)
    tube_end=bdeck-u*((projected+.011)/u[1])
    # The oblique pipe needs adequate projected bore at the outboard lip.
    # Keep the actual rim round as seen along its own normal.
    cos_angle=max(.4,float(u@inward))
    lip_r=max(lip_r,((diam*.45+.018)/cos_angle+.024)/.90)
    stub=pipe(model,stage,p,p+inward*lip_length,lip_r*2)
    model.new[stage][-1][1].find('color').set('hex',BLUE)
    shaft=pipe(model,stage,tube_start,tube_end,diam)
    model.new[stage][-1][1].find('color').set('hex',BLUE)
    # The visible surround uses the same edges as the two regular rows around
    # the aperture. The shaft itself stays below the deck and behind the lip.
    fair=attach_annulus(model,stage,outer,surface,-normal,lip_r+(.207 if side else .124),
                       -normal*(.060 if side else .092),SHELL,limit=54)
    skin=attach_annulus(model,stage,np.asarray(fair['inner']),p+inward*.020,inward,lip_r*1.012,inward*.067,SHELL,limit=54)
    leads=hollow_turn(model,stage,p+inward*.044,inward,lip_r*.49*2,tube_start,u,radius*.987)
    chain=attach_annulus(model,stage,deck,tube_end,u,radius*.984,-u*.084,BLUE)
    return dict(pipe=shaft,lip=stub,mouth=outer.tolist(),exit=deck.tolist(),skin=skin,fair=fair,chain=chain,lead_ids=leads,
                p=p.tolist(),normal=normal.tolist(),axis=u.tolist(),side=side)


def install_anchor(model,stage,fit):
    opening=np.asarray(fit['p']);axis=np.asarray(fit['axis']);out=np.asarray(fit['normal']);side=fit['side']
    metal='30373B'
    pin=opening-axis*(.36 if side else .37)+out*(.16 if side else .17)
    # 1194 has its crown pin near local Y=0 and the tail along +Y.
    heading=unit(opening+axis*.19-pin)
    v=basis(heading);shank=model.add_stock(stage,SHANK,1194,pin,np.column_stack([v[:,0],heading,v[:,1]]),
                                          [.53,.26 if side else .245,.53],metal)
    up=unit(np.array([0.,1.,0.])+out*.31)
    face=unit(out-up*(up@out));across=np.cross(up,face)
    crown=model.add_stock(stage,ANCHOR_BODY,894,pin+out*.064,np.column_stack([across,up,face]),
                                          [.58 if side else .52,.58 if side else .48,.48],metal)
    fit['anchor_body']=crown.get('instanceId');fit['shank']=shank.get('instanceId');fit['anchor_pin_m']=pin.tolist()


def main():
    from upper_rebuild import upper_deck
    model=Ship();h,d,s,f,lining=source()
    old_upper=model.original_groups.get(UPPER,[])
    model.deleted.update(old_upper)
    ends=[End(model,h,d,116.,1),End(model,s,f,-114.,-1)]
    holes={}
    for end in ends:
        end.body();ports=end.deck_surface()
        for (sign,bound),port in zip(end.anchor_patches,ports):
            name=('BowR' if sign>0 else 'BowL') if end.sign>0 else 'Stern'
            fit=aperture(model,end,sign,bound,port)
            install_anchor(model,end.tag,fit);holes[name]=fit
    u,objects,primary=source_arrays()
    upper_deck(model,u,objects,primary)
    model.merge_straight_cells()
    total=model.export()
    result=dict(baseline=sha(INPUT),final=sha(FINAL),parts=total,removed=sorted(model.deleted,key=int),
        replaced=sorted(model.replaced,key=int),added={k:[(g,e.get('instanceId')) for g,e in v] for k,v in model.new.items()},
        borders=model.borders,apertures=holes,exposed=model.exposed,details=model.details)
    (HERE/'Build.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('Removed',len(model.deleted),'cropped',len(model.replaced),'count',total)
    print({k:dict(Counter(g for g,e in v)) for k,v in model.new.items()})


if __name__=='__main__':
    main()
