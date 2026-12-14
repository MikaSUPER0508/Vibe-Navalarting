from pathlib import Path
import sys, xml.etree.ElementTree as ET, json
from collections import Counter
import numpy as np
from shapely.geometry import Polygon, LineString, MultiPoint
from shapely.ops import unary_union, polygonize
from shapely import constrained_delaunay_triangles
w=Path('work/工作07_5000'); sys.path[:0]=[str(w),'work/schlieffen_v4','NavalArt_Agent_Kit/navalart-native-shipwright/scripts']
from native_geometry import mesh, make_vertex_hull,make_round_hull,volume,F
from orientation import orient,forward_score
from sections import components,cut
source=ET.parse(next((w/'input').glob('Sch*.na'))); ship=source.find('ship'); ps={int(p.get('instanceId')):p for p in ship.findall('part')}
data=np.load('work/schlieffen_v17_upper/reference.npz'); body=data['gsb038_schlieffen_1944_midback_59__26']; main=components(body)[4]; details=components(data['gsb038_schlieffen_1944_midback_59__25']);new=[];section={};paint=[];grey='6B777B'; steel='707B7F'

def emit(v,label,color=grey,wood=False):
    v=np.array(v,float); order=orient(v); p=make_vertex_hull(42000+len(new),v[order],color=color,gloss=0 if wood else 5,armor=0,physics=False if wood else structure_physics,decimals=6);new.append(p); section.setdefault(label,[]).append(int(p.get('instanceId')))
    if wood:p.find('color').set('deckType','Wooden');paint.append(int(p.get('instanceId')))

def quads(poly):
    if poly.is_empty:return
    if poly.geom_type!='Polygon':
        for p in getattr(poly,'geoms',[]):
            if p.geom_type in ('Polygon','MultiPolygon'):yield from quads(p)
        return
    poly=poly.simplify(.000002,preserve_topology=True)
    if poly.area<1.e-7:return
    points=list(poly.exterior.coords)[:-1]
    if len(points)==4 and not poly.interiors and poly.convex_hull.area-poly.area<1e-9:yield np.array(points);return
    ts=list(constrained_delaunay_triangles(poly).geoms);cells=[]
    while ts:
        p=ts.pop(); match=None
        for i,q in enumerate(ts):
            if not p.touches(q) or p.boundary.intersection(q.boundary).length<.0001:continue
            m=p.union(q).simplify(.000001); co=list(m.exterior.coords)[:-1] if m.geom_type=='Polygon' else []
            if len(co)==4 and m.convex_hull.area-m.area<1.e-9:match=i;yield np.array(co);break
        if match is not None:ts.pop(match);continue
        pts=np.asarray(p.exterior.coords)[:3];middle=pts.mean(0)
        midpoints=[(pts[j]+pts[(j+1)%3])/2 for j in range(3)]
        for j in range(3): yield np.array([pts[j],midpoints[j],middle,midpoints[j-1]])

def prism(q,low,high,label,color=grey,wood=False):
    # Cycle and reverse the footprint until the leading face maps to ABCD.
    q=np.asarray(q,float)
    for reverse in (False,True):
        ring=q[::-1] if reverse else q
        for start in range(4):
            r=np.roll(ring,-start,axis=0)
            at=lambda pt,h:[pt[0],h,pt[1]]
            v=[at(r[0],low),at(r[1],low),at(r[0],high),at(r[1],high),at(r[3],low),at(r[2],low),at(r[3],high),at(r[2],high)]
            try:
                order=orient(np.asarray(v,float));candidate=np.asarray(v,float)[order]
                p=make_vertex_hull(42000+len(new),candidate,color=color,gloss=0 if wood else 5,armor=0,physics=False if wood else structure_physics,decimals=6)
            except ValueError:continue
            new.append(p);section.setdefault(label,[]).append(int(p.get('instanceId')))
            if wood:p.find('color').set('deckType','Wooden');paint.append(int(p.get('instanceId')))
            return
    raise ValueError(('no forward prism orientation',q.tolist(),low,high))

def slab(poly,low,high,label,color=grey,wood=False):
    for q in quads(poly):prism(q,low,high,label,color,wood)

def coords_at(y):return [p.simplify(.00003) for p in polygonize(unary_union([LineString(seg[:,[0,2]].round(5)) for seg in cut(body,1,y)])) if 110<p.area<111 and p.bounds[3]<-20]
foot=coords_at(9.1)[0]; edges=[(a,b) for a,b in zip(foot.exterior.coords,list(foot.exterior.coords)[1:]) if min(a[0],b[0])>0 and a[1]!=b[1]]
structure_physics=ps[12416].get('ignorePhysics')!='true';base_y=mesh(ps[12416])[0].min(0)[1]; platform_y=mesh(ps[12443])[0].min(0)[1];base_top=mesh(ps[12416])[0].max(0)[1];subtop=platform_y-.032
for (x,z),(X,Z) in edges:prism([(-x,z),(x,z),(X,Z),(-X,Z)],base_y,base_top,'aft_deckhouse')
tri=main[(abs(main[:,:,1]-12.7785)<.0001).all(1)];deck=unary_union([Polygon(f[:,[0,2]].round(5)) for f in tri]).simplify(.000002)
# Use the actual cabin and pedestal footprints. The finishing layer varies by occupied / exposed area.
# Vertical split stations give long full-width deck panels along the ship in uncomplicated spans.
from shapely.geometry import box
split=[-35,-34.4355,-32.3175,-28.32,-28.1235,-27.531,-26.82,-25.317,-22.3245,-20.3385,-20.319]
inner1=[(1.5165,-34.4355),(3.723,-34.4355),(3.723,-32.3175),(5.0775,-28.1235)]
outer1=[(1.5165,-34.455),(3.744,-34.455),(3.744,-32.3205),(5.097,-28.1265)]
flin1=[(1.536,-34.635),(3.924,-34.635),(3.924,-32.355),(5.277,-28.164)]
flout1=[(1.5165,-34.656),(3.9435,-34.656),(3.9435,-32.358),(5.2965,-28.167)]
inner2=[(5.268,-27.531),(5.9835,-25.317),(5.9835,-22.3245),(4.4895,-20.3385)]
outer2=[(5.289,-27.534),(6.003,-25.32),(6.003,-22.3185),(4.5,-20.319)]
flin2=[(5.469,-27.573),(6.183,-25.359),(6.183,-22.257),(4.5975,-20.139)]
flout2=[(5.4885,-27.576),(6.204,-25.3635),(6.204,-22.251),(4.6065,-20.118)]
wall_feet=[]
for sign in [-1,1]:
    for side,(il,ol,iu,ou) in enumerate([(inner1,outer1,flin1,flout1),(inner2,outer2,flin2,flout2)]):
        rings=[list(arr) for arr in (il,ol,iu,ou)];
        if side:
            for i,line in enumerate(rings):line.append(((1.683 if sign==-1 else -1.083),[-20.3385,-20.319,-20.139,-20.118][i]))
        def at(pt,y):return [sign*pt[0],y,pt[1]]
        def sec(k,lip):
            il,ol,iu,ou=[r[k] for r in rings]
            if lip:return [at(il,13.9755),at(ol,13.9755),at(iu,14.181),at(ou,14.181)]
            return [at(il,base_top),at(ol,base_top),at(il,13.9755),at(ol,13.9755)]
        for k in range(len(rings[0])-1):
            wall_feet.append(Polygon([(sign*x,z) for x,z in (rings[0][k],rings[1][k],rings[1][k+1],rings[0][k+1])]))
            for lip in (False,True):emit(sec(k,lip)+sec(k+1,lip),'flared_cap' if lip else 'bulwark')
deck=deck.difference(unary_union(wall_feet))
for a,b in zip(split,split[1:]):
    region=deck.intersection(box(-20,a,20,b));slab(region,base_top,subtop,'platform_substrate',steel)
    slab(region,subtop,platform_y,'wood_walkway','786A5D',True)
# Only the side stringers and treads for the two visible flights each side.
for j in range(443,451):
    vs=np.unique(details[j].reshape(-1,3).round(6),axis=0); xmin,xmax=vs[:,0].min(),vs[:,0].max(); low=vs[vs[:,1]==vs[:,1].min()]; high=vs[vs[:,1]==vs[:,1].max()];
    def ends(x):return [[x,low[0,1],low[:,2].min()],[x,low[0,1],low[:,2].max()],[x,high[0,1],high[:,2].min()],[x,high[0,1],high[:,2].max()]]
    emit(ends(xmin)+ends(xmax),'stair_stringer',steel)
for comp in details:
    vs=comp.reshape(-1,3);lo=vs.min(0);hi=vs.max(0);size=hi-lo;ctr=(lo+hi)/2
    if abs(size[0]-.5985)<.002 and .038<size[1]<.043 and .145<size[2]<.155 and 7.95<ctr[1]<12.77 and -34<ctr[2]<-28 and 4<abs(ctr[0])<6:
        prism([(lo[0],lo[2]),(hi[0],lo[2]),(hi[0],hi[2]),(lo[0],hi[2])],lo[1],hi[1],'stair_tread',steel)
exec((w/'aft/rail_detail.py').read_text(encoding='utf-8-sig'))
# Source upper mast horizontal yards and mounting straps. Each tapers outboard from its centre.
for k in (229,230):
    pts=np.unique(details[k].reshape(-1,3),axis=0);axis=pts[pts[:,0]==0].mean(0);tip=pts[pts[:,0]>0].mean(0); r0=(np.ptp(pts[pts[:,0]==0,1]))/2; r1=np.ptp(pts[pts[:,0]>0,1])/2
    for sign in (-1,1):
        p=make_round_hull(42000+len(new),axis,r0,tip*[sign,1,1],r1,color=grey,gloss=5,armor=0,physics=False,decimals=6);new.append(p);section.setdefault('yards',[]).append(int(p.get('instanceId')))
    p=make_round_hull(42000+len(new),[0,axis[1],-20.30],r0*.62,axis,r0*.62,color=grey,gloss=5,armor=0,physics=False,decimals=6);new.append(p);section['yards'].append(int(p.get('instanceId')))
remove=set(range(12394,12443))|set(range(9807,9820))|{9752,9755};
for g in ship.findall('partGroups/group'):
    ids=[i for i in g.get('ids','').split(',') if i and int(i) not in remove]
    if g is ship.find("partGroups/group[@hotkey='0']"):ids.extend(p.get('instanceId') for p in new)
    g.set('ids',','.join(ids))
for i in remove:ship.remove(ps[i]);
for p in new:ship.insert(list(ship).index(ship.find('partGroups')),p)
source.write(w/'aft/candidate.na',encoding='utf-8');(w/'aft/manifest.json').write_text(json.dumps(dict(areas={k:len(v) for k,v in section.items()},parts=section,remove=sorted(remove),finish_area=deck.area,deck_area=deck.area,base_y=base_y,base_top=base_top,platform_y=platform_y),indent=2),encoding='utf-8');print({k:len(v) for k,v in section.items()})



