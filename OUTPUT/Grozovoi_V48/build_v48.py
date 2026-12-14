from collections import Counter
from copy import deepcopy
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V47'))
import build_v47 as previous
from build_v47 import B, ET, N, OBJ, access_deck, digest, forward, group_ids, np, obj, read, same_xml, split, stock, write_json
from gear_v46 import box, center_fit, deck_at, fit, frame, geom_bounds, height, intersections, rect_direction, rod
from accessories_v46 import Clearance, deck_stock, lie_on_deck, swab_rack, transformed_mesh, wall_stock
from check_v41 import point_distances

BASE=D/'input_live_V47.na'
LIVE=previous.LIVE.with_name('Grozovoi_V47.na')
MODEL=D/'Grozovoi_V48.na'
SHA='792fcd844053dcfe92e6161717446901811e2183ada7c266f4778d626a45af1d'
LIMIT=4900
GREY='657580'
DARK='374048'
DETAIL='Hull Fittings'
PHYSICS_CODES=set('54 113 166 172 174 175 717 1242 1247 1248 1252 1256 1262 1270 1538 1645 1646'.split())


class Edit(previous.Edit):
    def __init__(self):
        self.root,self.ship,self.parts=read(BASE)
        self.groups=group_ids(self.ship)
        self.group_elements={g.get('name'):g for g in self.ship.findall('partGroups/group')}
        self.next_id=max(self.parts)+1
        self.added={}
        self.removed={}
        self.changed={}

    def export(self):
        for name,values in self.groups.items():
            self.group_elements[name].set('ids',','.join(map(str,values)))
        self.ship.set('description','Grozovoi V48 | Native deck and superstructure fittings')
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)


def mesh_assets():
    with np.load(D/'Native_Extras.npz') as z:
        return previous.v46.prefab_meshes() | {k[1:]:(z[k],z['f'+k[1:]]) for k in z.files if k.startswith('v')}


def mesh(part,assets):
    v,f=B.world_mesh(part,assets)
    return v[f]


def mountable_walls(parts):
    t=np.concatenate([N.mesh(q)[0][N.F] for q in parts.values()
                      if q.get('id') in ('0','701') and B.xyz(q,'position')[1]>2.9])
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    n=n/np.maximum(np.linalg.norm(n,axis=1),1.e-12)[:,None]
    keep=np.max(abs(n[:,[0,2]]),axis=1)>.70
    return t[keep],n[keep], t[keep].min(1),t[keep].max(1)


def wall_mount(vertices,walls,max_offset=.24):
    lo,hi=vertices.min(0),vertices.max(0)
    dim=hi-lo
    c=(lo+hi)/2
    t,n,lower,upper=walls
    results=[]
    for axis in (0,2):
        other=2-axis
        if dim[axis]>.85*dim[other]:
            continue
        order=[axis,1,other]
        p=c[[1,other]]
        d=dim[[1,other]]
        pattern=np.array([[0,0],[-.40,0],[.40,0],[0,-.38],[0,.38],
                           [-.29,-.29],[.29,-.29],[-.29,.29],[.29,.29]])
        sample=p+pattern*d
        for s in (-1,1):
            back=lo[axis] if s>0 else hi[axis]
            candidate=np.all((lower[:,[1,other]]<=sample.max(0)+.015)&
                             (upper[:,[1,other]]>=sample.min(0)-.015),axis=1)
            candidate&=(lower[:,axis]<back+max_offset)&(upper[:,axis]>back-max_offset)
            candidate&=n[:,axis]*s>.83
            v=B.exterior(sample,t[candidate][:,:,order],s) if np.any(candidate) else np.full(len(sample),np.inf)
            if not np.isfinite(v).all() or np.ptp(v)>.023 or abs(v[0]-back)>max_offset:
                continue
            surface=v.min() if s>0 else v.max()
            results.append((abs(v[0]-back),axis,s,float(surface),float(np.ptp(v))))
    return min(results)[1:] if results else None


def mount_stock(code,assets,source,wall,color):
    axis,s,level,span=wall
    lo,hi=geom_bounds(source)
    d=hi-lo
    c=(lo+hi)/2
    thickness=max(d[axis],.032)
    c[axis]=level+s*(thickness/2-.006)
    yaw={(0,1):90.,(0,-1):-90.,(2,1):0.,(2,-1):180.}[axis,s]
    return center_fit(code,assets,c,[d[2-axis],d[1],thickness],[0,yaw,0],color)


class Build:
    def __init__(self):
        self.e=Edit()
        self.assets=mesh_assets()
        self.scene=Clearance(self.e,self.assets)
        self.floor=access_deck(self.e.parts,self.e.groups)
        self.walls=mountable_walls(self.e.parts)
        self.source=obj()
        self.results=[]
        self.rejected={}
        self.catalog=json.loads((D.parents[1]/'work/native_catalog/raw.json').read_text('utf-8'))

    def add(self,key,name,pieces,method,support=None,allow=()):
        if len(self.e.parts)+len(pieces)>LIMIT:
            self.rejected[key]='budget'
            return []
        t=transformed_mesh(pieces,self.assets)
        if method in ('wall','deck'):
            wall=support[:3] if method=='wall' else None
            floor=support if method=='deck' else None
            blocker=self.scene.conflict(t,wall=wall,floor=floor)
            if blocker is not None and blocker not in allow:
                self.rejected[key]=['clearance',int(blocker)]
                return []
        ids=[self.e.put(p,DETAIL,key) for p in pieces]
        geom=[mesh(p,self.assets) for p in pieces]
        for i,v in zip(ids,geom,strict=True):
            self.scene.add(v,i)
        self.results.append({'source':key,'name':name,'method':method,'parts':ids,'support':support})
        return ids

    def remove_cosmetic_physics(self):
        native={x['prefab']:x for x in self.catalog if x.get('prefab') in PHYSICS_CODES and x.get('cl')==3}
        assert native.keys()==PHYSICS_CODES
        for row in native.values():
            assert set(row['components'])<= {'PartAttribute','Part_ColorMask'}
        result=[]
        for i,p in self.e.parts.items():
            if p.get('id') not in native or p.get('ignorePhysics')=='true':
                continue
            p.set('ignorePhysics','true')
            self.e.remember(i,'已核对为非功能装饰舾装，关闭物理计算')
            result.append(i)
        return result

    def marked_cylinders(self):
        p=self.e.parts
        pattern={1:(219,16496,500),-1:(223,16512,518)}
        out=[]
        for sign,targets,keyids in ((1,(16500,16508),('rm311_barrel_dv_199','rm311_barrel_dv_201')),
                                    (-1,(16516,16504),('rm311_barrel_dv_203','rm311_barrel_dv_200'))):
            sample,rack,finish=pattern[sign]
            s=p[sample]
            assert s.get('id')=='1262' and s.find('color').get('hex')=='FF0000'
            s.find('color').set('hex',p[finish].find('color').get('hex'))
            self.e.remember(sample,'样板去除纯红标记并用已有同类件色')
            center=B.xyz(s,'position')
            at=B.xyz(p[rack],'position')
            yaw=B.xyz(s,'rotation')[1]
            for target,key in zip(targets,keyids,strict=True):
                q=deepcopy(s)
                pose=B.xyz(p[target],'position')
                pose+=center-at
                B.set_xyz(q,'position',pose)
                angle=(yaw+B.xyz(p[target],'rotation')[1]-B.xyz(p[rack],'rotation')[1])%360
                B.set_xyz(q,'rotation',[0.,angle,0.])
                anchor=mesh(p[target],self.assets)
                assert len(intersections(mesh(q,self.assets),anchor))>0
                src=self.source[key]
                low,high=geom_bounds(src)
                assert np.all((pose[[0,2]]>=low[[0,2]])&(pose[[0,2]]<=high[[0,2]]))
                ids=self.add(key,'标红圆筒样板复用',[q],'cradle',target)
                out.append({'template':sample,'rack':target,'new':ids[0]})
        return out

    def walls_and_boxes(self):
        prior=json.loads((D.parent/'Grozovoi_V46'/'Verification.json').read_text('utf-8'))
        assigned={r['source']:r['ids'] for r in prior['accessory_sites']}
        groups={'rm214':('救生圈',1270,'A95C47'),
                'rm273':('舱壁消防柜',1247,'68423E'),
                'cm029':('舱壁应急柜',1247,GREY),
                'rm208':('信号旗箱',1248,GREY),
                'rm104':('电话箱',1247,'5D6972'),
                'rm231':('桥楼给养盒',1247,'647381'),
                'rm232':('操作盒',1247,'647381'),
                'rm233':('操作盒',1247,'647381')}
        for key,ts in self.source.items():
            kind=key.split('_',1)[0]
            if kind not in groups and kind not in ('rm020','rm225'):
                continue
            if key in assigned and any(i in self.e.parts for i in assigned[key]):
                continue
            v=ts.reshape(-1,3)
            wall=wall_mount(v,self.walls)
            if wall is None:
                self.rejected[key]='no wall contact'
                continue
            if kind in groups:
                label,code,color=groups[kind]
                p=[mount_stock(code,self.assets,ts,wall,color)]
            else:
                label='舱壁扬声器' if kind=='rm020' else '报警器'
                p=wall_stock(key,v,self.assets,wall[:3])
            self.add(key,label,p,'wall',wall)

    def deck_accessories(self):
        kinds={'cm028':'工具架','cm030':'工具架','rm061':'缆绳篮',
               'cm076':'碰垫','rm221':'小型通风帽','rm295':'立式通风筒','rm286':'甲板舱盖',
               'rm281':'双柱系缆桩','rm282':'导缆器','cm011':'消防栓'}
        # Same-family placements already accounted for by the factory or previous pass.
        excluded={'rm281_bollard_13','rm281_bollard_18','rm281_bollard_21','rm281_bollard_22',
                  'rm281_bollard_185','rm281_bollard_186','rm281_bollard_187','rm281_bollard_188',
                  'rm281_bollard_328','rm281_bollard_329','rm282_fairlead_23','rm282_fairlead_24',
                  'rm282_fairlead_334','rm282_fairlead_335','rm295_ventilation_30','cm076_fender_131'}
        prior=json.loads((D.parent/'Grozovoi_V46'/'Verification.json').read_text('utf-8'))
        assigned={r['source']:r['ids'] for r in prior['accessory_sites']}
        for key,t in self.source.items():
            kind=key.split('_',1)[0]
            if kind not in kinds or key in excluded or key in assigned and any(i in self.e.parts for i in assigned[key]):
                continue
            v=np.unique(t.reshape(-1,3).round(7),axis=0)
            if kind in ('cm028','cm030'):
                pieces=swab_rack(t,self.assets)
            else:
                pieces=deck_stock(key,v,self.assets)
            y=lie_on_deck(pieces,self.floor,self.assets,v[:,1].min())
            if y is None:
                self.rejected[key]='no deck contact'
                continue
            self.add(key,kinds[kind],pieces,'deck',y)

    def deck_loops(self):
        for loc in ('midback_99','midfront_204'):
            for n,t in enumerate(split(self.source[loc])):
                v=np.unique(t.reshape(-1,3).round(5),axis=0)
                l,h=v.min(0),v.max(0)
                size=h-l
                # This repeated component is the U-shaped access loop beside the deckhouse.
                if len(t)!=48 or len(v)!=28 or np.max(abs(size-[.101,.340,.259]))>.007:
                    continue
                c=(l+h)/2
                y=deck_at(self.floor,c[0],c[2],l[1],down=.17,up=.12)
                name=f'{loc}/{n}'
                if y is None:
                    self.rejected[name]='loop footing'
                    continue
                c[1]=y+size[1]/2-.011
                p=center_fit(929,self.assets,c,[size[2],size[0],size[1]],[-90,90,0],GREY)
                self.add(name,'甲板弯形登踏环',[p],'deck',y)

    def stern_staff(self):
        parts=split(self.source['stern_34'])
        tip=parts[192].reshape(-1,3)
        bottom=tip[tip[:,1]<tip[:,1].min()+.06].mean(0)
        top=tip[tip[:,1]>tip[:,1].max()-.05].mean(0)
        c=np.array([0.,0.,-67.080])
        bearing=deck_at(self.floor,*c[[0,2]],3.65,down=.095,up=.12)
        assert bearing is not None
        c[1]=bearing+.024
        plate=box(c,[1.112,.066,.410],GREY)
        base=rod([0,bearing+.045,-67.067],bottom+[0,.045,0],.176,DARK,.09)
        mast=rod(bottom,top,.085,GREY,.043)
        bits=[plate,base,mast]
        brace_checks=[]
        for k in (158,200):
            v=np.unique(parts[k].reshape(-1,3).round(6),axis=0)
            a=v[v[:,1]<3.67].mean(0)
            b=v[v[:,1]>6.6].mean(0)
            y=deck_at(self.floor,*a[[0,2]],a[1],down=.16,up=.13)
            assert y is not None
            a[1]=y-.018
            z=bottom[2]+(b[1]-bottom[1])/(top[1]-bottom[1])*(top[2]-bottom[2])
            b[2]=z; b[0]=0.
            side_rest=box(a+[0,.021,0],[.125,.057,.15],DARK)
            bits += [side_rest,rod(a,b,.041,GREY,.032)]
            brace_checks.append(a.tolist())
        for key,code in (('rm200_running_lights_b_67',1258),('rm021_screened_speed_light_38',1258),
                         ('rm200_running_lights_b_66',1258)):
            t=self.source[key]
            lo,hi=geom_bounds(t)
            center=(lo+hi)/2
            center[2]-=.016
            light_size=(hi-lo)*[.95,.93,.92]
            y=center[1]-light_size[1]/2-.010
            z=bottom[2]+(y-bottom[1])/(top[1]-bottom[1])*(top[2]-bottom[2])
            want=abs(center[2]-z)
            bits.append(box([0,y,(center[2]+z)/2],[max(.125,(hi-lo)[0]*.76),.034,want+.105],GREY))
            bits.append(center_fit(code,self.assets,center,light_size,[0,180,0],'626E75'))
        ids=self.add('stern_34/161,158,192,200 和三个原灯位','艉旗杆与灯架',bits,'assembly',bearing)
        assert len(ids)==13
        return {'parts':ids,'foot_m':bearing,'stays':brace_checks,'axis':np.array([bottom,top]).tolist()}


