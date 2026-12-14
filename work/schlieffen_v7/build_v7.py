from collections import Counter, defaultdict
import copy
import json
import math
import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon, constrained_delaunay_triangles
from shapely.ops import polylabel

from survey_v7 import HERE, INPUT, FINAL, gauge
from survey import ng, sha
from sections import cut, crossings, source_arrays, components
from anchor_probe import boundaries
from mesh_patch import source, polygons, triangles, clip, simplify_flat_fans, edge_loops
from build_v6 import cap_poly, preserve_diagonal, pipe, pipe_mesh, cylinder_relief
from rebuild import (Build, HULL, WATER, FLOOR, DECK, RIM, ANCHOR, ORDERS, axis_normals,
                     ordered_cube, ordered_loop, unit, HAWSE_BOTTOM)
from study_v6 import V5
from validate import load, series


SHELL = '6F7275'
STEEL = '636A6C'
LINER = '565D60'
UPPER = '甲板上方结构'
MIRROR = np.array([0, 2, 1, 3, 4, 6, 5, 7])
REFLECT = np.array([-1., 1., 1.])
MIN_VOLUME = .0001
MIN_WIDTH = .02
PART_LIMIT = 3000
STATIONS = V5 / 'Stations.npz'
Z0, Z1 = 128.45, 137.10
AFT = -120.


def quality(v):
    n = axis_normals(v)
    bends = np.einsum('ij,ij->i', n[:,0], n[:,1])
    return (ng.volume(v, ng.F) >= MIN_VOLUME and gauge(v) >= MIN_WIDTH and bends.min() >= -1.e-8
            and v[:4,2].mean() > v[4:,2].mean() and n[0,:,2].sum() > 0.)


class Model(Build):
    def __init__(self):
        self.by_id, self.original_groups, self.meshes = load(INPUT)
        self.root = ET.parse(INPUT).getroot()
        self.new = defaultdict(list)
        self.instance = max(map(int, self.by_id))+1
        self.deleted = set(self.original_groups[ANCHOR])
        self.replaced = {}
        self.seams = defaultdict(list)
        self.details = {}
        self.surface = defaultdict(list)

    def add(self, stage, group, vertices, color=SHELL, *, wooden=False):
        v = np.round(vertices, 5)
        if not quality(v):
            raise ValueError(f'{stage}, {group}, invalid closed 701: {v.tolist()}')
        part = ng.make_vertex_hull(self.instance, v, color, armor=0)
        if wooden:
            part.find('color').set('deckType', 'Wooden')
        self.instance += 1
        self.new[stage].append((group, part))
        return part

    def add_round(self, stage, a, b, r1, r2, color=LINER):
        part = ng.make_round_hull(self.instance, a, r1, b, r2, color, armor=0)
        self.new[stage].append((UPPER, part))
        self.instance += 1

    def mirror_701(self, src, stage):
        translated = {}
        for group, p in self.new[src]:
            if p.get('id') != '701':
                continue
            v, _ = ng.mesh(p)
            new = self.add(stage, group, (v*REFLECT)[MIRROR], p.find('color').get('hex'))
            translated[p.get('instanceId')] = new.get('instanceId')
        return translated

    def modify(self, i, v, color=None):
        old = self.by_id[i]
        e = copy.deepcopy(old)
        material = old.find('color')
        new = ng.make_vertex_hull(i, np.round(v, 5), color or material.get('hex'),
                  float(material.get('gloss','0')), float(old.find('armor').get('value','0')),
                  physics=old.get('ignorePhysics')!='true')
        for tag in ('position','rotation','scale','vertexData'):
            prev = e.find(tag)
            j = list(e).index(prev)
            if tag == 'vertexData':
                vertex = new.find(tag)
                vertex.set('sym', prev.get('sym', 'None'))
            e.remove(prev)
            e.insert(j, new.find(tag))
        if color:
            e.find('color').set('hex', color)
        self.replaced[i] = e

    def write(self, path):
        ship = self.root.find('ship'); group_container = ship.find('partGroups')
        for e in ship.findall('part'):
            i = e.get('instanceId')
            if i in self.deleted:
                ship.remove(e)
            elif i in self.replaced:
                pos = list(ship).index(e)
                ship.remove(e)
                ship.insert(pos, self.replaced[i])
        added = defaultdict(list)
        for zone, parts in self.new.items():
            for group, p in parts:
                ship.insert(list(ship).index(group_container), p)
                added[group].append(p.get('instanceId'))
        for g in group_container.findall('group'):
            members = [i for i in self.original_groups[g.get('name')] if i not in self.deleted]
            members.extend(added[g.get('name')]);g.set('ids', ','.join(members))
            if g.get('primary') not in members:
                g.set('primary', members[0])
        ET.SubElement(group_container,'group',name=UPPER,hotkey='0',primary=added[UPPER][0],ids=','.join(added[UPPER]))
        ship.set('description','施里芬 船体阶段1 V7')
        parts = len(ship.findall('part'))
        if parts>PART_LIMIT or not 120<=len(added[ANCHOR])<=150:
            path=HERE/'Trial.na'
        ET.indent(self.root, space='  ')
        ET.ElementTree(self.root).write(path, encoding='utf-8', xml_declaration=True)
        return path, parts, {g.get('name'): len(g.get('ids').split(',')) for g in group_container}


def panel_vertices(face, wanted, guard=None):
    face = np.asarray(face)
    c = face.mean(0)
    _, _, basis = np.linalg.svd(face-c, full_matrices=True)
    normal = basis[-1]
    if normal @ wanted < 0:
        normal = -normal
    side = np.dot(normal, wanted)
    a = max(.050, min(.115, np.linalg.norm(wanted)))
    for depth in (wanted, wanted + normal*max(0, .038-side), normal*a, normal*.16):
        for i in range(len(face)):
            q = cap_poly(np.roll(face, i, axis=0))
            try:
                ordered = ordered_cube([q, q+depth])
            except ValueError:
                continue
            ordered = np.round(ordered, 5)
            if quality(ordered) and (guard is None or guard(ordered)):
                return ordered
    # A small clipped perimeter face can still cap a sound solid if its
    # concealed section opens out. Keep the exterior polygon itself exact.
    if len(face)==3:
        tangent=basis[1];coords=(face-c)@tangent
        width=np.ptp(coords)
        if width>1.e-5:
            for inside_width in (.035,.055,.081):
                back=face+normal*.112+np.outer(coords*(max(1.,inside_width/width)-1.),tangent)
                for i in range(3):
                    try:
                        candidate=ordered_cube([cap_poly(np.roll(face,i,axis=0)),cap_poly(np.roll(back,i,axis=0))])
                    except ValueError:
                        continue
                    if quality(np.round(candidate,5)) and (guard is None or guard(candidate)):
                        return candidate
    return None


def slab(model, stage, group, face, depth, color=SHELL, wooden=False, *, tolerate=False, guard=None):
    v = panel_vertices(np.round(face,5), np.array(depth),guard)
    if v is None:
        if tolerate:
            return None
        raise ValueError(f'{stage} cannot close panel: {np.asarray(face).round(5).tolist()}')
    part = model.add(stage, group, v, color, wooden=wooden)
    model.surface[stage].append((group,part.get('instanceId'),np.asarray(face).tolist()))
    return part


def solid_skin(model, stage, surface, group_for, depth_for, color=SHELL, wooden=False, guard=None):
    """Only pair real shared triangles. Preserve the actual diagonal in the native mesh."""
    raw = np.round(surface,5)
    unique = {}
    for t in raw:
        area = np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))*.5
        if area > .000002:
            unique.setdefault(tuple(sorted(map(tuple,t))), t)
    work = list(unique.values())
    small = [t for t in work if panel_vertices(t, depth_for(t),guard) is None]
    adj = defaultdict(list)
    for i, t in enumerate(work):
        for a,b in ((0,1),(1,2),(2,0)):
            adj[tuple(sorted((tuple(t[a]),tuple(t[b]))))].append((i,a,b))
    pairs = []
    for refs in adj.values():
        if len(refs)!=2:
            continue
        (i,a,b),(j,c,d)=refs
        t1,t2=work[i],work[j]
        if group_for(t1)!=group_for(t2):
            continue
        f = np.array([t1[a],t1[3-a-b],t1[b],t2[3-c-d]])
        n1 = unit(np.cross(t1[1]-t1[0],t1[2]-t1[0]));n2 = unit(np.cross(t2[1]-t2[0],t2[2]-t2[0]))
        dot=abs(n1@n2)
        if dot<.80:
            continue
        e = np.roll(f,-1,axis=0)-f
        turn = np.cross(e,np.roll(e,-1,axis=0))@n1
        if not (np.all(turn >= -1.e-7) or np.all(turn <= 1.e-7)):
            continue
        pairs.append((int(any(np.array_equal(t1,s) or np.array_equal(t2,s) for s in small)),dot,i,j,f))
    used=set()
    for _,_,i,j,f in sorted(pairs,key=lambda p:(-p[0],-p[1])):
        if i in used or j in used:
            continue
        depth=depth_for(f)
        n=unit(np.cross(f[1]-f[0],f[2]-f[0]));n*=1 if n@depth>=0 else -1
        for off in (depth, depth + n*max(0.,.042-n@depth), n*.11):
            v=preserve_diagonal(f,off)
            if v is not None and quality(np.round(v,5)) and (guard is None or guard(v)):
                g=group_for(work[i])
                part=model.add(stage,g,v,color,wooden=wooden)
                model.surface[stage].append((g,part.get('instanceId'),f.tolist()))
                used.update((i,j))
                break
    omitted=[]
    for i,t in enumerate(work):
        if i in used:
            continue
        if slab(model,stage,group_for(t),t,depth_for(t),color,wooden,tolerate=True,guard=guard) is None:
            omitted.append(t.tolist())
    if omitted:
        model.details.setdefault('small_source_facets',{}).setdefault(stage,[]).extend(omitted)
    return len(used)//2


def cross_x(hull, y, z):
    q = cut(hull,2,z+1.e-7)
    values = crossings(q,1,[y],0)[0]
    return float(max(values,default=0.))


def interpolate_edge(nodes, axis, value):
    order=np.argsort(nodes[:,axis]);p=nodes[order];x=p[:,axis]
    return np.array([np.interp(value,x,p[:,j]) for j in range(3)])


def ring_angles(points, center, axis):
    u=unit(np.cross(axis,[1.,0.,0.]));v=np.cross(axis,u); basis=np.stack([u,v],axis=1)
    xyz=np.array(points); projected=(xyz-center)@basis
    order=np.argsort(np.arctan2(projected[:,1],projected[:,0])); return xyz[order],basis


def angular_seat(model, stage, edge, center, axis, diameter, inward, color=LINER, passage=None, opening=None):
    rim,basis=ring_angles(edge,center,axis)
    inside=[]
    outside=[]
    for start,end in zip(rim,np.roll(rim,-1,axis=0)):
        z,w=(np.array([start,end])-center)@basis
        angle=math.acos(np.clip(unit(z)@unit(w),-1.,1.))
        count=max(1,math.ceil(angle/math.radians(55)))
        seq=np.linspace(start,end,count,endpoint=False)
        outside.extend(seq)
        inside.extend(center+np.array([unit(q) for q in (seq-center)@basis])@basis.T*(diameter*.52))
    outside=np.asarray(outside);inside=np.asarray(inside)
    checks=[bore_guard(*p) for p in (passage,opening) if p]
    guard=(lambda v:all(test(v) for test in checks)) if checks else None
    for j,k in enumerate(np.roll(np.arange(len(outside)),-1)):
        face=np.array([outside[j],outside[k],inside[k],inside[j]])
        if slab(model,stage,ANCHOR,face,inward*.075,color,tolerate=True,guard=guard) is None:
            tris=list(triangles([face]))
            if passage:
                tris=clear_bore_faces(tris,*passage,inward*.085,start=-1.40)
            if opening:
                tris=clear_bore_faces(tris,*opening,inward*.085,start=-.16)
            for t in tris:
                slab(model,stage,ANCHOR,t,inward*.085,color,tolerate=bool(passage),guard=guard)
    return inside


def circular_points(center,axis,radius,sides):
    ref=np.array([1.,0.,0.]);u=unit(ref-axis*(ref@axis));v=np.cross(axis,u)
    a=np.linspace(0.,2.*np.pi,sides,endpoint=False)
    return center+radius*(np.outer(np.cos(a),u)+np.outer(np.sin(a),v))


def circular_rim(model,stage,center,inward,bore,length,color=LINER):
    """One original open annulus, orthogonal to its visible mouth."""
    diameter=2*bore/.9
    ring=pipe(model,stage,center,center+length*inward,diameter)
    model.new[stage][-1][1].find('color').set('hex',color)
    return ring


def visible_hawse(model,stage,mouth,a,b,diameter):
    axis=unit(b-a);origin=mouth.mean(0)
    _,_,directions=np.linalg.svd(mouth-origin);normal=directions[-1]
    if normal@axis>0:
        normal*=-1
    inward=unit(-normal+axis*.45)
    setback=(origin-a)@normal/(axis@normal)
    center=a+axis*(setback+(.12 if stage.startswith('Bow') else .06))
    inner_r=max(.364 if stage.startswith('Bow') else .244,(diameter*.45)/(axis@inward)+.041)
    start=center-.0175*inward
    visible=circular_rim(model,stage,start,inward,inner_r,.035,'41474B')
    optical=(center-inward*.10,center+inward*(.35 if stage.startswith('Bow') else .32),inner_r*.95)
    # Integrate the source triangles with the outside of the round collar.
    # The 1148 lip supplies the smooth visible circular boundary.
    ring=angular_seat(model,stage,mouth,center,inward,inner_r*2/.9,inward,LINER,
                      passage=(a,b,diameter*.415),opening=optical)
    duct_adapter(model,stage,start,inward,inner_r,a,axis,diameter*.5)
    if stage.startswith('Bow'):
        # Fill recessed skin behind the circular lip. The relief for the
        # bore cannot leave short dark gaps outside the flange in oblique view.
        face_center=start+inward*.054
        rim_guard=bore_guard(a,b,diameter*.415)
        inner=circular_points(face_center,inward,(inner_r+.010)/math.cos(math.pi/8),8)
        outer=circular_points(face_center,inward,inner_r+.226,8)
        for j,k in enumerate(np.roll(np.arange(8),-1)):
            slab(model,stage,HULL,[inner[j],inner[k],outer[k],outer[j]],inward*.082,
                 '454D50',tolerate=True,guard=rim_guard)
    return visible,ring,optical


def duct_adapter(model,stage,lip,normal,lip_radius,a,axis,core_radius):
    # The visible rim and the long pipe are tilted relative to one another.
    # Connect their mouths with a closed tapered duct, keeping the two native
    # rings on the same actual bore and hiding the back of the shell.
    first=lip+normal*.031
    last=a+axis*.013
    n=8;fit=1./math.cos(math.pi/n)
    front_inner=circular_points(first,normal,lip_radius+.005,n)
    front_outer=circular_points(first,normal,lip_radius+.097,n)
    rear_inner=circular_points(last,axis,core_radius*.92*fit,n)
    rear_outer=circular_points(last,axis,core_radius*.92*fit+.076,n)
    fn=np.array([unit(x-first) for x in front_inner]);rn=np.array([unit(x-last) for x in rear_inner])
    shift=max(range(n),key=lambda s:float(np.einsum('ij,ij->',fn,np.roll(rn,s,axis=0))))
    rear_inner=np.roll(rear_inner,shift,axis=0);rear_outer=np.roll(rear_outer,shift,axis=0)
    protect=bore_guard(a,last+axis*.35,core_radius*.828)
    for j,k in enumerate(np.roll(np.arange(n),-1)):
        f=np.array([front_inner[j],front_inner[k],front_outer[k],front_outer[j]])
        g=np.array([rear_inner[j],rear_inner[k],rear_outer[k],rear_outer[j]])
        solid=None
        for step in (0.,.020,.041):
            shifted=g+np.array([unit(x-last) for x in g])*step
            for phi in range(4):
                try:
                    v=ordered_cube([cap_poly(np.roll(f,phi,axis=0)),cap_poly(np.roll(shifted,phi,axis=0))])
                except ValueError:
                    continue
                if quality(np.round(v,5)) and protect(v):
                    solid=v
                    break
            if solid is not None:
                break
        if solid is None:
            # Some very short sectors have an oblique fold at the outside
            # miter. Their continuous inner face still admits a thick prism.
            inner=np.array([front_inner[j],front_inner[k],rear_inner[k],rear_inner[j]])
            push=unit(fn[j]+fn[k]+rn[j]+rn[k])*.090
            solid=panel_vertices(inner,push,protect)
        if solid is None:
            raise ValueError(f'{stage} cannot join duct sector {j}')
        model.add(stage,ANCHOR,solid,'363D42')


def circular_deck_exit(model,stage,origin,roof,radius):
    origin=origin.copy();origin[1]=roof(origin[2]);normal=np.array([0.,1.,0.])
    hole=circular_points(origin,normal,radius,16)
    hole[:,1]=[roof(z) for z in hole[:,2]]
    ring=circular_rim(model,stage,origin-[0.,.025,0.],normal,radius*.973,.111)
    return hole,ring


def core_membership(mouth,a,axis,margin):
    rim,basis=ring_angles(mouth,a,axis)
    recess=Polygon((rim-a)@basis).buffer(margin)
    from shapely import Point
    def group(face):
        center=face.mean(0);pt=Point((center-a)@basis)
        return ANCHOR if recess.contains(pt) and np.linalg.norm(center-a)<1.70 else HULL
    return group


def lip_membership(mouth, radius):
    ring=ordered_loop(mouth,(2,1)); edges=np.roll(ring,-1,axis=0)-ring
    length=np.einsum('ij,ij->i',edges,edges)
    def group(face):
        offset=face.mean(0)-ring
        t=np.clip(np.einsum('ij,ij->i',offset,edges)/length,0.,1.)
        distance=np.linalg.norm(offset-t[:,None]*edges,axis=1).min()
        return ANCHOR if distance <= radius else HULL
    return group


def clear_bore_faces(raw,a,b,radius,depth,start=-1.15):
    output=[]
    for t in raw:
        delta=depth(t) if callable(depth) else depth
        carve,hits=cylinder_relief(a,b,radius,start=start,stop=.025,depth=delta)
        output.extend(triangles(carve(t)) if hits(t) else [t])
    return output


def bore_guard(a,b,radius):
    _,intersects=cylinder_relief(a,b,radius,start=-1.16,stop=-.09)
    lo=np.minimum(a,b)-1.1;hi=np.maximum(a,b)+1.1
    def guard(vertices):
        if np.any(vertices.max(0)<lo) or np.any(vertices.min(0)>hi):
            return True
        return not any(intersects(p) for p in vertices[ng.F])
    return guard


def coaming(model,stage,rim,color=LINER):
    # Follow the plan shape with thick solid angled bars. Share all miters.
    p=ordered_loop(rim,(0,2));center=p.mean(0);out=p-center;out[:,1]=0.
    out=np.array([unit(x) for x in out])*.093+p
    for i,j in enumerate(np.roll(np.arange(len(p)),-1)):
        face=np.array([p[i],p[j],out[j],out[i]])-[0,.004,0]
        slab(model,stage,ANCHOR,face,[0,.127,0],color)


def pipe_centers(mouth, exit, y_wall, diameter):
    # Place the round bore using the actual full projected source aperture.
    a=mouth.mean(0);b=exit.mean(0)
    for _ in range(3):
        axis=unit(b-a); rim,basis=ring_angles(mouth,a,axis)
        region=Polygon((rim-a)@basis).buffer(0)
        center=polylabel(region,tolerance=.0015)
        a=a+basis@np.array([center.x,center.y])
        a=a+(y_wall-a[1])/axis[1]*axis
    if abs(b[0])<.001:
        a[0]=b[0]=0.
    axis=unit(b-a)
    # An inclined closed prefab end stays under the deck plane. The upper
    # lead-in joins its ring to the shared opening in the deck surface.
    plane=np.linalg.lstsq(np.c_[exit[:,0],exit[:,2],np.ones(len(exit))],exit[:,1],rcond=None)[0]
    inside_normal=np.array([-plane[0],1.,-plane[1]])
    orth=inside_normal-(inside_normal@axis)*axis
    shoulder=np.linalg.norm(orth)*diameter*.5
    b-=axis*((shoulder+.00065)/(inside_normal@axis))
    return a,b


def recess_pipe_end(hull,a,b,diameter,stern=False):
    axis=unit(b-a);u=unit(np.cross(axis,[1.,0.,0.]));v=np.cross(axis,u)
    theta=np.linspace(0.,2.*np.pi,24,endpoint=False)
    offsets=diameter*.5*(np.outer(np.cos(theta),u)+np.outer(np.sin(theta),v))
    def bow_hides(point):
        x,y,z=point
        return x<=cross_x(hull,y,z)-.002
    def stern_hides(point):
        x,y,z=point
        slice=cut(hull,1,y)
        nearby=np.r_[x,x+np.sign(x or 1.)*.20,x+np.sign(x or 1.)*.37]
        return any(len(q)>0 and z>=float(q.min())+.008 for q in crossings(slice,0,nearby,2))
    inside=stern_hides if stern else bow_hides
    for depth in np.linspace(0.,.79,32):
        center=a+depth*axis
        if all(inside(p) for p in center+offsets):
            return center,float(depth)
    return a+axis*.79,.79


def source_deck_with_hole(model, stage, outer, opening, height, group, color, *, wooden=False):
    outer=np.asarray(outer);opening=ordered_loop(opening,(0,2))
    area=Polygon(outer[:,[0,2]],[opening[:,[0,2]]]);assert area.is_valid
    surface=[]
    for t in constrained_delaunay_triangles(area).geoms:
        xz=np.asarray(t.exterior.coords)[:3]; surface.append(np.array([[x,height(z),z] for x,z in xz]))
    solid_skin(model,stage,surface,lambda f:group,lambda f:np.array([0.,-.11,0.]),color,wooden)


def crop_bow_surface(hull, sections):
    # Clip along the actual sloped sheer instead of imposing a horizontal
    # rectangular border through the curved hawse pocket.
    planes=sections[[0,3,-1]]
    for a,b in zip(planes,planes[1:]):
        slope=(b[1]-a[1])/(b[2]-a[2]);constant=a[1]-slope*a[2]
        frame=np.array([[1.,0.,0.],[0.,1.,0.],[0.,-slope,1.]])
        part=polygons(hull,[(0,0.,1),(1,HAWSE_BOTTOM,1),(2,a[2],1),(2,b[2],-1)])
        for poly in part:
            p=clip(poly@frame,1,constant,-1)
            if len(p)>=3:
                p=np.array(split_border(p,1,constant,2,sections[:,2]))
                p[:,1]+=p[:,2]*slope
                yield p


def bow(model, hull, deck, rows):
    stage='BowR'
    row_z=rows[-1,:,1,2]
    r=rows[:,(row_z>=Z0-1.e-6)&(row_z<=Z1+1.e-6),1]
    r=np.round(r,5);z=r[-1,:,2];top=r[-1]; ys=r[:,0,1]; k=int(np.argmin(abs(ys-HAWSE_BOTTOM)))
    height=lambda x:float(np.interp(x,z,top[:,1])+.11)
    def border(p):
        x,y,zz=p; wx=np.interp(zz,z,top[:,0]);yh=height(zz)-.11
        clip_y=float(np.interp(zz,z[[0,3,-1]],top[[0,3,-1],1]))
        at_fore_or_aft=abs(zz-Z0)<1.e-6 or abs(zz-Z1)<1.e-6
        if abs(y-HAWSE_BOTTOM)<1.e-6 or (at_fore_or_aft and abs(y-HAWSE_BOTTOM)<.0021):
            return interpolate_edge(r[k],2,zz)
        if at_fore_or_aft:
            q=interpolate_edge(r[k:,0 if abs(zz-Z0)<1.e-6 else -1],1,y)
            if abs(q[0]-x)<.25:
                return q
        if abs(y-clip_y)<1.e-6 and abs(x-wx)<.38:
            return np.array([wx,yh,zz])
        return p

    mouth=next(q for q in boundaries(hull) if len(q)==8 and q[:,0].mean()>0)
    exit=next(q for q in boundaries(deck) if len(q)==5 and q[:,0].mean()>0).copy()
    exit[:,1]=[height(q) for q in exit[:,2]]
    a,b=pipe_centers(mouth,exit,5.65,.44)
    a,offset=recess_pipe_end(hull,a,b,.44)
    axis=unit(b-a); channel=pipe(model,stage,a,b,.44)
    deck_exit,deck_rim=circular_deck_exit(model,stage,exit.mean(0),height,.53)
    collar,_,optical=visible_hawse(model,stage,mouth,a,b,.44)
    hull_offset=np.array([-.093,0.,0.])
    raw=[]
    for f in crop_bow_surface(hull,top):
        f=split_border(f,2,Z0,1,r[k:,0,1]);f=split_border(np.array(f),2,Z1,1,r[k:,-1,1])
        f=split_border(np.array(f),1,HAWSE_BOTTOM,2,z)
        raw.extend(triangles([np.array([border(p) for p in f])]))
    raw,merged,worst=simplify_flat_fans(raw,.010)
    # Only relieve triangle faces inside the genuine local passage, including
    # the lead-in to the mouth of the real round pipe.
    cut_faces=clear_bore_faces(raw,a,b,.197,hull_offset,start=-1.15-offset)
    cut_faces=clear_bore_faces(cut_faces,*optical,hull_offset,start=-.18)
    group_for=lip_membership(mouth,.055)
    bguard=bore_guard(a,b,.181);oguard=bore_guard(*optical)
    pairs=solid_skin(model,stage,cut_faces,group_for,lambda f:hull_offset,
                     guard=lambda part:bguard(part) and oguard(part))
    inner=circular_points(a,axis,.22,12)

    # The six cross-stations cover the retained rim and keep its blunt outline.
    outer=np.r_[[[0.,height(Z0),Z0],[0.,height(Z1),Z1]],
                [[x-.4,y+.11,q] for x,y,q in top[::-1]]]
    source_deck_with_hole(model,stage,outer,deck_exit,height,FLOOR,STEEL)
    upper_outline=deck_exit[::2]
    upper_inner=angular_seat(model,stage,upper_outline,b,axis,.44,-axis,passage=(a,b,.182))
    for x in (2.17,3.08):
        zz=129.62;yy=height(zz)
        face=np.array([[x-.11,yy,zz-.31],[x+.11,yy,zz-.31],[x+.11,yy,zz],[x-.11,yy,zz]])
        slab(model,stage,ANCHOR,face,[0.,.18,0.],LINER)
    model.seams['bow_lower'].extend(r[k].tolist())
    model.seams['bow_rim'].extend(top.tolist())
    model.seams['bow_deck_rim'].extend(outer[2:].tolist())
    model.seams['bow_forward_boundary'].extend(r[k:,-1].tolist())
    model.seams['bow_aft_boundary'].extend(r[k:,0].tolist())
    model.details['bow_surfaces']=dict(source_triangles=len(raw),paired=pairs,flat_fan_nodes=merged,
                                      fan_approximation_m=worst)
    return dict(pipe=channel, mouth=mouth.tolist(), exit=exit.tolist(), rings=[inner.tolist(),upper_inner.tolist()],
                mouth_axis_inward_adjustment_m=offset, circular_mouth=collar, circular_deck_rim=deck_rim,
                circular_deck_opening=deck_exit.tolist())


def split_border(face, axis, value, across, control):
    result=[]
    for a,b in zip(face,np.roll(face,-1,axis=0)):
        result.append(a)
        if abs(a[axis]-value)>1.e-6 or abs(b[axis]-value)>1.e-6 or abs(b[across]-a[across])<1.e-7:
            continue
        fractions=(control-a[across])/(b[across]-a[across])
        result.extend(a+(b-a)*t for t in sorted(fractions) if 2.e-6<t<1.-2.e-6)
    pivot=next((i for i,p in enumerate(result) if abs(p[axis]-value)>1.e-6),0)
    return result[pivot:]+result[:pivot]


def stern(model, hull, deck, liner, rows):
    stage='Stern'
    low=rows[0,:,1];front=rows[:,0,1]
    lowest=low[:,2].min();top0=front[-1,1]
    shell_edge=next(loop for loop in edge_loops(hull) if len(loop)==68)
    links=np.stack([shell_edge,np.roll(shell_edge,-1,axis=0)],axis=1)
    at_front=cut(hull,2,AFT+.000001)
    raw_level=links[(links[:,:,2].min(1)<=AFT)&(links[:,:,2].max(1)>=AFT)]
    raw_top=max(crossings(raw_level,2,[AFT],1)[0],default=5.48)

    def shore(zz):
        p=crossings(links,2,[zz],0)[0]; heights=crossings(links,2,[zz],1)[0]
        if len(p):
            i=max(range(len(p)),key=lambda j:(heights[j]>4.8,abs(p[j])))
            return abs(p[i]),heights[i]
        q=shell_edge[np.argmin(abs(shell_edge[:,2]-zz))]
        return abs(q[0]),q[1]

    def warp(p):
        x,y,z=p;sign=np.sign(x); q=p.copy()
        if z<=lowest and y<=1.54001:
            q[2]=lowest
            q[0]=sign*low[-1,0]
            return q
        if abs(y-1.54)<1.e-6:
            q[0]=sign*interpolate_edge(low,2,z)[0]
        if abs(z-AFT)<1.e-6:
            q[0]=sign*interpolate_edge(front,1,y)[0]
        if y>4.90:
            weight=np.clip((y-4.90)/max(.07,raw_top-4.90),0.,1.)*np.clip((z-AFT+2.)/2.,0.,1.)
            q[1]+=weight*(top0-raw_top)
        return q

    raw=[]
    for f in polygons(hull,[(1,1.54,1),(2,AFT,-1)]):
        f=split_border(f,1,1.54,2,low[:,2])
        f=split_border(np.array(f),2,AFT,1,front[:,1])
        raw.extend(triangles([np.array([warp(p) for p in f])]))
    raw,folded,worst=simplify_flat_fans(raw,.007)

    def depth(face):
        normal=unit(np.cross(face[1]-face[0],face[2]-face[0]));c=face.mean(0)
        guide=np.array([np.sign(c[0]),max(0.,c[1]-5.)*.8,-1.24 if c[2]<-135. else -.30])
        return -.103*normal if normal@guide>=0. else .103*normal

    # Tube opening and deck exit come from separate source meshes and share
    # their boundary loops respectively with the stern shell and afterdeck.
    mouth=next(r for r in boundaries(hull) if len(r)==6)
    exit=next(r for r in boundaries(deck) if len(r)==6)
    exit=exit.copy()
    a,b=pipe_centers(mouth,exit,2.60,.249)
    a,offset=recess_pipe_end(hull,a,b,.249,stern=True)
    axis=unit(b-a);channel=pipe(model,stage,a,b,.249)
    collar,_,optical=visible_hawse(model,stage,mouth,a,b,.249)
    raw=clear_bore_faces(raw,a,b,.112,depth,start=-.82-offset)
    raw=clear_bore_faces(raw,*optical,depth,start=-.16)
    bguard=bore_guard(a,b,.102);oguard=bore_guard(*optical)
    pairs=solid_skin(model,stage,raw,core_membership(mouth,a,axis,.005),depth,
                     guard=lambda part:bguard(part) and oguard(part))
    inner=circular_points(a,axis,.249*.5,12)
    # Use the original shell rim path at the stern. Both ends of every wooden
    # fascia panel and steel edge share the same underlying shell station.
    full=next(q for q in edge_loops(deck) if len(q)==36)
    ys0=front[-1,1]+.11
    hull_z=shell_edge[(shell_edge[:,1]>4.9)&(shell_edge[:,2]<=AFT)&(shell_edge[:,2]>=full[:,2].min()),2]
    samples=np.unique(np.round(np.r_[AFT,hull_z,full[(full[:,2]<AFT)&(full[:,0]>=0.),2]],5))[::-1]
    deck_z=[AFT]+[z for z in samples[1:-1] if samples[-1]+.032<z<AFT-.032]
    deck_z=[z for j,z in enumerate(deck_z) if j==0 or deck_z[j-1]-z>.032]+[samples[-1]]

    def roof(z):
        q=crossings(np.stack([full,np.roll(full,-1,axis=0)],axis=1),2,[z],1)[0]
        if z==AFT:
            return ys0
        default=5.565 if z<-135.2 else 5.49
        return max(q,default=default)

    deck_exit,deck_rim=circular_deck_exit(model,stage,exit.mean(0),roof,.349)
    upper_inner=angular_seat(model,stage,deck_exit[::2],b,axis,.249,-axis,passage=(a,b,.105))

    rim=[];planks=[]
    for z in deck_z:
        x,y=shore(z)
        if z==AFT:
            x=front[-1,0]
        x=max(x,.085)
        inside=max(x*.35,x-.4)
        if z< -136.60:
            inside=min(inside,.14)
        rim.append([x,roof(z),z]);planks.append([inside,roof(z),z])
    # Keep the outer rails along the transverse capped stern profile.
    outer=np.r_[np.array(planks),np.array(planks)[::-1]*REFLECT]
    source_deck_with_hole(model,stage,outer,deck_exit,roof,FLOOR,'AA9575',wooden=True)
    for sign in (-1.,1.):
        mult=np.array([sign,1.,1.])
        for x,y,u,v in zip(rim,rim[1:],planks,planks[1:]):
            slab(model,stage,RIM,np.array([x,y,v,u])*mult,[0.,-.11,0.])
    x,y,z=rim[-1];u,v,w=planks[-1]
    if x-u>.025:
        model.details['stern_deck_terminal_wood_halfwidth_m']=u
    for x in (-.37,.37):
        z=-134.54;y=roof(z)
        f=[[x-.071,y,z-.11],[x+.071,y,z-.11],[x+.071,y,z+.11],[x-.071,y,z+.11]]
        slab(model,stage,ANCHOR,f,[0.,.17,0.],LINER)
    model.seams['stern_lower'].extend(low.tolist())
    model.seams['stern_join'].extend(front.tolist())
    model.details['stern_surfaces']=dict(source_triangles=len(raw),paired=pairs,flat_fan_nodes=folded,
                                        fan_approximation_m=worst)
    return dict(pipe=channel, mouth=mouth.tolist(), exit=exit.tolist(),rings=[inner.tolist(),upper_inner.tolist()],
                mouth_axis_inward_adjustment_m=offset,circular_mouth=collar,circular_deck_rim=deck_rim,
                circular_deck_opening=deck_exit.tolist())


def clear_ends(model):
    # Freeze the actual source save's other waterline, shaft, armor and deck
    # members. The stern patch is bounded by the exact V5 transverse join.
    previous=json.loads((V5/'Build.json').read_text(encoding='utf8'))
    prev_aft={i for group,i in previous['added']['Stern'] if group in (HULL,FLOOR,DECK,RIM)}
    previous6=json.loads((HERE.parent/'schlieffen_v6/Build.json').read_text(encoding='utf8'))
    prev_aft.update(i for group,i in previous6['added']['Stern'] if group in (HULL,FLOOR,DECK,RIM))
    for i in prev_aft & model.by_id.keys():
        v,f=model.meshes[i]
        if v[:,1].min()>=1.5399 and v[:,2].max() <= AFT+.0002:
            model.deleted.add(i)


def sloped_belt(model, hull):
    ids=model.original_groups[HULL]
    print('Sloped shell band')
    green={i for i in ids if model.by_id[i].find('color').get('hex').upper() in ('00FF00','00FF00FF')}
    original=np.concatenate([model.meshes[i][0] for i in green]);minz,maxz=original[:,2].min(),original[:,2].max()
    y0,y1=2.81,3.0775
    raw_stations=np.unique(np.round(original[:,2],4))
    upper_stations=[]
    for i in ids:
        if i in model.deleted or model.meshes[i] is None:
            continue
        u=model.meshes[i][0]
        if u[:,1].min()>=y1-.00012:
            upper_stations.extend(u[np.abs(u[:,1]-y1)<.00012,2])
    zz=np.array([z for z in raw_stations if np.min(abs(np.array(upper_stations)-z))<.00015])
    targets=np.array([cross_x(hull,y1,z) for z in zz])
    # Adjacent upper shell vertices had a 0.11–0.13 m inset. The belt takes
    # source stations, and the adjacent face's bottom edge takes the same line.
    belt_row=[]; upper_row=[]
    for i in ids:
        if i in model.deleted or model.meshes[i] is None:
            continue
        old=model.meshes[i][0]
        mask=(old[:,2]>=minz-.00012)&(old[:,2]<=maxz+.00012)&(abs(old[:,1]-y1)<.00012)
        if not mask.any():
            continue
        v=old.copy();v[mask,0]=np.sign(v[mask,0])*np.interp(v[mask,2],zz,targets)
        model.modify(i,v,SHELL if i in green else None)
        entry=(i,np.round(v[mask],5).tolist())
        if old[:,1].min()>=y1-.00012:
            upper_row.append(entry)
        else:
            belt_row.append(entry)
    assert green <= model.replaced.keys()
    model.details['green_belt']=dict(rebuilt=sorted(green,key=int), lower_y=y0, upper_y=y1,
        stations=np.stack([zz,targets],axis=1).tolist(), belt= belt_row, upper=upper_row)


def sampled_house(model,geometry,levels):
    progress=np.array([.018,.105,.32,.69,.90,.982]);out=[];rows=[]
    for y in levels:
        region=cut(geometry,1,y)
        if not len(region):
            return []
        low=float(region[:,:,2].min());high=float(region[:,:,2].max()); z=low+(high-low)*progress
        spans=crossings(region,2,z,0)
        x=np.array([max(abs(q),default=.06) for q in spans])
        x=np.maximum(x,.085)
        rows.append([[[-a,y,b],[a,y,b]] for a,b in zip(x,z)])
    for lower,upper in zip(rows,rows[1:]):
        for j in range(len(progress)-1):
            q=[lower[j+1],upper[j+1],lower[j],upper[j]]
            try:
                vertices=ordered_cube(q)
            except ValueError:
                continue
            if quality(np.round(vertices,5)):
                out.append(model.add('Upper',UPPER,vertices,STEEL).get('instanceId'))
    return out


def upper_structures(model, objs, verts, primary, bow_rows, stern_deck):
    stage='Upper'
    zbow=bow_rows[-1,:,1,2]; ybow=bow_rows[-1,:,1,1]+.11
    bow_height=lambda z:np.interp(z,zbow,ybow)
    aft_cuts=cut(stern_deck,0,0.0001)
    def stern_height(z):
        return max(crossings(aft_cuts,2,[z],1)[0],default=5.54)

    candidates={}
    for (name,_),faces in objs.items():
        if name.startswith(('gm065_','gm952_')):
            candidates.setdefault(name,[]).append(verts[faces].reshape(-1,3))
    output=[]
    for name in sorted(candidates):
        x=np.concatenate(candidates[name]);lo=x.min(0);hi=x.max(0); c=(hi+lo)*.5
        fore=110.<c[2]<140. and lo[1]>=7.8
        aft=-136.<c[2]<-108. and 5.33<lo[1]<6.2
        if not (fore or aft) or max(hi-lo)>2.8 or hi[1]-lo[1]<.17:
            continue
        old=model.instance
        ht=bow_height(c[2]) if fore else stern_height(c[2])
        base=np.array([c[0],ht-.009,c[2]])
        xz=x[:,[0,2]]-c[[0,2]];_,_,ax=np.linalg.svd(xz,full_matrices=False)
        w,xl=np.ptp(xz@ax.T,axis=0)*.5
        theta=np.array([[w,xl],[-w,xl],[-w,-xl],[w,-xl]])@ax+c[[0,2]]
        face=[[u,base[1],v] for u,v in theta]
        slab(model,stage,UPPER,face,[0.,.14,0.],LINER)
        pole_h=min(.54,max(.21,hi[1]-lo[1]-.16));d=min(.21,max(.14,xl*.51))
        posts=(-.5,.5) if w>xl*1.25 else (0.,)
        for pos in posts:
            a=np.array([c[0],ht+.126,c[2]]);a[[0,2]]+=pos*w*ax[0]
            b=a+[0.,pole_h,0.];model.add_round(stage,a,b,d,d*.83)
            model.add_round(stage,b-[0.,.03,0.],b+[0.,.075,0.],d*1.14,d*1.17)
        output.append(dict(object=name,parts=list(range(old,model.instance))))
    front=primary['midfront_255_0']
    main_funnel=components(next(verts[f] for (n,_),f in objs.items() if n.endswith('midfront_255_1')))
    aft=components(next(verts[f] for (n,_),f in objs.items() if n.endswith('midback_60_1')))
    # Extract shared cross-sections from the actual detached superstructure
    # bodies. The sampled tiers represent main volumes and major deck edges.
    elements=[('bridge_deckhouse',front[2],[7.970,9.44,11.59,13.48,15.19,16.386]),
              ('bridge_tower',front[0],[15.183,17.40,19.92,22.38,24.65,27.716]),
              ('bridge_head',front[3],[27.605,28.46,29.36,30.156]),
              ('forward_funnel_deckhouse',main_funnel[4],[7.988,10.21,12.0,14.46,16.995]),
              ('after_funnel_deckhouse',aft[4],[8.012,10.46,12.48,14.163]),
              ('after_deckhouse',aft[5],[5.55,6.34,7.57,8.768])]
    for name,geometry,levels in elements:
        parts=sampled_house(model,geometry,levels)
        output.append(dict(object=name,source_bounds_m=[geometry.min((0,1)).tolist(),geometry.max((0,1)).tolist()],
                           section_heights_m=levels,parts=parts))
    model.details['upper_source_parts']=output


def material_key(part):
    return (tuple(sorted((k,v) for k,v in part.attrib.items() if k!='instanceId')),
            tuple((e.tag,tuple(sorted(e.attrib.items()))) for e in part
                  if e.tag not in ('position','rotation','scale','vertexData')))


def merge_long_sections(model):
    """Join 701s with the same material/ownership and an actual coincident cut."""
    owners=defaultdict(list)
    for g,ids in model.original_groups.items():
        for i in ids:
            owners[i].append(g)
    merged={};pieces={}
    for i,part in model.by_id.items():
        if i in model.deleted or i in model.replaced or part.get('id')!='701':
            continue
        if not set(owners[i]) <= {HULL,FLOOR,DECK,RIM,WATER}:
            continue
        v,_=model.meshes[i];z=v[:,2].mean()
        # Also remove short original splice slivers at the two midships joints.
        if abs(z) <= 100. and i not in ('326','329','738'):
            if not any(abs(z-p)<6.0 for p in (-93.605,-80.005,-69.338)):
                continue
        if (v[:,2].max()>=Z0-.001 and v[:,2].min()<=Z1+.001
                and (RIM in owners[i] or abs(v[:,1].max()-HAWSE_BOTTOM)<.00014)):
            continue
        if v[:,2].min()<AFT and abs(v[:,1].max()-1.54)<.00014:
            continue
        if v[:4,2].mean()-v[4:,2].mean()<.002:
            continue
        pieces[i]=(v,(tuple(owners[i]),material_key(part)),[i])
    changes=[]
    for _ in range(8):
        by_face=defaultdict(list)
        for i,(v,k,_) in pieces.items():
            by_face[k,tuple(sorted(map(tuple,np.round(v[:4],4))))].append(i)
        used=set(); found=[]
        for i,(a,key,old) in pieces.items():
            if i in used:
                continue
            rear=tuple(sorted(map(tuple,np.round(a[4:],4))))
            for j in by_face[key,rear]:
                if j==i or j in used:
                    continue
                b,_,former=pieces[j]
                if np.linalg.norm(a[4:]-b[:4],axis=1).max()>.00016:
                    continue
                outer=np.r_[a[:4],b[4:]]
                target=outer[:4];origin=outer[4:];u=target-origin
                t=np.einsum('ij,ij->i',a[4:]-origin,u)/np.maximum(1.e-12,np.einsum('ij,ij->i',u,u))
                residual=np.linalg.norm(a[4:]-(origin+t[:,None]*u),axis=1).max()
                if residual>.006 or np.any(t<0.) or np.any(t>1.) or not quality(np.round(outer,5)):
                    continue
                av=ng.volume(a,ng.F)+ng.volume(b,ng.F);nv=ng.volume(outer,ng.F)
                if abs(av-nv)>max(.00075,av*.017):
                    continue
                if ng.convex_error(outer,ng.F)>.012 or max(ng.convex_error(a,ng.F),ng.convex_error(b,ng.F))>.012:
                    continue
                found.append((i,j,outer,key,old+former,float(residual)))
                used.update((i,j));break
        if not found:
            break
        for i,j,v,key,old,error in found:
            pieces[i]=(v,key,old);del pieces[j]
            model.deleted.add(j)
            changes.append((i,j,error));merged[i]=v
            merged.pop(j,None)
    for i,v in merged.items():
        model.modify(i,v)
    model.details['merged_existing_sections']=changes
    return len(changes)


def thicken_shared_tip_cells(model):
    cells={}
    for i in model.original_groups[HULL]:
        if i in model.deleted or model.by_id[i].get('id')!='701':
            continue
        e=model.replaced.get(i,model.by_id[i])
        if e.get('ignorePhysics')!='true':
            cells[i]=ng.mesh(e)[0]
    changed=set();moves=[]
    for _ in range(3):
        pending=[i for i,v in cells.items() if gauge(v)<.02003 and abs(v[:,2].mean())>100.]
        if not pending:
            break
        for i in pending:
            v=cells[i]; t=v[ng.F];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);mag=np.linalg.norm(n,axis=1)
            n=n[mag>1.e-6]/mag[mag>1.e-6,None];w=np.ptp(v@n.T,axis=0);k=int(w.argmin())
            if w[k]>=.02003:
                continue
            axis=n[k]; shift=np.zeros_like(v)
            key=v@axis;shift=np.outer((key-key.mean())*(.0211/w[k]-1.),axis)
            # Paired full-span pieces must stay symmetric about centerline.
            table={}
            for a,delta in zip(v,shift):
                for flip in (REFLECT,np.ones(3)):
                    kk=tuple(np.round(a*flip,4))
                    table.setdefault(kk,[]).append(delta*flip)
            fixes={k:np.mean(x,axis=0) for k,x in table.items()}
            affected={}
            for j,q in cells.items():
                if q[:,2].min()>v[:,2].max()+.001 or q[:,2].max()<v[:,2].min()-.001:
                    continue
                add=np.array([fixes.get(tuple(np.round(x,4)),np.zeros(3)) for x in q])
                if np.any(add):
                    test=np.round(q+add,5)
                    normals=axis_normals(test)
                    if ng.volume(test,ng.F)<=MIN_VOLUME or normals[0,:,2].sum()<=0.:
                        affected={};break
                    affected[j]=test
            if i in affected and gauge(affected[i])>w[k]+.00005:
                cells.update(affected);changed.update(affected)
                moves.append(dict(instance=i,old_width_m=float(w[k]),new_width_m=gauge(affected[i]),
                                  max_shift_m=float(np.linalg.norm(shift,axis=1).max())))
    for i in changed:
        model.modify(i,cells[i])
    model.details['thickened_tip_cells']=moves


def main():
    model=Model();v,objs,primary=source_arrays(); h,d,s,ad,sl=source()
    stations=np.load(STATIONS)
    clear_ends(model)
    right=bow(model,h,d,stations['bow'])
    left=dict(right)
    lookup=model.mirror_701('BowR','BowL')
    r=right['pipe'];a,b=np.array(r['endpoints_m'])*REFLECT
    left['pipe']=pipe(model,'BowL',a,b,r['diameter_m'])
    for k in ('circular_mouth','circular_deck_rim'):
        ref=right[k];a,b=np.array(ref['endpoints_m'])*REFLECT
        left[k]=pipe(model,'BowL',a,b,ref['diameter_m'])
        model.new['BowL'][-1][1].find('color').set('hex','41474B' if k=='circular_mouth' else LINER)
    left['circular_deck_opening']=(np.array(right['circular_deck_opening'])*REFLECT).tolist()
    for k in ('mouth','exit','rings'):
        left[k]=[np.asarray(p).tolist() for p in np.array(right[k])*REFLECT] if k!='rings' else [
            (np.array(loop)*REFLECT).tolist() for loop in right[k]]
    model.details['bow_mirror_ids']=lookup
    rear=stern(model,s,ad,sl,stations['stern'])
    fit_source=np.concatenate([primary['midfront_255_0'][1],h,
            next(v[f] for (n,_),f in objs.items() if n.endswith('bow_1_2'))])
    sloped_belt(model,fit_source)
    upper_structures(model,objs,v,primary,stations['bow'],ad)
    print('Original longitudinal merges',merge_long_sections(model))
    thicken_shared_tip_cells(model)
    print('Removed',len(model.deleted),'updated',len(model.replaced))
    print('Additions', {stage:dict(Counter(g for g,_ in parts)) for stage,parts in model.new.items()})
    candidate,*counts=model.write(FINAL)
    print(candidate.name,*counts)
    (HERE/'Build.json').write_text(json.dumps(dict(input=sha(INPUT),candidate=sha(candidate),filename=candidate.name,
        removed=sorted(model.deleted,key=int),modified=sorted(model.replaced,key=int),regions=dict(BowR=right,BowL=left,Stern=rear),
        added={stage:[(g,p.get('instanceId')) for g,p in rows] for stage,rows in model.new.items()},
        exposed_faces=model.surface,seams=model.seams,details=model.details),ensure_ascii=False,indent=2), encoding='utf8')


if __name__=='__main__':
    main()

