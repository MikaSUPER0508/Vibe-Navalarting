import numpy as np
from shapely.geometry import Polygon,box
from shapely.ops import unary_union

from model17 import BODY,GRAY,METAL,DARK,unit
from source17 import trilon,named,plane_regions
from inspect_inputs import cut

PLANS=(
 ("midfront",10.38,"前炮台首层",(-9.2,39.5,9.2,52.6),30.,.27,7.82),
 ("midfront",10.28,"前烟囱两舷工作台",(6.13,44.39,9.13,49.13),3.,.18,8.80),
 ("midfront",10.38,"舰桥下层左右翼",(4.46,26.02,6.08,35.0),3.,.17,8.07),
 ("midfront",12.78,"探照灯下翼台",(4.45,23.56,6.10,34.85),3.,.20,10.38),
 ("midfront",15.18,"大舰桥基台",(-7.75,20.59,7.75,46.76),28.,.25,0.),
 ("midfront",17.25,"前圆形平台",(-4.75,32.6,4.75,44.68),24.,.24,15.18),
 ("midfront",17.02,"前烟囱外翼小平台",(6.42,10.85,10.09,14.51),3.,.17,14.80),
 ("midfront",18.33,"前烟囱环行平台",(-6.74,4.32,6.74,14.23),12.,.20,16.88),
 ("midfront",18.23,"前烟囱邻接平台",(-6.00,14.39,6.00,19.12),4.,.19,16.65),
 ("midfront",19.98,"舰桥后向小平台",(-4.28,18.57,4.28,26.25),10.,.19,18.00),
 ("midfront",20.73,"舰桥窄耳台",(3.17,22.16,5.01,24.38),1.5,.17,19.10),
 ("midfront",22.28,"中层指挥平台",(-6.73,20.59,6.73,32.25),14.,.21,0.),
 ("midfront",23.41,"中层外挑耳台",(3.78,24.68,6.75,27.66),3.,.19,22.28),
 ("midfront",24.78,"前倾观察喙台",(-3.08,28.62,3.08,33.53),4.,.20,23.59),
 ("midfront",27.78,"上层环形舰桥平台",(-5.36,19.49,5.36,30.44),20.,.24,0.),
 ("midfront",30.18,"舰桥顶部瞭望台",(-2.76,24.16,2.76,30.45),9.,.18,27.78),
 ("midback",8.79,"后端高台",(-7.,-70.75,7.,-59.05),22.,.26,5.48),
 ("midback",10.38,"后部小侧台",(3.67,-32.36,6.10,-29.27),2.4,.18,8.1),
 ("midback",10.34,"后烟囱外伸小台",(5.52,-15.26,9.37,-12.62),2.6,.18,8.0),
 ("midback",12.78,"后炮台主平台",(-6.06,-34.5,6.06,-20.24),22.,.24,8.08),
 ("midback",15.08,"后炮台上平台",(-2.7,-34.52,2.7,-30.14),7.,.21,12.78),
 ("midback",17.01,"后圆盘小平台",(-1.86,-27.16,1.86,-23.49),5.,.20,12.78),
 ("midback",18.33,"后烟囱环行平台",(-7.23,-11.37,7.23,-3.37),14.,.19,17.0),
 ("midback",18.23,"后烟囱邻接平台",(-6.03,-21.49,6.03,-11.42),8.,.20,16.8),
 ("midback",22.67,"后桅下小平台",(-.94,-22.05,.94,-19.00),2.9,.18,21.30),
 ("midback",33.83,"后桅观察平台",(-3.12,-21.17,3.12,-18.70),5.,.18,0.),
)

def stadium(cx,z,w,l,n=12):
    t=np.linspace(0.,2.*np.pi,n,endpoint=False)+np.pi/n
    return Polygon(np.c_[cx+w*.5*np.cos(t),z+l*.5*np.sin(t)])


def part_area(p):
    return np.array(p.exterior.coords)[:-1]


def pod(e,cap,low,hi,label,shrink=.80):
    from shapely.affinity import scale
    c=scale(cap,xfact=shrink,yfact=shrink)
    return e.block(BODY,c,low,hi,label)


def shaped_shell(e,src,ylist,center,label,n=16):
    cx,cz=center
    angles=np.linspace(0.,2*np.pi,n,endpoint=False)
    directions=np.c_[np.cos(angles),np.sin(angles)]
    loops=[]
    for y,sx,sz in ylist:
        section=cut(src,1,y)
        v=section.reshape(-1,3)
        v=v[(abs(v[:,0]-cx)<sx*1.18)&(abs(v[:,2]-cz)<sz*1.23)]
        d=v[:,[0,2]]-center
        if len(d):
            r=np.linalg.norm(d/np.array([sx,sz]),axis=1)
            points=d[(r>.56)&(r<1.35)]
        else:
            points=np.empty((0,2))
        samples=[]
        for d in directions:
            nominal=1./np.linalg.norm(d/np.array([sx,sz]))
            if len(points):
                p=points@d
                side=np.abs(points[:,0]*d[1]-points[:,1]*d[0])
                sel=(p>.55*nominal)&(side<.55)
                if sel.any():
                    nominal=.64*np.clip(p[sel].max(),.65*nominal,1.15*nominal)+.36*nominal
            samples.append([cx+nominal*d[0],y,cz+nominal*d[1]])
        loops.append(np.array(samples))
    ids=[]
    for k,(a,b) in enumerate(zip(loops,loops[1:])):
        for j in range(n):
            z=(j+1)%n
            p=np.array([a[j],a[z],b[z],b[j]])
            inside=p.copy()
            inside[:,0]=(inside[:,0]-cx)*.935+cx
            inside[:,2]=(inside[:,2]-cz)*.947+cz
            color=METAL if "指挥" in label and k==len(loops)-2 else GRAY
            ids.append(e.slab(BODY,p,inside,color,role=label,armor=8))
    return ids


def pick_surface(src,y,bounds,minimum):
    envelope=box(*bounds)
    regions=[]
    for p in plane_regions(src,y,.014):
        s=p.intersection(envelope)
        for q in getattr(s,"geoms",[s]):
            if q.geom_type=="Polygon" and q.area>minimum:
                regions.append(q)
    if not regions:
        return []
    pieces=[]
    from shapely.geometry.polygon import orient
    for p in regions:
        p=p.buffer(.075,join_style=2).buffer(-.075,join_style=2).simplify(.41)
        if p.area>.5 and (p.convex_hull.area-p.area)/p.area<.085 and not p.interiors:
            p=p.convex_hull
        if p.is_empty:
            continue
        for q in getattr(p,"geoms",[p]):
            if q.geom_type=="Polygon" and q.area>minimum*.8:
                # Preserve the larger source cutouts; remove tiny trim holes.
                parts=[a for a in q.interiors if Polygon(a).area>.48]
                pieces.append(orient(Polygon(q.exterior,parts)))
    return pieces


def build_upper(e):
    from shapely.affinity import scale
    data=trilon()
    src={side:named(data,"gsb038_schlieffen_1944_"+side) for side in ("midfront","midback")}
    e.rect(BODY,0.,33.4,9.05,24.1,7.84,15.18,"前上层建筑中轴承重舱")
    e.rect(BODY,0.,47.2,12.6,9.46,7.84,10.37,"艏部大平台前座")
    shaped_shell(e,src["midfront"],[(15.15,4.30,4.80),(21.46,3.94,4.54),
             (22.28,4.95,5.43),(23.60,3.83,4.18),(26.10,3.88,3.96),(27.76,4.42,4.75)],
             np.array([0.,25.67]),"多层指挥塔曲面",12)
    shaped_shell(e,src["midfront"],[(27.76,3.79,4.67),(28.88,2.79,4.09),(30.16,2.64,3.05)],
                 np.array([0.,26.15]),"舰桥顶屋侧壁",8)
    fallback=[]
    for side,y,label,bounds,minimum,thick,support in PLANS:
        polygons=pick_surface(src[side],y,bounds,minimum)
        if not polygons:
            l,a,r,b=bounds
            polygons=[stadium((l+r)*.5,(a+b)*.5,(r-l)*.93,(b-a)*.93,8)]
            fallback.append(label)
        for p in polygons:
            objects=[(p,"")]
            if "烟囱环行" in label or "烟囱邻接" in label:
                shell=p.convex_hull
                if shell.area<1.30*p.area:
                    p=shell
                    objects=[(p,"")]
            if bounds[0]>.1:
                objects.append((scale(p,xfact=-1,yfact=1,origin=(0.,0.)),"左舷"))
            for q,sfx in objects:
                pts=part_area(q)
                ids=e.block(BODY,q,y-thick,y,label+sfx)
                # The broad platform sits on a smaller deckhouse. Side
                # wings get visible stays and maintain their walkable edges.
                extra=[]
                center=np.array([q.centroid.x,q.centroid.y])
                if support and y-support>.5:
                    if abs(center[0])<.5 and q.area>13.:
                        ll,ff,rr,aa=q.bounds
                        mask=stadium(q.centroid.x,q.centroid.y,(rr-ll)*.62,(aa-ff)*.70,8)
                        body=mask.intersection(q.buffer(-.12)).convex_hull.simplify(.35)
                        extra+=e.block(BODY,body,support-.03,y-thick+.028,label+"下部承重舱")
                    else:
                        for rail in (-.64,.64):
                            loc=center+[0.,rail*np.ptp(pts[:,1])*.34]
                            inner=[loc[0]*.71,support-.045,loc[1]-.22]
                            outer=[loc[0],y-thick+.036,loc[1]]
                            extra.append(e.beam(BODY,inner,outer,.182,.202,label+"斜承托"))
                e.plan["platforms"].append(dict(name=label+sfx,level=y,outline=pts.tolist(),parts=ids,
                          supports=extra,holes=[list(r.coords) for r in q.interiors]))
    e.plan["platform_fallback"]=fallback
    # Source-mounted features make the rough decks readable without
    # drawing a window in a place where there is an actual opening.
    e.rect(BODY,0.,29.70,4.7,1.10,27.78,29.47,"驾驶室前围窗台",DARK)
    e.rect(BODY,0.,24.95,2.0,4.68,27.78,30.12,"舰桥顶部中梁")
    for side in (-1.,1.):
        x=side*6.7
        for z,top,base in ((38.2,15.18,10.38),(27.2,12.76,8.08),(-28.3,12.78,8.08)):
            e.beam(BODY,[x*.76,base,z-.38],[x*.93,top-.08,z],.21,.22,"翼台支柱")
    add_masts(e)
    return src


def add_masts(e):
    # Tapered centerlines measured from the two elevated source platforms.
    for z,base,top,lean in ((18.9,15.18,42.45,-1.92),(-19.66,18.23,47.35,-1.40)):
        knots=[base,base+(top-base)*.35,base+(top-base)*.69,top]
        for j,(a,b) in enumerate(zip(knots,knots[1:])):
            f=lambda y:[0.,y,z+lean*(y-base)/(top-base)]
            e.beam(BODY,f(a-.025),f(b),.38-j*.08,.39-j*.085,"桅杆承托与细立段")
        for ratio,width in ((.63,3.06),(.82,2.24),(.94,1.48)):
            y=base+ratio*(top-base)
            at=z+lean*ratio
            e.beam(BODY,[-width,y,at-.04],[width,y,at+.04],.115,.14,"桅杆横桁")

