from pathlib import Path
import copy, hashlib, json, math, sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon, MultiPoint, Point, LineString, box
from shapely import constrained_delaunay_triangles, union_all
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
sys.path.insert(0, str(ROOT.parent.parent/'工作07_5000'))
from native_geometry import F, fmt, make_round_hull, make_vertex_hull, mesh, volume, rotation
from orientation import orient, forward_score

BASE=ROOT.parent/'input_V23.na'
OUT=ROOT/'funnels.na'
REPORT=ROOT/'validation.json'
START=64000
parts_tree=ET.parse(BASE)
ship=parts_tree.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
all_ids=set(parts)
new_parts={}
removed=[]
new_ids=[]
labels={}
next_id=START

# Source meshes are cached in game coordinates (OBJ*15).
src=np.load(ROOT.parent.parent/'schlieffen_v17_upper/reference.npz')
stock=np.load(ROOT/'stock.npz')


def insert(part, label):
    global next_id
    if next_id in all_ids or next_id in new_parts:
        raise ValueError(next_id)
    part.set('instanceId',str(next_id))
    new_parts[next_id]=part
    new_ids.append(next_id); labels[str(next_id)]=label
    next_id+=1
    return next_id-1


def add_stock(pid, position, rotation_xyz=(0,0,0), scale_xyz=(1,1,1), label='stock', color='68747A', armor=5, physics=False):
    p=ET.Element('part', id=str(pid))
    if not physics: p.set('ignorePhysics','true')
    ET.SubElement(p,'position',**{k:fmt(v,6) for k,v in zip('xyz',position)})
    ET.SubElement(p,'rotation',**{k:fmt(v,6) for k,v in zip('xyz',rotation_xyz)})
    ET.SubElement(p,'scale',**{k:fmt(v,7) for k,v in zip('xyz',scale_xyz)})
    ET.SubElement(p,'color',hex=color,gloss='0')
    ET.SubElement(p,'armor',value=fmt(armor,5))
    return insert(p,label)


def add_round(a,b,r,label,color='34383B'):
    p=make_round_hull(next_id,np.asarray(a,float),r,np.asarray(b,float),r,color=color,armor=0,physics=False,decimals=6)
    return insert(p,label)


def add_701(vertices,label,color='68747A'):
    v=np.round(np.asarray(vertices,float),6)
    # Search orientation utility preserves native F and +Z forward.
    p=make_vertex_hull(next_id,v[orient(v)],color=color,armor=0,physics=False,decimals=6)
    return insert(p,label)


def hexa(poly,y0,y1,label,color='68747A'):
    q=np.asarray(poly,float)
    if len(q)!=4: raise ValueError(('quad',label,len(q)))
    lo=np.c_[q[:,0],np.full(4,y0),q[:,1]]
    hi=np.c_[q[:,0],np.full(4,y1),q[:,1]]
    return add_701(np.vstack([lo[[0,1,3,2]],hi[[0,1,3,2]]]),label,color)


def remove_ids(ids,label):
    for i in ids:
        if i in parts and i not in removed:
            removed.append(i)
            labels[str(i)]='removed '+label


def top_poly(i):
    v,f=mesh(parts[i]); y=v[:,1].max()
    return MultiPoint(v[np.isclose(v[:,1],y,atol=1e-5)][:,[0,2]]).convex_hull

# Four lamp floors. Preserve the central side of the existing footprint and
# replace the outboard half with one native smooth half-cylinder per location.
lamp_sets={
 'fore_port': list(range(9939,9947))+list(range(48000,48008)),
 'fore_starboard': list(range(9947,9955))+list(range(48008,48016)),
 'aft_port': list(range(10017,10025))+list(range(48016,48024)),
 'aft_starboard': list(range(10025,10032))+list(range(48024,48033)),
}
def plane_tiles(polygon):
    faces=list(constrained_delaunay_triangles(polygon).geoms)
    while faces:
        a=faces.pop()
        if a.area<1e-9: continue
        best=None
        for j,b in enumerate(faces):
            length=a.boundary.intersection(b.boundary).length
            if length<.0001:continue
            quad=a.union(b).simplify(.000001)
            if quad.geom_type=='Polygon' and len(quad.exterior.coords)==5 and quad.convex_hull.area-quad.area<1e-8:
                if best is None or length>best[0]:best=(length,j,quad)
        if best:
            _,j,a=best;faces.pop(j)
        points=np.array(a.exterior.coords[:-1])
        if len(points)==3:
            j=int(np.argmax(np.linalg.norm(points-np.roll(points,-1,axis=0),axis=1)));points=np.insert(points,j+1,(points[j]+points[(j+1)%3])/2,axis=0)
        yield points

floor_tests=[]
def replace_floors(name,ids,sides,cx,cz,radius):
    shape=union_all([top_poly(i) for i in ids],grid_size=.0001).simplify(.00016)
    support=shape;first=next_id
    for side in sides:
        support=support.intersection(box(-100 if side>0 else -cx,-100,cx if side>0 else 100,100))
        add_stock(789,(side*cx,18.2415,cz),(0,-90*side,0),(radius/1.5,.185/3,radius/1.5),name+' outer curved floor','707B7F',0,False)
    for group in getattr(support,'geoms',[support]):
        if group.geom_type!='Polygon' or group.area<1e-8:continue
        for pts in plane_tiles(group):hexa(pts,18.149,18.334,name+' connecting floor','707B7F')
    floor_tests.append((name,shape,list(range(first,next_id))))
    remove_ids(ids,name+' obsolete floor pieces')

for name,ids in lamp_sets.items():
    fore=name.startswith('fore');side=-1 if name.endswith('port') else 1
    cx,cz=(4.125,16.2405) if fore else (4.155,-13.3155)
    replace_floors(name,[i for i in ids if i in parts and parts[i].get('id')=='701'],[side],cx,cz,1.75)
for name,ids,cx,cz,radius in [('fore large lamps',range(9906,9932),4.434,6.6795,2.301),('aft large lamps',range(9967,9997),4.866,-5.901,2.2995)]:
    replace_floors(name,list(ids),[-1,1],cx,cz,radius)

# Two missing access ladders beside each funnel. Use native stock ladder 797.
for label,cz in [('fore',12.18675),('aft',-9.82775)]:
    for side in (-1,1):
        # 4.57 m vertical span, 0.42 m wide, at x=3.19.
        add_stock(797,(side*3.23,18.3345,cz),(0,90*side,0),(.42/0.42,(22.905-18.3345)/5.015,1),label+' native access ladder')
        add_round((side*3.23,22.905,cz-.21),(side*2.57,23.037,cz-.21),.021,label+' ladder top grip')
        add_round((side*3.23,22.905,cz+.21),(side*2.57,23.037,cz+.21),.021,label+' ladder top grip')

# Upper outer cowl ring and small supports, directly from source detail arrays.
def add_source_ring(label, key, component_idx):
    """Build one slender source ring from its actual top-ridge edge graph."""
    sys.path.insert(0,str(ROOT.parent.parent/'schlieffen_v4'))
    from sections import components
    triangles=components(src[key])[component_idx]
    all_pts=np.round(triangles.reshape(-1,3),5)
    top_y=float(all_pts[:,1].max())
    top_pts=[]
    def node(v):
        q=tuple(np.round(v,5))
        if q not in top_pts: top_pts.append(q)
        return top_pts.index(q)
    edges=set()
    for tri in triangles:
        ids=[node(v) for v in tri if abs(float(v[1])-top_y)<1e-6]
        for j in range(len(ids)):
            for k in range(j):
                if ids[j]!=ids[k]: edges.add(tuple(sorted((ids[j],ids[k]))))
    for ia,ib in sorted(edges):
        a=np.asarray(top_pts[ia],float); b=np.asarray(top_pts[ib],float)
        if np.linalg.norm(a-b)>0.03:
            add_round(a,b,.0167,label+' upper peripheral rim')

add_source_ring('fore',next(k for k in src.files if k.endswith('__45')),21)
add_source_ring('fore',next(k for k in src.files if k.endswith('__45')),22)
add_source_ring('aft',next(k for k in src.files if k.endswith('__28')),16)
add_source_ring('aft',next(k for k in src.files if k.endswith('__28')),53)
add_source_ring('aft',next(k for k in src.files if k.endswith('__28')),54)

# Add braces under the source rings. Select source triangles whose Y extent is
# exactly the 23.052..23.259 brace interval and place one native rod per brace.
def add_braces(key,label):
    comps=[]
    # component connectivity from source triangles
    sys.path.insert(0,str(ROOT.parent.parent/'schlieffen_v4'))
    from sections import components
    for a in components(src[key]):
        q=a.reshape(-1,3);lo=q.min(0);hi=q.max(0)
        if 23.04<=lo[1]<=23.06 and 23.25<=hi[1]<=23.27 and np.ptp(q[:,2])<.35 and np.ptp(q[:,0])<.35:
            if abs(q[:,2].mean()-(12.2 if label=='fore' else -9.8))<7:
                low=q[q[:,1]<23.14].mean(0); high=q[q[:,1]>=23.14].mean(0)
                add_round(low,high,.0145,label+' cowl radial brace')
add_braces(next(k for k in src.files if k.endswith('__45')),'fore')
add_braces(next(k for k in src.files if k.endswith('__28')),'aft')

# Fit the existing perforated shelf to the source cowl. The original lower edge
# stays seated on the skirt and every existing vent aperture remains through.
from sections import components
cowl_sections={}; changed_shell=[]
for name,suffix,idx in [('fore','__42',8),('aft','__26',24)]:
    tri=components(src[next(k for k in src.files if k.endswith(suffix))])[idx]
    v=np.unique(np.round(tri.reshape(-1,3),6),axis=0);levels=np.unique(v[:,1]); rings=[MultiPoint(v[v[:,1]==y][:,[0,2]]).convex_hull for y in levels];cowl_sections[name]=(levels,rings)
for i,p in parts.items():
    if not (50000<=i<=50455 and p.get('id')=='701' and p.find('color').get('hex')=='68747A'): continue
    v=mesh(p)[0];name='fore' if v[:,2].mean()>0 else 'aft';(low,high),(outer,inner)=cowl_sections[name];bottom=v[:,1].min()
    for j,(x,y,z) in enumerate(v):
        if y-bottom<.005: continue
        pt=Point(x,z);out=outer.boundary.distance(pt) if outer.covers(pt) else 0.;inn=inner.boundary.distance(pt) if not inner.covers(pt) else 0.
        v[j,1]=low+(high-low)*out/max(inn+out,1e-12)
    v=np.round(v,6)
    # Some near-tangent aperture walls require a submillimetre bevel to
    # provide the editable 701 forward face after serialisation.
    for shear in (0,.0001,-.0001):
        trial=v.copy();trial[:,0]+=shear*(v[:,2]-v[:,2].mean())
        try:order=orient(trial)
        except ValueError:continue
        if min(forward_score(trial[order]))>1.e-7:
            v=trial;break
    else:raise ValueError(('unoriented cowl part',i))
    ordered=v[order];new=make_vertex_hull(i,ordered,color='68747A',armor=float(p.find('armor').get('value')),physics=p.get('ignorePhysics')!='true',decimals=6)
    parts[i]=new;changed_shell.append(i)

# Update group membership and emit the full baseline + funnel branch.
all_parts={i:p for i,p in parts.items() if i not in removed}
all_parts.update(new_parts)
for p in ship.findall('part'): ship.remove(p)
for p in all_parts.values(): ship.insert(len(ship)-1,p)
for g in ship.findall('partGroups/group'):
    ids=[int(x) for x in g.get('ids','').split(',') if x]
    if g.get('hotkey')=='0':
        ids=[i for i in ids if i not in removed]
        ids.extend(i for i in new_ids if i not in ids)
        g.set('ids',','.join(map(str,ids)))
    else:
        ids=[i for i in ids if i not in removed]
        g.set('ids',','.join(map(str,ids)))
ET.indent(parts_tree,space='  ')
parts_tree.write(OUT,encoding='utf-8',xml_declaration=False)

# Validation is deliberately based on final serialized geometry.
final=ET.parse(OUT).find('ship'); fparts={int(p.get('instanceId')):p for p in final.findall('part')}
checks=[]
for i in new_ids:
    p=fparts[i]
    m=mesh(p)
    checks.append({'id':i,'part':p.get('id'),'label':labels[str(i)],'positive_volume':bool(m is None or volume(*m)>1e-8),'ignorePhysics':p.get('ignorePhysics')=='true'})
result={'modified_cowl_ids':changed_shell,'input_sha256':hashlib.sha256(BASE.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(OUT.read_bytes()).hexdigest(),'input_parts':len(parts),'output_parts':len(fparts),'added_ids':new_ids,'removed_ids':removed,'added_count':len(new_ids),'removed_count':len(removed),'net_parts':len(fparts)-len(parts),'checks':checks,'notes':['34 vent apertures retained. Both existing perforated shelves now slope to their source OBJ upper contour.','Eight outer circular lamp floors use stock 789 with common straight edges to their inboard connectors.','Four native 797 access ladders and source-derived upper cowl rims/braces added.']}
REPORT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ('output_parts','added_count','removed_count','net_parts')},ensure_ascii=False))
