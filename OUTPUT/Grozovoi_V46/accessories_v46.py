from gear_v46 import *
from build_v45 import assemble
from shapely.geometry import MultiPoint


def transformed_mesh(pieces,assets):
    return np.concatenate([v[f] for v,f in (B.world_mesh(p,assets) for p in pieces)])


class Clearance:
    def __init__(self,edit,assets):
        self.items=[]
        for i,p in edit.parts.items():
            if p.get('id') in assets.keys()|{'701','0'} and p.get('isCustomPart')!='true':
                v,f=B.world_mesh(p,assets)
                if v[:,1].max()>2.5:
                    self.add(v[f],i)
        self.first_new=len(self.items)
        self.lows=np.array([u[0] for u in self.items])
        self.highs=np.array([u[1] for u in self.items])

    def add(self,t,i):
        lo,hi=geom_bounds(t)
        self.items.append((lo,hi,t,i))

    def conflict(self,mesh,wall=None,floor=None):
        lo,hi=geom_bounds(mesh)
        near=np.flatnonzero(np.all((self.highs>=lo)&(self.lows<=hi),axis=1))
        for j in (*near,*range(self.first_new,len(self.items))):
            a,b,t,i=self.items[j]
            if np.any(b<lo) or np.any(a>hi):
                continue
            existing=t[np.all((t.max(1)>=lo)&(t.min(1)<=hi),axis=1)]
            if not len(existing):
                continue
            # Fast path also finds an object wholly enclosed by another small item.
            if np.all(a<lo-.004) and np.all(b>hi+.004):
                if max(b-a)<3.0 and np.prod(hi-lo)<.72*np.prod(b-a):
                    return i
            hits=intersections(mesh,existing)
            if not len(hits):
                continue
            if floor is not None and max(hits[:,1])<=floor+.029:
                continue
            if wall is not None:
                axis,sign,plane=wall
                if max(sign*(hits[:,axis]-plane))<.022:
                    continue
            return i
        return None


def lie_on_deck(pieces,floor,assets,y0):
    v=np.concatenate([B.world_mesh(p,assets)[0] for p in pieces])
    foot=v[v[:,1]<=v[:,1].min()+.008][:,[0,2]]
    if MultiPoint(foot).convex_hull.area<1e-8:
        return None
    vals,bottom=bearing_data(pieces,assets,floor,y0)
    if not np.isfinite(vals).all() or np.ptp(vals)>.105:
        return None
    dy=float(vals.min()-bottom-.010)
    if abs(dy)>.155:
        return None
    for p in pieces:
        fittings.move(p,[0,dy,0])
    return float(vals.max())


def wall_surface(edit):
    groups=edit.groups
    ids = set(groups['Upper Screens']+groups['Stern Hull']+groups['Bow Hull']+groups['Hull Midbody'])
    t=B.triangles(edit.parts,ids)
    t=t[t[:,:,1].max(1)>2.9]
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    return t,n/np.maximum(1e-15,np.linalg.norm(n,axis=1))[:,None]


def wall_anchor(v,walls):
    lo,hi=v.min(0),v.max(0); mid=(lo+hi)/2
    options=[]
    t,n=walls
    for axis in (0,2):
        other=2-axis
        coords=[1,other]
        low,high=t.min(1),t.max(1)
        patch=np.all((low[:,coords]<mid[coords]+.04)&(high[:,coords]>mid[coords]-.04),axis=1)
        patch&=(high[:,axis]>lo[axis]-.18)&(low[:,axis]<hi[axis]+.18)
        for sign in (-1,1):
            subset=t[patch&(n[:,axis]*sign>.76)]
            if not len(subset):
                continue
            back=lo[axis] if sign>0 else hi[axis]
            subset=subset[(subset[:,:,axis].max(1)>back-.16)&(subset[:,:,axis].min(1)<back+.16)]
            if not len(subset):
                continue
            q=np.array([mid[coords],mid[coords]+[.29*(hi[1]-lo[1]),0],
                         mid[coords]-[.29*(hi[1]-lo[1]),0],mid[coords]+[0,.28*(hi[other]-lo[other])],
                         mid[coords]-[0,.28*(hi[other]-lo[other])]])
            hit=B.exterior(q,subset[:,:,[axis,*coords]],sign)
            if not np.isfinite(hit).all() or np.ptp(hit)>.064 or abs(hit[0]-back)>.15:
                continue
            score=abs(hit[0]-back)+.09*(hi[axis]-lo[axis])/(max(hi[other]-lo[other],.01))
            options.append((score,axis,sign,float(hit[0])))
    return min(options)[1:] if options else None


def wall_stock(key,v,assets,wall):
    axis,sign,surface=wall
    lo,hi=v.min(0),v.max(0)
    size=hi-lo
    center=(lo+hi)/2
    center[axis]=surface+sign*(size[axis]/2-.013)
    yaw={(0,1):90.,(0,-1):-90.,(2,1):0.,(2,-1):180.}[axis,sign]
    kind=key.split('_',1)[0]
    if kind in ('cm029','rm273','rm208','rm104','rm233','rm232'):
        code=1247 if size[1]<.86 else 1248
        dims=[size[2-axis],size[1],size[axis]]
        paint='5F4240' if kind=='rm273' else COLOR_STEEL
        part=center_fit(code,assets,center,dims,[0,yaw,0],paint)
        return [part]
    if kind=='rm214':
        return [center_fit(1270,assets,center,[size[2-axis],size[1],size[axis]],[0,yaw,0],'8A4D3C')]
    if kind in ('rm020','rm225'):
        radius=.48*min(size[2-axis],size[1])
        normal=np.zeros(3); normal[axis]=sign
        a=center-normal*size[axis]/2
        if kind=='rm020':
            return [rod(a,a+normal*size[axis]*.33,radius*.54,COLOR_DARK),
                    rod(a+normal*size[axis]*.29,a+normal*size[axis],radius*.33,COLOR_STEEL,radius)]
        return [rod(a,a+normal*size[axis]*.56,radius,COLOR_DARK),
                rod(a+normal*size[axis]*.53,a+normal*size[axis],radius*.79,'70534A',radius*.65)]
    return []


FLOOR_DETAILS={
 'rm060':'舱盖','rm286':'舱盖','rm221':'通风帽','rm295':'通风筒','rm281':'系缆桩',
 'rm282':'导缆器','rm290':'卷缆盘','rm291':'卷缆盘','cm011':'消防栓','rm008':'传声管',
 'rm028':'信号灯','rm199':'桅灯','rm200':'尾灯','rm021':'尾灯','rm173':'信号灯','rm070':'望远镜',
 'rm157':'气瓶','rm270':'救生筏','rm311':'甲板桶架','rm096':'扫雷浮具','rm299':'甲板手推车',
 'cm076':'碰垫','rm231':'物资装置','rm196':'方位仪','rm266':'车钟','cm056':'舰钟',
 'cm030':'清洁工具架','cm028':'清洁工具架','rm208':'信号旗箱','rm061':'缆绳篮',
}
WALL_DETAILS={'cm029':'应急箱','rm273':'消防器材箱','rm214':'救生圈','rm020':'传声扬声器',
              'rm104':'电话箱','rm225':'报警器','rm208':'信号旗箱','rm232':'开关盒','rm233':'开关盒'}

ASSEMBLE={'rm060','rm286','rm221','rm295','rm281','rm282','rm290','rm291','cm011'}
DIRECT={'rm008':1646, 'rm199':1200,'rm200':1200,'rm021':1200,'rm028':1200,'rm173':1200,
        'rm070':1645,'rm096':113,'rm196':1200,'rm266':1200,'cm056':712}


def deck_stock(key,v,assets):
    kind=key.split('_',1)[0]
    lo,hi=v.min(0),v.max(0)
    if kind in ASSEMBLE:
        return assemble(key,v,assets)
    dims=hi-lo
    yaw=0.
    if max(dims[0],dims[2]) > min(dims[0],dims[2])*1.3:
        yaw=rect_direction(v)
    c,d=frame(v,yaw)
    y=np.array([0.,1.,0.])
    if kind in DIRECT:
        return [fit(DIRECT[kind],assets,c,d,yaw)]
    if kind=='rm270':
        if d[1]>.6 and min(d[[0,2]])<.64:
            angle = [0,yaw,0] if d[0]<d[2] else [0,yaw+90,0]
            return [center_fit(1262,assets,c+y*d[1]/2,d,angle,COLOR_STEEL)]
        return [fit(1261,assets,c,d,yaw,COLOR_STEEL)]
    if kind in ('rm157','cm076'):
        r=.48*min(d[[0,2]])
        body=rod(c,c+y*d[1]*.906,r,COLOR_DARK,r*.96)
        cap=rod(c+y*d[1]*.902,c+y*d[1],r*.77,COLOR_STEEL,r*.56)
        if kind=='cm076':
            band=rod(c+y*d[1]*.32,c+y*d[1]*.37,r*1.02,COLOR_STEEL)
            return [body,cap,band]
        return [body,cap]
    if kind=='rm311':
        air=np.array([0.,d[1]*.47,0.])
        axis=rotation(yaw)[:,2]*d[2]*.48
        center=c+air
        r=min(d[0]*.45,d[1]*.45)
        barrel=rod(center-axis,center+axis,r,COLOR_DARK)
        bands=[rod(center+axis*u,center+axis*(u+.12),r*1.013,COLOR_STEEL) for u in (-.71,.60)]
        seat=fit(1422,assets,c,[1.7*r,max(.12,d[1]*.14),d[2]*.72],yaw,COLOR_STEEL)
        return [seat,barrel,*bands]
    if kind=='rm299':
        # The cart has a low U-frame with two wheels. Reuse the open base and solid axles.
        base=fit(1040,assets,c,[d[0]*.7,.19,d[2]*.94],yaw,COLOR_DARK)
        spread=rotation(yaw)[:,0]*d[0]*.38
        length=rotation(yaw)[:,2]*d[2]*.36
        bits=[base]
        for side in (-1,1):
            mid=c+side*spread+y*d[1]*.22
            bits.append(rod(mid-spread*.16,mid+spread*.16,d[1]*.21,COLOR_DARK))
            bits.append(rod(mid-length,mid+length,.045,COLOR_STEEL))
        bits.append(fit(1422,assets,c+y*.16,[d[0]*.93,d[1]-.16,.18],yaw,COLOR_STEEL))
        return bits
    if kind=='rm231':
        return [fit(1247,assets,c,d,yaw,COLOR_DARK)]
    if kind=='rm208':
        return [fit(1248,assets,c,d,yaw,COLOR_STEEL)]
    if kind=='rm061':
        r=.5*min(d[0],d[2])
        return [rod(c,c+y*d[1],r*.9,'675747',r)]
    return []


def swab_rack(t,assets):
    cm=split(t)
    lo,hi=geom_bounds(t)
    best=max(cm,key=lambda p: max(np.ptp(p.reshape(-1,3),axis=0)[[0,2]])-np.ptp(p[:,:,1])*.36)
    frame_v=best.reshape(-1,3)
    yaw=rect_direction(frame_v)
    c,d=frame(frame_v,yaw)
    c[1]=lo[1]
    rack=fit(1422,assets,c,[d[0]*.88,.88,d[2]*.95],yaw,COLOR_STEEL)
    items=[rack]
    for t0 in cm:
        v=t0.reshape(-1,3)
        if np.ptp(v[:,1]) < 1.00:
            continue
        if max(np.ptp(v,axis=0)[[0,2]])>.40:
            continue
        lower=v[v[:,1]<v[:,1].min()+.06].mean(0)
        upper=v[v[:,1]>v[:,1].max()-.06].mean(0)
        items.append(rod(lower-[0,.04,0],upper,.023,'716353'))
    return items


def accessory_candidates(edit,floor,source,assets):
    wall=wall_surface(edit)
    tests=Clearance(edit,assets)
    catalog={key.split('_',1)[0]:[] for key in source}
    for key in source:
        catalog[key.split('_',1)[0]].append(key)
    order=('rm060','rm286','rm221','rm295','cm011','rm281','rm282','rm290','rm291',
           'rm270','rm311','cm076','rm096','rm299','rm157','rm214','cm029','rm273','rm008',
           'rm028','rm199','rm200','rm021','rm173','rm070','rm020','rm104','rm225','rm208',
           'rm231','rm232','rm233','rm196','rm266','cm056','cm030','cm028','rm061')
    stats=Counter()
    placed=[]
    unused=[]
    for kind in order:
        for key in catalog.get(kind,[]):
            src=source[key]
            v=np.unique(src.reshape(-1,3).round(7),axis=0)
            lo,hi=v.min(0),v.max(0)
            if lo[1]<2.60:
                continue
            mounted=surface=None
            if kind in FLOOR_DETAILS:
                pieces=swab_rack(src,assets) if kind in ('cm030','cm028') else deck_stock(key,v,assets)
                surface=lie_on_deck(pieces,floor,assets,lo[1])
                if surface is None:
                    stats[kind,'support']+=1;continue
            else:
                mounted=wall_anchor(v,wall)
                if mounted is None:
                    stats[kind,'support']+=1;continue
                pieces=wall_stock(key,v,assets,mounted)
            t=transformed_mesh(pieces,assets)
            blocked=tests.conflict(t,wall=mounted,floor=surface)
            if blocked is not None:
                stats[kind,'collision']+=1;continue
            if len(pieces)+len(edit.parts)>PART_LIMIT:
                unused.append((key,len(pieces)));continue
            label=(FLOOR_DETAILS|WALL_DETAILS)[kind]
            ids=put(edit,pieces,key)
            tests.add(t,ids[0])
            stats[kind,'placed']+=1
            placed.append({'label':label,'source':key,'ids':ids,'measured_deck_m':surface,
                           'wall_contact':mounted})
    for k in order:
        print(k,tuple(stats[k,q] for q in ('placed','support','collision')),flush=True)
    print('Access. parts',len(edit.parts),unused,flush=True)
    return placed,stats

