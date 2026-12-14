import copy
from survey_v32 import BASE,PATH,D,A,R,S,N,V,ET,np,json,part,groups,geo,normal
from build_v31 import GROUP
from upper_v23 import section,loft,flat
from rails_v28 import exterior
from weapons_v32 import STOCK, weapon_plan, local_rotation

MODEL=D/'Grozovoi_V32.na'
INTERMEDIATE=D/'geometry_v32.na'
DESCRIPTION='Grozovoi V32 | OBJ platforms, weapon mounts and calibrated waterline'
STEEL='536572'
FLOOR='515D66'
WEB='41525E'
PLATFORMS=[
    # Source top height, structural bottom height, installed top height.
    ('midfront11',5.985,5.835,5.985,'Port forward AA gallery'),
    ('midfront12',5.985,5.835,5.985,'Starboard forward AA gallery'),
    ('midfront4',8.3355,8.185,8.3355,'Gallery behind the lower bridge'),
    ('midfront159',8.844,8.7945,8.844,'Foreship access landing'),
    ('midfront188',10.4955,10.4435,10.5455,'Starboard bridge deck return'),
    ('midfront189',10.4955,10.4435,10.5455,'Port bridge deck return'),
    ('midfront15',12.7245,12.624,12.7245,'Port upper bridge wing'),
    ('midfront16',12.7245,12.624,12.7245,'Starboard upper bridge wing'),
    ('midfront2',15.792,15.642,15.792,'Fore rangefinder platform'),
    ('midfront31',22.0185,21.819,22.0185,'Lower foremast platform'),
    ('midfront29',24.1335,24.033,24.1335,'Upper foremast platform'),
    ('midback4',15.2865,15.1875,15.2865,'Lower aft mast platform'),
    ('midback4',15.4365,15.1825,15.4365,'Starboard aft mast extension'),
    ('midback8',18.5145,18.315,18.5145,'Upper aft mast platform'),
]


def top_faces(source,y):
    t=V.source(source)
    valid=np.all(np.abs(t[:,:,1]-y)<.0010,axis=1)&(np.abs(normal(t)[:,1])>3e-7)
    assert np.any(valid),(source,y)
    return t[valid]


def union_x(faces,z):
    intervals=[]
    for t in faces:
        hit=[]
        for a,b in zip(t,np.roll(t,1,axis=0)):
            if min(a[1],b[1])<z<max(a[1],b[1]):
                hit.append(a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]))
        if len(hit)==2:
            intervals.append(sorted(hit))
    merged=[]
    for l,r in sorted(intervals):
        if merged and l<merged[-1][1]+.00003:
            merged[-1][1]=max(r,merged[-1][1])
        else:
            merged.append([l,r])
    return np.asarray(merged)


def strips(tri):
    t=tri[:,:,[0,2]].round(6)
    zs=np.unique(t[:,:,1])
    sections=[]
    for lo,hi in zip(zs,zs[1:]):
        if hi-lo<.00003: continue
        a,b=[union_x(t,lo+(hi-lo)*q) for q in (.25,.75)]
        assert len(a)==len(b),(lo,hi,a,b)
        for l,r in zip(a-(b-a)*.5,b+(b-a)*.5):
            if (np.diff(l)[0]+np.diff(r)[0])*.5 < .00005: continue
            sections.append((lo,hi,l,r))
    cells=[]
    for lo,hi,l,r in sections:
        for j,(a,b,end0,end1) in enumerate(cells):
            if (abs(b-lo)<.000005 and np.linalg.norm(l-end1)<.00004 and
                np.linalg.norm((end1-end0)/(b-a)-(r-l)/(hi-lo))<.0005):
                cells[j]=(a,hi,end0,r)
                break
        else:
            cells.append((lo,hi,l,r))
    return cells


def plate_rows(s,cells,lower,upper,color,desc):
    ids=[]
    for z0,z1,left,right in cells:
        if np.diff(left)[0]<.00022:left=np.mean(left)+np.array([-.00011,.00011])
        if np.diff(right)[0]<.00022:right=np.mean(right)+np.array([-.00011,.00011])
        corners=np.array([[right[1],upper,z1],[right[0],upper,z1],[right[1],lower,z1],[right[0],lower,z1],
                          [left[1],upper,z0],[left[0],upper,z0],[left[1],lower,z0],[left[0],lower,z0]])
        ids.append(s.solid(corners,GROUP,desc,color))
    return ids


def seat_round(s,source,seat,deck):
    obj=V.source(source).reshape(-1,3)
    center=np.array(seat)
    rad=min(np.ptp(obj[:,0]),np.ptp(obj[:,2]))*.5
    angles=np.arange(32)*np.pi/16
    ring=np.c_[np.cos(angles),np.sin(angles)]*(rad*.995)+center[[0,2]]
    substrate=exterior(np.vstack([ring,center[[0,2]]]),deck,1.)
    assert np.isfinite(substrate).all() and substrate.max()<center[1]+.03
    foot=center.copy()
    foot[1]=substrate.min()-.026
    assert center[1]-foot[1]>.04
    elem=N.make_round_hull(0,foot,rad,center,rad,color=STEEL,armor=12,decimals=8)
    return s.place(elem,GROUP,'Weapon mounting ring from '+source)


def add_brace(s,world_points,r,name):
    out=[]
    for a,b in zip(world_points,world_points[1:]):
        p=N.make_round_hull(0,a,r,b,r,color=WEB,armor=12,decimals=8)
        out.append(s.place(p,GROUP,name))
    return out


def fit_shield(s,source,source_floor):
    mask=top_faces(source,13.8555)
    cells=strips(mask)
    floor=source_floor[:,:,[0,2]]
    front_top,aft_top=mask[:,:,2].max(),mask[:,:,2].min()
    front_bottom,aft_bottom=floor[:,:,1].max()-.008,floor[:,:,1].min()+.008
    def at(z,pair):
        back_z=np.interp(z,[aft_top,front_top],[aft_bottom,front_bottom])
        xs=union_x(floor,back_z)
        assert len(xs)>0
        x=(pair[0]+pair[1])*.5
        nearest=min(xs,key=lambda b:abs(x-np.clip(x,b[0],b[1])))
        radius=min(.017,max(.004,(pair[1]-pair[0])*.34),(nearest[1]-nearest[0])*.22)
        middle=np.clip(x,nearest[0]+radius,nearest[1]-radius)
        return middle+np.array([-radius,radius]),back_z
    result=[]
    for z0,z1,x0,x1 in cells:
        if np.diff(x0)[0]<.00022:x0=np.mean(x0)+np.array([-.00011,.00011])
        if np.diff(x1)[0]<.00022:x1=np.mean(x1)+np.array([-.00011,.00011])
        b0,q0=at(z0,x0)
        b1,q1=at(z1,x1)
        corners=np.array([[x1[1],13.8555,z1],[x1[0],13.8555,z1],[b1[1],12.711,q1],[b1[0],12.711,q1],
                          [x0[1],13.8555,z0],[x0[0],13.8555,z0],[b0[1],12.711,q0],[b0[0],12.711,q0]])
        result.append(s.solid(corners,GROUP,'Flaring upper bridge wing shield with seated foot',STEEL))
    return result


def deck_supports(s):
    out=[]
    for m,h0,h1,rad in ((13611,21.764,22.075,.239),(13611,23.978,24.212,.231),
                         (13612,15.117,15.374,.297),(13612,18.276,18.553,.324)):
        v,_=N.mesh(s.parts[m])
        a,b=v[:24].mean(0),v[24:].mean(0)
        pts=[a+(b-a)*(y-a[1])/(b[1]-a[1]) for y in (h0,h1)]
        out+=add_brace(s,pts,rad,'Mast collar seats original platform around the existing mast')
    for sign in (-1.,1.):
        foot=np.array([sign*.674,8.801,10.895])
        down=N.ray_hits(foot,[0,-1,0],geo)
        height=min(down,default=1e8)
        assert .005<height<.8,(foot,height)
        out+=add_brace(s,[foot-[0,height+.023,0],foot],.052,'Landing support seated in the fore funnel skin')
    return out


def platforms(s):
    out=[]
    supports=[]
    # The V31 input retains the mast but is missing the trunk below the lookout and
    # the taper connecting the rear mast landing.
    supports+=loft(s,section('midfront118',10.506,12),section('midfront118',15.71,12),
                   flat(10.538),flat(15.748),STEEL,'Fore lookout support matching the OBJ trunk')
    supports+=loft(s,section('midback100',12.80,12),section('midback100',15.178,12),
                   flat(12.789),flat(15.192),WEB,'Taper below the aft mast landing')
    for src,top,base,finish,role in PLATFORMS:
        t=top_faces(src,top)
        rows=strips(t)
        adjust=finish-top
        # Share actual front bridge deck stations and preserve the original thin plates.
        finish_lo=max(finish-.05,base+adjust)
        ids=[]
        if finish_lo>base+adjust+.006:
            ids+=plate_rows(s,rows,base+adjust,finish_lo,STEEL,role+' substrate')
        else:
            finish_lo=base+adjust
        ids+=plate_rows(s,rows,finish_lo,finish,FLOOR,role+' floor')
        if src in ('midfront15','midfront16'):
            ids+=fit_shield(s,src,t)
        out.append({'source':src,'role':role,'y':finish,'ids':ids,
                    'section_cells':len(rows),'source_plan_area_m2':float(abs(normal(t)[:,1]).sum()*.5)})
        print(src,role,len(ids),flush=True)
    for sign in (-1,1):
        p=np.array([[2.985,5.603,16.91],[4.31,5.71,17.348],[5.96,5.71,17.348],
                    [6.84,5.75,17.921],[6.84,5.868,18.0]])
        p[:,0]*=sign
        supports+=add_brace(s,p,.052,'OBJ wing gallery brace')
        p=np.array([[2.942,8.02,15.205],[1.435,8.102,15.15],[1.376,8.248,13.572]])
        p[:,0]*=sign
        supports+=add_brace(s,p,.053,'OBJ lower gallery corner support')
    from platform_rails import add_platform_rails
    rails=add_platform_rails(s,out)
    supports+=deck_supports(s)
    result={'platforms':out,'support_ids':supports,'platform_rails':rails}
    return result


def mount_weapons(s,plan):
    template={}
    for p in part.values():
        i=p.get('id')
        if i in ('129','35205','35419'):
            assert i not in template
            template[i]=p
    chosen={}
    for kind,src in template.items():
        existing=np.array([float(src.find('position').get(c)) for c in 'xyz'])
        chosen[kind]=min((k for k,v in plan.items() if v['code']==kind),
                         key=lambda k: np.linalg.norm(np.asarray(plan[k]['mount'])-existing))
    context=V.cat(s.parts,[i for k in ('Deck',GROUP) for i in s.groups[k]
                            if s.parts[i].get('id') in ('0','701')])
    main=V.cat(s.parts,s.groups['Deck'])[:,:,[1,0,2]]
    fixed=[]
    for i,row in plan.items():
        kind=row['code']
        old=template[kind]
        p=copy.deepcopy(old)
        mount=np.array(row['mount'])
        before_y=mount[1]
        if 'foundation' in row:
            base_deck=(context if i==216 else main[:,:,[1,0,2]])[:,:,[1,0,2]]
            record=seat_round(s,row['foundation'],mount,base_deck)
            row['pad_id']=record
        else:
            low=mount[1]
            sub=context[context[:,:,1].mean(1)<low+.15][:,:,[1,0,2]]
            mount[1]=exterior(mount[None,[0,2]],sub,1.)[0]
            assert abs(mount[1]-low)<.061
        rot=local_rotation(row['yaw'])
        scale=np.array([float(p.find('scale').get(c)) for c in 'xyz'])
        origin=mount-(np.array(row['local_bottom_center'])*scale)@rot.T
        origin[1]-=.002
        for key,vals in ('position',origin),('rotation',(0,row['yaw'],0)):
            for attr,val in zip('xyz',vals):
                p.find(key).set(attr,N.fmt(val,8))
        instance=int(old.get('instanceId')) if i==chosen[kind] else s.next
        if i==chosen[kind]:
            added_node=s.parts[instance]
            k=list(s.ship).index(added_node)
            s.ship.remove(added_node)
            s.ship.insert(k,p)
            s.parts[instance]=p
            s.changed[instance]='Accurate OBJ weapon location'
        else:
            s.next+=1
            p.set('instanceId',str(instance))
            s.ship.insert(0,p)
            s.parts[instance]=p
            s.added[instance]='Copy of existing weapon at OBJ station'
        row.update(id=instance,template=int(old.get('instanceId')),seat=mount.tolist(),
                   deck_height_offset_m=float(mount[1]-before_y))
        fixed.append(row)
        print('weapon',i,kind,instance,origin.round(5),row['yaw'],flush=True)
    return fixed


def save(s,model):
    for actual in s.ship.findall('./partGroups/group'):
        k=actual.get('name')
        if s.groups[k]!=groups[k]:
            actual.set('ids',','.join(map(str,s.groups[k])))
            assert int(actual.get('primary')) in s.groups[k]
    s.ship.set('description',DESCRIPTION)
    ET.indent(s.root,space='  ')
    ET.ElementTree(s.root).write(model,encoding='utf-8',xml_declaration=True)


def build():
    assert S.digest(BASE)==S.digest(PATH)
    assert S.digest(A.OBJ)==A.SOURCE_HASH
    S.INPUT,S.OUT,S.MODEL=BASE,D,INTERMEDIATE
    s=S.Ship()
    p=platforms(s)
    w=mount_weapons(s,weapon_plan_cached())
    save(s,INTERMEDIATE)
    result={'input_path':str(PATH),'input_sha256':S.digest(BASE),'obj_path':str(A.OBJ),
            'obj_sha256':A.SOURCE_HASH,'obj_scale':15,'build_sha256':S.digest(INTERMEDIATE),
            'input_parts':len(part),'geometry_parts':len(s.parts),'added':s.added,
            'weapon_templates_adjusted':s.changed,**p,'weapons':w,
            'unavailable_weapon_instances':['rga089_25mm_4m120_219','rga089_25mm_4m120_220']}
    (D/'Geometry.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')


def weapon_plan_cached():
    p=D/'Weapon_Plan.json'
    if p.exists():
        return {int(k):v for k,v in json.loads(p.read_text('utf-8')).items()}
    return weapon_plan()


if __name__=='__main__':build()


