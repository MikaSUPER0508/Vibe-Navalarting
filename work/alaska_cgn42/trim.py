from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from model import D, ET as XML, native, np
import hydro_v37 as physics

TARGET=12000.
UNIFORM_ARMOR=13
MOD='940001'


def mass_table(parts):
    physics.MASS_TABLE=D/'MassPrefabs.json'
    data=physics.prep_spec({p.get('id') for p in parts.values()}-{MOD})
    if MOD not in data['parts']:
        from model import Path
        from prefab import UnityPy
        src=Path('D:/Steam/steamapps/workshop/content/842780/2780164076/american radar set.namod')
        e=UnityPy.load(str(src));r=next(p for k,p in e.container.items() if k.endswith('/940001.prefab')).read()
        box=next(m.component.read() for m in r.m_Component if m.component.type.name=='BoxCollider')
        size=np.array([box.m_Size.x,box.m_Size.y,box.m_Size.z],dtype=np.float32)
        data['parts'][MOD]=dict(density=.25,volume=float(size@size),weight=-1,part_class=4,armor=50)
        data['mod_proxy']=dict(id=MOD,name='American Radar Set',sha256=sha256(src.read_bytes()).hexdigest(),collider=size.tolist())
        physics.MASS_TABLE.write_text(json.dumps(data,indent=2),encoding='utf-8')
    return data['parts']


def block(b,pos,volume,armor):
    i=b.next;b.next+=1
    w=5.8 if armor>12 else 7.8
    h=(7.8*1.65)/w;length=volume/(w*h)
    pos=pos.copy();pos[1]+=(h-1.65)*.5
    p=native._base(i,0,'636A6F',0,int(armor),True)
    vals=dict(length=length,height=h,frontWidth=w,backWidth=w,frontSpread=0,backSpread=0,
              upCurve=0,downCurve=0,heightScale=1,heightOffset=0)
    XML.SubElement(p,'data',**{k:native.fmt(v,8) for k,v in vals.items()})
    native._finish(p,pos,(0,0,0),'636A6F',0,int(armor),8)
    b.parts[i]=p;b.added[i]=dict(code=0,label='Internal buoyancy and trim block',group='Underwater hull',source='Internal')
    b.details['buoyancy_blocks'].append(dict(id=i,center=pos.tolist(),volume_m3=float(volume),armor_mm=int(armor)))


def trim(b):
    parts=b.elements();s=mass_table(parts);before=physics.as_report(physics.rows(b.old,s,[]))
    changed=0;adjustable=[]
    for i,p in parts.items():
        if p.get('id') not in ('0','5','701') or p.get('ignorePhysics') is not None or i in (609,1343):
            continue
        adjustable.append(i)
        if int(p.find('armor').get('value'))==UNIFORM_ARMOR:
            continue
        q=b.touch(i,'Apply a common armor thickness to ordinary structure throughout the ship')
        q.find('armor').set('value',str(UNIFORM_ARMOR));parts[i]=q;changed+=1
    _,pos,m,v=physics.rows(parts,s,[])
    h,x=physics.displacement_curve(pos[:,1],v)
    extra=TARGET-float(np.interp(0,h,x))
    assert 900<extra<2200,extra
    base_m=float(m.sum(dtype=float));base_v=float(v.sum(dtype=float));all_volume=extra+base_v
    mz=float(m.astype(float)@pos[:,2]);vz=float(v.astype(float)@pos[:,2])
    coords=np.array([[0.,-4.10,-49.],[0.,-2.70,-20.],[0.,-2.70,20.],[0.,-4.10,48.]])
    z=coords[:,2];guess=np.full(4,extra/4);f=TARGET/all_volume
    nominal_z=(vz+guess@z)/all_volume
    dense=np.linalg.solve(np.array([[1,1],[z[0],z[-1]]]),
                          [TARGET-base_m-.2*guess[0],TARGET*nominal_z-mz])
    mm=np.array([round(dense[0]/guess[0]/.008),12,12,round(dense[1]/guess[0]/.008)])
    density=np.array([physics.density(a) for a in mm],dtype=float)
    mat=np.stack([np.ones(4),density,z*(density-f)])
    target=np.array([extra,TARGET-base_m,f*vz-mz])
    volume=guess+mat.T@np.linalg.solve(mat@mat.T,target-mat@guess)
    transverse_m=float(m.astype(float)@pos[:,0]);transverse_v=float(v.astype(float)@pos[:,0])
    dx=(f*transverse_v-transverse_m)/(mat[1,[0,3]]@volume[[0,3]]-f*volume[[0,3]].sum())
    coords[[0,3],0]=dx
    for p,v0,a in zip(coords,volume,mm):
        block(b,p,v0,a)
    complete=b.elements();after=physics.as_report(physics.rows(complete,s,[]))
    # Float accumulation can put the mass on the lower side of a very flat
    # interval. Transfer a little volume between the forward and aft cells.
    dense_cell,light_cell=[b.parts[r['id']].find('data') for r in b.details['buoyancy_blocks'][:2]]
    raw=[float(p.get('length')) for p in (dense_cell,light_cell)]
    correction=(TARGET+.002-after['mass_t'])/(density[0]-density[1])/(7.8*1.65)
    for p,length in zip((dense_cell,light_cell),np.array(raw)+[correction,-correction]):
        p.set('length',native.fmt(length,8))
    for r,p in zip(b.details['buoyancy_blocks'][:2],(dense_cell,light_cell)):
        r['volume_m3']=float(p.get('length'))*7.8*1.65
    after=physics.as_report(physics.rows(complete,s,[]))
    assert abs(after['mass_t']-TARGET)<.035 and abs(after['static_waterline_y_m'])<.001,after
    assert np.linalg.norm(np.array(after['mass_minus_buoyancy_m'])[[0,2]])<.01,after
    assert after['mass_minus_buoyancy_m'][1]<-.10,after
    b.evidence['hydro']=dict(before=before,after=after,uniform_armor_mm=UNIFORM_ARMOR,structural_count=len(adjustable),
                            adjusted_count=changed,internal_block_volume_m3=extra,existing_ballast_untouched=[609,1343],
                            game_load=False)
    print('Trim',b.evidence['hydro']['after'])
