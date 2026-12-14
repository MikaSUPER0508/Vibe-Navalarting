"""Fit original NavalArt rails to supported, unblocked routes observed in the OBJ."""
import math
import xml.etree.ElementTree as ET

import numpy as np
from shapely import get_parts
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.strtree import STRtree

from geometry import components, part_triangles, stock_meshes, vector, world_stock, ng
from study import FORWARD, AFT

RAILS = {"1293":2.0, "1294":4.0, "1295":10.0}
DETAIL = {FORWARD:"87ffd7b6-2df4-463e-be98-7d431d2015d8",
          AFT:"04edc764-2e95-4a5a-8eab-ce731647fb69"}
STAIR = "318"


def rail_axis(part):
    center = vector(part,"position")
    half = RAILS[part.get("id")]*vector(part,"scale",1)[2]/2
    span = ng.rotation(part.find("rotation"))[:,2]*half
    return np.array([center-span,center+span])


def openings(parts, stock):
    """Actual native stair approaches and ladder landings, in world coordinates."""
    result = []
    for ident,p in parts.items():
        kind = p.get("id")
        if kind == STAIR:
            for end,(z0,z1,y) in enumerate(((.035,.66,0.),(-2.67,-1.77,3.0))):
                q = np.array([[-.317,y,z0],[.317,y,z0],[.317,y,z1],[-.317,y,z1]])
                v = world_stock(p,q)
                result.append((ident,end,float(v[:,1].mean()),Polygon(v[:,[0,2]])))
        elif kind == "797" and kind in stock:
            t = world_stock(p,stock[kind])
            lo,hi = t.min((0,1)),t.max((0,1))
            if hi[1]-lo[1] > 1.25:
                q = box(lo[0]-.12,lo[2]-.04,hi[0]+.12,hi[2]+.04)
                for end,y in enumerate((lo[1],hi[1]-.68)):
                    result.append((ident,end,float(y),q))
    return result


def in_mouth(axes, masks, padding=.055):
    zs = axes[:,1]
    line = LineString(axes[:,[0,2]])
    return [(i,end,poly) for i,end,y,poly in masks
            if abs(zs.mean()-y)<.21 and line.distance(poly)<padding]


def source_rails(src):
    """Match stanchion pairs only when source mesh rails span the pair."""
    routes = []
    for obj,mat in DETAIL.items():
        tris = src[obj,mat]
        posts = []
        for c in components(tris):
            lo,hi = c.min((0,1)),c.max((0,1))
            w,h,d = hi-lo
            if (len(c)==7 and .018<w<.095 and .018<d<.095 and .57<h<1.27
                    and lo[1]>7.9 and -65<lo[2]<66):
                p=(lo+hi)/2
                p[1]=lo[1]
                posts.append((p,h))
        flat = np.ptp(tris[:,:,1],axis=1) < .20
        flat &= np.linalg.norm(np.ptp(tris[:,:,[0,2]],axis=1),axis=1)>.14
        flat &= tris[:,:,1].max(1)>8.47
        bars=tris[flat]
        lo,hi=bars.min(1),bars.max(1)
        for j,(a,ha) in enumerate(posts):
            for c,hc in posts[j+1:]:
                u=(c-a)[[0,2]]
                l=float(np.linalg.norm(u))
                if not (.34<l<2.65 and abs(a[1]-c[1])<.065 and abs(ha-hc)<.12):
                    continue
                lower,upper=np.minimum(a,c),np.maximum(a,c)
                sel=np.all(hi>=lower-[.095,-.14,.095],axis=1)
                sel &= np.all(lo<=upper+[.095,(ha+hc)/2+.025,.095],axis=1)
                if not np.any(sel):
                    continue
                t=bars[sel]
                u/=l
                relative=t[:,:,[0,2]]-a[[0,2]]
                along=relative@u
                perp=relative@[-u[1],u[0]]
                along_ok=np.ptp(along,axis=1)>.11
                perp_ok=np.maximum(perp.min(1),-perp.max(1))<.050
                perp_ok &= np.ptp(perp,axis=1)<.14
                valid=True
                for s in (.22,.50,.78):
                    covers=along_ok & perp_ok & (along.min(1)<s*l+.035) & (along.max(1)>s*l-.035)
                    vertical=t[covers,:,1].mean(1)
                    if len(vertical)<2 or np.ptp(vertical)<.20:
                        valid=False
                        break
                if valid:
                    routes.append((a,c,(ha+hc)/2,obj))
    return routes


class Decks:
    def __init__(self, parts, geo):
        surface=[]
        hulls=[]
        self.blockers=[]
        for i,t in geo.items():
            p=parts[i]
            kind=p.get("id")
            if kind in RAILS or kind in (STAIR,"797","1299","1300","1301"):
                continue
            lo,hi=t.min((0,1)),t.max((0,1))
            if hi[1]<7.7 or lo[1]>34:
                continue
            if kind in ("0","701","789"):
                n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
                select=(n[:,1]>.55*np.linalg.norm(n,axis=1)) & (t[:,:,1].min(1)>7.7)
                for tri in t[select]:
                    poly=Polygon(tri[:,[0,2]])
                    if poly.area>1e-9:
                        surface.append((poly,tri))
            if hi[1]-lo[1]>.20:
                hulls.append(box(lo[0],lo[2],hi[0],hi[2]))
                self.blockers.append((t,lo,hi))
        self.surf=STRtree([p for p,t in surface])
        t=np.array([t for p,t in surface])
        self.normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        self.origin=t[:,0]
        self.boxes=STRtree(hulls)
        self.outline={}

    def supports(self, point, margin=.039):
        x,y,z=point
        candidates=self.surf.query(Point(x,z),predicate="intersects")
        if len(candidates)==0:
            return None
        a,n=self.origin[candidates],self.normal[candidates]
        ys=a[:,1]-((x-a[:,0])*n[:,0]+(z-a[:,2])*n[:,2])/n[:,1]
        k=np.argmin(abs(ys-y))
        return float(ys[k]) if abs(ys[k]-y)<=margin else None

    def blocked(self, axes, h):
        a,b=axes
        # Trim the rail ends by one post radius so abutting a jamb is allowed.
        line=LineString([(a+.045*(b-a))[[0,2]],(b-.045*(b-a))[[0,2]]])
        base=(a[1]+b[1])/2
        for j in self.boxes.query(line.buffer(.055)):
            t,lo,hi=self.blockers[j]
            if hi[1]<base+.15 or lo[1]>base+h-.07:
                continue
            if j not in self.outline:
                self.outline[j]=MultiPoint(t[:,:,[0,2]].reshape((-1,2))).convex_hull
            if line.intersection(self.outline[j].buffer(.043)).length>.055:
                return True
        return False


def rail_element(a,b,height,side,width_scale,kind=None):
    delta=b-a
    length=float(np.linalg.norm(delta))
    if kind is None:
        kind="1293" if length<2.9 else ("1294" if length<6.3 else "1295")
    if side<0:
        delta=-delta
    pitch=-math.degrees(math.atan2(delta[1],np.linalg.norm(delta[[0,2]])))
    yaw=math.degrees(math.atan2(delta[0],delta[2]))%360
    part=ET.Element("part",id=kind,ignorePhysics="true")
    for name,values in (("position",(a+b)/2),("rotation",(pitch,yaw,0.)),
                        ("scale",(width_scale,height/1.0435,length/RAILS[kind]))):
        ET.SubElement(part,name,**{axis:ng.fmt(val,7) for axis,val in zip("xyz",values)})
    ET.SubElement(part,"color",hex="707D83",gloss="0")
    ET.SubElement(part,"armor",value="0")
    return part


def feet(part, stock):
    t=stock[part.get("id")]
    base=np.unique(t.reshape(-1,3).round(6),axis=0)
    base=base[base[:,1]<.008]
    return world_stock(part,base)


def supported(part, deck, stock, margin=.039):
    return all(deck.supports(p,margin) is not None for p in feet(part,stock))


def nearly_same(axes, occupied):
    a,c=axes
    l=LineString(axes[:,[0,2]])
    y=(a[1]+c[1])/2
    for ea in occupied:
        d,f=ea
        if abs((d[1]+f[1])/2-y)>.18:
            continue
        e=LineString(ea[:,[0,2]])
        if l.distance(e)>.16 or abs(np.dot(c-a,f-d))<.85*l.length*e.length:
            continue
        if l.intersection(e.buffer(.16,cap_style=2)).length>.30*l.length:
            return True
    return False


def fit(a,c,h,deck,stock,masks,occupied=None,kind=None,max_shift=.19):
    axis=c-a
    l=float(np.linalg.norm(axis[[0,2]]))
    if l<.33:
        return None
    slide=np.array([axis[2],0,-axis[0]])/l
    for amount in (0.,.045,.085,.135,.19,.255,.31):
        if amount>max_shift:
            break
        for side in (1,-1):
            aa,cc=a+slide*amount*side,c+slide*amount*side
            yy=[deck.supports(p,.13) for p in (aa,cc)]
            if any(y is None for y in yy):
                continue
            aa[1],cc[1]=yy[0]-.009,yy[1]-.009
            axes=np.array([aa,cc])
            if in_mouth(axes,masks,.10) or deck.blocked(axes,h):
                continue
            if occupied is not None and nearly_same(axes,occupied):
                return None
            for width in (1.,.72,.51):
                part=rail_element(aa,cc,h,side,width,kind)
                if supported(part,deck,stock):
                    return part
    return None


def apply(b):
    stock=stock_meshes()
    masks=openings(b.parts,stock)
    geo=part_triangles(b.parts)
    deck=Decks(b.parts,geo)
    occupied=[]
    removed_crossings=[]
    moved=[]
    removed_floating=[]
    front_platform_rails={30054,30055,11844,11845,11846,11847}
    for i,p in list(b.parts.items()):
        kind=p.get("id")
        if kind not in RAILS:
            continue
        axes=rail_axis(p)
        a,c=axes
        y,z=axes.mean(0)[[1,2]]
        affected=i in front_platform_rails or (17.9<y<20.1 and -22<z<26.3)
        blocked=in_mouth(axes,masks)
        if blocked:
            removed_crossings.append({"id":i,"mouths":[[j,end] for j,end,_ in blocked]})
            b.remove([i])
            # The remaining spans stay clear of both the opening and its jamb.
            free=LineString(axes[:,[0,2]])
            for _,_,poly in blocked:
                free=free.difference(poly.buffer(.14,join_style=2))
            heights=vector(p,"scale",1)[1]*1.0435
            for line in get_parts(free):
                if line.geom_type!="LineString" or line.length<.45:
                    continue
                (x0,z0),(x1,z1)=line.coords[0],line.coords[-1]
                result=fit(np.array([x0,y,z0]),np.array([x1,y,z1]),heights,deck,stock,masks)
                if result is not None:
                    k=b.add(result,"0","rail_landing_trim")
                    occupied.append(rail_axis(b.parts[k]))
        elif affected and not supported(p,deck,stock):
            h=vector(p,"scale",1)[1]*1.0435
            result=fit(a,c,h,deck,stock,masks,kind=kind,max_shift=.31)
            if result is None:
                removed_floating.append(i)
                b.remove([i])
            else:
                b.replace(i,result,"rail_reseated")
                moved.append(i)
                occupied.append(rail_axis(result))
        else:
            occupied.append(axes)

    source=source_rails(b.src)
    added=[]
    for a,c,h,obj in source:
        wanted=np.array([a,c])
        if nearly_same(wanted,occupied) or in_mouth(wanted,masks,.10):
            continue
        result=fit(a,c,h,deck,stock,masks,occupied,max_shift=.255)
        if result is not None:
            ident=b.add(result,"0","rail_source")
            world=rail_axis(result)
            occupied.append(world)
            added.append({"id":ident,"source":obj,"obj_endpoints":wanted.tolist(),
                          "world_endpoints":world.tolist()})
    b.record["rails"]={"source_spans":len(source),"added":added,"reseated":moved,
                       "removed_floating":removed_floating,"removed_crossings":removed_crossings,
                       "openings":[[i,end,y,list(poly.exterior.coords)] for i,end,y,poly in masks]}
