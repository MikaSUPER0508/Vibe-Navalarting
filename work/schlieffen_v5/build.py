from collections import defaultdict
import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from study import HERE,V4,INPUT,load,tagged
from survey import ng,sha
from sections import source_arrays,cut,crossings
from anchor_probe import boundaries
from rebuild import (Build,EndShape,HULL,WATER,FLOOR,DECK,RIM,ANCHOR,J_BOW,J_AFT,HAWSE_START,
                     HAWSE_END,HAWSE_BOTTOM,compatible_join,level_color,longitudinal_deck,
                     ordered_loop,profile_hit,patch_grid,unit,stern_deck,ordered_cube,axis_normals)


FINAL=HERE/'施里芬_船体阶段1_V5.na'


class Revision(Build):
    def __init__(self):
        super().__init__()
        self.by_id,self.original_groups=load(INPUT)
        previous,_=load(V4/'施里芬_船体阶段1_V4.na')
        self.instance=max(map(int,self.by_id.keys() | previous.keys()))+1
        self.attrs={name:dict(self.by_id[next(i for i in ids if i in self.by_id)].attrib)
                    for name,ids in self.original_groups.items()}

    def remove_regions(self, mid_begin, mid_end):
        hull_groups=(HULL,WATER,FLOOR,DECK,RIM,ANCHOR)
        for group in hull_groups:
            for i in self.original_groups[group]:
                e=self.by_id[i]
                if e.get('id')=='228':
                    self.removed['Hawse'].add(i)
                if e.get('id')!='701':
                    continue
                v,_=ng.mesh(e);y0,z0=v[:,1:].min(0);y1,z1=v[:,1:].max(0)
                if z0>=J_BOW-.00008 and z1>J_BOW+.00008:
                    self.removed['Bow'].add(i)
                if group in (FLOOR,DECK,RIM,ANCHOR) and z1<=J_AFT+.00008 and z0<J_AFT-.00008:
                    self.removed['Stern'].add(i)
                if group==HULL and z1<=J_AFT+.00008 and z0<J_AFT-.00008 and y0>=1.54-.00002:
                    self.removed['Stern'].add(i)
                if (group==HULL and -2.52002<=y0<=-1.50 and -1.52001<=y1<=-1.03998
                        and z0>=mid_begin-.00005 and z1<=mid_end+.00005):
                    self.removed['Mid'].add(i)

    def export(self, filename, stages, chain_free=True):
        root=ET.parse(INPUT).getroot();ship=root.find('ship'); pg=ship.find('partGroups')
        removed=set().union(*(self.removed[s] for s in stages))
        if chain_free:
            removed|={i for i,e in self.by_id.items() if e.get('id')=='228'}
        new_group=defaultdict(list)
        for e in ship.findall('part'):
            if e.get('instanceId') in removed:
                ship.remove(e)
        for stage in stages:
            for group,e in self.new[stage]:
                ship.insert(list(ship).index(pg),copy.deepcopy(e))
                new_group[group].append(e.get('instanceId'))
        for e in pg.findall('group'):
            keys=[i for i in e.get('ids','').split(',') if i in self.by_id and i not in removed]
            keys.extend(new_group[e.get('name')]);e.set('ids',','.join(keys))
            if e.get('primary') not in keys:
                e.set('primary',keys[0])
        ship.set('description','施里芬 船体阶段1 V5' + (' / '+stages[0] if len(stages)==1 else ''))
        path=HERE/filename;ET.indent(root,space='  ');ET.ElementTree(root).write(path,encoding='utf-8')
        return len(ship.findall('part'))


def station(y,z,left,right):
    return np.array([[left,y,z],[right,y,z]])


def cell(build,stage,group,lo0,hi0,lo1,hi1,color=None):
    a=np.vstack([lo0,hi0]);b=np.vstack([lo1,hi1]);
    if b[:,2].mean()<a[:,2].mean():
        a,b=b,a
    build.add(stage,group,np.vstack([b,a]),color,standard=True)


def mid_smoothing(build,z0,z1):
    marks={i for i,e in build.by_id.items() if tagged(e)}
    ids=build.removed['Mid']; old=[ng.mesh(build.by_id[i])[0] for i in ids]
    heights=(-2.52,-1.52,-1.04)
    assert marks.intersection(ids)
    edges={y:[] for y in heights}; knots={z0,z1}
    for v in old:
        for y in heights:
            side=v[(abs(v[:,1]-y)<.00005)&(v[:,0]>0)]
            if len(side)==2:
                edges[y].append(side[:,[2,0]])
                if y in (heights[0],heights[-1]):
                    knots.update(np.round(side[:,2],5))
    z=np.array(sorted(q for q in knots if z0-1.e-6<=q<=z1+1.e-6))

    def points(y):
        d=np.concatenate(edges[y]); keys,idx=np.unique(d[:,0].round(5),return_index=True)
        x=np.interp(z,keys,d[idx,1]);return np.array([station(y,q,-k,k) for q,k in zip(z,x)])

    a,m,b=map(points,heights)
    mid=a+(b-a)*(1./1.48);mid[0]=m[0];mid[-1]=m[-1]
    for j in range(len(z)-1):
        if j in (0,len(z)-2):
            cell(build,'Mid',HULL,a[j],mid[j],a[j+1],mid[j+1],'6E5041')
            cell(build,'Mid',HULL,mid[j],b[j],mid[j+1],b[j+1],'6E5041')
        else:
            cell(build,'Mid',HULL,a[j],b[j],a[j+1],b[j+1],'6E5041')
    build.audit['mid_sites']=z.tolist()


def curve_width(shape,y,z,side,roof):
    width=shape.width(y,z,side,roof)
    if not roof and z>shape.join+.25 and width>.075 and abs(z-shape.end_at(y))>.28:
        # Keep original hard features, average only the small faceting on long fair runs.
        flanks=[shape.width(y,s,side) for s in (z-.16,z+.16)]
        if min(flanks)>.035:
            width=float(np.clip((2.*width+sum(flanks))*.25,width-.013,width+.013))
    return side*width


def bow_shape(build,source,deck):
    join=compatible_join(build,J_BOW,1); old_y=sorted(join)
    shape=EndShape(source,deck,1,J_BOW,join,max(join)+.11)
    base=np.array([J_BOW,122.65,123.9,125.12,126.38,127.45,HAWSE_START])
    middle=np.linspace(0,1,7)
    tip=np.array([0,.09,.18,.28,.38,.49,.60,.70,.80,.88,.94,.98,1])
    y_upper=[y for y in old_y if y>=-1.04]
    y_upper=sorted(set(y_upper)|{4.90,7.30,7.80})
    rows=[]
    for y0 in y_upper:
        roof=y0==y_upper[-1]
        z_end=143.6728 if roof else shape.end_at(y0)
        pivot=min(HAWSE_END,z_end-.15)
        zz=np.r_[base[:-1],HAWSE_START+(pivot-HAWSE_START)*middle[:-1],pivot+(z_end-pivot)*tip]
        new=[]
        for j,z in enumerate(zz):
            y=y0 if not roof or j==0 else shape.deck_y(z)-.11
            if j==0:
                x=[np.interp(y,old_y,[join[k][s] for k in old_y]) for s in (0,1)]
            elif j==len(zz)-1:
                half=.085 if roof else .0003
                x=[-half,half]
            else:
                x=[curve_width(shape,y,z,s,roof) for s in (-1,1)]
            new.append(station(y,z,*x))
        rows.append(np.array(new))
    rows=np.array(rows)
    for k,(y0,y1) in enumerate(zip(y_upper,y_upper[1:])):
        group,col=level_color(y0,y1)
        for j in range(rows.shape[1]-1):
            if y0>=HAWSE_BOTTOM and len(base)-1<=j<len(base)+len(middle)-2:
                continue
            cell(build,'Bow',group,rows[k,j],rows[k+1,j],rows[k,j+1],rows[k+1,j+1],col)
    longitudinal_deck(build,'Bow',rows[-1,:,0,2],rows[-1],.4,False)
    collapse_same_finish(build)
    underwater(build,shape,old_y,join,rows[0])
    return shape,y_upper,rows


def collapse_same_finish(build):
    # The steel nose uses one 110 mm panel where the original deck substrate and
    # 10 mm facing have the same paint. Wooden and structural stock stay distinct.
    fixtures=build.new['Bow']; floors={};decor={}
    for index,(group,e) in enumerate(fixtures):
        if group not in (FLOOR,DECK) or e.find('color').get('hex')!='636A6C':
            continue
        v,_=ng.mesh(e)
        if v[:,2].min()<HAWSE_END-.00005:
            continue
        sort=tuple(np.round([v[:,2].min(),v[:,2].max()],5))
        (floors if group==FLOOR else decor)[sort]=(index,e,v)
    removed=set()
    for key,(i,e,v) in floors.items():
        j,_,d=decor[key]
        v[[2,3,6,7]]=d[[2,3,6,7]]
        mesh=ng.make_vertex_hull(int(e.get('instanceId')),v,'636A6C',armor=0,
                                 physics=e.get('ignorePhysics')!='true')
        fixtures[i]=(FLOOR,mesh);removed.add(j)
    build.new['Bow']=[t for i,t in enumerate(fixtures) if i not in removed]


def underwater(build,shape,old_y,join,top):
    levels=[old_y[0],-8.27,-6.52,-4.52,-2.52,-1.04]
    interface_z=123.9
    zsites=[interface_z,126.38,128.45,130.30,132.05,133.2]
    # The end stations lean with the submerged stem. Large layers share all vertices.
    cap_spacing=np.array([0,.47,.88,1.])
    rows=[]
    for level in levels:
        end=shape.end_at(level)
        pivot=min(zsites[-1],end-.22)
        zz=np.r_[zsites[:-1],pivot+(end-pivot)*cap_spacing]
        if level==-1.04:
            layer=[]
            for z in zz:
                side=[np.interp(z,top[:,s,2],top[:,s,0]) for s in (0,1)]
                layer.append(station(level,z,*side))
        else:
            layer=[station(level,z,-.0003,.0003) if j==len(zz)-1 else
                   station(level,z,*(curve_width(shape,level,z,s,False) for s in (-1,1)))
                   for j,z in enumerate(zz)]
        rows.append(np.array(layer))
    rows=np.asarray(rows)
    old_levels=[y for y in old_y if y<=-1.04]
    ramp=[]
    for y in old_levels:
        start=station(y,J_BOW,*join[y]);dest=station(y,interface_z,*[np.interp(y,levels,rows[:,0,s,0]) for s in (0,1)])
        shoulder=start+(dest-start)*((122.65-J_BOW)/(interface_z-J_BOW))
        if y==-1.04:
            shoulder=top[np.argmin(abs(top[:,0,2]-122.65))]
        ramp.append((start,shoulder,dest))
    for q,p in zip(ramp,ramp[1:]):
        if p[0][0,1]==-1.04:
            for j in (0,1):
                cell(build,'Bow',HULL,q[j],p[j],q[j+1],p[j+1],'6E5041')
        else:
            cell(build,'Bow',HULL,q[0],p[0],q[2],p[2],'6E5041')
    for k in range(len(rows)-2):
        # The forefoot turns up rapidly. Refine only its two broad bottom bands,
        # sharing a straight transverse edge with the long blocks behind the turn.
        added_levels={0:[-9.02,-8.60],1:[-7.48]}.get(k,[])
        start_cap=3 if added_levels else rows.shape[1]-1
        for j in range(start_cap):
            cell(build,'Bow',HULL,rows[k,j],rows[k+1,j],rows[k,j+1],rows[k+1,j+1],'6E5041')
        if added_levels:
            lower,upper=rows[k:k+2,start_cap:]; seq=[lower]
            for h in added_levels:
                f=(h-levels[k])/(levels[k+1]-levels[k]); first=lower[0]*(1-f)+upper[0]*f
                end=shape.end_at(h); pivot=min(zsites[-1],end-.22)
                tt=np.r_[zsites[start_cap+1:-1],pivot+(end-pivot)*cap_spacing]
                layer=[first]
                for i,z in enumerate(tt):
                    if i==len(tt)-1:
                        layer.append(station(h,z,-.0003,.0003))
                        continue
                    fz=np.clip((z-first[0,2])/2.1,0,1)
                    chord=lower[i+1]*(1-f)+upper[i+1]*f
                    x=[chord[j,0]*(1-fz)+curve_width(shape,h,z,s,False)*fz for j,s in enumerate((-1,1))]
                    layer.append(station(h,z,*x))
                layer=np.array(layer)
                seq.append(layer)
            seq.append(upper)
            for a,b in zip(seq,seq[1:]):
                for j in range(len(a)-1):
                    cell(build,'Bow',HULL,a[j],b[j],a[j+1],b[j+1],'6E5041')
    low,high=rows[-2],top[top[:,0,2]>=interface_z-.00001]
    t0=(low[:,0,2]-low[0,0,2])/(low[-1,0,2]-low[0,0,2])
    t1=(high[:,0,2]-high[0,0,2])/(high[-1,0,2]-high[0,0,2])
    union=np.unique(np.round(np.r_[t0,t1],8))

    def sample(points,ts):
        return np.stack([[np.interp(union,ts,points[:,s,d]) for d in range(3)] for s in (0,1)],axis=1).transpose(2,1,0)

    a,b=sample(low,t0),sample(high,t1)
    for j in range(len(union)-1):
        cell(build,'Bow',HULL,a[j],b[j],a[j+1],b[j+1],'6E5041')
    build.audit['submerged_bow']=dict(layers=levels,stations=rows[:,:,0,2].tolist())


def section_piece(build,stage,group,surface,thick,color,a0,a1,b0,b1):
    outer=np.array([[surface(q) for q in a0],[surface(q) for q in a1]])
    inner=np.array([[surface(q) for q in b0],[surface(q) for q in b1]])
    return build.add(stage,group,[outer,inner+thick],color)


def strip_aperture(build, stage, group, opening, dims, rectangle, at_surface, thickness, color, perimeter=None):
    # Two continuous banks of planks meet the real mouth. Their transverse boundaries
    # follow the section coordinate, keeping fan seams out of the visible outer skin.
    axis,other=dims; s0,s1,u0,u1=rectangle
    ring=ordered_loop(np.asarray(opening),dims)
    ends=ring[:,[axis,other]]
    # Avoid degenerate 701s at exactly tangent slices; the small flat is within the source rim.
    rails=[]
    for u in (u0,u1):
        if perimeter is None:
            pts=np.array([at_surface(s,u) for s in (s0,s1)])
        else:
            pts=np.asarray(perimeter)[np.isclose(np.asarray(perimeter)[:,other],u,atol=.00001,rtol=0)]
            if len(pts)<2:
                pts=np.array([at_surface(s,u) for s in (s0,s1)])
        rails.append(pts[np.argsort(pts[:,axis])])

    def rail(s,side):
        grid=rails[side]
        return np.array([np.interp(s,grid[:,axis],grid[:,i]) for i in range(3)])

    knots=np.unique(np.round(np.r_[s0,ends[:,0],s1,rails[0][:,axis],rails[1][:,axis]],6))
    raw_close=np.r_[ring,ring[:1]]
    lower=[];upper=[]
    for t in knots:
        x=[]
        for a,b in zip(raw_close,raw_close[1:]):
            if min(a[axis],b[axis])-1.e-6<=t<=max(a[axis],b[axis])+1.e-6 and abs(a[axis]-b[axis])>1.e-7:
                alpha=np.clip((t-a[axis])/(b[axis]-a[axis]),0,1)
                x.append(a+(b-a)*alpha)
        if x:
            a=min(x,key=lambda p:p[other]).copy(); b=max(x,key=lambda p:p[other]).copy()
            if abs(a[other]-b[other])<.001:
                a[other]-=.0004;b[other]+=.0004
        else:
            center=float(np.mean(ends[:,1]));a=at_surface(t,center-.0004);b=at_surface(t,center+.0004)
        lower.append(a);upper.append(b)
    holes=[]
    for j,(a,b) in enumerate(zip(knots,knots[1:])):
        if b-a<.00010:
            continue
        ua=rail(a,0);ub=rail(b,0);va=rail(a,1);vb=rail(b,1)
        if b<=ends[:,0].min()+1.e-6 or a>=ends[:,0].max()-1.e-6:
            outside=np.array([[ua,ub],[va,vb]])
            build.add(stage,group,[outside,outside+thickness],color)
        else:
            for l,r in ((np.array([ua,ub]),np.array(lower[j:j+2])),(np.array(upper[j:j+2]),np.array([va,vb]))):
                q=np.array([l,r]);build.add(stage,group,[q,q+thickness],color)
    return ring


def bore(build,stage,side_ring,deck_ring,st,dt,color='4F5150'):
    a,b=(q.mean(0) for q in (side_ring,deck_ring)); normal=unit(b-a)
    n=unit(np.cross(normal,[1.,0,0]));w=np.cross(normal,n); axes=np.stack([n,w],axis=1)
    locals=[(loop-c)@axes for loop,c in zip((side_ring,deck_ring),(a,b))]
    uv=np.concatenate(locals)
    radians=np.unique(np.round(np.mod(np.arctan2(uv[:,1],uv[:,0]),2*np.pi),5))
    transverse=np.c_[np.cos(radians),np.sin(radians)]; ext=transverse@axes.T
    strips=[]
    for ring,local,shift in zip((side_ring,deck_ring),locals,(st,dt)):
        loop=[]
        for ray in transverse:
            j,w=profile_hit(local,np.zeros(2),ray)
            loop.append(ring[j]*(1-w)+ring[(j+1)%len(ring)]*w+shift)
        strips.append(np.array(loop))
    a0,b0=strips; a1,b1=[q+ext*.093 for q in strips]
    for i in range(len(a0)):
        j=(i+1)%len(a0)
        def region(a,b,c,d):
            return np.array([[a[i],a[j],b[i],b[j]],[c[i],c[j],d[i],d[j]]])
        q=region(a0,b0,a1,b1)
        norm=axis_normals(ordered_cube(q))
        if stage=='Stern' and np.any(np.einsum('ij,ij->i',norm[:,0],norm[:,1]) < -1.e-9):
            m0=(a0+b0)*.5;m1=(a1+b1)*.5
            for q in (region(a0,m0,a1,m1),region(m0,b0,m1,b1)):
                build.add(stage,ANCHOR,q,color)
        else:
            build.add(stage,ANCHOR,q,color)
    return dict(centerline=[a.tolist(),b.tolist()],side_back=strips[0].tolist(),deck_back=strips[1].tolist())


def bow_hawse(build,shape,y_rows,rows,source):
    loopset=boundaries(source);s0,s1=HAWSE_START,HAWSE_END
    span=(rows[-1,:,0,2]>=s0-1.e-7)&(rows[-1,:,0,2]<=s1+1.e-7)
    cols=rows[:,span]; bottom=y_rows.index(HAWSE_BOTTOM)
    for side,index in ((-1,0),(1,1)):
        start=build.instance
        top=cols[-1,:,index]; datum=top[:,2]
        st=np.array([-.085*side,0,0]);dt=np.array([0,-.11,0])
        side_box=(4.40,6.42,132.48,135.53)
        deck_box=(128.70,133.62,1.75,3.64)

        def side_at(y,z):
            if y==10:
                return np.array([np.interp(z,datum,top[:,0]),np.interp(z,datum,top[:,1]),z])
            if y==HAWSE_BOTTOM:
                return np.array([np.interp(z,datum,cols[bottom,:,index,0]),y,z])
            if min(abs(z-s0),abs(z-s1))<1.e-7:
                edge=cols[bottom:,0 if z<130 else -1,index]
                return np.array([np.interp(y,edge[:,1],edge[:,0]),y,z])
            x=shape.face(y,z,side=side)
            if 5.9<y<6.7 and 132.6<z<134.9:
                x=side*max(abs(x),2.77)
            return np.array([x,y,z])

        def deck_at(z,x):
            outer=abs(np.interp(z,datum,top[:,0]));rim=min(.4,outer*.28)
            width=outer-rim
            real_x=width if x==7 else min(x,width-.055)
            return np.array([real_x*side,np.interp(z,datum,top[:,1])+.11,z])

        # Rims share the exact four deck-edge vertices on both sides of the anchor zone.
        for za,zb in zip(datum,datum[1:]):
            top_quad=np.array([[deck_at(z,7),[np.interp(z,datum,top[:,0]),
                                  np.interp(z,datum,top[:,1])+.11,z]] for z in (za,zb)])
            build.add('Hawse',RIM,[top_quad,top_quad+dt],'6F7275')
        ys=np.unique(np.r_[y_rows[bottom:-1],side_box[:2],10.]);zs=np.unique(np.r_[datum,side_box[2:]])
        side_window=patch_grid(build,ys,zs,side_box,side_at,st,'6F7275')
        zmin,zmax,xmin,xmax=deck_box
        # The large plating grid uses the normal deck direction; the small window is independent.
        deck_window=patch_grid(build,np.array([0,xmin,xmax,7.]),np.unique(np.r_[datum,zmin,zmax]),
                   (xmin,xmax,zmin,zmax),lambda x,z:deck_at(z,x),dt,'636A6C')
        mouth=next(p for p in loopset if len(p)==8 and p[:,0].mean()*side>0)
        roof=next(p for p in loopset if len(p)==21 and p[:,0].mean()*side>0).copy()
        roof[:,1]=np.interp(roof[:,2],datum,top[:,1])+.11
        side_ring=strip_aperture(build,'Hawse',ANCHOR,mouth,(1,2),side_box,side_at,st,'6F7275',side_window)
        # Project the two source rims in the same axial frame. Only the local collar uses short pieces.
        if side<0:
            deck_at_signed=lambda z,x:deck_at(z,-x)
            signed=(zmin,zmax,-xmax,-xmin)
        else:
            deck_at_signed=deck_at;signed=deck_box
        deck_ring=strip_aperture(build,'Hawse',ANCHOR,roof,(2,0),signed,deck_at_signed,dt,'636A6C',deck_window)
        build.audit[f'hawse_{side}']=bore(build,'Hawse',side_ring,deck_ring,st,dt)
        build.audit[f'hawse_{side}']['ids']=list(map(str,range(start,build.instance)))


def tube_contour(tube,y):
    lo,hi=tube[:,:,1].min(),tube[:,:,1].max()
    return cut(tube,1,float(np.clip(y,lo+.002,hi-.012))).reshape(-1,3)


def stern_shape(build,source,tube,wood):
    left=compatible_join(build,J_AFT,-1);oy=sorted(left)
    shape=EndShape(source,wood,-1,J_AFT,left,max(left)+.11)
    legacy=np.load(V4/'Stations.npz')['stern']
    base=next(row for row in legacy if abs(row[0,0,1]-1.54)<.00001)
    ys=sorted(set(y for y in oy if y>=1.54)|{1.923,2.25,2.78,2.9835,4.90})
    mouth=next(p for p in boundaries(source) if len(p)==6)
    m=mouth[mouth[:,0]>=0].copy();m=m[np.argsort(m[:,1])]

    def muzzle(y):
        if y<m[0,1]-1.e-5 or y>m[-1,1]+1.e-5:
            return None
        return np.interp(y,m[:,1],m[:,0]),np.interp(y,m[:,1],m[:,2])
    positions=np.array([-120,-122.65,-125.25,-127.8,-130.15,-132.2,-133.85,-134.6,-135.3])
    rows=[base]
    tube_window=[]
    for j,y in enumerate(ys[1:],1):
        roof=y==ys[-1]
        opening=muzzle(y)
        z_end=-136.735 if roof else opening[1] if opening is not None else shape.end_at(y)
        # Measure the known inclined guide pipe at each height. The rear cap follows
        # the cross-section instead of clipping a rectangular projection through it.
        outline=tube_contour(tube,5.625 if roof else y)
        outline_top=outline[:,2].max();outline_bottom=outline[:,2].min()
        if roof:
            window_hi=-134.950;window_lo=-136.04
        else:
            window_lo=max(outline_bottom-.055,z_end+.055)
            window_hi=max(outline_top+.04,window_lo+.10)
        step=np.linspace(-120,window_hi,len(positions)+1)[:-1]
        # Same longitudinal fractions until the local aperture boundary and three tight cap stations.
        zz=np.r_[step,window_hi,window_lo,z_end]
        assert len(zz)==len(base),(len(zz),len(base))
        tube_window.append((window_lo,window_hi))
        r=[]
        for k,z in enumerate(zz):
            h=y if k==0 or not roof else shape.deck_y(z)-.11
            if k==0:
                x=[np.interp(y,oy,[left[q][s] for q in oy]) for s in (0,1)]
            elif k==len(zz)-1:
                w=.11 if roof else max(.022,opening[0]+.027) if opening is not None else max(.0003,min(.045,shape.width(h,z,edge=roof)))
                x=[-w,w]
            else:
                x=[shape.face(h,z,roof,min(1,abs(z+120)/2.3),side) for side in (-1,1)]
            r.append(station(h,z,*x))
        rows.append(np.array(r))
    rows=np.asarray(rows)

    def cheek(point,y,side,terminal=False):
        shell=point[0 if side<0 else 1].copy()
        s=tube_contour(tube,y)
        aperture=muzzle(y) if terminal else None
        if aperture is not None:
            width=min(abs(shell[0])*.975, aperture[0]+.012)
        else:
            width=min(abs(shell[0])*.935,max(.12,np.max(abs(s[:,0]))+.045))
        inside=shell.copy();inside[0]=side*width
        return np.array([shell,inside] if side<0 else [inside,shell])

    for k in range(len(ys)-1):
        for j in range(rows.shape[1]-1):
            a,b=rows[k:k+2]
            if k==0:
                # Run the lower edge onto the saved V4 stations without changing its shape.
                cell(build,'Stern',HULL,a[j],b[j],a[j+1],b[j+1],'6F7275')
                continue
            if j==len(a)-3 or (j==len(a)-2 and 1.923<=ys[k]<2.9835):
                for side in (-1,1):
                    aa=[cheek(a[q],ys[k],side,q==len(a)-1) for q in (j,j+1)]
                    bb=[cheek(b[q],ys[k+1],side,q==len(b)-1) for q in (j,j+1)]
                    cell(build,'Stern',HULL,aa[0],bb[0],aa[1],bb[1],'6F7275')
            else:
                cell(build,'Stern',HULL,a[j],b[j],a[j+1],b[j+1],'6F7275')
    # The upper plate follows the approved rounded after deck treatment, with an oval insert.
    stern_deck(build,rows[-1])
    loops=sorted((a for a in boundaries(tube) if len(a)==16),key=lambda a:a[:,1].mean())
    upper=next(a for a in boundaries(wood) if len(a)==6).copy()
    top=rows[-1,:,0]; reverse=np.argsort(top[:,2]); top=top[reverse]

    def deck_at(z,x):
        return np.array([x,np.interp(z,top[:,2],top[:,1])+.11,z])

    upper=np.array([deck_at(p[2],p[0]) for p in upper])
    lower_loop=ordered_loop(loops[0],(0,1))
    ext=(float(rows[-1,-2,0,2]),float(rows[-1,-3,0,2]),-.41,.41)
    i=build.instance
    roof=strip_aperture(build,'Stern',ANCHOR,upper,(2,0),ext,deck_at,np.array([0,-.11,0]),'636A6C')
    axis=unit(roof.mean(0)-lower_loop.mean(0))
    build.audit['hawse_stern']=bore(build,'Stern',lower_loop,roof,axis*.065,-axis*.235)
    build.audit['hawse_stern']['ids']=list(map(str,range(i,build.instance)))
    return rows


def main():
    ship=Revision()
    z0,z1=-.33,52.2
    ship.remove_regions(z0,z1)
    vertices,objects,core=source_arrays()
    bow,stern=core['bow_1_0'][0],core['stern_25_0'][0]
    fdeck=next(vertices[f] for (k,_),f in objects.items() if k.endswith('bow_1_1'))
    adeck=next(vertices[f] for (k,_),f in objects.items() if k.endswith('stern_25_1'))
    mid_smoothing(ship,z0,z1)
    shape,y,br=bow_shape(ship,bow,fdeck)
    bow_hawse(ship,shape,y,br,bow)
    ar=stern_shape(ship,stern,core['stern_25_0'][1],adeck)
    expected={i for i,e in ship.by_id.items() if tagged(e)}
    assert expected<=set().union(*ship.removed.values()),expected-set().union(*ship.removed.values())
    for name,stages in [('Schlieffen_V5_Bow.na',['Bow','Hawse','Mid']),('Schlieffen_V5_Stern.na',['Stern']),
                        (FINAL.name,['Bow','Hawse','Stern','Mid'])]:
        print(name,ship.export(name,stages))
    np.savez_compressed(HERE/'Stations.npz',bow=br,stern=ar,source_bow=bow,source_stern=stern)
    data=dict(audit=ship.audit,removed={k:sorted(v,key=int) for k,v in ship.removed.items()},
              added={k:[(g,e.get('instanceId')) for g,e in v] for k,v in ship.new.items()},source_scale=15)
    print('Counts',[(k,len(v),len(ship.removed[k])) for k,v in ship.new.items()])
    (HERE/'Build.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')


if __name__=='__main__':
    main()
