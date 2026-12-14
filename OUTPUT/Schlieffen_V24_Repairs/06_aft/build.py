"""Repair the aft platform and restore the aft ventilation assembly in the V24 snapshot."""
from collections import defaultdict
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aft_survey import B, H, M, MID, STERN, W, cmp
sys.path.insert(0,str(W/"\u5de5\u4f5c07_5000"))
from audit_na import load_model, signature
from native_geometry import make_round_hull, make_vertex_hull, mesh, ray_hits, volume
from orientation import forward_score, orient

GEOM = {}
CATEGORY = defaultdict(list)
NEW = {}
REPLACE = {}

def make(v, role, instance=None, color="6B777B", physics=False):
    v = np.array(v, dtype=float)
    reuse = instance is not None
    instance = instance if reuse else 160001+len(NEW)
    if reuse:
        old = M.parts[instance]
        color = old.find("color").get("hex")
        gloss = float(old.find("color").get("gloss"))
        armor = float(old.find("armor").get("value"))
        physics = old.get("ignorePhysics") != "true"
    else:
        gloss = 5
        armor = 0
    p = make_vertex_hull(instance,v[orient(v)],color=color,gloss=gloss,armor=armor,
                         physics=physics,decimals=7)
    GEOM[instance] = v
    CATEGORY[role].append(instance)
    (REPLACE if reuse else NEW)[instance] = p
    return instance

def prism(lo,hi,role,color="6B777B"):
    lo,hi = np.array(lo),np.array(hi)
    v = [lo[0],lo[1],hi[0],hi[1],lo[3],lo[2],hi[3],hi[2]]
    return make(v,role,color=color)

def planar(q, bottom, top, role, color="6B777B"):
    v=np.asarray(q)
    if len(v)==3:
        mids=(v+np.roll(v,-1,axis=0))*.5
        c=v.mean(0)
        for j in range(3):
            planar([v[j],mids[j],c,mids[j-1]],bottom,top,role,color)
        return
    planar_lo=np.c_[v[:,0],np.full(4,bottom),v[:,1]]
    planar_hi=np.c_[v[:,0],np.full(4,top),v[:,1]]
    prism(planar_lo,planar_hi,role,color)

def rect(a,b,y0,y1,z0,z1,role,color="6B777B"):
    planar([(a,z1),(b,z1),(b,z0),(a,z0)],y0,y1,role,color)

def shape(boxlo,boxhi,role,color="6B777B"):
    lo,hi=np.array(boxlo),np.array(boxhi)
    rect(lo[0],hi[0],lo[1],hi[1],lo[2],hi[2],role,color)

# Exact source end stations of the two guard stretches, inside followed by outside.
# Final x at the forward threshold is intentionally asymmetric.
rings = [
    ([(1.5165,-34.4355),(3.723,-34.4355),(3.723,-32.3175),(5.0775,-28.1235)],
     [(1.5165,-34.455),(3.744,-34.455),(3.744,-32.3205),(5.097,-28.1265)],
     [(1.536,-34.635),(3.924,-34.635),(3.924,-32.355),(5.277,-28.164)],
     [(1.5165,-34.656),(3.9435,-34.656),(3.9435,-32.358),(5.2965,-28.167)]),
    ([(5.268,-27.531),(5.9835,-25.317),(5.9835,-22.3245),(4.4895,-20.3385)],
     [(5.289,-27.534),(6.003,-25.32),(6.003,-22.3185),(4.5,-20.319)],
     [(5.469,-27.573),(6.183,-25.359),(6.183,-22.257),(4.5975,-20.139)],
     [(5.4885,-27.576),(6.204,-25.3635),(6.204,-22.251),(4.6065,-20.118)]),
]
obj_guard=cmp(MID,"5a5d")[4].reshape(-1,3)
guard_pairs=[]
seam_spec=[]
def repair_guards():
    for side_index,side in enumerate((-1,1)):
        for sec,index in enumerate((42013,42019)):
            contours=[list(line) for line in rings[sec]]
            if sec==1:
                for z,line in zip((-20.3385,-20.319,-20.139,-20.118),contours):
                    line.append((1.683 if side==-1 else -1.083,z))
            li,lo,hi,ho = [np.c_[np.array(line)[:,0]*side,np.array(line)[:,1]]
                           for line in contours]
            def pt(q,y):
                return np.array([q[0],y,q[1]])
            upper_inboard=li.copy()
            if sec==0:
                upper_inboard[0,0]=1.536*side
            for ring,y in ((upper_inboard,13.9755),(lo,13.9755),(hi,14.181),(ho,14.181)):
                error=np.linalg.norm(np.array([pt(p,y) for p in ring])[:,None,:]-obj_guard[None,:,:],axis=2).min(1).max()
                assert error < .00001,error
            def section(j,cap):
                if cap:
                    return np.array([pt(upper_inboard[j],13.9755),pt(lo[j],13.9755),
                                     pt(hi[j],14.181),pt(ho[j],14.181)])
                return np.array([pt(li[j],12.578),pt(lo[j],12.578),
                                 pt(upper_inboard[j],13.9755),pt(lo[j],13.9755)])
            for j in range(len(li)-1):
                number=index+side_index*14+2*j
                for cap in (False,True):
                    make(np.r_[section(j,cap),section(j+1,cap)],"guard_lip" if cap else "guard_wall",number+cap)
                    if j:
                        seam_spec.append((number+cap,number+cap-2,section(j,cap)))
                seam_spec.append((number,number+1,np.r_[section(j,False)[2:],section(j+1,False)[2:]]))
                guard_pairs.append((number,np.array([pt(li[j],12.778),pt(li[j+1],12.778)])))

repair_guards()

# Ventilation chamber. A lower fore chamber opens into the stair of source-shaped
# louvres, while the upper aft arm remains open between its two wing caps.
obj_vents=cmp(MID,"5a5d")
src= obj_vents[5].reshape(-1,3)
assert np.max(abs(src.min(0)-[-6.8085,5.5305,-70.62]))<.000001
assert np.max(abs(src.max(0)-[6.8085,8.7885,-59.115]))<.000001
da,db,dc=-69.318,-64.3005,-59.301
rect(-1.5075,1.5075,5.5,5.7045,da,dc,"vent_deck_floor")
for a,b in [(-1.5075,-1.407),(1.407,1.5075)]:
    rect(a,b,5.7045,6.7515,db,dc,"fore_wall")
    rect(a,b,5.7045,7.236,da,db,"aft_wall")
    prism(np.array([[a,7.236,db],[b,7.236,db],[b,7.236,da],[a,7.236,da]]),
          np.array([[a,8.688,db],[b,8.688,db],[b,8.688,-70.2675],[a,8.688,-70.2675]]),
          "aft_wall")
rect(-1.407,1.407,5.7045,6.7515,-59.4015,dc,"fore_end")
rect(-1.407,1.407,5.7045,8.688,-64.416,db,"central_bulkhead")
rect(-1.407,1.407,5.7045,7.236,da,-69.219,"aft_end")
prism([[-1.407,7.236,-69.219],[1.407,7.236,-69.219],
       [1.407,7.236,da],[-1.407,7.236,da]],
      [[-1.407,8.688,-70.1655],[1.407,8.688,-70.1655],
       [1.407,8.688,-70.2675],[-1.407,8.688,-70.2675]],"aft_end")

# The fore chamber is roofed below the first visible vent blade. Use actual
# source footprints for all four blades and the top ledge.
rect(-1.407,1.407,6.65,6.7515,db,dc,"fore_chamber_roof")
def lip(lo,hi,label):
    prism([[-1.692,lo,-59.115],[1.692,lo,-59.115],[1.692,lo,db],[-1.692,lo,db]],
          [[-1.5075,hi,dc],[1.5075,hi,dc],[1.5075,hi,db],[-1.5075,hi,db]],label)
for j in (161,162,163,164):
    blade=obj_vents[j].reshape(-1,3)
    lip(blade[:,1].min(),blade[:,1].max(),"open_vent_blade")
lip(8.5875,8.7885,"vent_top_ledge")
# Side stringers link the otherwise open blades, matched to the source grids.
detail=cmp(MID,"48da")
blade_brackets=cmp(MID,"04ed")
for side in (-1,1):
    for j in (317,318):
        q=blade_brackets[j].reshape(-1,3)
        a,b=q.min(0),q.max(0)
        x0,x1=sorted([a[0]*side,b[0]*side])
        rect(x0,x1,5.5,b[1],a[2],b[2],"blade_stringer")

# D-shaped wing platforms. Their top plate has the exact source outline;
# the lower rolled rim follows the separate inside contour and leaves the
# plate underside hollow as in the reference.
front=[(1.5075,-66.0195),(4.509,-66.0195),(5.2185,-66.132),(5.8605,-66.459),
       (6.369,-66.9675),(6.696,-67.6095),(6.8085,-68.3205)]
aft=[(1.5075,-70.62),(4.509,-70.62),(5.2185,-70.5075),(5.8605,-70.1805),
     (6.369,-69.672),(6.696,-69.03),(6.8085,-68.3205)]
in_front=[(1.5075,-66.0705),(4.5045,-66.0705),(5.2035,-66.18),(5.8305,-66.4995),
          (6.3285,-66.9975),(6.648,-67.6245),(6.7575,-68.3205)]
in_aft=[(1.5075,-70.5705),(4.5045,-70.5705),(5.2035,-70.4595),(5.8305,-70.14),
        (6.3285,-69.642),(6.648,-69.015),(6.7575,-68.3205)]
def scaled(contour,side):
    q=np.asarray(contour).copy()
    q[:,0]*=side
    return q
for side in (-1,1):
    o1,o2,i1,i2=[scaled(c,side) for c in (front,aft,in_front,in_aft)]
    for j in range(len(o1)-1):
        cap=[o1[j],o1[j+1],o2[j+1],o2[j]]
        if j==len(o1)-2:
            del cap[2]
        planar(cap,8.688,8.7885,"vent_wing_deck")
        for o,i in ((o1,i1),(o2,i2)):
            planar([o[j],o[j+1],i[j+1],i[j]],8.5875,8.688,"vent_wing_edge")
    inner,outer=sorted([1.4565*side,1.5075*side])
    rect(inner,outer,8.5875,8.7885,-70.62,-70.3335,"inner_vent_wing_seat")
    for j in (460,518) if side<0 else (461,519):
        v=detail[j].reshape(-1,3)
        a,b=v.min(0),v.max(0)
        if j in (460,461):
            a[1]=5.5
        shape(a,b,"wing_support")

# Each of the two transverse round ducts uses one stock adjustable hull.
# Three stools per duct extend only their hidden lower ends to the V24 deck.
source_stern=cmp(STERN,"a428")
for j in (64,65):
    q=source_stern[j].reshape(-1,3)
    a,b=q.min(0),q.max(0)
    c=(a+b)*.5
    instance=160001+len(NEW)
    NEW[instance]=make_round_hull(instance,[a[0],c[1],c[2]],(b[1]-a[1])*.5,
                                  [b[0],c[1],c[2]],(b[1]-a[1])*.5,color="6B777B",
                                  gloss=5,armor=0,physics=False,decimals=7)
    CATEGORY["cross_deck_round_duct"].append(instance)
for j in range(523,529):
    t=source_stern[j].reshape(-1,3)
    a,b=t.min(0),t.max(0)
    low=t[t[:,1]==a[1]];high=t[t[:,1]==b[1]]
    def corners(q,y):
        z0,z1=q[:,2].min(),q[:,2].max()
        return [[a[0],y,z1],[b[0],y,z1],[b[0],y,z0],[a[0],y,z0]]
    prism(corners(low,5.5),corners(high,b[1]),"duct_seat")
for j in range(475,481):
    v=np.unique(source_stern[j].reshape(-1,3),axis=0)
    make(v[[1,5,3,7,0,4,2,6]],"duct_clamp")

def write():
    model=load_model(B/"input.na")
    ship=model.ship
    out=H/"branch.na"
    index={p:i for i,p in enumerate(list(ship))}
    for i,p in REPLACE.items():
        old=model.parts[i]
        ship.remove(old)
        ship.insert(index[old],p)
    g=model.groups[-1]
    assert all(i in set(map(int,g.get("ids").split(","))) for i in REPLACE)
    for p in NEW.values():
        ship.insert(len(ship)-1,p)
    g.set("ids",g.get("ids")+","+",".join(map(str,NEW)))
    ET.indent(model.tree,space="  ")
    ET.ElementTree(model.tree).write(out,encoding="utf-8",xml_declaration=True)
    saved=load_model(out)
    assert saved.report["passed"] and not saved.report["part_reference_warnings"]
    assert all(signature(saved.parts[i])==signature(p) for i,p in model.parts.items() if i not in REPLACE)
    v={i:mesh(saved.parts[i])[0] for i in GEOM}
    for i,w in v.items():
        ft,dz=forward_score(w)
        assert ft>0 and dz>0 and volume(*mesh(saved.parts[i]))>1e-10,(i,ft,dz)
    max_snap=max(float(np.linalg.norm(w[:,None]-GEOM[i][None,:],axis=2).min(1).max()) for i,w in v.items())
    by_node=defaultdict(list)
    for i,nodes in GEOM.items():
        for p in nodes:
            by_node[tuple(p.round(7))].append(i)
    pairs=list(seam_spec)
    for pt,ids in by_node.items():
        for a,b in zip(ids,ids[1:]):
            pairs.append((a,b,[pt]))
    max_seam=max(float(np.linalg.norm(v[i][:,None,:]-np.array(q)[None,:,:],axis=2).min(0).max())+
                 float(np.linalg.norm(v[j][:,None,:]-np.array(q)[None,:,:],axis=2).min(0).max())
                 for i,j,q in pairs)
    assert max_snap<=.001 and max_seam<=.001
    shell=np.concatenate([mesh(saved.parts[i])[0][mesh(saved.parts[i])[1]]
                          for i in NEW])
    guard=np.concatenate([mesh(saved.parts[i])[0][mesh(saved.parts[i])[1]] for i in REPLACE])
    openings = []
    for x in np.linspace(-1.673,-1.093,11):
        for y in [12.82,13.15,13.75,14.03]:
            hits=ray_hits([x,y,-20.75],[0,0,1],guard)
            assert not len(hits[(hits>.01)&(hits<.75)]),(x,y,hits)
            openings.append((x,y))
    # Rays through the clear y-bands at the outside edge of the fore stack;
    # the intersection test checks the gap mouth without requiring a through
    # passage through the rear bulkhead of the elbow.
    for y in (6.87,7.29,7.69,8.09,8.49):
        for x in (-1.15,0,1.15):
            hits=ray_hits([x,y,-58.95],[0,0,-1],shell)
            assert not len(hits[(hits>0)&(hits<.6)]),(x,y,hits)
            openings.append((x,y))
    # Read main deck top in way of the rebuilt chamber, D-arm supports and pipes.
    deck=[]
    for i in (943,948,953,958,963):
        a,b=mesh(saved.parts[i])
        deck.extend(a[b])
    deck=np.array(deck)
    anchors=[]
    for key in ("vent_deck_floor","wing_support","duct_seat","blade_stringer"):
        for i in CATEGORY[key]:
            w=v[i]; low=w[:,1].min()
            if low>6:continue
            p=w[abs(w[:,1]-low)<.001].mean(0)
            rr=ray_hits(p+[0,.03,0],[0,-1,0],deck)
            assert len(rr) and abs(rr[0]-.03)<.001,(i,rr)
            anchors.append(float(abs(rr[0]-.03)))
    wood=[]
    for i in range(42041,42085):
        p=saved.parts.get(i)
        if p is None or p.find("color").get("deckType") is None:continue
        a,b=mesh(p)
        wood.extend(Polygon(t[:,[0,2]]) for t in a[b] if abs(t[:,1]-12.778).max()<.001)
    wood=unary_union(wood)
    guard_deck=max(wood.distance(Point(point[[0,2]])) for _,edge in guard_pairs for point in edge)
    assert guard_deck <= .001,(guard_deck)
    old_borders=[]
    for i,edge in guard_pairs:
        vs=mesh(model.parts[i])[0]
        a=vs[abs(vs[:,1]-12.578)<.001]
        for p in edge:
            old_borders.append(float(np.linalg.norm(a[:,[0,2]]-p[[0,2]],axis=1).min()))
    rep=dict(input_sha256=M.report["sha256"],branch_sha256=saved.report["sha256"],
             added=len(NEW), changed=len(REPLACE), parts=len(saved.parts), geometry=CATEGORY,
             max_shared_vertex_gap_m=max_seam,max_source_reconstruction_error_m=max_snap,
             max_footprint_to_wood_m=guard_deck,old_inner_edge_max_deviation_m=max(old_borders),
             nearest_deck_level_error_m=max(anchors),open_samples=len(openings),
             preserved_ports_m={"platform_forward_entrance":.600,"side_stair_openings_z":[-28.1265,-27.534]},
             source_components={"aft_high_vent":"midback_59 material 5a5d0b6a component 5 and 161-164",
                                "duct_seats":"stern_24 material a428a04e components 64/65 and 523-528",
                                "aft_parapets":"midback_59 material 5a5d0b6a component 4"},
             source_offset=[0,0,0],source_scale=15,game_test=False)
    (H/"report.json").write_text(json.dumps(rep,indent=2),encoding="utf-8")
    print({k:rep[k] for k in ("added","changed","parts","max_shared_vertex_gap_m","max_footprint_to_wood_m","open_samples")})

if __name__=="__main__":
    write()


