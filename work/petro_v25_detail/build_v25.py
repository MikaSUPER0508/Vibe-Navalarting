from copy import deepcopy
from collections import Counter,defaultdict
from math import atan2,degrees
from setup import *
from check import load_mesh,projection
from build_v24 import fmt,set_vec,splice
from mast_survey import T,G,connected
from preview import render
from PIL import Image,ImageDraw

METAL='81919A'
DARK='4B4B4B'
EXPECTED='e7d59c01b296d86be5dc44e410d4efe204945513ceedfac69e4148165817390e'
RAIL_IDS=(664,665,599)
SOURCE='162b5248144ec820f91d9a13e4e16bcb5672af7386f79810b975d4999064674c'

def sq_angle(xz):
    return np.rad2deg(np.arctan2(xz[0],xz[1]))%360

def bearing(theta):
    a=np.deg2rad(theta)
    return np.array([np.sin(a),np.cos(a)])

def native_points(p,span=.5):
    axis=ng.rotation(p.find('rotation'))[:,2]
    return vec(p)[None,:]+np.array([-span,span])[:,None]*vec(p,'scale')[2]*axis

def in_plan(samples,triangles,eps=1e-5):
    a,b,c=triangles[:,0],triangles[:,1],triangles[:,2]
    ov=lambda p,q:p[...,0]*q[...,1]-p[...,1]*q[...,0]
    den=ov(b-a,c-a)
    nz=abs(den)>1e-10
    out=[]
    for p in samples:
        lam=ov(p-a,b-a)[nz]/(-den[nz])
        mu=ov(p-a,c-a)[nz]/den[nz]
        out.append(bool(np.any((lam>=-eps)&(mu>=-eps)&(mu+lam<=1+eps))))
    return np.asarray(out)

def plane_prism(lo,hi,top,base_lo,base_hi,fixed,fixed_axis,thick):
    poly=np.array([[lo,top],[hi,top],[hi,base_hi],[lo,base_lo]])
    profile=np.zeros((4,3))
    profile[:,1]=poly[:,1]
    profile[:,fixed_axis]=fixed
    profile[:,2-fixed_axis]=poly[:,0]
    delta=np.eye(3)[fixed_axis]*(thick/2)
    v=np.array([p+d for p in profile for d in (-delta,delta)])
    v=v[[0,1,2,3,6,7,4,5]]
    if ng.volume(v,ng.F)<0:
        v=v[[1,0,3,2,5,4,7,6]]
    return v

def render_checks(before,after,stock):
    frames=Image.new('RGB',(1320,730))
    zones=[((-5,24,-.3),(5,41.6,10),[0,32.8,5.5],21),
           ((-2,23,-22.4),(2,32.4,-18.8),[0,27.9,-20.85],35),
           ((-4,8.4,-19),(4,22.1,-11.2),[0,15.2,-15],24),
           ((-2,10.6,-30.6),(2,18.2,-25.8),[0,14.45,-28.1],39)]
    for j,(lo,hi,ctr,sc) in enumerate(zones):
        s=T[clip(T,lo,hi)]
        im,_=render(s,np.tile([146,163,174],(len(s),1)),np.ones(len(s)),(330,365),
                    (1,.075,.026),np.asarray(ctr),sc)
        frames.paste(im,(330*j,0))
        im,_=projection(after,lo,hi,(1,.075,.026),ctr,330,365,sc,stock)
        frames.paste(im,(330*j,365))
    frames.save(D/'obj_and_v25.jpg',quality=90)
    frames=Image.new('RGB',(1170,700))
    for row,parts in enumerate((before,after)):
        for j,index in enumerate(RAIL_IDS):
            p=vec(parts[index]);p[1]=p[1]-1.29
            im,_=projection(parts,p-[2.3,1.4,2.3],p+[2.3,2.8,2.3],(.38,1,.26),
                            p,390,350,71,stock)
            frames.paste(im,(390*j,350*row))
    frames.save(D/'708_before_after.jpg',quality=89)

def main():
    assert fp(BASE)==fp(CUR)==EXPECTED and fp(SRC)==SOURCE
    _,ship,b,groups=read_parts(BASE)
    stock=np.load(D/'stock.npz')
    assert len(b)==5991 and all(f'v{i}' in stock for i in [708,826,827,357,1090])
    replace,added={},{}
    remove=set()
    categories=defaultdict(list)
    group_add=defaultdict(list)
    rail_fit=[]
    next_id=max(b)+1
    def add(p,label):
        i=int(p.get('instanceId'));assert i not in b and i not in added
        added[i]=p
        categories[label].append(i)
        for k in ('4','9'):group_add[k].append(i)
        return p
    def ident():
        return next_id+len(added)
    def stock_part(code,position,rotation,scale,label,color=METAL,reuse=None):
        p=deepcopy(b[598])
        i=ident() if reuse is None else reuse
        p.set('id',str(code));p.set('instanceId',str(i))
        for tag,x in [('position',position),('rotation',rotation),('scale',scale)]:
            set_vec(p,tag,x)
        p.find('color').set('hex',color)
        if reuse is None:add(p,label)
        else:
            replace[i]=p
            categories[label].append(i)
        return p
    def rod(a,b0,r,label,color=METAL):
        return add(ng.make_round_hull(ident(),a,r,b0,r,color,0,5,False,7),label)
    def beam(lo,hi,top,base_lo,base_hi,fixed,axis,width,label,color=METAL):
        v=plane_prism(lo,hi,top,base_lo,base_hi,fixed,axis,width)
        return add(ng.make_vertex_hull(ident(),v,color,0,5,False,7),label)
    def hoop(center,radius,count,tube,label,color=METAL):
        pts=[np.asarray(center)+np.insert(radius*bearing(a),1,0)
             for a in np.linspace(0,360,count,endpoint=False)]
        for a,b0 in zip(pts,pts[1:]+pts[:1]):rod(a,b0,tube,label,color)

    # Side directors: keep the partial ring's existing ladder opening. Match
    # both endpoints of each 827 to the shared four-segment circular guide.
    local=np.array([[.24,-.235],[-.235,.24]])
    for label,index,cap,first,last in [('rail_664',664,15106,16268,16281),
                                              ('rail_665',665,15107,16282,16295)]:
        p=b[index]
        c=vec(b[cap])[[0,2]]
        assert np.allclose(c,vec(p)[[0,2]],atol=.00001)
        v,f=ng.mesh(b[cap])
        cap_top=v[:,1].max()
        top_tri=v[f][np.all(abs(v[f][:,:,1]-cap_top)<.00001,axis=1)][:,:,[0,2]]
        assert len(top_tri)>3
        start=sq_angle(native_points(b[first])[0,[0,2]]-c)
        finish=sq_angle(native_points(b[last])[1,[0,2]]-c)
        covered=(finish-start)%360
        assert 329<covered<331
        endpoints=c+np.stack([bearing(a) for a in np.linspace(start,start+covered,5)])*1.455
        for j,(a,b0) in enumerate(zip(endpoints,endpoints[1:])):
            delta=b0-a;original=local[1]-local[0]
            scale=np.linalg.norm(delta)/np.linalg.norm(original)
            yaw=(sq_angle(delta)-sq_angle(original))%360
            co,si=np.cos(np.deg2rad(yaw)),np.sin(np.deg2rad(yaw))
            R=np.array([[co,si],[-si,co]])
            center=a-(local[0]*scale)@R.T
            new=stock_part(827,(center[0],cap_top+.35-.006,center[1]),(0,yaw,0),
                           (scale,1,scale),label,'6F7275',reuse=first+j)
            w,_=load_mesh(new,stock)
            assert np.all(in_plan(w[:,[0,2]],top_tri)),(label,j)
            assert abs(w[:,1].min()-(cap_top-.006))<.000003
            radii=np.linalg.norm(w[:,[0,2]]-c,axis=1)
            assert radii.min()>1.37,(label,j,radii.min())
            rail_fit.append((index,j,round(covered,3),float(radii.min()),float(radii.max())))
        remove.update(range(first+4,last+1))
    # The aft director's circular platform is the 726 deck over the 840 rim. Follow its
    # original center, size the complete 826 inside the cap and sink the feet.
    top,_=load_mesh(b[597],stock);y=float(top[:,1].max())
    c=vec(b[597])[[0,2]]
    p=stock_part(826,(c[0],y-.005,c[1]),vec(b[598],'rotation'),(1.88,1,1.88),
                 'rail_599',col(b[598]),reuse=598)
    rr,rf=load_mesh(p,stock)
    tv,tf=load_mesh(b[597],stock)
    cap_tri=tv[tf][np.all(abs(tv[tf][:,:,1]-y)<.000015,axis=1)][:,:,[0,2]]
    assert np.all(in_plan(rr[:,[0,2]],cap_tri)), '826 base overhang'
    assert abs(rr[:,1].min()-(y-.005))<.000003

    fore='fore_mast'
    # Main yard underside: the two open longitudinal stiffeners meet behind
    # the mast, with tapered solid transverse ribs at the source stations.
    stock_part(357,(0,32.7065,3.188),(0,90,0),(1.77,.79,4.1),fore)
    stock_part(357,(0,32.7065,7.412),(0,270,0),(1.77,.79,4.1),fore)
    ribs=[(2.377,.1215,.729,32.742),(3.350,.1215,.9405,32.586),
          (4.3237,.1215,1.1595,32.430),(5.2972,.375,1.3695,32.2515),
          (6.2602,.1215,1.305,32.430),(7.2218,.1215,1.245,32.5845),
          (8.184,.1215,1.173,32.736)]
    for z,l,h,bottom in ribs:
        for s in (-1,1):
            beam(l*s,h*s,33.103,bottom,33.068,z,2,.100,fore)
    stock_part(1090,(0,28.785,5.313),(0,0,0),(.764,.824,2.05),fore)
    for z in (6.2085,6.7785,7.3492):
        for s in (-1,1):
            beam(.1215*s,.8115*s,28.789,28.415,28.744,z,2,.100,fore)
    # The cage at the top has two horizontal bands. Preserve the V24.1
    # uprights and mount each ring at the original OBJ station.
    for y0 in (38.985,39.828):
        hoop((0,y0,1.9645),.360,8,.0155,fore)
    for j,h in enumerate(np.linspace(34.73,37.73,9)):
        s=1 if j%2==0 else -1
        rod((s*.103,h,1.965),(s*.555,h+.055,1.965),.018,fore)
    # The source has a knot/eye directly below the forward extremity.
    a=(0,33.104,1.51);p0=(0,32.804,1.51)
    rod(a,p0,.019,fore)
    for ds in (-1,1):
        rod(p0,(0,32.716,1.51+ds*.086),.012,fore)
        rod((0,32.716,1.51+ds*.086),(0,32.631,1.51),.012,fore)

    aft='aft_masthead'
    # Restore the top hoop, two missing stays and the ladder step shapes,
    # leaving the radio head and support braces adjusted in V24.1 in place.
    hoop((0,31.193,-20.856),.815,6,.017,aft,DARK)
    for a,b0 in [((-.595,30.73,-20.856),(-.805,31.21,-20.856)),
                 ((.298,30.73,-20.3407),(.405,31.21,-20.1545))]:
        rod(a,b0,.026,aft,DARK)
    for j,h in enumerate(np.linspace(24.93,30.194,15)):
        s=1 if j%2==0 else -1
        rod((s*.085,h,-20.865),(s*.547,h+.055,-20.865),.018,aft,DARK)
    # Fit the direction set's feed arm and small reflector support to the
    # OBJ envelope. Let the outer end rest against the existing inclined panel.
    rod((0,31.59,-20.905),(0,31.679,-20.626),.030,aft,DARK)
    rod((0,31.648,-20.628),(0,31.800,-20.628),.036,aft,DARK)
    rod((-.321,31.654,-21.048),(.321,31.654,-21.048),.022,aft,DARK)

    lower='aft_access_and_yard'
    # Reinforce the little aft yard below its plate using the light native
    # corner braces. Mount the lower end on the mast near the centerline.
    stock_part(356,(-.5385,24.108,-15.7245),(0,225,0),(.882,.375,1.44),lower)
    stock_part(356,(.5385,24.108,-15.7245),(0,315,0),(.882,.375,1.44),lower)
    # Guide stays on the rear tubular main mast; source outriggers are
    # narrow enough to preserve the outlines of the two existing long legs.
    for y0 in (10.68,11.88,14.283,16.085):
        a=(0,y0,-17.558);b0=(0,y0,-16.934)
        rod(a,b0,.039,lower)
        rod((-.52,y0,-16.934),(.52,y0,-16.934),.027,lower)
    # Correct three-foot signal tower joints. The existing tripod and
    # model-specific radar remain the visible skeleton and head.
    small='aft_tripod'
    for s in (-1,1):
        rod((.445*s,16.445,-26.992),(.445*s,16.389,-27.682),.028,small)
        rod((.448*s,16.447,-29.003),(.448*s,16.381,-28.553),.027,small)
    rod((0,16.442,-26.621),(0,16.411,-27.105),.036,small)

    raw=splice(BASE.read_bytes(),replace,remove,added,group_add,ship)
    tmp=D/'candidate.na';tmp.write_bytes(raw)
    _,_,after,gains=read_parts(tmp)
    assert after.keys()==(b.keys()-remove)|added.keys()
    assert {i for i in after.keys()&b.keys() if signature(after[i])!=signature(b[i])}==set(replace)
    assert {i for i in replace}=={598,*range(16268,16272),*range(16282,16286)}
    assert len(remove)==20
    assert all(signature(b[i])==signature(after[i]) for i in RAIL_IDS)
    assert {after[i].get('id') for i in replace}=={'826','827'}
    for k,ids in groups.items():
        assert gains[k]==(ids-remove)|set(group_add[k])
    for ids in categories.values():
        for i in ids:
            p=after[i];kind=p.get('id')
            assert kind in ('0','701','356','357','1090','826','827')
            v,f=load_mesh(p,stock)
            assert np.isfinite(v).all()
            if kind in ('0','701'):assert ng.volume(v,f)>0,i
    assert fp(BASE)==fp(CUR)==EXPECTED
    OUT.write_bytes(raw)
    report=dict(base=fp(BASE),source=fp(SRC),sha256=fp(OUT),before_parts=len(b),
                parts=len(after),updated=sorted(replace),removed=sorted(remove),
                categories={k:len(ids) for k,ids in categories.items()},rail_fit=rail_fit,
                game_runtime_test=False)
    (D/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,ensure_ascii=True),flush=True)
    render_checks(b,after,stock)

if __name__=='__main__':main()



