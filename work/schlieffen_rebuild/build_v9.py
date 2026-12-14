import json
from collections import Counter
import xml.etree.ElementTree as ET

import numpy as np

import build_rebuild as v8
from build_rebuild import ANCHOR, ANCHOR_BODY, BLUE, DECK, FLOOR, HULL, RIM, SHELL, SHANK, WATER
from build_rebuild import attach_annulus, basis, circular_points, houserow, level_color, pipe, unit
from build_v7 import panel_vertices, solid_skin, source_deck_with_hole, split_border
from mesh_patch import edge_loops, polygons, simplify_flat_fans, source, triangles
from sections import crossings
from survey_rebuild import GAME, HERE, OBJ, ROOT, ng, resolved, sha


OUT = ROOT / 'outputs/Schlieffen_V9'
BASE = GAME / v8.FINAL.name
FILE = OUT / '施里芬_船体阶段1_V9_圆收与锚窝.na'
REFLECT = np.array([-1., 1., 1.])
MIRROR = [0, 2, 1, 3, 4, 6, 5, 7]
BOW_BOUNDS = (128.5, 136.45)
STERN_JOIN = -132.90
BOW_LOW, STERN_LOW = 4.28, 1.54


def along(points, axis, value):
    table = np.asarray(points)
    table = table[np.argsort(table[:, axis])]
    return np.array([np.interp(value, table[:, axis], c) for c in table.T])


def plane_fit(points, facing):
    _, _, fit = np.linalg.svd(points - points.mean(0))
    n = fit[-1]
    return n if n @ facing > 0 else -n


class FairEnd(v8.End):
    def __init__(self, model, hull, deck, join, sign):
        super().__init__(model, hull, deck, join, sign)
        self.lower = self.rows.copy()
        self.rows = [self.fair(row.copy(), y, j == len(self.levels)-1)
                     for j, (row, y) in enumerate(zip(self.rows, self.levels))]
        self.deck_nodes = self.rows[-1][:, 1].copy()

    def fair(self, row, y, deck):
        if self.sign > 0:
            if y >= BOW_LOW-.00001:
                start, stop = BOW_BOUNDS[1], row[7,1,2]
                for k, t in ((5,.34),(6,.70)):
                    z = start+(stop-start)*t
                    yy = self.top_level(z) if deck else y
                    row[k] = np.array([self.width(z, yy, edge=deck), yy, z]) * [REFLECT, np.ones(3)]
                for k, z in zip((2, 3, 4), (BOW_BOUNDS[0], 131.5, BOW_BOUNDS[1])):
                    yy = self.top_level(z) if deck else y
                    row[k] = np.array([self.width(z, yy, edge=deck), yy, z]) * [REFLECT, np.ones(3)]
            if y >= 1.04-.00001:
                a, b, tip = row[7, 1], row[8, 1], row[-1, 1]
                x0 = a[0]
                length = tip[2] - a[2]
                slope = (b[2]-a[2]) / max(.01, a[0]-b[0])
                m = np.clip(slope*x0/length, 1.1, 2.05)
                def round_point(q):
                    z = tip[2] - length*((3.-m)*q*q+(m-2.)*q*q*q)
                    return np.array([x0*q, self.top_level(z) if deck else y, z]) * [REFLECT, np.ones(3)]
                # Short flanks share the same quadratic nose in each sloping course.
                q_tip = .057 / x0
                finer = [.79, .58, .37, .19, q_tip]
                row = np.concatenate([row[:8], [round_point(q) for q in finer]])
        else:
            if y >= STERN_LOW-.00001:
                for k, z in enumerate(np.linspace(STERN_JOIN,row[-1,1,2],6)[:-1],5):
                    yy = self.top_level(z) if deck else y
                    row[k] = np.array([self.width(z, yy, edge=deck), yy, z]) * [REFLECT, np.ones(3)]
        return np.round(row, 5)

    def regular(self):
        model = self.model
        for k, (low, high) in enumerate(zip(self.levels, self.levels[1:])):
            group, color = level_color(low, high)
            if low < 1.0399:
                # The original underwater courses keep their full-height construction.
                bottom, top = self.lower[k:k+2]
                if self.sign > 0 and high >= 1.0399:
                    self.water_transition(group, color, bottom, top)
                    continue
                for j in range(len(bottom)-1):
                    a, b = houserow((bottom[j],top[j])), houserow((bottom[j+1],top[j+1]))
                    model.add(self.tag,group,np.r_[b,a] if self.sign>0 else np.r_[a,b],color)
                continue
            bottom, top = self.rows[k:k+2]
            for j in range(len(bottom)-1):
                if self.sign > 0 and low >= BOW_LOW-.00001 and 2 <= j < 4:
                    continue
                if self.sign < 0 and low >= STERN_LOW-.00001 and j >= 5:
                    continue
                for s, i in ((-1,0), (1,1)):
                    face = [bottom[j,i],bottom[j+1,i],top[j+1,i],top[j,i]]
                    depth=[-s*.135,0.,0.]
                    if panel_vertices(face,depth) is not None:
                        model.plate(self.tag,group,face,depth,color)
                    else:
                        for tri in ((0,1,2),(0,2,3)):
                            model.plate(self.tag,group,np.asarray(face)[list(tri)],depth,color)
            if self.sign > 0 or low < STERN_LOW-.00001:
                model.plate(self.tag,HULL,[bottom[-1,0],bottom[-1,1],top[-1,1],top[-1,0]],
                            [0.,0.,-self.sign*.135],SHELL)

    def water_transition(self, group, color, bottom, top):
        model = self.model
        top_new = self.rows[np.argmin(abs(self.levels-1.04))]
        for j in range(7):
            a = houserow((bottom[j],top[j])); b = houserow((bottom[j+1],top[j+1]))
            model.add(self.tag,group,np.r_[b,a],color)
        d = top_new[-1,1,2] - top_new[7,1,2]
        ends = (top_new[7:,1,2]-top_new[7,1,2])/d
        for j in range(len(ends)-1):
            a, b = [houserow((along(bottom[7:,1],2,bottom[7,1,2]+f*(bottom[-1,1,2]-bottom[7,1,2])) *
                            [REFLECT,np.ones(3)],top_new[7+i])) for i,f in ((j,ends[j]),(j+1,ends[j+1]))]
            model.add(self.tag,group,np.r_[b,a],color)

    def roof(self, z):
        return along(self.deck_nodes, 2, z)[1]+.11

    def plates(self, openings):
        bow = self.sign > 0
        ends = (128.50,134.55) if bow else (-136.42,-133.55)
        nodes = np.unique(np.round(np.r_[self.deck_nodes[:,2],ends],5))[::self.sign]
        def line(z, inner=False):
            x, y, _ = along(self.deck_nodes, 2, z)
            return np.array([x-min(.40,.58*x) if inner else x,y+.11,z])
        for za, zb in zip(nodes, nodes[1:]):
            for sign in (1.,-1.):
                poly = np.array([line(za,True),line(zb,True),line(zb),line(za)])
                self.model.plate(self.tag,RIM,poly*[sign,1,1],[0,-.11,0],SHELL)
            if ends[0] <= min(za,zb) and max(za,zb) <= ends[1]:
                continue
            q, s = line(za,True), line(zb,True)
            wood = not bow or max(za,zb) <= ends[0]
            self.model.plate(self.tag,DECK if wood else FLOOR,[q,q*REFLECT,s*REFLECT,s],
                             [0.,-.11,0.],v8.WOOD if wood else v8.STEEL,wooden=wood)
        outline = np.array([line(z,True) for z in nodes if ends[0] <= z <= ends[1]])
        if bow:
            end_points = np.array([[0,self.roof(z),z] for z in ends])
            for sign, opening in zip((1.,-1.),openings):
                source_deck_with_hole(self.model,self.tag,np.r_[end_points,outline[::-1]*[sign,1,1]],
                                      opening,self.roof,FLOOR,v8.STEEL)
        else:
            source_deck_with_hole(self.model,self.tag,np.r_[outline,outline[::-1]*REFLECT],openings[0],
                                  self.roof,FLOOR,v8.WOOD,wooden=True)


def borrow_v8(model):
    old = json.loads((HERE/'Build.json').read_bytes())
    if sha(BASE) != old['final']:
        raise ValueError('V8 changed on disk')
    # Prior input supplies the exact established midship splice controls. V8
    # supplies all original parts and metadata that actually go into the file.
    v8p, v8g, _ = resolved(BASE)
    ends = {i for k in ('Bow','Stern') for _,i in old['added'][k]}
    return old, v8p, v8g, ends


def seat(end, bow, liner):
    perimeter = next(q for q in edge_loops(liner) if len(q)==16 and q[:,1].mean()<3.) if not bow else None
    if bow:
        # Center and slope of the actual lower throat in the side wall.
        from anchor_probe import boundaries
        perimeter = next(q for q in boundaries(end.hull) if len(q)==8 and q[:,0].mean()>0.)
    facing = np.array([1.,0.,0.]) if bow else np.array([0.,0.,-1.])
    center = perimeter.mean(0)
    out = plane_fit(perimeter,facing)
    top = np.array([2.5836,0,131.7168] if bow else [0,0,-135.5255])
    top[1] = end.roof(top[2])
    axis = unit(top-center)
    return perimeter, center, out, top, axis


def openings(end, bow, liner):
    perimeter, center, normal, top, axis = seat(end,bow,liner)
    if bow:
        center += np.array([.085,.17,-.12])
    else:
        center += np.array([0.,.08,.065])
    axis = unit(top-center)
    inward = unit(-normal+axis*.68)
    tube_d = .575 if bow else .482
    lip_d = .98 if bow else .74
    sh = tube_d/2.
    start = center+axis*(.75 if bow else .49)
    end_pt = top-axis*((sh*np.sqrt(1-axis[1]**2)+.025)/axis[1])
    hole = circular_points(top,axis,sh+.047,12)
    hole -= np.outer((hole[:,1]-top[1])/axis[1],axis)
    hole[:,1] = [end.roof(q) for q in hole[:,2]]
    return dict(perimeter=perimeter, center=center, normal=normal, top=top, axis=axis, inward=inward,
                tube_d=tube_d, lip_d=lip_d,start=start, end_pt=end_pt,hole=hole)


def shell_bow(end, fit):
    z0,z1=BOW_BOUNDS
    k = int(np.argmin(abs(end.levels-BOW_LOW)))
    lower = end.rows[k][2:5,1];upper=end.deck_nodes[2:5]
    sides = [r[j,1] for r in end.rows[k:] for j in (2,4)]
    left, right = np.asarray(sides)[::2], np.asarray(sides)[1::2]
    raw=[]
    for a,b in zip(upper,upper[1:]):
        slope = (b[1]-a[1])/(b[2]-a[2]); const = a[1]-slope*a[2]
        matrix = np.array([[1.,0.,0.],[0.,1.,0.],[0.,-slope,1.]])
        cut = polygons(end.hull@matrix,[(0,1.,1),(2,a[2],1),(2,b[2],-1),
                                        (1,const+.065,-1)])
        for f in cut:
            for p in polygons(np.array(list(triangles([f@np.linalg.inv(matrix)]))),[(1,BOW_LOW,1)]):
                for z, tab in ((z0,left),(z1,right)):
                    p = np.asarray(split_border(p,2,z,1,tab[:,1]))
                p = np.asarray(split_border(p,1,BOW_LOW,2,lower[:,2]))
                for j,q in enumerate(p):
                    x,y,z=q;roof=along(upper,2,z)
                    if abs(y-BOW_LOW)<1.e-6:
                        p[j]=along(lower,2,z)
                    elif abs(z-z0)<.00001 or abs(z-z1)<.00001:
                        p[j]=along(left if abs(z-z0)<.00001 else right,1,y)
                    elif abs(y-roof[1]-.065)<.00002 and x>roof[0]-.38:
                        p[j]=roof
                raw.extend(triangles([p]))
    return source_skin(end, fit, raw, bow=True)


def shell_stern(end, fit):
    k = int(np.argmin(abs(end.levels-STERN_LOW)))
    low = end.rows[k][5:,1]
    front = np.array([r[5,1] for r in end.rows[k:]])
    border = max(edge_loops(end.hull), key=len)
    sheer = np.stack([border,np.roll(border,-1,axis=0)],axis=1)
    raw=[]
    for f in polygons(end.hull,[(2,STERN_JOIN,-1),(1,STERN_LOW,1)]):
        p = np.asarray(split_border(f,1,STERN_LOW,2,low[:,2]));p=np.asarray(split_border(p,2,STERN_JOIN,1,front[:,1]))
        for j,(x,y,z) in enumerate(p.copy()):
            sign=-1. if x<0. else 1.
            if abs(y-STERN_LOW)<1.e-6:
                point=along(low,2,z); point = point if z>=low[-1,2] else low[-1].copy()
                point[0] = min(abs(x),point[0]) if z<=low[-1,2] else point[0]
                p[j]=point*[sign,1,1]
            elif abs(z-STERN_JOIN)<1.e-6:
                p[j]=along(front,1,y)*[sign,1,1]
            elif y>5.2:
                # Bring the source sheer down to the matching deck edge. Fade
                # this correction away before the turn of the counter.
                ref = max(crossings(sheer,2,[z],1)[0], default=5.70)
                pos = along(end.deck_nodes,2,z)
                t = np.clip((y-5.2)/max(.16,ref-5.2),0.,1.)
                p[j,1] += t*(pos[1]-ref)
    
        raw.extend(triangles([p]))
    return source_skin(end,fit,raw,bow=False)


def source_skin(end,fit,raw,bow):
    from build_v7 import bore_guard, clear_bore_faces

    model=end.model; stage=end.tag
    center, inward, axis = [fit[q] for q in ('center','inward','axis')]
    radius=fit['lip_d']*.45
    r=fit['tube_d']*.45
    raw, nodes, err = simplify_flat_fans(raw, .016)
    raw_center=np.asarray(raw).mean(1)
    source_bowl = np.linalg.norm((raw_center-center)[:,1:],axis=1)<2.15 if bow else np.linalg.norm(raw_center-center,axis=1)<.85

    def depth(face):
        if bow:
            return np.array([-.090,0.,0.])
        mid=face.mean(0)
        return -unit(np.array([mid[0]*.42,0.,-1.]))*.097

    def group(face):
        q=face.mean(0)-center
        if bow:
            return ANCHOR if abs(q[1])<1.76 and abs(q[2])<1.45 and face.mean(0)[0]<3.36 else HULL
        return ANCHOR if np.linalg.norm(q)<.86 else HULL

    # Cut round only at the three original outlets, through actual retained
    # source facets. Its centerline is checked against the separate long liner.
    wall_a = center-inward*.67
    wall_b = center+inward*.62
    shell = clear_bore_faces(raw,wall_a,wall_b,radius+.002,depth,start=-.04)
    shell = clear_bore_faces(shell,center,fit['end_pt'],r*.97,depth,start=-.035)
    guard_wall=bore_guard(wall_a,wall_b,radius*.95)
    guard_axis=bore_guard(center,fit['end_pt'],r*.90)
    paired=solid_skin(model,stage,shell,group,depth,guard=lambda p:guard_wall(p) and guard_axis(p))
    return dict(input_triangles=len(raw)+2*nodes,simplified_triangles=len(raw),source_bowl_triangles=int(source_bowl.sum()),
                paired=paired, simplification_limit_m=err)


def anchor_parts(end,fit):
    model=end.model;stage=end.tag
    p,n,u,v = [fit[q] for q in ('center','normal','axis','inward')]
    r=fit['tube_d']*.5
    w=fit['lip_d']*.5
    lip=pipe(model,stage,p-v*.047,p+v*.073,w*2.)
    model.new[stage][-1][1].find('color').set('hex','525B62')
    shaft=pipe(model,stage,fit['start'],fit['end_pt'],r*2.)
    model.new[stage][-1][1].find('color').set('hex',BLUE)
    leads=v8.hollow_turn(model,stage,p+v*.069,v,w*.969,fit['start'],u,r*.990)
    top=attach_annulus(model,stage,fit['hole'],fit['end_pt'],u,r*.981,-u*.085,BLUE)
    config=dict(lip=lip,pipe=shaft,exit=fit['hole'].tolist(),mouth=fit['perimeter'].tolist(),normal=n.tolist(),
                axis=u.tolist(),p=p.tolist(),side=1 if end.sign>0 else 0,lead_ids=leads,chain=top)
    v8.install_anchor(model,stage,config)
    return config


def mirrored(model, entries):
    ids = {}
    for group, p in entries:
        if p.get('id')!='701':
            continue
        v,_=ng.mesh(p)
        new=model.add('Bow',group,(v*REFLECT)[MIRROR],p.find('color').get('hex'))
        ids[p.get('instanceId')]=new.get('instanceId')
    return ids


def main():
    model=v8.Ship()
    old, before, groups, remove=borrow_v8(model)
    model.instance=max(map(int,before))+1
    h,d,s,f,liner=source()
    bow=FairEnd(model,h,d,116.,1);stern=FairEnd(model,s,f,-114.,-1)
    fits={}; patch={}
    for end, is_bow, key in ((bow,True,'BowR'),(stern,False,'Stern')):
        end.regular()
        fit=openings(end,is_bow,liner)
        ends=[fit['hole']]
        if is_bow:
            ends.append(fit['hole']*REFLECT)
        end.plates(ends)
        start=len(model.new[end.tag]); e_start=len(model.exposed[end.tag]);
        patch[key] = shell_bow(end,fit) if is_bow else shell_stern(end,fit)
        patch[key]['ids']=[p.get('instanceId') for _,p in model.new[end.tag][start:]]
        if is_bow:
            mirror=mirrored(model,model.new[end.tag][start:].copy())
            model.exposed['Bow'] += [(group,mirror[i],(np.asarray(face)*REFLECT).tolist())
                                     for group,i,face in model.exposed['Bow'][e_start:].copy()]
            patch['BowL'] = patch[key] | {'ids':list(mirror.values())}
        fits[key]=anchor_parts(end,fit)
        if is_bow:
            left = {k:(v*REFLECT if isinstance(v,np.ndarray) else v) for k,v in fit.items()}
            fits['BowL']=anchor_parts(end,left)
            fits['BowL']['side']=-1
    if len(before)-len(remove)+sum(map(len,model.new.values()))>3000:
        raise ValueError('part limit')
    model.root=ET.parse(BASE).getroot();model.deleted=remove;model.replaced={}
    v8.OUTPUT=OUT;v8.FINAL=FILE
    count=model.export()
    model.root.find('ship').set('description','施里芬 V9 · 圆艏、艉柱与三处锚窝')
    ET.ElementTree(model.root).write(FILE,encoding='utf-8',xml_declaration=True)
    if model.details.get('small_source_facets'):
        print('Small facets',[(k,len(v)) for k,v in model.details['small_source_facets'].items()])
    result=dict(baseline=sha(BASE),file=FILE.name,final=sha(FILE),source=sha(OBJ),parts=count,
        removed=sorted(remove,key=int),borders=old['borders'],apertures=fits,exposed=model.exposed,details=model.details,
        patches=patch,added={k:[(g,e.get('instanceId')) for g,e in ps] for k,ps in model.new.items()})
    (OUT/'Build.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('Total',count,'stages',{key:dict(Counter(g for g,_ in batch)) for key,batch in model.new.items()})
    print('patches',{k:{n:c for n,c in v.items() if n!='ids'} for k,v in patch.items()})


if __name__=='__main__':
    main()
