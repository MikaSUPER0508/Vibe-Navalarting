from copy import deepcopy
from pathlib import Path
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V46'))
import build_v46 as v46
from build_v46 import B, ET, N, OBJ, digest, np, read, group_ids, same_xml, write_json
from build_v46 import forward, hull_qa, obj, points_close, ship_floor, split, vertex_part, wave, write_vertices
from gear_v46 import deck_at, stock
from build_v39 import box, height
from check_v39 import intersections
from math import atan2, degrees
import json
import shapely as sh

BASE=D/'input_user_V46.na'
LIVE=v46.LIVE.with_name('Grozovoi_V46.na')
MODEL=D/'Grozovoi_V47.na'
SHA='05881d389704b3edaf36d05797db3f2bd37fd27c36fab4dedff3cd3d5be65559'
TITLE='Grozovoi V47 | Stern decking, tracks and deckhouse stairs'
ARCHIVE=v46.MODEL
PART_LIMIT=4600
MISSING_MIRRORS={40:11695,11549:11550,11559:11560,11635:11636,11657:11656,
                 11681:11680,11754:11753,11757:11758,11762:11761,11765:11766,
                 11770:11769,12326:12325,12766:12765,12768:12767}
MISSING_JOIN_PLATES=(14341,14342,14343,14344,14345)
MIRROR=np.array([-1.,1.,1.])


class Edit(v46.Edit):
    def __init__(self):
        self.root,self.ship,self.parts=read(BASE)
        self.groups=group_ids(self.ship)
        self.group_elements={g.get('name'):g for g in self.ship.findall('partGroups/group')}
        self.next_id=max(self.parts)+1
        self.added={}
        self.removed={}
        self.changed={}

    def recover(self,i,p,groups,reason):
        assert i not in self.parts
        self.ship.insert(0,p)
        self.parts[i]=p
        self.added[i]=reason
        for g in groups:
            self.groups[g].append(i)

    def replace(self,i,p,reason):
        old=self.parts[i]
        self.ship.insert(list(self.ship).index(old),p)
        self.ship.remove(old)
        self.parts[i]=p
        self.remember(i,reason)

    def export(self):
        for group,members in self.groups.items():
            self.group_elements[group].set('ids',','.join(map(str,members)))
        self.ship.set('description',TITLE)
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)


def mirror_shell(archive,current,pair):
    u,f=N.mesh(archive)
    source=N.mesh(current)[0]*MIRROR
    d=np.linalg.norm(u[:,None]-source[None,:],axis=2)
    match=d.argmin(1)
    assert len(set(match))==8 and max(d.min(1))<.00010, pair
    p=deepcopy(archive)
    write_vertices(p,source[match])
    assert forward(N.mesh(p)[0]) and N.volume(*N.mesh(p))>0
    return p


def stern_corners(parts):
    left=N.mesh(parts[11558])[0]
    right=N.mesh(parts[11557])[0]
    assert np.linalg.norm(left[3]-right[0])<.00005
    return left[2],(left[3]+right[0])/2,right[2]


CORNERS={
    11639:((5,7,0),(4,6,1)),
    11644:((6,4,1),(7,5,2)),
    11763:((4,5,0),),
    11764:((5,4,2),)
}


def close_stern(edit):
    _,ship,older=read(ARCHIVE)
    groups=group_ids(ship)
    for i,j in MISSING_MIRRORS.items():
        p=mirror_shell(older[i],edit.parts[j],(i,j))
        own=[name for name,ids in groups.items() if i in ids] or ['Deck']
        edit.recover(i,p,own,f'按当前右舷共边镜像重建，右舷 {j}')
    for i in MISSING_JOIN_PLATES:
        p=deepcopy(older[i])
        own=[name for name,ids in groups.items() if i in ids]
        edit.recover(i,p,own,'艉槽内侧及外缘连接恢复')
    # The inner edges of the two shell halves were 2.24 mm apart in X.
    # Give that internal wall and both pieces of decking one shared corner.
    left=N.mesh(edit.parts[11558])[0]
    right=N.mesh(edit.parts[11557])[0]
    center=(left[[3,1]]+right[[0,1]])/2
    left[[3,1]]=right[[0,1]]=center
    for i,v in ((11558,left),(11557,right)):
        write_vertices(edit.parts[i],v)
        edit.remember(i,'横艉板内角吸附到甲板共同端点')
    corners=stern_corners(edit.parts)
    repaired={}
    for i,entries in CORNERS.items():
        p=edit.parts[i]
        v,f=N.mesh(p)
        for top,bottom,n in entries:
            v[top]=corners[n]
            v[bottom]=corners[n]-[0,.024,0]
        assert forward(v) and N.volume(v,f)>0
        write_vertices(p,v)
        repaired[i]=v
        edit.remember(i,'甲板艉尖与横艉板内缘共边')
    return repaired


def footprint(t,source=False):
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    y=np.abs(n[:,1]) if source else n[:,1]
    q=t[(t[:,:,2].min(1)<-60.9)&(t[:,:,1].min(1)>3.32)&
        (t[:,:,1].max(1)<3.75)&(y>.78*np.linalg.norm(n,axis=1))]
    return sh.union_all(sh.polygons(q[:,:,[0,2]])).intersection(sh.box(-6,-67.38,6,-61.0))


def deck_coverage(parts,source_base):
    mesh=np.concatenate([N.mesh(e)[0][N.F] for e in parts.values()
                         if e.get('id')=='701' and abs(B.xyz(e,'position')[2]+64)<11])
    fixed=footprint(mesh)
    missing=source_base.difference(fixed.buffer(.0008))
    return missing, fixed


INNER2=(
    (0.,-55.677,0.,-55.6965,3.7155,3.789),
    (.831,-55.677,.831,-55.6965,3.7005,3.768),
    (1.5525,-55.677,1.551,-55.6965,3.675,3.7425),
    (1.983,-55.779,1.974,-55.797,3.6615,3.7275),
    (2.322,-56.0655,2.3055,-56.0775,3.651,3.717),
    (2.4975,-56.475,2.4765,-56.478,3.645,3.7125),
    (2.4705,-56.916,2.4495,-56.913,3.6465,3.714),
    (1.9875,-58.5045,1.968,-58.4985,3.6645,3.7305),
    (1.4025,-60.399,1.383,-60.393,3.6675,3.7335),
    (1.101,-61.674,1.0815,-61.671,3.666,3.732),
    (.9345,-63.087,.915,-63.0855,3.660,3.726),
    (.9345,-64.989,.915,-64.989,3.642,3.7125),
    (.9345,-66.8775,.915,-66.8775,2.634,2.706),
)


def rail_cap(q,deck):
    pts=q.copy()
    for i in (0,1):
        x,y,z=q[i]
        h=deck_at(deck,x,z,y,down=.18,up=.17)
        if h is not None:
            pts[[i,i+2],1]+=h-y-.012
    return pts


def stern_upper_surface(parts,groups):
    t=B.triangles(parts,[i for i in groups['Stern Hull']
                         if parts[i].get('id') in ('0','701')])
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    return t[(n[:,1]>.78*np.linalg.norm(n,axis=1))&
             (t[:,:,1].min(1)>3.30)&(t[:,:,1].max(1)<3.83)]


def access_deck(parts,groups,excluded=()):
    current={k:[i for i in ids if i not in excluded] for k,ids in groups.items()}
    # Both outer planks near the tail of the wide guides are ungrouped.
    current['Deck'].extend(i for i in (20,39) if i not in current['Deck'])
    return ship_floor(parts,current)


def revise_rails(edit,source):
    spec=json.loads((v46.D/'Verification.json').read_text('utf-8'))['rails']
    old_ids={i for r in spec for i in r['parts']}
    floor=access_deck(edit.parts,edit.groups,old_ids|{1422,1429})
    stern=split(source['stern_34'])
    tracks=[]
    for name,seq,types in (('内轨',v46.INNER_RUN,(96,96)),
                           ('外轨',v46.OUTER_RUN,(242,56)),('中轨',INNER2,(133,133))):
        for n,side in enumerate((1,-1)):
            raw=[np.array(wave(*s))*[side,1,1] for s in seq]
            if name in ('中轨','外轨'):
                raw[-2][2:,2]-=.0105 if name=='中轨' else .009
                raw[-1][2:,2]-=.027 if name=='中轨' else .0285
            err=points_close(np.concatenate(raw),stern[types[n]])
            assert err<.004,(name,side,err)
            nodes=[rail_cap(q,floor) for q in raw]
            if name in ('内轨','中轨'):
                # Join the two nearly straight spans at each side of the central crossbar.
                a,b,c=nodes[-1],nodes[-2],nodes[-3]
                if name=='中轨':
                    a,b,c=nodes[:3]
                along=(b[0,0]-a[0,0])/(c[0,0]-a[0,0])
                assert np.linalg.norm(b-(a+along*(c-a)),axis=1).max()<.012
                nodes.pop(-2 if name=='内轨' else 1)
            ids=[]
            if name=='中轨':
                old=[]
            else:
                fmt='内侧' if name=='内轨' else '外侧'
                old=list(next(r['parts'] for r in spec if r['type']==fmt and r['side']==side))
                if name=='内轨':
                    nodes=nodes[::-1]
                    edit.drop(old.pop(1),'内轨横联共直段简化')
            for j,(a,b) in enumerate(zip(nodes,nodes[1:])):
                p,_=vertex_part(np.r_[a,b],v46.COLOR_TRACK)
                if old:
                    i=old[j]
                    p.set('instanceId',str(i))
                    edit.replace(i,p,name+' 回到实测甲板高度')
                    ids.append(i)
                else:
                    ids.append(edit.put(p,'Deck Edges','OBJ 中轨'))
            tracks.append({'type':name,'side':side,'ids':ids,'stations':np.array(nodes).tolist(),
                           'source_corner_m':err})
    support=np.r_[floor,stern_upper_surface(edit.parts,edit.groups)]
    for side,i in ((1,1422),(-1,1429)):
        v=N.mesh(edit.parts[i])[0]
        at=v[v[:,0]*side<5.3]
        cols=np.unique(at[:,0].round(6))
        assert len(cols)==2
        near=[]
        for x in cols:
            q=at[abs(at[:,0]-x)<.000001]
            near.append(sorted(q,key=lambda a:a[1]))
        near.sort(key=lambda q:abs(q[0][0]))
        a=np.array([near[0][0],near[1][0],near[0][1],near[1][1]])
        b=rail_cap(np.array([[4.8675,3.504,-57.783],[5.01,3.495,-57.7875],
                            [4.8735,3.6045,-57.783],[5.016,3.5955,-57.7875]])*[side,1,1],support)
        q,_=vertex_part(np.r_[a,b],'5B3832')
        j=edit.put(q,'Deck Edges','外侧宽导轨缺失尾段')
        tracks.append({'type':'舷侧宽导轨尾段','side':side,'join_to':i,'ids':[j],
                       'stations':np.array([a,b]).tolist(),'source_corner_m':0.})
    return tracks


def endpoints_cylinder(p):
    v,_=N.mesh(p)
    centers=(v[:24].mean(0),v[24:].mean(0))
    dia=float(np.mean(np.linalg.norm(v[:24]-centers[0],axis=1))+
              np.mean(np.linalg.norm(v[24:]-centers[1],axis=1)))
    return centers,dia


def cable_251(p,a,b,dia):
    yaw=degrees(atan2(b[0]-a[0],b[2]-a[2]))
    pitch=-degrees(atan2(b[1]-a[1],np.linalg.norm((b-a)[[0,2]])))
    t=stock(251,(a+b)/2,[pitch,yaw,0],[1,1,1],p.find('color').get('hex'),p.find('armor').get('value'))
    t.set('instanceId',p.get('instanceId'))
    rope={'diameter':N.fmt(dia,8),'sides':'12'}
    for k,values in (('start',a),('end',b)):
        for axis,val in zip('XYZ',values):
            rope[k+axis]=N.fmt(val,8)
    t.insert(0,ET.Element('rope',rope))
    return t


def cables(edit):
    stage=json.loads((D.parent/'Grozovoi_V40'/'Build.json').read_text('utf-8'))
    ids=[16368,16379,*[q['id'] for q in stage['aerials']['wire_runs']]]
    out={}
    for i in ids:
        if i not in edit.parts:
            continue
        p=edit.parts[i]
        assert p.get('id')=='0'
        (a,b),dia=endpoints_cylinder(p)
        edit.replace(i,cable_251(p,a,b,dia),'原生 251 缆线，复用原端点')
        out[i]={'a':a.tolist(),'b':b.tolist(),'diameter_m':dia}
    return out


def make_stairs(edit,assets):
    floor=ship_floor(edit.parts,edit.groups)
    rows=[]
    for side in (1,-1):
        z_top=-28.812
        z_bottom=-30.34
        x=side*3.40875
        y_floor=deck_at(floor,x,z_bottom,3.60,down=.12)
        y_top=deck_at(floor,side*2.99,-28.40,5.95,down=.09)
        assert y_floor is not None and y_top is not None
        # The stock stair is three metres of rise; its original top is local z=-2.
        stairs=stock(318,[x,y_floor-.026,z_bottom],[0,180,0],
                    [.7005/.684215,(y_top-y_floor+.026)/3,(z_top-z_bottom)/2],
                    '536572',8)
        start=np.array([side*3.010,y_top,-28.812])
        outer=np.array([side*3.8745,y_top,-28.812])
        front=np.array([side*3.010,y_top,-27.9075])
        front_outer=np.array([side*3.8745,y_top,-27.9075])
        def end(a,b):
            a,b=sorted((a,b),key=lambda q:q[0])
            return np.array([a-[0,.12,0],b-[0,.12,0],a,b])
        platform,v=vertex_part(np.r_[end(front,front_outer),end(start,outer)],'503435')
        # Round the outboard forward corner via the stock hexahedron's top and bottom.
        delta=np.array([side*.075,0,0])
        sel=(np.abs(abs(v[:,0])-3.8745)<.00001)&(abs(v[:,2]+27.9075)<.00001)
        v[sel]-=delta
        write_vertices(platform,v)
        pi=edit.put(platform,'Upper Screens','后甲板室楼梯外伸平台')
        i=edit.put(stairs,'Upper Screens','后甲板室原版斜梯')
        # One outboard guard spans the landing up to the staircase handrail.
        sx=abs(x)+.329*.7005/.684215
        guard=stock(808,[side*sx,y_top-.009,-28.363],[0,0,0],
                    [1,1.15,.847],'475461',5)
        gi=edit.put(guard,'Upper Screens','斜梯平台外舷护栏')
        rows.append({'side':side,'stairs':i,'landing':pi,'guard':gi,'wood_join_y_m':y_top,
                     'bottom_y_m':y_floor,'length_m':z_top-z_bottom})
    return rows

