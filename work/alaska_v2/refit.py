from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from survey import D, INPUT, V1, get_parts, native, np, world_by_id
from fair_fit import fair_underwater

MODEL=D/"Alaska_Hull_V2.na"
F=native.F
REAR_COARSE_STATIONS=(0,1,2,8)
REAR_COARSE_CAP=8
THICKNESS=.05
WATER_RED_BEFORE="8C3432"
WATER_RED="702A28"


def id_for(i,r):
    return 1+21*i+r


def marked_grid(world):
    nodes=defaultdict(list)
    for i in range(63):
        for r in range(21):
            v=world[id_for(i,r)]
            for p,q in (((i+1,r+1),0),((i+1,r),2),((i,r+1),4),((i,r),6)):
                nodes[p].append(v[q])
    grid=np.array([[np.mean(nodes[i,r],axis=0) for r in range(22)] for i in range(64)])
    assert all(np.linalg.norm(grid[key]-q,axis=-1).max()<.001 for key,q in nodes.items())
    return grid


def rings(alo,ahi,blo,bhi, x_bounds=None):
    controls=[bhi,blo,ahi,alo]
    if x_bounds is None:
        x_bounds=[(-p[0],p[0]) for p in controls]
    result=[]
    for (_,y,z),(left,right) in zip(controls,x_bounds):
        result.extend([(right,y,z),(left,y,z)])
    v=np.array(result)
    assert native.volume(v,F)>1e-10 and v[:4,2].mean()>v[4:,2].mean()
    return v


def set_world(p,v):
    q=deepcopy(p)
    center=np.round(v.mean(0)).astype(int)
    for ax,x in zip("xyz",center):
        q.find("position").set(ax,str(x))
        q.find("rotation").set(ax,"0")
        q.find("scale").set(ax,"1")
    for k,local in zip(native.PRE,v-center):
        for ax,x in zip("xyz",local):
            q.find("vertexData").set(k+ax,f"{x:.7f}")
    return q


def hull_rail_snap(g):
    # A nonconforming side meets a single plane at the forward end of the
    # merged skeg. Use the same line for each surviving junction on it.
    i=REAR_COARSE_STATIONS[-1]
    r=REAR_COARSE_CAP
    base,top=g[i,0].copy(),g[i,r].copy()
    original=g[i,:r+1].copy()
    f=(original[:,1]-base[1])/(top[1]-base[1])
    g[i,:r+1]=base+f[:,None]*(top-base)
    drift=np.linalg.norm(g[i,:r+1]-original,axis=1).max()
    assert drift < .001,drift
    a,b=REAR_COARSE_STATIONS[-2:]
    for j in range(a+1,b):
        left,right=g[a,r],g[b,r]
        u=(g[j,r,2]-left[2])/(right[2]-left[2])
        target=left+u*(right-left)
        assert np.linalg.norm(target-g[j,r])<.001
        g[j,r]=target


def apply_hull(revised,initial,changed,removed,merged):
    hull_rail_snap(revised)
    for i in range(63):
        for r in range(14):
            pid=id_for(i,r)
            if i<REAR_COARSE_STATIONS[-1] and r<REAR_COARSE_CAP:
                removed.add(pid)
                continue
            if np.max(abs(revised[i:i+2,r:r+2]-initial[i:i+2,r:r+2]))>1e-7:
                changed[pid]=rings(revised[i,r],revised[i,r+1],revised[i+1,r],revised[i+1,r+1])
    for a,b in zip(REAR_COARSE_STATIONS,REAR_COARSE_STATIONS[1:]):
        r=REAR_COARSE_CAP
        pid=id_for(a,0)
        removed.remove(pid)
        changed[pid]=rings(revised[a,0],revised[a,r],revised[b,0],revised[b,r])
        merged[pid]=[id_for(i,j) for i in range(a,b) for j in range(r)]


def as_group_ids(ship):
    return {g.get("name"):list(map(int,g.get("ids").split(","))) for g in ship.findall("partGroups/group")}


def apply_decks(g,world,groups,markers,changed,removed,new):
    hull_top=g[:,21]
    last_strake=g[:,19]
    u=1-THICKNESS/(hull_top[:,1]-last_strake[:,1])
    underside=last_strake+u[:,None]*(hull_top-last_strake)
    blue=sorted(markers["0000FF"])
    walls=groups["Bow bulwark"]
    assert len(walls)==2*len(blue)
    for i in range(63):
        top_a,top_b=hull_top[i:i+2]
        bottom_a,bottom_b=underside[i:i+2]
        pid=id_for(i,20)
        buried=pid in markers["FFFF00"]
        if buried:
            bottom_a,bottom_b=top_a,top_b
            removed.add(pid)
        changed[pid-1]=rings(last_strake[i],bottom_a,last_strake[i+1],bottom_b)
        if buried:
            continue
        if pid not in markers["0000FF"]:
            changed[pid]=rings(bottom_a,top_a,bottom_b,top_b)
            continue

        wall_pair=[walls[blue.index(pid)],walls[blue.index(pid)+len(blue)]]
        pair=np.concatenate([world[k] for k in wall_pair])
        inner_x=[]
        for rows,ref in (([6,7,14,15],top_a),([2,3,10,11],top_b)):
            foot=pair[rows,:]
            assert np.max(np.linalg.norm(foot[:,1:]-ref[1:],axis=1))<.001
            assert max(abs(foot[:,0]).max()-ref[0],0)<.001
            inner_x.append(max(.00055,float(abs(foot[:,0]).min())))
        ax,bx=inner_x
        ab,bb=min(ax,bottom_a[0]-.00055),min(bx,bottom_b[0]-.00055)
        assert min(ax,bx,ab,bb)>0
        controls=[top_b,bottom_b,top_a,bottom_a]
        opening=np.array([bx,bb,ax,ab])
        radii=np.array([q[0] for q in controls])
        changed[pid]=rings(bottom_a,top_a,bottom_b,top_b,[(-w,w) for w in opening])
        for k,bounds in zip(wall_pair,[list(zip(-radii,-opening)),list(zip(opening,radii))]):
            # The lower rail and deck reuse the exact same inboard face.
            new.append((k,rings(bottom_a,top_a,bottom_b,top_b,bounds),pid))

    for pid in groups["Flight deck"]+groups["Raised deck"]:
        v=world[pid].copy()
        support=world[pid-1].copy()
        assert pid-1 in groups["Raised structure"]
        assert np.linalg.norm(v[[2,3,6,7]]-support[[0,1,4,5]],axis=1).max()<.001
        v[[2,3,6,7]]=v[[0,1,4,5]]-[0,THICKNESS,0]
        support[[0,1,4,5]]=v[[2,3,6,7]]
        changed[pid]=v
        changed[pid-1]=support


def build():
    tree,parts=get_parts(INPUT)
    _,original=get_parts(V1/"Alaska_Hull_68.81x.na")
    ship=tree.find("ship")
    start_groups=as_group_ids(ship)
    world=world_by_id(parts)
    grid=marked_grid(world)
    revised=fair_underwater(grid)
    markers={color:{i for i,p in parts.items() if p.find("color").get("hex")==color}
             for color in ["000000","00FF00","FFFF00","0000FF"]}
    assert tuple(map(len,markers.values()))==(64,63,13,19)
    changed,removed,new,merged={},set(),[],{}
    apply_hull(revised,grid,changed,removed,merged)
    apply_decks(grid,world,start_groups,markers,changed,removed,new)
    membership=defaultdict(list)
    for gname,ids in start_groups.items():
        for i in ids:
            membership[i].append(gname)
    for i,old in merged.items():
        assert all(membership[x]==membership[i] for x in old)
    marked_ids=set().union(*markers.values())
    underwater_ids=set(start_groups["Underwater hull"])
    painted=0
    elements=[]
    for i,p in parts.items():
        if i in removed:
            continue
        if i in changed:
            p=set_world(p,changed[i])
        if i in marked_ids:
            p=deepcopy(p)
            p.find("color").set("hex",original[i].find("color").get("hex"))
        if i in underwater_ids and p.find("color").get("hex")==WATER_RED_BEFORE:
            p=deepcopy(p)
            p.find("color").set("hex",WATER_RED)
            painted+=1
        elements.append(p)
    added={}
    for i,(template,v,deck) in enumerate(new,max(parts)+1):
        p=set_world(parts[template],v)
        p.set("instanceId",str(i))
        elements.append(p)
        added[i]={"wall_template":template,"deck":deck}
    group_root=ship.find("partGroups")
    for p in list(ship):
        if p.tag=="part":
            ship.remove(p)
    for i,p in enumerate(elements):
        ship.insert(i,p)
    for g in group_root:
        ids=[i for i in start_groups[g.get("name")] if i not in removed]
        if g.get("name")=="Bow bulwark":
            ids.extend(added)
        g.set("ids",",".join(map(str,ids)))
        if int(g.get("primary")) not in ids:
            g.set("primary",str(ids[0]))
    ship.set("description","Alaska | 68.81x OBJ | V2 solid native hull")
    ET.indent(tree)
    tree.write(MODEL,encoding="utf-8",xml_declaration=True)
    meta=dict(source_input_sha256=sha256(INPUT.read_bytes()).hexdigest(),
              candidate_sha256=sha256(MODEL.read_bytes()).hexdigest(),parts=len(elements),
              markers={k:sorted(v) for k,v in markers.items()},adjusted_vertices=sorted(changed),
              removed=sorted(removed),merged=merged,bow_lower_rail=added,
              underwater_color=dict(before=WATER_RED_BEFORE,after=WATER_RED,parts=painted),
              deck_thickness_m=THICKNESS,original_input_parts=len(parts))
    assert len(elements)<=1500
    (D/"Build.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    np.savez_compressed(D/"grids.npz",before=grid,after=revised)
    print("parts",len(elements),"removed",len(removed),"new",len(added),
          "merge",list(merged),"max fairing",float(abs(revised-grid).max()))


if __name__=="__main__":
    build()
