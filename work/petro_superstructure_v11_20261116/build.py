from pathlib import Path
import sys,json,copy,hashlib,collections,math
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent;S=D.parent/'petro_funnels_20261116'
sys.path.insert(0,str(S/'_deps'));sys.path.insert(0,str(S))
import numpy as np
from scipy.spatial import ConvexHull
from shapely.geometry import Polygon,box,LineString,Point
from shapely.geometry.polygon import orient
from shapely import get_parts,union_all
from building_study import slice_polys
import geometry as G
V=np.load(S/'source.npz')['v'];F=np.load(S/'source.npz')['f'];C=np.load(S/'components.npz');CI=C['indices'];CL=C['labels'];ORDER=C['order']
reference=json.loads((S/'source_inventory.json').read_text(encoding='utf-8'))
assert hashlib.sha256(Path(reference['path']).read_bytes()).hexdigest()==reference['sha256']
def T(rank):return V[F[CI[CL==ORDER[rank]]]]
def section(rank,y,filterfn=lambda p:True):
    pp=[p for p in slice_polys(T(rank),y) if filterfn(p)];assert pp,(rank,y);return max(pp,key=lambda p:p.area)
def planar(rank,y,tol=.001):
    tt=T(rank);cross=np.cross(tt[:,1]-tt[:,0],tt[:,2]-tt[:,0]);length=np.linalg.norm(cross,axis=1);ny=abs(cross[:,1])/np.maximum(length,1e-20)
    k=(ny>.9995)&(abs(tt.mean(1)[:,1]-y)<tol)
    if not k.any():return Polygon()
    return union_all([Polygon(q[:,[0,2]]) for q in tt[k]],grid_size=.00001).buffer(0)
FLOORS=collections.defaultdict(list);DETAILS=[]
def floor(poly,y,label):
    if not poly.is_empty:FLOORS[round(y,4)].append((poly,label))
def house(poly,y0,y1,label,cap=True):
    G.footprint(poly,y0,y1,label,block=True)
    if cap:floor(poly,y1+.05,label+' roof')

# All layer plans are taken from source cross-sections; no mirror or convex hull fills the low deck recesses.
base=section(1,4.5);house(base,4.054,6.2755,'lower_deckhouse')
low=slice_polys(T(0),6.5)
for p in low:
    if p.area>20:house(p,6.2755,8.5255,'lower_upper_deckhouse')
front_lower=section(0,8.7,lambda p:p.bounds[3]>15).intersection(box(-12,1.2585,12,25))
house(front_lower,8.5255,10.7755,'forward_lower_bridge')
bridge1=section(0,11.,lambda p:p.bounds[1]>4 and p.area>10);house(bridge1,10.7755,13.0255,'forward_bridge_level_2')
bridge2=section(0,14.5,lambda p:p.bounds[1]>4 and p.area>10);house(bridge2,13.0255,15.2755,'forward_bridge_level_3')
core=section(0,16.7,lambda p:p.bounds[1]>4 and p.area>10);house(core,15.2755,22.0255,'forward_tower_core')
# The rounded aft overhang of the upper tower starts at the source's real 19.7265m floor.
points=np.unique(T(0).reshape(-1,3),axis=0);aft=points[(points[:,1]>19.7)&(points[:,1]<22.1)&(points[:,2]>4.5)&(points[:,2]<7.7)&(abs(points[:,0])<1.8)][:,[0,2]]
aft=Polygon(aft[ConvexHull(aft).vertices]).difference(core.buffer(-.02))
house(aft,19.7265,22.0255,'forward_upper_aft_case')
floor(aft,19.776,'aft case base floor')

# Use the completed funnel geometry in source coordinates. Strip the trim and steam pipes for a plain blank.
for mode in ['front','rear']:
    data=json.loads((S/(mode+'_build.json')).read_text(encoding='utf-8'));p=Path(data['path']);assert hashlib.sha256(p.read_bytes()).hexdigest()==data['sha256']
    offset=np.array(data['local_to_source_translation']);r=E.parse(p).find('customPart');tags=data['tag_by_instance']
    wanted={'barrel','shoulder','hood','recess'}
    for part in r.findall('part'):
        tag=tags[part.get('instanceId')]
        if tag not in wanted:continue
        part=copy.deepcopy(part);pos=part.find('position')
        for j,a in enumerate('xyz'):pos.set(a,G.ng.fmt(float(pos.get(a))+offset[j],7))
        part.find('color').set('hex',G.BODY if tag!='recess' else '171D23');G.add(part,'funnel_'+mode+'_'+tag)
    barrel=[]
    for part,tag in zip(G.PARTS,G.TAGS):
        if tag=='funnel_'+mode+'_barrel':
            v,_=G.ng.mesh(part);barrel.append(Polygon(v[ConvexHull(v[:,[0,2]]).vertices][:,[0,2]]))
    G.BLOCKERS.append((8.5755,18.717,union_all(barrel)))

# Aft rooms, support tower and major platforms reuse only their plain structural members.
rear=json.loads((S/'rear_build.json').read_text(encoding='utf-8'));rp=E.parse(rear['path']).findall('./customPart/part');offset=np.array(rear['local_to_source_translation']);rt=rear['tag_by_instance']
keep={'aft_cabin','aft_vent','tower_strut','tower_center','tower_neck','tower_house','tower_crossbeam','aft_platform_pedestal'}
for part in rp:
    tag=rt[part.get('instanceId')]
    if tag not in keep:continue
    part=copy.deepcopy(part);pos=part.find('position')
    for j,a in enumerate('xyz'):pos.set(a,G.ng.fmt(float(pos.get(a))+offset[j],7))
    part.find('color').set('hex',G.BODY);G.add(part,tag)
    v,f=G.ng.mesh(part);p=Polygon(v[ConvexHull(v[:,[0,2]]).vertices][:,[0,2]]);G.BLOCKERS.append((float(v[:,1].min()),float(v[:,1].max()),p))

# The after director platform is carried by the OBJ's actual tripod, rather
# than the filled rectangular block used in the old V10 approximation.
for side in [-1,1]:
    G.rod([side*1.382,10.79,-26.931],[side*.152,16.4485,-28.026],.094,'aft_director_tripod')
G.rod([0,10.79,-29.028],[0,16.4485,-28.1355],.1065,'aft_director_tripod')

# Decks use their actual horizontal OBJ plans plus the body roofs they finish.
for rank,y in [(1,6.3255),(0,8.5755),(0,10.8255),(3,10.8255),(0,13.0755),(0,15.3255),(10,16.4625),(6,17.5755),(11,17.5755),(0,19.776),(0,22.0755),(35,24.3255),(9,28.8255),(34,30.75),(8,33.1395)]:
    floor(planar(rank,y),y,f'OBJ floor {rank}')
# The open upper bridge and the two wing galleries receive complete floors under their walls.
upper_pts=np.unique(T(4).reshape(-1,3),axis=0)[:,[0,2]];upper_plan=Polygon(upper_pts[ConvexHull(upper_pts).vertices]);floor(upper_plan,22.0755,'upper open bridge floor')
for rank in [6,11]:
    points=np.unique(T(rank).reshape(-1,3),axis=0)[:,[0,2]]
    floor(Polygon(points[ConvexHull(points).vertices]),17.5755,'working platform')
# Three circular working platforms and matching simple support pedestals.
for x,z in [(3.75,-16.455),(-3.75,-10.455),(0,-36.355)]:
    disc=Point(x,z).buffer(1.635,quad_segs=6);floor(disc,10.188,'round working platform')
    if z>-30:
        G.add(G.ng.make_round_hull(1,[x,8.5755,z],.6,[x,10.138,z],1.15,color=G.BODY,gloss=0,armor=8,physics=False,decimals=7),'working_platform_pedestal')

# Retain the user's existing major mast trunks, in their current V10 positions.
root=E.parse(D/'input.na');ship=root.find('ship');by={p.get('instanceId'):p for p in ship.findall('part')}
preserved_mast_ids=set(str(i) for i in range(1827,1831)) & set(by)
for ident in sorted(preserved_mast_ids,key=int):
    p=copy.deepcopy(by[ident])
    if ident=='1829':
        # Concealed 30mm root extension closes the 4.5mm gap to the OBJ-height floor;
        # the tip, diameter, paint and horizontal position remain unchanged.
        p.find('data').set('length',G.ng.fmt(float(p.find('data').get('length'))+.03,7))
        p.find('position').set('y',G.ng.fmt(float(p.find('position').get('y'))-.015,7))
    G.add(p,'existing_main_mast')
# A pair of principal front mast braces runs from the body to the mast, matching the source silhouette.
for side in [-1,1]:
    G.rod([side*1.60,22.0,7.8],[side*.18,29.0,5.298],.16,'front_mast_brace')

# Merge each floor level once before generating cells; this avoids duplicate coplanar slabs.
floorplans={};floor_report=[]
for y,items in sorted(FLOORS.items()):
    poly=union_all([p for p,_ in items],grid_size=.00001).buffer(0)
    # Reject isolated micron slivers, and retain true openings larger than 0.04m².
    pp=[]
    for p in get_parts(poly):
        if p.geom_type!='Polygon' or p.area<.04:continue
        # Closed source gaps are the footprints of enclosed rooms and mast trunks.
        # A blank gets a continuous slab beneath those structures; the explicit
        # access openings below remain available on exposed boundaries.
        pp.append(Polygon(p.exterior).simplify(.045,preserve_topology=True))
    poly=union_all(pp);floorplans[y]=poly
    if y==10.188:
        start=len(G.PARTS)
        for x,z in [(3.75,-16.455),(-3.75,-10.455),(0,-36.355)]:G.rod([x,y-.05,z],[x,y,z],1.635,'floor_'+str(y),G.DECK)
        count=len(G.PARTS)-start
    else:count=G.footprint(poly,y-.05,y,'floor_'+str(y),G.DECK,tol=0)
    floor_report.append(dict(y=y,area=poly.area,parts=count,plans=[dict(exterior=list(p.exterior.coords),holes=[list(h.coords) for h in p.interiors]) for p in get_parts(poly) if p.geom_type=='Polygon']))

# Wall footprints follow each exposed floor edge, inset so they do not enlarge the deck.
# Cut openings at the principal access points; tall enclosed bodies also suppress hidden wall pieces.
wall_report=[]
for y,poly in floorplans.items():
    if y==19.776:continue
    height=.85 if y>24 else 1.05
    if y==6.3255:height=1.26
    if y==22.0755:height=1.35
    thickness=.10 if y<24 else .075
    # A narrow window sill is not a walking platform. Suppress fence fragments
    # on ledges within 160mm of a tall room, keeping the broad gallery edges.
    occupied=union_all([p.buffer(.16) for lo,hi,p in G.BLOCKERS if lo<y+.12 and hi>y+.28])
    openings=[]
    if y==6.3255:
        openings=[box(-.9,23.45,.9,24.3),box(-.9,-45.3,.9,-44.2),box(-4,-14.1,4,-12.9)]
    elif y==8.5755:
        openings=[box(-3.5,3.2,-2.5,5.8),box(2.5,3.2,3.5,5.8),box(-.85,-13.9,.85,-11.8)]
    elif y in [10.8255,13.0755,15.3255]:
        openings=[box(-5.8,5.4,-2.4,6.65),box(2.4,5.4,5.8,6.65)]
    elif y==17.5755:openings=[box(-1.0,5.5,1.0,7.1),box(-.7,-19.4,.7,-17.9)]
    elif y==22.0755:openings=[box(-1.0,7.0,1.0,8.5)]
    cut=union_all([occupied,*openings]);start=len(G.PARTS);wallcells=[]
    # One mitered solid for each genuine straight edge. Shared inner corner
    # coordinates remove the thin triangle fans produced by offset-ring triangulation.
    for p in get_parts(poly):
        if p.geom_type!='Polygon':continue
        co=np.array(orient(p,sign=1).exterior.coords)[:-1]
        d=np.roll(co,-1,axis=0)-co;d/=np.linalg.norm(d,axis=1)[:,None];n=np.c_[-d[:,1],d[:,0]]
        inner=[]
        for i,q in enumerate(co):
            mat=np.array([n[i-1],n[i]])
            if abs(np.linalg.det(mat))<1e-8:off=n[i]*thickness
            else:off=np.linalg.solve(mat,np.array([thickness,thickness]))
            if np.linalg.norm(off)>thickness*5:off=off/np.linalg.norm(off)*thickness*5
            inner.append(q+off)
        inner=np.array(inner)
        for i in range(len(co)):
            j=(i+1)%len(co);q=Polygon([co[i],co[j],inner[j],inner[i]])
            if not q.is_valid:q=q.buffer(0)
            q=q.intersection(poly).difference(cut)
            if q.is_empty or q.area<.004:continue
            wallcells.append(q);G.footprint(q,y-.012,y+height,'bulwark_'+str(y),G.WALL,tol=0)
    count=len(G.PARTS)-start;border=union_all(wallcells)
    wall_report.append(dict(y=y,height=height,thickness=thickness,parts=count,area=border.area,access_gaps=[list(p.bounds) for p in openings]))

# Update existing groups by set membership, preserving all unrelated source XML exactly.
groups=ship.find('partGroups');supergroup=next(g for g in groups if g.get('name')=='Superstructure');funnelgroup=next(g for g in groups if g.get('name')=='Funnels')
removed=set(supergroup.get('ids','').split(','))|set(funnelgroup.get('ids','').split(','));removed&=set(by)
for p in list(ship.findall('part')):
    if p.get('instanceId') in removed:ship.remove(p)
nextid=max(int(i) for i in by)+1;newids=[];funnelids=[];structids=[]
for i,(p,tag) in enumerate(zip(G.PARTS,G.TAGS)):
    p.set('instanceId',str(nextid+i));ship.append(p);newids.append(str(nextid+i))
    (funnelids if tag.startswith('funnel_') else structids).append(str(nextid+i))
for g in groups:
    old=g.get('ids','').split(',');ids=[i for i in old if i not in removed]
    if g is supergroup:ids+=structids
    elif g is funnelgroup:ids+=funnelids
    elif g.get('hotkey')=='9':ids+=newids
    g.set('ids',','.join(dict.fromkeys(ids)))
    if g.get('primary') not in ids:g.set('primary',ids[0] if ids else '0')
ship.set('description','V11 | V10 base preserved | OBJ x15 full superstructure blank | layered metal floors and inward bulwarks | both open funnels')
E.indent(root,space='  ');candidate=D/'V11_Upper_Structure_Blank.na';root.write(candidate,encoding='utf-8',xml_declaration=True)

# A self-contained whole-superstructure custom part accompanies the complete ship save.
custom=E.Element('root');cp=E.SubElement(custom,'customPart',author='Codex',description='彼得罗完整上层建筑毛胚；V10底稿；OBJ×15；各层金属地板与围板')
points=np.vstack([G.ng.mesh(p)[0] for p in G.PARTS]);center=(points.min(0)+points.max(0))/2
for i,p in enumerate(G.PARTS):
    p=copy.deepcopy(p);p.set('instanceId',str(i+1));pos=p.find('position')
    for j,a in enumerate('xyz'):pos.set(a,G.ng.fmt(float(pos.get(a))-center[j],7))
    cp.append(p)
points=np.vstack([G.ng.mesh(p)[0] for p in cp]);lo=points.min(0);hi=points.max(0);cp.set('Parts',str(len(G.PARTS)))
for i,a in enumerate('XYZ'):cp.set('Size'+a,G.ng.fmt(hi[i]-lo[i],7));cp.set('Center'+a,G.ng.fmt((hi[i]+lo[i])/2,7))
name='彼得罗_完整上层建筑毛胚_V11';folder=D/'CustomParts'/name;folder.mkdir(parents=True,exist_ok=True);custompath=folder/(name+'.napart');E.indent(custom,space='  ');E.ElementTree(custom).write(custompath,encoding='utf-8',xml_declaration=True)
upperroot=E.Element('root');uppership=E.SubElement(upperroot,'ship')
for p in G.PARTS:uppership.append(copy.deepcopy(p))
E.ElementTree(upperroot).write(D/'upper_only.na',encoding='utf-8',xml_declaration=True)
report=dict(candidate=str(candidate),sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),source_input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),reference=reference['path'],reference_sha256=reference['sha256'],reference_scale=15,removed_ids=sorted(removed,key=int),new_ids=newids,retained_original_parts=len(by)-len(removed),reused_mast_ids=sorted(preserved_mast_ids),new_parts=len(G.PARTS),total_ship_parts=len(ship.findall('part')),type_counts=dict(collections.Counter(p.get('id') for p in G.PARTS)),categories=dict(collections.Counter(G.TAGS)),tag_by_id={p.get('instanceId'):tag for p,tag in zip(G.PARTS,G.TAGS)},floors=floor_report,bulwarks=wall_report,footprint_checks=G.FOOTPRINT_CHECKS,custom_part=str(custompath),custom_sha256=hashlib.sha256(custompath.read_bytes()).hexdigest(),source_custom_pivot=center.tolist(),game_runtime_test=False)
(D/'build_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['sha256','retained_original_parts','reused_mast_ids','new_parts','total_ship_parts','type_counts','categories']},ensure_ascii=False,indent=2))
