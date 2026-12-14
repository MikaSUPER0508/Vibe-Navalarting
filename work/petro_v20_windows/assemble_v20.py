from features import *
from build_type0 import rotation_angles, set_vec, insert_only
from probe import read_obj, ET, sha256

OUT=ROOT/'outputs/Petropavlovsk_V20_OBJ_Bridge_Windows.na'

PLANS={
    'star': {'round':[1,2,8,9,13,14,15,17,18,19,20,22,23,24,31,32,33,35,36,38,39,41,43,44,45],
             'slot':[3,4,5,26,27,28,29]},
    'port': {'round':[6,7,10,11,13,16,17,18,23,24,25,32,33,34,37,38,39,40,41,42,43,44,45,46,47],
             'slot':[3,4,5,28,29,30,31]},
    'bow':  {'round':[7,8,9,10,],
             'slot':[2,3,4,5,24,25,26,27,28]}
}

def rows(mesh):
    for name,view,center,scale,size in VIEWS:
        if name not in PLANS:continue
        src=np.asarray(Image.open(HERE/f'feature_{name}.png'))
        mapped=np.load(HERE/f'feature_{name}_buf.npy')
        res=[]
        cam=np.array(view,float)
        for pixels in components((src.max(2)<51)&(mapped>=0)):
            mx,my=np.ptp(pixels,axis=0)+1
            if len(pixels)<27 or mx>110 or my>95 or min(mx,my)<4:continue
            xy=pixels.mean(0)
            ii=mapped[pixels[:,1],pixels[:,0]]
            idx=Counter(ii).most_common(1)[0][0]
            around=world(xy,name,center,scale,size)
            n,pos=surface(cam,center,around,mesh[idx])
            res.append((xy,pixels,ii,n,pos))
        for i,(xy,pixels,ii,n,pos) in enumerate(sorted(res,key=lambda x:(round(x[4][1]*2),x[0][0]),reverse=True),1):
            kind=next((k for k, ids in PLANS[name].items() if i in ids),None)
            if not kind:continue
            unique,inv,weights=np.unique(ii,return_inverse=True,return_counts=True)
            normals=[];points=np.zeros((len(ii),3))
            for j,idx in enumerate(unique):
                samples=pixels[inv==j]
                rain=np.array([world(s,name,center,scale,size) for s in samples])
                normal,hit=surface(cam,center,rain,mesh[idx])
                normals.append(normal)
                points[inv==j]=hit
            n=np.average(normals,axis=0,weights=weights);n[1]=0;n/=np.linalg.norm(n)
            tangent=np.cross([0.,1.,0.],n)
            u=points@tangent
            y=points[:,1]
            u0,u1=np.quantile(u,[.012,.988]);v0,v1=np.quantile(y,[.05,.95])
            center3=points.mean(0)
            if kind=='round':
                # Circular source windows have one native diameter. Large apparent eccentricity
                # at the front of the tower reflects foreshortening, not a different window.
                diameter=np.clip(v1-v0+.023,.228,.250)
                width=height=diameter
            else:
                width,height=u1-u0+.012,np.clip(v1-v0+.014,.115,.128)
            center3+=(.5*(u0+u1)-center3@tangent)*tangent
            center3[1]=np.median(y)
            yield f'{name}-{i}',kind,center3,n,width,height

def safe_surface(native,ids,center,n,width,height):
    near=clip(native,center-.75,center+.75)
    wall=native[near]
    wall_ids=ids[near]
    unit=np.cross(wall[:,1]-wall[:,0],wall[:,2]-wall[:,0]);unit/=np.maximum(np.linalg.norm(unit,axis=1)[:,None],1e-15)
    select=np.abs(unit@n)>.48
    wall,wall_ids=wall[select],wall_ids[select]
    # Fit the first projected structural face around the OBJ feature, using a set of
    # points across the interior. Restrict the anchor to the original wall vicinity.
    def at(point, axis=n):
        h=ng.ray_hits(point+.69*axis,-axis,wall)
        if not len(h):raise RuntimeError('No wall at '+str(point))
        return point+(.69-min(h))*axis
    t=np.cross([0.,1.,0.],n)
    u,v=np.meshgrid(np.linspace(-.52,.52,9)*width,np.linspace(-.52,.52,9)*height)
    sel=(u/(.56*width))**2+(v/(.56*height))**2<1
    uv=np.c_[u[sel],v[sel]]
    design=np.c_[uv,np.ones(len(uv))]
    probe=center+uv[:,0,None]*t+uv[:,1,None]*np.array([0.,1.,0.])
    anchored=np.array([at(p) for p in probe])
    offset=(anchored-probe)@n
    slope_x,slope_y,depth=np.linalg.lstsq(design,offset,rcond=None)[0]
    fitted_normal=n-slope_x*t-slope_y*np.array([0.,1.,0.])
    fitted_normal/=np.linalg.norm(fitted_normal)
    error=(offset-design@np.array([slope_x,slope_y,depth]))*(fitted_normal@n)
    return center+n*depth,fitted_normal,depth,error.min(),error.max()

def element(i,center,axis,width,height,thickness,curve,hexcode):
    tang=np.cross([0.,1.,0.],axis);tang/=np.linalg.norm(tang)
    up=np.cross(axis,tang)
    basis=np.column_stack((tang,up,axis))
    e=ET.Element('part',id='0',ignorePhysics='true',instanceId=str(i))
    data=dict(length=thickness,height=height,frontWidth=width,backWidth=width,
              frontSpread=0,backSpread=0,upCurve=curve,downCurve=curve,heightScale=1,heightOffset=0)
    ET.SubElement(e,'data',**{k:ng.fmt(v,8) for k,v in data.items()})
    set_vec(e,'position',center)
    set_vec(e,'rotation',rotation_angles(basis))
    set_vec(e,'scale',[1.,1.,1.])
    ET.SubElement(e,'color',hex=hexcode,gloss='0')
    ET.SubElement(e,'armor',value='8')
    return e

def ring_mesh_data(by):
    _,_,pre,_=read_parts(ROOT/'outputs/V19_AA_Bulwarks_and_Bridge_Windows.na')
    for sign in (1,-1):
        for i in ([832,17593,17597] if sign==1 else [833,17594,17598]):
            verts,_=ng.mesh(pre[i])
            front=verts[[2,3,6,7]]
            back=verts[[0,1,4,5]]
            n=np.cross(front[1]-front[0],front[2]-front[0])
            n/=np.linalg.norm(n)
            if n@(front.mean(0)-back.mean(0))<0:n=-n
            yield f'pane-{i}', 'ring', front.mean(0),n,.285,.285

from collections import Counter
import json

def source_distance(mesh,center,n):
    tri=mesh[clip(mesh,center-.24,center+.24)]
    ray=ng.ray_hits(center+.18*n,-n,tri)
    return min(abs(ray-.18),default=np.inf)

def make():
    _,p=load()
    native,_,ids=native_mesh()
    original=BASE.read_bytes()
    _,ship,by,groups=read_parts(BASE)
    assert sha256(original).hexdigest()=='efa959f01b4689e8d8f3f04819244e0b5bf06d1fcbeecfbd69fb750445b29632'
    specs=[]
    distances=[]
    vertices,faces,labels,objects,_=read_obj()
    source=vertices[faces[labels[:,0]==objects.index('HP_MidBack_2')]]
    for name,kind,center,n,w,h in rows(p['t']):
        d=source_distance(source,center,n)
        assert d<.024,(name,d)
        distances.append(d)
        c,normal,depth,_,_=safe_surface(native,ids,center,n,w,h)
        assert abs(depth)<.11
        specs.append((name,kind,c,normal,w,h,depth))
    specs.extend((*spec,0.) for spec in ring_mesh_data(by))
    for j,(name,kind,center,*_) in enumerate(specs):
        assert all(np.linalg.norm(center-b[2])>.28 for b in specs[:j]),name

    parts={}
    features=[]
    next_id=max(by)+1
    for name,kind,c,n,width,height,wall_shift in specs:
        ring=kind=='ring'
        curve=.42 if kind=='slot' else 1.
        band=.025 if ring else .014 if kind=='round' else .018
        ow,oh=width+2*band,height+2*band
        face,normal,_,lo,hi=safe_surface(native,ids,c,n,ow,oh)
        assert hi-lo<.031,(name,hi-lo)
        # The back of the frame reaches beyond the deepest sampled part of the wall.
        offset=hi+.006
        thickness=offset-lo+.012
        frame=element(next_id,face+n*(offset-thickness/2),n,ow,oh,thickness,curve,
                      '52636D' if ring else '6A7B86')
        glazing=element(next_id+1,face+n*(offset+.004-.010),n,width,height,.020,curve,
                        '000000' if ring else '151D23')
        parts.update({next_id:frame,next_id+1:glazing})
        features.append(dict(reference=name,kind=kind,center=face,normal=n,dim=(width,height),
                             band=band,offset=offset,thickness=thickness,wall_shift=wall_shift,
                             frame=next_id,glass=next_id+1))
        next_id+=2

    payload=insert_only(original,parts)
    tmp=HERE/'candidate.na'
    tmp.write_bytes(payload)
    _,saved_ship,saved,after_groups=read_parts(tmp)
    assert saved_ship.attrib==ship.attrib and after_groups==groups
    assert set(saved)-set(by)==set(parts)
    assert len(saved)==len(by)+len(parts)
    assert BASE.read_bytes()==original
    verify_geometry(tmp,features)
    final={k:int(v) for k,v in Counter(s['kind'] for s in features).items()}
    proof={'features':features,'count':final,'existing_parts':len(by),'new_parts':len(parts),
           'source_reference_largest_distance_m':max(distances),'sha256':sha256(payload).hexdigest()}
    (HERE/'verification.json').write_text(json.dumps(proof,indent=2,default=lambda v:v.tolist()),encoding='utf-8')
    OUT.write_bytes(payload)
    assert sha256(OUT.read_bytes()).hexdigest()==proof['sha256']
    print(final,'parts',len(parts),len(saved),'source',max(distances),proof['sha256'])

def verify_geometry(path,features):
    native,_,ids=native_mesh(path)
    print('auditing',len(features))
    audits=[]
    for spec in features:
        c,n=spec['center'],spec['normal']
        width,height=spec['dim']
        frame,glass=spec['frame'],spec['glass']
        tang=np.cross([0.,1.,0.],n);tang/=np.linalg.norm(tang)
        up=np.cross(n,tang)
        near=clip(native,c-.55,c+.55)
        targets={i:native[near & (ids==i)] for i in np.unique(ids[near])}
        for i in (frame,glass):
            one=targets[i]
            assert len(one)==92
            pts,inv,counts=np.unique(one.reshape(-1,3).round(7),axis=0,return_inverse=True,return_counts=True)
            edges=Counter(tuple(sorted([int(f[a]),int(f[b])]))
                          for f in inv.reshape(-1,3) for a,b in ((0,1),(1,2),(2,0)))
            assert set(edges.values())=={2},(i,edges)
            assert ng.volume(one.reshape(-1,3),np.arange(one.size//3).reshape(-1,3))>1e-5
        probes=[(0,0)]+[(.79*np.cos(a),.79*np.sin(a)) for a in np.linspace(0,2*np.pi,8,endpoint=False)]
        surrounding=[(1,0),(-1,0),(0,1),(0,-1)]
        spans=[]
        for dx,dy,target in [(a*width/2,b*height/2,glass) for a,b in probes]+[
            (a*(width+spec['band'])/2,b*(height+spec['band'])/2,frame) for a,b in surrounding]:
            origin=c+dx*tang+dy*up+.08*n
            hits={i:r for i,t in targets.items() if len(r:=ng.ray_hits(origin,-n,t))}
            if min(hits,key=lambda i:hits[i][0])!=target:
                raise ValueError((spec['reference'],target,dx,dy,[(i,hits[i]) for i in hits]))
            if target==frame:
                base=[r[0] for i,r in hits.items() if i not in (frame,glass)]
                assert base,(spec['reference'],'frame without a backing wall')
                delta=min(base)-hits[frame][0]
                assert .002<delta<hits[frame][-1]-hits[frame][0]-.002, (spec['reference'],delta,hits)
                spans.append(delta)
        audits.extend(spans)
    print('Checked',len(features)*13,'glass and frame probes; frame relief range:',round(min(audits),4),round(max(audits),4))

if __name__=='__main__':
    make()



