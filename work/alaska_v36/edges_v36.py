from dataclasses import dataclass

from survey_v36 import ids, native, np, points, unit, world, xml_xyz
from build_v35 import DECK, UPPER
from sculpt import Decks


FLIGHT=(1325,1327,1329,1331,1333,1335,1337)
HANGAR=(1470,1471,1472)
BLUE=(154,155,462,2691,2692,2693)
MODERN=tuple(range(1285,1293))
UP=np.array([0.,1.,0.])


@dataclass
class DeckEdges:
    triangles: np.ndarray

    def __post_init__(self):
        self.vertices=self.triangles.reshape(-1,3,3)
        self.a=self.vertices.reshape(-1,3)
        self.c=np.roll(self.vertices,-1,axis=1).reshape(-1,3)
        self.delta=self.c-self.a
        self.field=Decks(self.triangles)

    def side(self,z,side,y):
        dz=self.delta[:,2]
        ok=(abs(dz)>1e-9)&(z>=np.minimum(self.a[:,2],self.c[:,2])-2e-5)&(z<=np.maximum(self.a[:,2],self.c[:,2])+2e-5)
        hit=self.a[ok]+(z-self.a[ok,2])[:,None]/dz[ok,None]*self.delta[ok]
        if len(hit)==0:
            raise ValueError(f'No deck side at Z={z}')
        dy=abs(hit[:,1]-y)
        near=hit[dy<=min(max(dy.min()+.045,.09),.22)]
        if not len(near):
            raise ValueError(f'No adjacent deck height at Z={z}, Y={y}, nearest {dy.min()}')
        return near[np.argmax(near[:,0]*side)]


def surfaces(b):
    keys=set()
    for group in ('Main deck','Flight deck','Raised deck'):
        keys.update(i for i in ids(b.groups[group]) if b.old[i].get('id')=='701' and b.old[i].get('ignorePhysics')!='true')
    keys.update((1338,1340,1342,1344))

    def fit(keys):
        return DeckEdges(np.concatenate([native.mesh(b.changed.get(i,b.old[i]))[0][native.F[8:10]] for i in sorted(keys)]))

    return {'deck':fit(keys),'roof':fit(HANGAR),'flight':fit(FLIGHT)},sorted(keys)


def rail_endpoints(p,b):
    key=int(p.get('id'));lo,hi=b.lo[key],b.hi[key]
    return world(p,[[0,0,lo[2]],[0,0,hi[2]]])


def reduce_path(v):
    if len(v)<=2:
        return v
    zrel=(v[:,2]-v[0,2])/(v[-1,2]-v[0,2]);chord=v[0]+zrel[:,None]*(v[-1]-v[0])
    error=np.linalg.norm((v-chord)*[1,1.5,0],axis=1)
    mid=int(np.argmax(error))
    if error[mid]<.031:
        return v[[0,-1]]
    return np.concatenate([reduce_path(v[:mid+1])[:-1],reduce_path(v[mid:])])


def stock_rail(b,code,start,end,height,group,source,i=None):
    z=unit(end-start);x=unit(np.cross(UP,z));y=np.cross(z,x)
    frame=np.column_stack((x,y,z)); pos=(start+end)*.5
    depth=np.linalg.norm(end-start)
    factors=np.array([1,height/(b.hi[code][1]-b.lo[code][1]),depth/(b.hi[code][2]-b.lo[code][2])])
    if i is not None:
        b.transform(i,pos,frame,factors,'Refit original railing to actual exposed deck edge')
        return i
    return b.stock_part(code,'Repositioned deck perimeter railing',pos,factors,frame,color='7B8585',group=group,source=source)


def railings(b):
    b.edges,deck_keys=surfaces(b)
    b.evidence['deck_ids']=deck_keys
    b.deck=b.edges['deck'].field
    observed=[]
    for i in BLUE:
        for q in rail_endpoints(b.old[i],b):
            v=b.edges['roof'].side(q[2],np.sign(q[0]),q[1]+.026)
            observed.append(abs(v[0]-q[0]))
    offset=float(np.median(observed))
    assert .055<offset<.16
    b.evidence['rail_clearance']=dict(references=list(BLUE),inset_m=offset,reference_range_m=[min(observed),max(observed)])
    pending=[]
    for i,p in b.old.items():
        code=int(p.get('id'))
        if code not in MODERN:
            continue
        pair=rail_endpoints(p,b)
        middle=pair.mean(0)
        height=float(xml_xyz(p.find('scale'))[1])
        if -60.1<middle[2]<-35.70 and 8.95<middle[1]<9.35:
            b.remove((i,),'Replace flight deck upright railing with horizontal safety net')
            continue
        if i in (2708,2737):
            b.remove((i,),'Extend railing around true aft deck edge')
            continue
        if i in BLUE:
            b.details['rails'].append(dict(id=i,deck='roof',reference=True))
            continue
        if i in (2705,2734):
            # The bulwark transition begins at Z=65.1768. End the railing just
            # before it, where the outboard foot still has a continuous deck.
            f=(65.135-pair[0,2])/(pair[1,2]-pair[0,2])
            pair[1]=pair[0]+f*(pair[1]-pair[0])
        z0,z1=pair[:,2]
        assert abs(z1-z0)>.1 and abs(middle[0])>6.4,(i,pair)
        surface='roof' if middle[1]>14 else 'deck'
        side=np.sign(middle[0]);data=b.edges[surface]
        raw=[]
        for f in np.linspace(0,1,max(3,int(np.ceil(abs(z1-z0)/.27))+1)):
            q=pair[0]*(1-f)+pair[1]*f
            v=data.side(q[2],side,q[1]+.026)
            x=v[0]-side*offset
            y=float(data.field.y(x,v[2]))
            assert np.isfinite(y)
            raw.append([x,y-.028,v[2]])
        path=reduce_path(np.array(raw))
        section=[]
        for j,(a,c) in enumerate(zip(path,path[1:])):
            k=stock_rail(b,code,a,c,height,UPPER if surface=='roof' else DECK,[5,'actual exposed deck edge',i],i if j==0 else None)
            b.details['rails'].append(dict(id=k,deck=surface,reference=False,from_id=i))
            section.append(k)
        if min(z0,z1)<-105.25:
            pending.append((side,section[0],path[np.argmin(path[:,2])]))
    # Follow the actual stern chord around the two quarters and leave the central working edge open.
    for side,previous,point in pending:
        path=[point]
        for x,z in [(9.4429,-106.0789),(8.5941,-106.7648),(6.8318,-107.3063)]:
            x=side*(x-offset*.7);z=z+offset*.82
            p=np.array([x,float(b.deck.y(x,z))-.028,z])
            assert np.isfinite(p).all()
            path.append(p)
        for a,c in zip(path,path[1:]):
            k=stock_rail(b,1286,a,c,.925,DECK,[5,'stern corner actual edge'])
            b.details['rails'].append(dict(id=k,deck='deck',reference=False,stern_return=True))
    assert len(pending)==2


def flight_outline(b):
    half=[]
    for i in FLIGHT:
        v=native.mesh(b.old[i])[0]
        half.extend([v[4],v[0]])
    half=sorted({round(v[2],5):v for v in half}.values(),key=lambda v:v[2])
    mirrored=np.asarray(half[::-1])*[-1,1,1]
    return np.concatenate([mirrored,half])


def landing_net(b):
    path=flight_outline(b)
    sections=[];last=None
    for i,(start,end) in enumerate(zip(path,path[1:])):
        t=unit(end-start);out=np.cross(UP,t)
        width=.86
        plane_x=unit(out-UP*.145)
        plane_y=np.cross(t,plane_x)
        # Take deck edge to be zero width. Inner lip has 85 mm of bite into it.
        inside=-.088
        outside=.772
        center_out=(inside+outside)/2
        datum_y=-.029
        n=max(1,int(np.ceil(np.linalg.norm(end-start)/1.84)))
        joints=np.linspace(start,end,n+1)
        for j,(a,c) in enumerate(zip(joints,joints[1:])):
            z_len=np.linalg.norm(c-a)-.017
            center=(a+c)/2+out*center_out+[0,datum_y-.145*center_out,0]
            f=np.column_stack((plane_x,plane_y,t))
            k=b.fit(345,'Flight deck perforated safety net',center,[width,.048,z_len],f,
                    color='738384',group='Flight deck',source=[5,'flight deck perimeter',i,j])
            sections.append(dict(id=k,inner=((a+c)*.5+inside*out).tolist(),outer=((a+c)*.5+outside*out).tolist(),
                                 out=out.tolist(),center=center.tolist(),kind='run'))
        if last is not None:
            last_t,last_out=last
            angle=np.arccos(np.clip(last_out@out,-1,1))
            if angle>.12:
                bis=unit(last_out+out)
                # Match the outboard wedge with a short mesh under the neighboring panels.
                x=unit(bis-UP*.155);z=np.cross(x,UP);y=np.cross(z,x)
                f=np.column_stack((x,y,z))
                corner=start+bis*.34+[0,-.091,0]
                span=2*.79*np.sin(angle/2)+.10
                k=b.fit(345,'Flight net corner joint',corner,[.78,.038,span],f,color='738384',group='Flight deck',
                        source=[5,'flight deck corner',i])
                sections.append(dict(id=k,inner=(start-bis*.02).tolist(),outer=(start+bis*.72).tolist(),
                                     out=bis.tolist(),center=corner.tolist(),kind='corner'))
        last=t,out
    b.details['net']=sections
    b.evidence['net_path']=path.tolist()
