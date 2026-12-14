import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon, box, set_precision
from shapely.ops import unary_union

from refit import (D, INPUT, STACKS_DONE, FINAL, Revision, read_path, verts, ng, base, seam_distance,
                   make_child, memberships, color, save_report, hash_bytes, OBJ)
from survey import source_hull, source_platforms
from decks import construct, cut, polygon_parts
from interfaces import survey_mesh, seatings


def slab(plan, bottom, top):
    for v in construct(set_precision(plan,0.),bottom):
        v[[2,3,6,7],1] = top
        yield v


def lay(r, plan, bottom, top, template, reuse=(), paint=None):
    owner = r.parts[template]
    result = []
    for n, v in enumerate(slab(plan,bottom,top)):
        iid = reuse[n] if n<len(reuse) else r.next_id
        material = paint or color(owner)
        p = make_child(owner,iid,v,material)
        if iid in r.parts:
            r.edits[iid] = p
        else:
            r.add(p,memberships(r,template))
        result.append(iid)
    r.removed.update(reuse[len(result):])
    return result


def symmetric(edges):
    return Polygon(edges + [(-x,z) for x,z in reversed(edges)])


def section(meshes, ids, elevation):
    return unary_union([cut(meshes[i][0],elevation) for i in ids])


def forward(r,m):
    # Between the two side decks the existing roof ends 199 mm lower.
    # Clip only the finish around the tower and the forward deckhouse.
    plate = box(-4.499,26.2165,4.499,39.678)
    core = lay(r,plate,14.979,15.178,270542)
    walls = [62001,11975,11976,11977,11978]
    obstruction = section(m,walls,15.194).simplify(.00008)
    wood = plate.difference(obstruction).simplify(.00008)
    planks = lay(r,wood,15.178,15.206,270546)
    for i in (270539,270540):
        v = verts(r.parts[i])
        v[:,2] += .00032
        r.mesh(i,v)
    for i in (270233,270234):
        v = verts(r.parts[i])
        v[v[:,2]<26.2,2] = 26.2165
        r.mesh(i,v)
    # Align trim to the existing chamfered shoulder where the stair turns.
    v = verts(r.parts[270546])
    v[v[:,2]>26.,0] = np.sign(v[v[:,2]>26.,0])*4.499
    r.mesh(270546,v)
    return [(plate,core,15.07),(wood,planks,15.19)]


def aft(r,m):
    # Use the actual inner edges of the coamings, keeping the two stair landings.
    stern = box(-3.723,-34.4355,3.723,-32.3175)
    base_ids = lay(r,stern,12.578,12.746,270543,[270543],"707B7F")
    notch = box(-1.5165,-34.455,1.5165,-34.4355)
    fill = lay(r,notch,12.578,12.778,270543,paint="707B7F")
    a = symmetric([(3.723,-32.3175),(5.0775,-28.1235)])
    b = box(-4.499,-28.1235,4.499,-22.3245)
    c = symmetric([(5.9835,-22.3245),(4.4895,-20.3385)])
    target = unary_union([a,b,c])
    base_ids2 = lay(r,target,12.578,12.746,270543,paint="707B7F")
    mast = cut(m[9609][0],12.76)
    wood = target.difference(mast).simplify(.0001)
    finish = lay(r,wood,12.746,12.778,270544,list(range(273958,273974)))
    # At each landing a 3 mm longitudinal step interrupted the wooden surface.
    for i in [270263,270264]:
        v = verts(r.parts[i])
        v[v[:,2]<-27.53,2] = -27.534
        r.mesh(i,v)
    return [(stern,base_ids,12.67),(notch,fill,12.70),
            (target,base_ids2,12.64),(wood,finish,12.76)]


def tower(r):
    # Rebuild to the actual wall chain. The old peripheral fillers continued
    # past the parapet, and the simplified and original wall sets overlapped.
    r.removed.update([270534,270535,270547,*range(274012,274058)])
    points = []
    for i in range(62033,62054,2):
        v = verts(r.parts[i])
        line = v[np.isclose(v[:,1],29.064405,atol=.00001)][:,[0,2]]
        a,b = line[line[:,1].argsort()]
        if points:
            assert np.linalg.norm(points[-1]-a)<.001
        else:
            points.append(a)
        points.append(b)
    plan = symmetric([tuple(v) for v in points])
    assert plan.is_valid
    floor_ids = [270536,62235,62236,270537,62238,62239,62240,62241,270312,270313,270538,62245]
    steel = lay(r,plan,27.579,27.778,12335,list(range(12335,12347)))
    wood = lay(r,plan,27.778,27.806,62238,floor_ids)
    return [(plan,steel,27.69),(plan,wood,27.79)]


def rail(r, a, b, level):
    a,b = np.array(a),np.array(b)
    delta = b-a
    p = ET.fromstring(ET.tostring(r.parts[270094]))
    x,z = (a+b)*.5
    p.find('position').attrib.update(x=str(round(x,7)),y=str(level),z=str(round(z,7)))
    p.find('rotation').set('y',str(round(np.degrees(np.arctan2(delta[0],delta[1]))%360,7)))
    p.find('scale').attrib.update(x='0.6',y='0.81838045',z=str(round(np.linalg.norm(delta)/2.0,7)))
    return r.add(p,memberships(r,270094))


def wings(r,source):
    plans = []
    # Match the rounded lobes and the levered walkway's support line in the OBJ.
    r.removed.update([270091,270094])
    rails = []
    for s,base_id,wood_ids in [(-1,10059,[62188,62189,62191,62193]),(1,10063,[62197,62198,62200,62202])]:
        base_plan = Polygon(source[269 if s<0 else 270][1].exterior)
        top = source[271 if s<0 else 272][1]
        ids = lay(r,base_plan,20.588,20.729,10064,list(range(base_id,base_id+4)))
        woods = lay(r,top,20.729,20.757,62197,wood_ids)
        plans += [(base_plan,ids,20.662),(top,woods,20.744)]
        # Two straight sections of the original lower coaming carry each wing.
        support = [(3.222,22.5645),(3.6405,23.3625),(3.9555,24.342)]
        ends = []
        for x,z in support:
            # Seat the coaming in the 55 mm band between the steel edge and wood.
            edge = sorted([(x*s,z),((x-.055)*s,z)])
            ends.append(np.array([[a,h,b] for h in (19.978,20.588) for a,b in edge]))
        for end1,end2 in zip(ends,ends[1:]):
            item = make_child(r.parts[62045],r.next_id,np.vstack((end2,end1)),"6B777B")
            r.add(item,("0",))
        line = [(4.220,22.586),(3.254,22.586),(3.254,23.738),(3.641,24.309),
                (4.615,24.309),(4.615,22.948)]
        points = [(s*x,z) for x,z in line]
        if s<0:
            points.reverse()
        for a,b in zip(points,points[1:]):
            rails.append(rail(r,a,b,20.729))
    return plans,rails


def run():
    r = Revision(STACKS_DONE)
    original = read_path(D.parent/'schlieffen_v37/Schlieffen_V37.na')[1]
    marked = [i for i,p in r.parts.items() if color(p)=='00FF00']
    assert len(marked)==30
    m = survey_mesh(r.parts)
    src = list(source_platforms(source_hull()))
    repairs = {'fore':forward(r,m),'aft':aft(r,m),'tower':tower(r)}
    repairs['wings'],rails = wings(r,src)
    # Clear the inspection colors using the pre-marking materials for each group.
    for i in marked:
        if i in r.removed or i in r.edits:
            continue
        part = ET.fromstring(ET.tostring(r.parts[i]))
        part.find('color').attrib.update(original[i].find('color').attrib)
        r.edits[i] = part
    for i,p in r.parts.items():
        if color(p)=='FF0000':
            part = ET.fromstring(ET.tostring(p))
            part.find('color').set('hex','6B777B')
            r.edits[i] = part
    parts = r.commit(FINAL)
    mesh = survey_mesh(parts)
    checks = {}
    for key,plans in repairs.items():
        checks[key] = []
        for plan,ids,h in plans:
            actual = section(mesh,ids,h)
            missed = plan.difference(actual.buffer(.001)).area
            excess = actual.difference(plan.buffer(.001)).area
            assert max(missed,excess)<.000001,(key,h,missed,excess)
            checks[key].append(dict(y=h,area=plan.area,pieces=len(ids),missing_over_1mm=missed))
    assert not [i for i,p in parts.items() if color(p) in ('FF0000','00FF00')]
    for i in rails:
        assert parts[i].get('ignorePhysics')=='true'
    save_report(r,FINAL,marked_ids=marked,local_checks=checks,wing_rails=rails,
                source_obj_sha256=hash_bytes(OBJ.read_bytes()),forward_701=sum(p.get('id')=='701' for p in parts.values()))


if __name__=='__main__':
    run()
