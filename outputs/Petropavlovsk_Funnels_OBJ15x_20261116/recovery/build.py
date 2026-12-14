from pathlib import Path
import sys,json,math,copy,hashlib,collections
import xml.etree.ElementTree as ET
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'_deps'))
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
from scipy.optimize import least_squares,brentq
from scipy.interpolate import CubicSpline
from scipy.spatial import ConvexHull
from shapely.geometry import Polygon,box
from shapely import constrained_delaunay_triangles,get_parts
from shapely.ops import triangulate,unary_union
import native_geometry as ng
from building_study import slice_polys

BODY='4D5863'; LIP='56636E'; DECK='596670'; BLACK='171D23'
SOURCE=np.load(D/'source.npz');V=SOURCE['v'];F=SOURCE['f'];COMP=np.load(D/'components.npz');CI=COMP['indices'];CL=COMP['labels'];ORDER=COMP['order']
parts=[];tags=[];primitive_fit=[]
def add(p,tag):
    p.set('instanceId',str(len(parts)+1));parts.append(p);tags.append(tag);return p
def hexpart(bottom,top,tag,color=BODY):
    b=np.array(bottom,float);t=np.array(top,float)
    if len(b)==3:b=np.array([b[0],b[1],b[2],b[2]]);t=np.array([t[0],t[1],t[2],t[2]])
    verts=np.array([b[0],b[1],b[3],b[2],t[0],t[1],t[3],t[2]])
    if ng.volume(verts,ng.F)<0:
        b=b[::-1];t=t[::-1];verts=np.array([b[0],b[1],b[3],b[2],t[0],t[1],t[3],t[2]])
    return add(ng.make_vertex_hull(1,verts,color=color,gloss=.06,armor=5,physics=False,decimals=7),tag)
def prism(poly,y0,y1,tag,color=BODY):
    q=np.array(poly,float)
    return hexpart(np.c_[q[:,0],np.full(len(q),y0),q[:,1]],np.c_[q[:,0],np.full(len(q),y1),q[:,1]],tag,color)
def convex_quads(poly,tol=.02):
    p=poly.simplify(tol,preserve_topology=True)
    cells=list(get_parts(constrained_delaunay_triangles(p)))
    while True:
        choices=[]
        for i,a in enumerate(cells):
            for j in range(i+1,len(cells)):
                b=cells[j]
                if a.boundary.intersection(b.boundary).length<1e-5:continue
                u=a.union(b).simplify(1e-7)
                if u.geom_type=='Polygon' and not u.interiors and len(u.exterior.coords)<=5 and abs(u.convex_hull.area-u.area)<1e-7:
                    choices.append((u.area,i,j,u))
        if not choices:break
        _,i,j,u=max(choices,key=lambda x:x[0]);cells=[p for k,p in enumerate(cells) if k not in (i,j)]+[u]
    if abs(unary_union(cells).area-p.area)>1e-5:raise RuntimeError('Footprint decomposition failed')
    return [np.array(p.exterior.coords)[:-1] for p in cells]
def footprint(poly,y0,y1,tag,color=BODY,tol=.02):
    for q in convex_quads(poly,tol):prism(q,y0,y1,tag,color)
def rod(a,b,r,tag,color=BODY):
    return add(ng.make_round_hull(1,a,r,b,r,color=color,gloss=.06,armor=5,physics=False,decimals=7),tag)
def elliptical(y0,y1,lower,upper,tag,color=BODY):
    # lower/upper = center longitudinal Z, radius X, radius longitudinal Z.
    z0,rx0,rz0=lower;z1,rx1,rz1=upper
    p=ET.Element('part',id='0',ignorePhysics='true')
    vals=dict(length=y1-y0,height=2*rz0,frontWidth=2*rx1,backWidth=2*rx0,frontSpread=0,backSpread=0,upCurve=1,downCurve=1,heightScale=rz1/rz0,heightOffset=(z0-z1)/(2*rz0))
    ET.SubElement(p,'data',**{k:ng.fmt(v,7) for k,v in vals.items()})
    ET.SubElement(p,'position',x='0',y=ng.fmt((y0+y1)/2,7),z=ng.fmt(z0,7));ET.SubElement(p,'rotation',x='270',y='0',z='0');ET.SubElement(p,'scale',x='1',y='1',z='1');ET.SubElement(p,'color',hex=color,gloss='.06');ET.SubElement(p,'armor',value='5')
    return add(p,tag)
def tangent_bridge(fore,aft):
    zf,axf,azf=fore;za,axa,aza=aft
    # The game uses 24-vertex native rings. At these radius differences the common
    # support segment meets both rings at their X-extreme vertices; use those
    # actual vertices instead of an ideal ellipse tangent outside the polygon.
    assert abs((axf-axa)/(zf-za))<math.tan(math.pi/24)
    return np.array([[-axa,za],[axa,za],[axf,zf],[-axf,zf]])
def capsule(y0,y1,lower,upper,tag,color=BODY):
    elliptical(y0,y1,lower[0],upper[0],tag,color);elliptical(y0,y1,lower[1],upper[1],tag,color)
    q0=tangent_bridge(*lower);q1=tangent_bridge(*upper)
    hexpart(np.c_[q0[:,0],np.full(4,y0),q0[:,1]],np.c_[q1[:,0],np.full(4,y1),q1[:,1]],tag,color)
def fit_ring(y):
    d=json.loads((D/'sections.json').read_text(encoding='utf-8'));q=np.array(next(r['points'] for r in d['front'] if abs(r['y']-y)<1e-5))[:,[0,2]]
    out=[]
    for mask,initial in [(q[:,1]>1.8,[1.2585,max(abs(q[:,0])),max(q[:,1])-1.2585]),(q[:,1]<-1.9,[-1.58,max(abs(q[:,0]))*.9,-1.58-min(q[:,1])])]:
        a=q[mask]
        fit=least_squares(lambda p:(a[:,0]/p[1])**2+((a[:,1]-p[0])/p[2])**2-1,initial,bounds=([-2.0,.5,.5],[1.7,3,3]),xtol=1e-13,ftol=1e-13,gtol=1e-13).x
        out.append(fit.tolist())
    primitive_fit.append(dict(y=y,ellipses=out));return out

RINGS={y:fit_ring(y) for y in [18.4125,18.5745,18.684,18.717]}
def offset_capsule(e,delta):return [[z,rx+delta,rz+delta] for z,rx,rz in e]
def smooth_cowl(front,segments=36):
    paths=np.array(json.loads((D/'cowl_paths.json').read_text(encoding='utf-8')))
    base=paths[:,0];dist=np.r_[0,np.cumsum(np.linalg.norm(np.roll(base,-1,axis=0)-base,axis=1))]
    tt=np.linspace(0,dist[-1],segments,endpoint=False)
    # Keep a true straight lower collar; preserve two curvature spans on the taller forward hood.
    indices=[0,3,4] if front else [0,3]
    rings=[]
    for k in indices:
        q=paths[:,k];cs=CubicSpline(dist,np.vstack([q,q[0]]),axis=0,bc_type='periodic');rings.append(cs(tt))
    for k in range(len(rings)-1):
        b,t=rings[k:k+2]
        inner=[]
        for loop in [b,t]:
            tangent=np.roll(loop[:,[0,2]],-1,axis=0)-np.roll(loop[:,[0,2]],1,axis=0)
            inward=np.c_[-tangent[:,1],tangent[:,0]];inward/=np.linalg.norm(inward,axis=1)[:,None]
            # Polygon is CCW in X/Z. Interior faces retain the real open mouth.
            q=loop.copy();q[:,[0,2]]+=inward*.055;inner.append(q)
        bi,ti=inner
        for j in range(segments):
            n=(j+1)%segments
            hexpart([b[j],b[n],bi[n],bi[j]],[t[j],t[n],ti[n],ti[j]],'hood',BODY)
    # Three native primitives make the dark floor below the open mouth.
    # Their outer edge is tucked under the collar, avoiding a 13-cell flat tessellation.
    recess=offset_capsule(RINGS[18.717],-.09)
    capsule(18.712,18.722,recess,recess,'recess',BLACK)
    return dict(segments=segments,source_rings=indices,control_paths=paths.tolist())
def funnel(front):
    start=len(parts)
    capsule(8.5755,18.4125,RINGS[18.4125],RINGS[18.4125],'barrel')
    ys=[18.4125,18.5745,18.684,18.717]
    for a,b in zip(ys,ys[1:]):capsule(a,b,RINGS[a],RINGS[b],'shoulder')
    for y in [14.9325,16.1325,17.3325]:
        r=offset_capsule(RINGS[18.4125],.016)
        capsule(y,y+.03,r,r,'band',LIP)
    cowl=smooth_cowl(front)
    # Paired steam pipes and their short inboard returns; their positions are taken from the source sides.
    for side in [-1,1]:
        rod([side*2.03,8.5755,2.22],[side*2.03,11.08,2.22],.058,'steam_pipe',LIP)
        rod([side*2.03,11.08,2.22],[side*2.29,11.08,1.05],.058,'steam_pipe',LIP)
        rod([side*2.29,11.08,1.05],[side*2.29,17.2,1.05],.058,'steam_pipe',LIP)
    return dict(parts=len(parts)-start,cowl=cowl)

def triangles(rank):return V[F[CI[CL==ORDER[rank]]]]
def section(rank,y):return slice_polys(triangles(rank),y)
def building():
    start=len(parts)
    base=next(p for p in section(0,7.5) if p.bounds[3]<-10)
    footprint(base,6.306,8.5755,'lower_deck',DECK,tol=.025)
    # Cabin behind the aft funnel. Its curved rear ventilator and U-shaped raised walls stay distinct.
    prism([[-1.462,-31.455],[1.462,-31.455],[1.462,-25.322],[-1.462,-25.322]],8.556,10.806,'aft_cabin')
    rod([0,8.556,-31.455],[0,10.806,-31.455],1.462,'aft_cabin')
    combined=np.concatenate([triangles(0),triangles(3)])
    for p in slice_polys(combined,11.):
        if 2<p.area<10 and p.centroid.y<-29:
            center=p.centroid;radius=math.sqrt(p.area/math.pi)
            rod([center.x,10.80,center.y],[center.x,11.8755,center.y],radius,'aft_vent',LIP)
        elif p.area<1 and abs(p.centroid.x)>1.5 and -29.5<p.centroid.y<-25 and p.bounds[0]>-3.5 and p.bounds[2]<3.5:footprint(p,10.806,11.8755,'aft_screen',BODY,tol=.015)
    ct=triangles(3);cross=np.cross(ct[:,1]-ct[:,0],ct[:,2]-ct[:,0]);norm=cross/np.maximum(np.linalg.norm(cross,axis=1)[:,None],1e-20)
    horizontal=(abs(norm[:,1])>.99)&(abs(ct.mean(1)[:,1]-10.8255)<1e-5)
    roof=unary_union([Polygon(t[:,[0,2]]) for t in ct[horizontal]])
    for p in get_parts(roof):
        if p.area>.02:footprint(Polygon(p.exterior),10.776,10.8255,'aft_wing_floor',DECK,tol=.02)
    # The aft mast base: two sloping struts, a lower working platform, a center shaft and the upper enclosed tower.
    for rank in [575,581]:
        tt=triangles(rank).reshape(-1,3);lo=tt[:,1].min();hi=tt[:,1].max();a=np.unique(tt[abs(tt[:,1]-lo)<1e-5],axis=0).mean(0);b=np.unique(tt[abs(tt[:,1]-hi)<1e-5],axis=0).mean(0)
        rod(a,b,.31,'tower_strut')
    for rank,y0,y1 in [(11,17.4255,17.5755),(35,24.225,24.3255)]:
        for p in section(rank,(y0+y1)/2):footprint(p,y0,y1,'tower_platform',DECK,tol=.025)
    rod([0,8.556,-17.955],[0,22.0755,-17.955],.4005,'tower_center')
    capsule(22.0755,24.2865,[[ -16.2555,.4005,.4005],[-17.955,.4005,.4005]],[[ -16.2555,.4005,.4005],[-17.955,.4005,.4005]],'tower_neck')
    # Convex tower plan from its actual upper outline, plus the sloped lower front.
    vv=np.unique(triangles(148).reshape(-1,3),axis=0)
    bottom=vv[abs(vv[:,1]-17.4255)<1e-5][:,[0,2]]
    poly=Polygon(bottom[ConvexHull(bottom).vertices]);footprint(poly,17.4255,22.0755,'tower_house',BODY,tol=.004)
    q=np.array([[-1.368,-15.7155],[1.368,-15.7155],[1.155,-15.393],[-1.155,-15.393]])
    b=q.copy();b[:,1]=-15.7155
    hexpart(np.c_[b[:,0],np.full(4,17.4255),b[:,1]],np.c_[q[:,0],np.full(4,19.7505),q[:,1]],'tower_house')
    prism(q,19.7505,22.0755,'tower_house')
    # The actual rear platform is carried by both struts. A small crossbeam completes its roots.
    prism([[-1.3,-16.45],[1.3,-16.45],[1.3,-15.95],[-1.3,-15.95]],17.38,17.53,'tower_crossbeam')
    # Small linked aft deckhouses from the OBJ, retained as the principal low-count silhouettes.
    rod([0,10.038,-36.355],[0,10.188,-36.355],1.635,'aft_round_platform',DECK)
    add(ng.make_round_hull(1,[0,8.5755,-36.355],.6,[0,10.038,-36.355],1.15,color=BODY,gloss=.06,armor=5,physics=False,decimals=7),'aft_platform_pedestal')
    return dict(parts=len(parts)-start,source_lower_deck=list(base.exterior.coords))

def export(name,origin,report):
    root=ET.Element('root');cp=ET.SubElement(root,'customPart',author='Codex',description='OBJ ×15；原生可编辑；'+('前烟囱' if '前烟囱' in name else '后烟囱、相连平台、后舱室及前侧塔架'))
    # Stable local pivot: actual bounds center. Record the inverse translation for reference alignment.
    world=[]
    for p in parts:
        v,_=ng.mesh(p);world.append(v)
    world=np.vstack(world);center=(world.min(0)+world.max(0))/2
    for p in parts:
        p=copy.deepcopy(p);pos=p.find('position')
        for i,a in enumerate('xyz'):pos.set(a,ng.fmt(float(pos.get(a))-center[i],7))
        cp.append(p)
    vertices=np.vstack([ng.mesh(p)[0] for p in cp]);lo=vertices.min(0);hi=vertices.max(0)
    cp.set('Parts',str(len(parts)))
    for i,a in enumerate('XYZ'):cp.set('Size'+a,ng.fmt(hi[i]-lo[i],7));cp.set('Center'+a,ng.fmt((hi[i]+lo[i])/2,7))
    folder=D/'assets'/name;folder.mkdir(parents=True,exist_ok=True);path=folder/(name+'.napart')
    ET.indent(root,space='  ');ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
    # A ship-format wrapper is only for offline rendering; the deliverable remains a genuine customPart document.
    wrapper=ET.Element('root');ship=ET.SubElement(wrapper,'ship')
    for p in cp.findall('part'):ship.append(copy.deepcopy(p))
    ET.ElementTree(wrapper).write(D/(('front' if '前烟囱' in name else 'rear')+'.na'),encoding='utf-8',xml_declaration=True)
    data=dict(name=name,path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),parts=len(parts),types=dict(collections.Counter(p.get('id') for p in parts)),categories=dict(collections.Counter(tags)),size=(hi-lo).tolist(),source_to_local_translation=(-center-np.array(origin)).tolist(),local_to_source_translation=(center+np.array(origin)).tolist(),details=report,tag_by_instance={str(i+1):tag for i,tag in enumerate(tags)},game_runtime_test=False)
    (D/(('front' if '前烟囱' in name else 'rear')+'_build.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:data[k] for k in ['name','parts','types','categories','size','sha256']},ensure_ascii=False))

front=funnel(True);export('彼得罗_前烟囱_OBJ15倍',[0,0,0],dict(funnel=front));parts.clear();tags.clear()
rear=funnel(False)
for p in parts:
    pos=p.find('position');pos.set('z',ng.fmt(float(pos.get('z'))-22.5,7))
structure=building();export('彼得罗_后烟囱及上层建筑_OBJ15倍',[0,0,0],dict(funnel=rear,building=structure))
(D/'primitive_fits.json').write_text(json.dumps(primitive_fit,indent=2),encoding='utf-8')
