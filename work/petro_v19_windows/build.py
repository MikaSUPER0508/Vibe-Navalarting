from copy import deepcopy
from facades import *

OUT = ROOT/'outputs/V19_AA_Bulwarks_and_Bridge_Windows.na'
PARTS = (831,832,833,834)
TARGET = (17541,17542)

def make_element(tpl, i, points):
    if ng.volume(points,ng.F)<0:
        points=points[[1,0,3,2,5,4,7,6]]
    e=deepcopy(tpl)
    e.set('instanceId',str(i))
    c=points.mean(0)
    for axis,val in zip('xyz',c):
        e.find('position').set(axis,ng.fmt(val,8))
        e.find('scale').set(axis,'1')
    data=e.find('vertexData')
    for label,v in zip(ng.PRE,points-c):
        for axis,val in zip('xyz',v):
            data.set(label+axis,ng.fmt(val,8))
    v,f=ng.mesh(e)
    assert ng.volume(v,f)>0.008 and ng.convex_error(v,f)<1e-6
    return e

def plane_solve(n, d, u, s, h):
    return np.linalg.solve(np.array([u,[0.,1.,0.],n]),[s,h,d])

def strips():
    source_diag, source_side, tu=obj_centers()
    source_begin=np.array([1.491,14.643,18.054+(14.643-14.3325)*(18.3195-18.054)/(15.1335-14.3325)])
    source_end=np.array([2.9925,14.643,15.9105+(14.643-14.3325)*(16.1775-15.9105)/(15.1335-14.3325)])
    source_length=(source_end-source_begin)@tu
    source_z=15.9105+(14.7765-14.3325)*(16.1775-15.9105)/(15.1335-14.3325)
    _,_,by,_=read_parts(NA)
    vg,fg=ng.mesh(by[17542])
    surf=vg.copy()
    a,b=surf[3],surf[1]
    tdir=nrm(b-a)
    target_begin=a@tdir
    target_end=b@tdir
    centers_diag=target_begin+((source_diag-source_begin)@tu)/source_length*(target_end-target_begin)
    target_z=b[2]+(14.7765-b[1])*(surf[5,2]-b[2])/(surf[5,1]-b[1])
    centers_side=-(source_side[:,2]+target_z-source_z)
    return list(centers_diag), list(centers_side), tdir

def thickness(tpl, shell):
    v,_=ng.mesh(tpl)
    normal=nrm(np.cross(shell[3]-shell[2],shell[6]-shell[2]))
    if normal[2]<0: normal=-normal
    coords=v@normal
    wall=shell[2]@normal
    return max(coords)-wall, wall-min(coords), np.ptp(v[:,0]), v[:,1].min(), v[:,1].max()

def fit_window(shell, along, front, center, width, y0, y1, protrudes, embeds):
    """Fit a rigid four-corner pane to the local triangulated wall."""
    s,h=np.meshgrid(np.linspace(center-width/2,center+width/2,9),np.linspace(y0,y1,9))
    # The horizontal world basis for each facade is orthonormal.
    base=s.reshape(-1,1)*along+h.reshape(-1,1)*np.array([0,1.,0])
    normal_heights=[]
    for ref in base:
        far=ref+25*front
        hits=ng.ray_hits(far,-front,shell)
        assert len(hits), (center,ref)
        normal_heights.append(25-min(hits))
    sh=np.column_stack((s.ravel(),h.ravel(),np.ones(s.size)))
    coef=np.linalg.lstsq(sh,np.array(normal_heights),rcond=None)[0]
    n=nrm(front-coef[0]*along-coef[1]*np.array([0,1.,0.]))
    d=coef[2]*(n@front)
    delta=(sh@coef-np.array(normal_heights))*(n@front)
    assert np.max(abs(delta))<.004, (center,delta.min(),delta.max())
    # All eight vertices keep the same top and bottom heights as the front windows.
    ext=np.array([plane_solve(n,d+protrudes,along,ss,yy) for yy in (y0,y1) for ss in (center-width/2,center+width/2)])
    inner=np.array([plane_solve(n,d-embeds,along,ss,yy) for yy in (y0,y1) for ss in (center-width/2,center+width/2)])
    points=np.vstack((inner[:2],ext[:2],inner[2:],ext[2:]))
    return points,n,float(delta.min()+protrudes),float(delta.max()+protrudes)

def signature(p):
    return [(e.tag,sorted(e.attrib.items()),(e.text or '').strip()) for e in p.iter()]

def main():
    tree,ship,by,groups=read_parts(NA)
    original=sha256(NA.read_bytes()).hexdigest()
    assert original=='c8e00cd99b96ba152e55bce40da846ed457b67f27a03f8905e98922c6ec40395'
    diag,side,diag_axis=strips()
    side_axis=np.array([0.,0.,-1.])
    tpl=by[831]
    protrudes,embeds,width,y0,y1=thickness(tpl,ng.mesh(by[17542])[0])
    print('Template: width / height / outward / embed',width,y1-y0,protrudes,embeds)
    assert .008<protrudes<.011 and .024<embeds<.026
    start=max(by)+1
    result={}
    for facade,centers,along,wall_id in [('chamfer',diag,diag_axis,17542),('side',side,side_axis,17541)]:
        front=np.cross(along,[0.,1.,0.])
        shell,ff=ng.mesh(by[wall_id])
        for j,center in enumerate(centers,1):
            points,normal,least,greatest=fit_window(shell[ff],along,front,center,width,y0,y1,protrudes,embeds)
            for sign in (1,-1):
                i=start+len(result)
                mirrored=points*np.array([sign,1,1])
                e=make_element(tpl,i,mirrored)
                ship.insert(list(ship).index(ship.find('partGroups')),e)
                result[i]=(facade,j,sign,mirrored.mean(0).round(6).tolist(),least,greatest)
    ET.indent(tree,space='  ')
    tree.write(OUT,encoding='utf-8',xml_declaration=True)

    _,ship_out,saved,after_groups=read_parts(OUT)
    assert saved.keys()-by.keys()==set(result) and not (by.keys()-saved.keys())
    assert all(signature(p)==signature(saved[i]) for i,p in by.items())
    assert after_groups==groups
    assert sha256(NA.read_bytes()).hexdigest()==original
    for key in ship.attrib:
        assert ship.attrib[key]==ship_out.attrib[key]
    print('Output',len(saved),sha256(OUT.read_bytes()).hexdigest())
    for i,s in result.items():print(i,s)
    for i,p in saved.items():
        if i not in result: continue
        v,f=ng.mesh(p)
        n=nrm(np.cross(v[3]-v[2],v[6]-v[2]))
        if (n@np.r_[v.mean(0)[0],0,(v.mean(0)[2]-14)])<0:n=-n
        near={}
        for j,e in saved.items():
            c=vec(e)
            if e.get('id') not in ('701','0') or np.linalg.norm(c-v.mean(0))>9:
                continue
            w,g=ng.mesh(e)
            if clip(w[None,:,:],v.min(0)-.4*n.clip(0).max()-.4,v.max(0)+.4)[0]:
                near[j]=w[g]
        # Both pane and wall must be hit, with the pane first from outside.
        d,u=v[2],v[3]-v[2]
        vv=v[6]-v[2]
        for a in np.linspace(.06,.94,5):
            for b in np.linspace(.06,.94,5):
                p=d+a*u+b*vv
                origin=p+.12*n
                h={j:min(r) for j,t in near.items() if len(r:=ng.ray_hits(origin,-n,t))}
                assert min(h,key=h.get)==i, (i,min(h,key=h.get),a,b)
                assert any(k in h for k in TARGET)
    print('Validated 250 pane visibility samples')

if __name__=='__main__':
    main()
