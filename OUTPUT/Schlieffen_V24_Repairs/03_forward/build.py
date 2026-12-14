"""Local bridge-deck repair against the measured V24 and its aligned OBJ."""
import hashlib
import json

from shapely import set_precision
from shapely.affinity import scale
from shapely.geometry import LineString, Point

from decks import *

sys.path.insert(0, str(ROOT / 'work/工作07_5000'))
from orientation import orient, forward_score

tree = E.parse(HERE.parent / 'input.na')
ship = tree.find('ship')
parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
groups = ship.find('partGroups')
upper = next(g for g in groups if g.get('name') == '上层建筑')
added, edited, design, part_roles = [], [], {}, {}
wing_parts = {}
next_id = 130001
steel = parts[30024]
wood = parts[41]


def place(v, template, name, ident=None, finish=False):
    global next_id
    if ident is None:
        ident = next_id
        next_id += 1
    v = np.asarray(v, float)
    try:
        v = v[orient(v, keep_surface=True)]
    except ValueError:
        v = v[orient(v)]
    part = ng.make_vertex_hull(ident, v, decimals=7)
    part.find('color').attrib = template.find('color').attrib.copy()
    part.find('armor').attrib = template.find('armor').attrib.copy()
    physical = template.get('ignorePhysics')
    if finish:
        part.set('ignorePhysics', 'true')
    elif physical is not None:
        part.set('ignorePhysics', physical)
    else:
        part.attrib.pop('ignorePhysics', None)
    if ident in parts:
        k = list(ship).index(parts[ident]); ship.remove(parts[ident]); ship.insert(k, part); edited.append(ident)
    else:
        ship.insert(list(ship).index(groups), part); added.append(ident)
    design[ident] = v
    parts[ident] = part
    part_roles[ident] = name
    return ident


def deck_pair(xa, xb, z, y0, y1):
    return [[xa,y0,z],[xb,y0,z],[xa,y1,z],[xb,y1,z]]


def strip(a, b, y0, y1, template, name, ident=None, finish=False):
    return place(deck_pair(*b, y0, y1) + deck_pair(*a, y0, y1), template, name, ident, finish)


def rect(x0, z0, x1, z1, lo, hi, template, name, finish=False):
    return strip((x0,x1,z0),(x0,x1,z1),lo,hi,template,name,finish=finish)


def tapered(z0,w0,z1,w1,lo,hi,template,name,ident=None,finish=False):
    return strip((-w0,w0,z0),(-w1,w1,z1),lo,hi,template,name,ident,finish)


def quads_area(g, lo, hi, template, role, finish=False):
    """Form the curving floor from shared straight stations."""
    ids = []
    g = set_precision(g.simplify(.00008, preserve_topology=True), .00001)
    for p in polygons(g):
        zs = sorted({z for ring in [p.exterior,*p.interiors] for _,z in ring.coords})
        for a,b in zip(zs,zs[1:]):
            if b-a<.00005:
                continue
            ends = []
            for z in (a+(b-a)*.05,b-(b-a)*.05):
                cut = p.intersection(LineString([(-20,z),(20,z)]))
                ends.append(sorted(tuple(m.bounds[::2]) for m in getattr(cut,'geoms',[cut]) if m.geom_type=='LineString' and m.length>1e-9))
            for l,r in zip(*ends, strict=True):
                l,r=np.array(l),np.array(r)
                delta=(r-l)/18
                l=l-delta; r=r+delta
                if (b-a)*((l[1]-l[0])+(r[1]-r[0]))*.5<.00001:
                    continue
                for q in (l,r):
                    if q[1]-q[0]<.00008:
                        q[:]=q.mean()+np.array([-.00004,.00004])
                ids.append(strip((*l,a),(*r,b),lo,hi,template,role,finish=finish))
    return ids


def outside_face(p,y):
    return top(p,y)


def original_footprint(ids,y):
    return polyunion(outside_face(parts[i],y) for i in ids)


def mirror(g):
    return scale(g, xfact=-1, yfact=1, origin=(0,0))


# Restore the center of the exaggerated openings left by the former full-width cuts.
# Only the two real stair footprints remain open at each landing level.
landing_patches = []
landing_patches.append(rect(-4.5105,30.383,4.5105,31.73625,10.378,10.406,wood,'10 m 层中央木地板',True))
landing_patches.append(rect(-4.58,27.4431,4.58,28.68,12.778,12.806,wood,'12 m 层中央木地板',True))
for s in (-1,1):
    x0,x1=sorted((s*4.94035,s*5.57615))
    landing_patches.append(rect(x0,29.8006,x1,30.5564,12.623,12.778,parts[12540],'12 m 层废弃旧梯口承板'))
    landing_patches.append(rect(x0,29.8006,x1,30.5564,12.778,12.806,wood,'12 m 层废弃旧梯口木地板',True))

# The aligned source has both semicircular lobes. The O/S save still supplies the
# shared rim material and the full run of board stations on the intact side.
skin_ids = [62122,62123,62124,62128,62129,62132]
rim_ids = [12467,12471,12475,12479,12481,12483,12485,12487]
round_checks = []
for y0,y1,ids,finish,role in [(10.22,10.378,rim_ids,False,'左舷圆平台承板'),(10.378,10.406,skin_ids,True,'左舷圆平台木面')]:
    src = mirror(original_footprint(ids,y1))
    other = polyunion(footprint_at(parts,y1,44,54).values())
    # Clip only coplanar material already supplied by the central deck.
    target = src.difference(other)
    built = quads_area(target,y0,y1,parts[ids[0]],role,finish)
    round_checks.append((y1, built, target))

# Replace the old continuous 15 m platform with a fixed central plate and
# two independent folding steel gangways, including a short curved nose.
back = 32.75448
ends = [(back,6.66),(39.07922,6.66),(39.309,6.7125),(39.45,6.8715),(39.507,7.055),(39.678,7.478955)]
fores = [(39.678,7.478955),(46.6785,3.528045)]
deck_build = [(a,b,30023 if j==1 else None) for j,(a,b) in enumerate(zip(ends,ends[1:]))]
deck_build.append((fores[0],fores[1],30024))
fixed_ids = []
for (z0,w0),(z1,w1),ident in deck_build:
    fixed_ids.append(tapered(z0,w0,z1,w1,14.979,15.178,steel,'前平台固定承板',ident))

fixed_wood = [(32.79332,6.602),*((z,w-.058) for z,w in ends[1:])]
wood_ids = []
for j,((z0,w0),(z1,w1)) in enumerate(zip(fixed_wood,fixed_wood[1:])):
    wood_ids.append(tapered(z0,w0,z1,w1,15.178,15.206,wood,'前平台固定木面',62168 if j==0 else None,True))
wood_ids.append(tapered(fores[0][0],fores[0][1]-.058,fores[1][0],fores[1][1]-.058,15.178,15.206,wood,'前平台固定木面',41,True))
for i in [62166]:
    # The last 38.84 mm changes from the fixed full-width apron to the centerline deck.
    tapered(32.7513,7.523,back,7.523,15.178,15.206,wood,'后接板铺面',i,True)
    wood_ids.append(tapered(back,6.602,32.79332,6.602,15.178,15.206,wood,'固定前平台铺面衔接',finish=True))


def side_strip(a,b,lo,hi,src,role,side,ident=None):
    coord = lambda t:(*sorted((side*t[0],side*t[1])),t[2])
    return strip(coord(a),coord(b),lo,hi,src,role,ident)


for side,name in ((-1,'左廊桥'),(1,'右廊桥')):
    z0=32.75548
    stations=[(6.684,7.581,z0),(6.684,7.5285,39.0855),
              (6.741,7.4715,39.2955),(6.8955,7.317,39.45),(7.10546,7.10554,39.507)]
    ids = []
    for a,b in zip(stations,stations[1:]):
        ids.append(side_strip(a,b,14.979,15.159,steel,name+'独立承板',side))
    # Mitered rear plate with longitudinal edges terminating at the source opening.
    z1=32.805
    ids.append(side_strip((6.684,7.581,z0),(6.684,7.58055,z1),15.159,16.179,steel,name+'后封板',side))
    ids.append(side_strip((6.684,6.7335,z1),(6.684,6.7335,38.9475),15.159,16.179,steel,name+'内围板',side))
    ids.append(side_strip((7.53055,7.58055,z1),(7.4785,7.5285,39.0855),15.159,16.179,steel,name+'外围板',side))
    # One boxed beam beneath the original longitudinal center rib, plus a joint at the aft sill.
    ids.append(side_strip((7.056,7.1565,33.309),(7.056,7.1565,39.4815),14.822,14.979,steel,name+'梁',side))
    beam0=ng.make_round_hull(1,[side*6.648,14.922,32.75],.06,[side*7.543,14.922,32.75],.06,decimals=7)
    beam0.set('instanceId',str(next_id)); beam0.find('color').attrib=steel.find('color').attrib.copy();beam0.find('armor').attrib=steel.find('armor').attrib.copy()
    beam0.attrib.pop('ignorePhysics',None)
    ship.insert(list(ship).index(groups),beam0); parts[next_id]=beam0; added.append(next_id); part_roles[next_id]=name+'铰轴'
    ids.append(next_id); next_id+=1
    wing_parts[name]=ids


def offset_open(ring,width):
    tangents=np.diff(ring,axis=0)
    tangents/=np.linalg.norm(tangents,axis=1)[:,None]
    normals=np.c_[-tangents[:,1],tangents[:,0]]
    moves=[normals[0]]
    moves.extend((a+b)/(1+a@b) for a,b in zip(normals,normals[1:]))
    moves.append(normals[-1])
    return ring+np.array(moves)*width


# Rebuild the fixed forward parapet as a mitered U. Its external bottom line
# is read from the existing structure immediately below it (#11964).
U=np.array([[7.055,39.507],[7.478955,39.678],[3.528045,46.6785],
            [-3.528045,46.6785],[-7.478955,39.678],[-7.055,39.507]])
inner=offset_open(U,.03)
cap_outer,cap_inner=offset_open(U,-.145),offset_open(U,-.112)


def wall_section(ext,int_,ext_high,int_high,y_o0,y_i0,y_o1,y_i1):
    return [[ext[0],y_o0,ext[1]],[int_[0],y_i0,int_[1]],[ext_high[0],y_o1,ext_high[1]],[int_high[0],y_i1,int_high[1]]]


base_panels, lip_panels = [], []
for j,ident in enumerate([30031,30033,30035,30034,30032]):
    def sec(i):return wall_section(U[i],inner[i],U[i],inner[i],14.979,14.979,16.18,16.18)
    v=sec(j)+sec(j+1)
    base_panels.append(place(v,parts[ident],'贴合船体的前围板',ident))
for j,ident in enumerate([30036,30038,30037],1):
    def sec(i):return wall_section(U[i],inner[i],cap_outer[i],cap_inner[i],16.18,16.18,16.34,16.34)
    v=sec(j)+sec(j+1)
    lip_panels.append(place(v,parts[ident],'前围板折边',ident))

# Restore symmetry at the aft sill without doubling the separate swing bridge.
p=parts[30027]; v=world(p).copy(); v[:,0]*=-1
place(v[[1,0,3,2,5,4,7,6]],p,'左后固定围板')

upper.set('ids',upper.get('ids').rstrip(',')+','+','.join(map(str,added)))
E.indent(tree,space='  ')
output=HERE/'branch.na'
tree.write(output,encoding='utf-8',xml_declaration=True)

result, result_groups=read(output)
all_added=set(added)|set(edited)
assert set(added)<=result_groups['上层建筑']
assert len(result)==4304+len(added)
score=[]
for i in all_added:
    v,f=ng.mesh(result[i])
    assert ng.volume(v,f)>1e-10
    if result[i].get('id')=='701':
        n,d=forward_score(v)
        assert n>0 and d>0,(i,n,d)
        score.append(d)
errors=[]
for i,v in design.items():
    w=world(result[i]);errors.append(float(np.max(np.linalg.norm(w-v,axis=1))))
assert max(errors)<.000001
seams={}
for name, ids in [('固定前平台承板',fixed_ids),('固定前平台木面',wood_ids[:-1]),
                  ('前围板',base_panels),('前围板折边',lip_panels),
                  *[(k,v[:4]) for k,v in wing_parts.items()]]:
    gaps=[]
    for a,b in zip(ids,ids[1:]):
        m=np.linalg.norm(world(result[a])[:,None,:]-world(result[b])[None,:,:],axis=2)
        gaps.extend(np.sort(m.min(axis=1))[:4].tolist())
    seams[name]=max(gaps)
    assert seams[name]<.001,(name,seams[name])
round_results = []
for y,ids,target in round_checks:
    achieved=polyunion(top(result[i],y) for i in ids)
    delta=achieved.symmetric_difference(target).area
    assert delta < .002,(y,delta)
    round_results.append(dict(level_m=y, area_m2=achieved.area, outline_area_difference_m2=delta))
for ident in (62076,62077,62084,62085,62078,62086):
    assert E.tostring(result[ident])==E.tostring(parts[ident])
for y,z in ((10.406,30.77),(12.806,27.75)):
    stage=polyunion(footprint_at(result,y,z-1,z+1).values())
    for x in (-4.94,4.94):
        assert not stage.covers(Point(x,z)),(y,x,z)
fixed_deck_foot=polyunion(top(result[i],15.178) for i in fixed_ids)
bridge_gaps={}
for name,ids in wing_parts.items():
    plan=polyunion(top(result[i],15.159) for i in ids[:4])
    assert fixed_deck_foot.intersection(plan).area<1.e-8,(name,fixed_deck_foot.intersection(plan).area)
    bridge_gaps[name]=plan.distance(fixed_deck_foot)
actual_foot=top(result[11964],14.979)
front_wall=polyunion(top(result[i],14.979) for i in base_panels[1:4])
maximum_wall_overhang=max(Point(p).distance(actual_foot) for q in polygons(front_wall) for p in q.exterior.coords)
assert maximum_wall_overhang<.001,maximum_wall_overhang
report=dict(
    input_sha256=hashlib.sha256((HERE.parent/'input.na').read_bytes()).hexdigest(),
    branch_sha256=hashlib.sha256(output.read_bytes()).hexdigest(), parts=len(result),
    added=added,edited=edited,roles=part_roles,landing_patches=landing_patches,folding_gangways=wing_parts,
    round_platforms=round_results,minimum_abcd_front_separation_m=min(score),max_roundtrip_position_error_m=max(errors),
    shared_vertices_span_error_m=seams,gangway_fixed_deck_clearances_m=bridge_gaps,front_wall_maximum_overhang_m=maximum_wall_overhang,
    alignment='指定 OBJ ×15，零平移；以前廊桥定位边 (6.684, 14.979, 32.721)、平台龙骨和两舷圆台核对。',
    source_gangways='OBJ 两舷钢步道保持单独构造，内外挡边和弧形前端；原生实体表达。轴件仅造型，游戏内展开未设定。',
    source_mark='输入未见绿色标记；以前平台的实际承托结构 #11964 上缘和 OBJ 前廊桥范围定位前围板。',
    reference_build='Schlachtschiff H #1343/#2457，KMS Württemberg #3472/#3475。参考同部位分开的承板、薄铺面和端部支承。',
    stair_holes='保留两层四个当前楼梯的踏步横截面；12 m 层无楼梯的旧梯口已补。',
)
(HERE/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
