from copy import deepcopy
from math import atan2, degrees, ceil
from collections import defaultdict
from inspect_v24 import *
from mast_survey import T, G, connected
from inspect_deck import target_decks
from deck_sections import cross, floor_faces
from preview import render
from PIL import Image, ImageDraw

sys.path.insert(0, str(ROOT/'work/petro_side_deflector_study'))
from assemble_v22 import splice

OUT=ROOT/'outputs/Petropavlovsk_V24_Masts_and_Railings.na'
METAL='81919A'
DARK='4B4B4B'
WIRE='49565E'
RAIL='6F7275'
EXPECTED='ce5ec1007e769e0a5d69ea73ccd45c5afb10b14b668829ed04daef12416b5831'

def fmt(v):
    return '0' if abs(v)<1e-8 else f'{v:.8f}'.rstrip('0').rstrip('.')

def set_vec(p, tag, point):
    p.find(tag).attrib.update({k:fmt(v) for k,v in zip('xyz',point)})

def ring(p, upper):
    v,_=ng.mesh(p)
    y=(max if upper else min)(v[:,1])
    return v[np.isclose(v[:,1],y,atol=.000001,rtol=0)]

def center_and_radius(points):
    c=points.mean(0)
    return c, float(np.linalg.norm(points[:,[0,2]]-c[[0,2]],axis=1).mean())

def prism(poly, lower, upper):
    a,b,c,d=poly
    v=np.array([[p[0],y,p[1]] for p,y in [(a,lower),(a,upper),(b,lower),(b,upper),
                                          (d,lower),(d,upper),(c,lower),(c,upper)]])
    return v if ng.volume(v,ng.F)>0 else v[[1,0,3,2,5,4,7,6]]

def source_y_ends(t,l=.22):
    v=np.unique(t.reshape(-1,3),axis=0)
    a=v[v[:,1]<v[:,1].min()+l].mean(0)
    b=v[v[:,1]>v[:,1].max()-l].mean(0)
    return a,b

def simplify(points, tolerance):
    points=np.array(points)
    if len(points)<3:
        return points
    a,b=points[[0,-1]]
    d=b-a
    offsets=points-a
    pos=np.clip((offsets@d)/(d@d),0,1)
    dist=np.linalg.norm(offsets-pos[:,None]*d,axis=1)
    split=int(np.argmax(dist))
    if dist[split]<=tolerance:
        return points[[0,-1]]
    return np.concatenate((simplify(points[:split+1],tolerance)[:-1],
                           simplify(points[split:],tolerance)))

def line_circle(points):
    return np.array([points[j] for j in np.argsort(np.arctan2(points[:,1]-points[:,1].mean(),
                                                            points[:,0]-points[:,0].mean()))])

def preview_file(after, parts, deck, red_floor, upper_floor, guides, base, additions):
    # Compare native meshes and the original four annotated groups in the same projections.
    ref=np.load(D/'mast_source.npz')
    rt,rg=ref['xyz'],ref['groups']
    archive=np.load(ROOT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
    def save_parts(selected):
        triangles=[]; colors=[]; owners=[]
        for i,p in selected:
            kind=p.get('id')
            if kind in ('0','701'):
                v,f=ng.mesh(p)
            elif 'v'+kind in archive:
                v,f=archive['v'+kind],archive['f'+kind]
                v=(v*vec(p,'scale'))@ng.rotation(p.find('rotation')).T+vec(p)
            else:
                continue
            triangles.extend(v[f]);owners.extend([i]*len(f))
            h=col(p) or METAL
            colors.extend([tuple(int(h[k:k+2],16) for k in (0,2,4))]*len(f))
        return np.asarray(triangles),np.asarray(colors),np.asarray(owners)
    out=Image.new('RGB',(1320,720),(39,52,63))
    zones=[((-4,23,-.3),(4,41.6,10),[0,32.3,5.5],21),
           ((-2,23,-22.2),(2,32.4,-19),[0,27.75,-20.85],36),
           ((-4,8.4,-19),(4,22,-11.2),[0,15.2,-15],25),
           ((-2,10.6,-30.6),(2,18.2,-25.8),[0,14.45,-28.1],41)]
    for j,(lo,hi,ctr,sc) in enumerate(zones):
        mask=clip(rt,lo,hi)
        a=rt[mask]
        raw=np.tile([143,161,173],(len(a),1))
        im,_=render(a,raw,np.ones(len(a),int),(330,360),(1,.07,.025),np.array(ctr),sc)
        out.paste(im,(330*j,0))
        subset=((i,p) for i,p in after.items() if np.all(vec(p)>=np.array(lo)-[2,4,4]) and np.all(vec(p)<=np.array(hi)+[2,3,4]))
        a,c,o=save_parts(subset)
        mask=clip(a,lo,hi)
        im,_=render(a[mask],c[mask],o[mask],(330,360),(1,.07,.025),np.array(ctr),sc)
        out.paste(im,(330*j,360))
    out.save(D/'mast_comparison.jpg',quality=88)
    im=Image.new('RGB',(1400,500),(37,49,58));draw=ImageDraw.Draw(im)
    def flat(tris, origin, scale):
        for p in tris:
            draw.polygon([(origin[0]+z*scale,origin[1]+x*scale) for x,z in p],fill='#805950')
    flat(upper_floor,(1130,150),25)
    flat(red_floor,(1130,398),25)
    for label,y,segments in guides:
        origin=(1130,398 if y<8 else 150)
        for a,b in segments:
            draw.line([(origin[0]+a[1]*25,origin[1]+a[0]*25),(origin[0]+b[1]*25,origin[1]+b[0]*25)],fill='#80F0EF',width=2)
    draw.text((80,23),'Upper deck railing at Y 8.5855',fill='white')
    draw.text((80,280),'Aft rail at Y 6.3355',fill='white')
    im.save(D/'rail_fit.png')

def build():
    tree,ship,by,groups=read_parts(SNAP)
    assert fp(SNAP)==EXPECTED==fp(D/'v23_uploaded.na')
    assert len(by)==5806
    _,_,base,_=read_parts(OLD)
    replace,added={},{}
    remove=set()
    group_add=defaultdict(list)
    batches=defaultdict(list)
    def add(part, label):
        i=int(part.get('instanceId'))
        assert i not in by and i not in added
        added[i]=part
        batches[label].append(i)
        for k in ('4','9'):
            group_add[k].append(i)
        return i
    first=max(by)+1
    def nid():
        return first+len(added)
    def rod(a,b,r,label,color=METAL,tip=None):
        return add(ng.make_round_hull(nid(),a,r,b,r if tip is None else tip,color,0,5,False,7),label)
    def polyline(points,r,label,color=METAL):
        for a,b in zip(points,points[1:]):
            rod(a,b,r,label,color)
    def panel(poly,y1,y2,label,color=METAL):
        return add(ng.make_vertex_hull(nid(),prism(poly,y1,y2),color,0,5,False,7),label)

    # Build the missing conductors around the two original forward pole shafts.
    fore='fore_mast'
    rod((0,40.38,1.965),(0,41.398,1.965),.024,fore)
    rod((0,37.262,2.020),(0,37.262,3.082),.034,fore)
    rod((0,37.245,2.956),(0,38.924,2.956),.042,fore)
    rod((0,38.480,2.020),(0,38.480,3.648),.032,fore)
    for z in (3.225,3.358,3.490):
        rod((0,38.097,z),(0,38.870,z),.028,fore)
    rod((0,37.746,1.932),(0,37.746,1.697),.035,fore)
    rod((0,37.747,1.697),(0,38.720,1.697),.038,fore)
    for axis in (0,2):
        p=np.tile([0.,0.,1.9645],(5,1))
        p[:,1]=[38.636,39.015,39.811,40.179,39.811]
        p[:,axis]+=[0,.367,.367,0,-.367]
        q=p[2:4].copy()
        q[0,axis]-=.734
        polyline([p[0],p[1],p[2],p[3]],.020,fore)
        polyline([p[0],p[1]-np.eye(3)[axis]*.734,q[0],p[3]],.020,fore)
    panel([(-.028,2.065),(.028,2.065),(.028,2.825),(-.028,2.825)],37.205,37.254,fore)
    rod((0,36.41,2.078),(0,37.22,2.824),.055,fore)
    rod((0,36.675,2.946),(0,37.255,2.946),.107,fore)
    for s in (-1,1):
        rod((.27*s,33.145,1.80),(.092*s,33.86,1.944),.045,fore)

    # After masthead. The main V23 pole remains the attachment for the new station.
    aft='aft_masthead'
    c=(0,-20.856)
    rod((c[0],30.625,c[1]),(c[0],30.778,c[1]),.604,aft,DARK)
    rod((c[0],30.75,c[1]),(c[0],31.652,c[1]),.15,aft,DARK,tip=.10)
    dish=prism([(-.801,-21.0255),(.801,-21.0255),(.801,-20.865),(-.801,-20.865)],
               31.65,32.165)
    dish[dish[:,1]>32,2]+=.131
    add(ng.make_vertex_hull(nid(),dish,DARK,0,5,False,7),aft)
    for angle in (0,2*np.pi/3,4*np.pi/3):
        d=np.array([np.cos(angle),0,np.sin(angle)])
        rod(np.array([0,30.725,-20.856])+.565*d,
            np.array([0,31.209,-20.856])+.803*d,.027,aft,DARK)
    rod((-.806,31.19,-20.856),(.806,31.19,-20.856),.022,aft,DARK)
    for s,x in [(1,-21.35),(-1,-21.329)]:
        y=28.381 if s==1 else 28.916
        rod((0,y,-20.86),(.88*s,y,x),.041,aft,DARK)
        rod((.05*s,y-.55,-20.856),(.84*s,y,x),.032,aft,DARK)
        rod((.84*s,y-.012,x),(.84*s,30.04 if s==1 else 29.396,x),.038,aft,DARK)
    rod((.84,29.60,-21.65),(.84,29.60,-20.658),.031,aft,DARK)
    for z in (-21.082,-20.950,-20.816):
        rod((.84,29.214,z),(.84,29.987,z),.023,aft,DARK)
    rod((.84,29.076,-21.752),(.84,30.111,-21.752),.039,aft,DARK)
    rod((.84,29.60,-21.752),(.84,29.60,-21.346),.026,aft,DARK)
    for s in (-1,1):
        rod((.18*s,24.315,-21.092),(.04*s,25.393,-20.875),.070,aft,DARK)

    # Slender forward-side stays of the aft mast. Read their two main axes directly from OBJ.
    truss='aft_lower_aerials'
    m=(G=='HP_MidBack_2')&clip(T,[-3.5,8.4,-14.5],[3.5,20.2,-12.65])
    axes=[]
    for t in connected(T[m]):
        a,b=t.min((0,1)),t.max((0,1))
        if 8.6<a[1]<9.2 and 19.9<b[1]<20.1 and b[2]>-13 and a[2]>-14 and b[0]-a[0]<1:
            low,high=source_y_ends(t)
            # The source feet sit behind the winch platform. Extend the core to the deck.
            foot=low+(high-low)*((8.57-low[1])/(high[1]-low[1]))
            rod(foot,high,.065,truss,tip=.039)
            axes.append((foot,high))
    assert len(axes)==2
    for foot,high in axes:
        s=float(np.sign(foot[0]))
        p=lambda y: foot+(high-foot)*((y-foot[1])/(high[1]-foot[1]))
        rod((2.90*s,8.574,-12.671),(2.827*s,20.355,-12.657),.016,truss,WIRE)
        rod(p(10.365),(2.535*s,20.37,-12.97),.025,truss,WIRE)
        rod((1.53*s,8.67,-13.621),p(14.02),.021,truss,WIRE)
        rod((2.29*s,17.56,-14.10),p(17.57),.036,truss)
        rod((1.48*s,12.98,-15.118),p(13.03),.043,truss)
    rod((-1.53,13.081,-15.095),(1.53,13.081,-15.095),.092,truss)
    for sign in (-1,1):
        rod((2.40*sign,17.49,-13.92),(1.27*sign,14.30,-15.23),.062,truss)
        rod((.46*sign,24.29,-21.20),(.27*sign,23.53,-18.32),.047,aft,DARK)

    # Preserve the tripod and radar pedestal, and restore the light triangular bracing.
    small='aft_small_mast'
    polyline([(-.777,13.453,-27.473),(0,13.453,-28.617),(.777,13.453,-27.473),
              (-.777,13.453,-27.473)],.059,small)
    for s in (-1,1):
        rod((.24*s,16.19,-27.940),(.626*s,16.440,-27.109),.044,small)
        rod((.03*s,16.24,-28.23),(.766*s,16.440,-29.012),.045,small)
    # Use one span on each board from the set of eight equal OBJ aerial lines.
    wires='main_aerial_spans'
    for s in (-1,1):
        a=(3.472*s,28.716,4.138)
        b=(3.472*s,24.182,-19.108)
        rod((1.49*s,28.78,5.45),a,.046,wires)
        rod((.48*s,24.307,-18.83),b,.048,wires,DARK)
        rod(a,b,.016,wires,WIRE)

    # Join #621 to the white support at its actual top ring and keep the upper ring.
    lower,rl=center_and_radius(ring(by[14988],True))
    upper,ru=center_and_radius(ring(by[621],True))
    frustum=ng.make_round_hull(621,lower,rl,upper,ru,col(base[621]),0,5,True,8)
    p=deepcopy(by[621])
    for tag in ('data','position','rotation','scale'):
        p.find(tag).attrib.update(frustum.find(tag).attrib)
    p.find('rotation').attrib.update(by[621].find('rotation').attrib)
    p.find('color').set('hex',col(base[621]))
    replace[621]=p
    assert np.allclose(center_and_radius(ring(p,True))[0],upper,atol=.000001)

    # Copy the actual exterior of the blue pedestal deck and cut the 24-sided
    # boundary to the existing cylinder's current center and rotation.
    blue='blue_pedestal_floor'
    old_floor=set(range(17563,17591))
    outer_faces=[]
    for i in sorted(old_floor):
        v,f=ng.mesh(by[i])
        tops=v[f][np.all(abs(v[f][:,:,1]-15.3355)<.00004,axis=1)]
        outer_faces.extend(tops[:,:,[0,2]])
    outer_faces=np.asarray(outer_faces)
    blue_ring=line_circle(ring(by[640],False)[:,[0,2]])
    assert len(blue_ring)==24
    cz=vec(by[640])[[0,2]]
    # .001 of engagement consumes floating point seams behind the cylinder.
    inner=cz+(blue_ring-cz)*(1-.001/1.15)
    edges=np.round(np.r_[outer_faces[:,:,1].ravel(),inner[:,1]],5)
    z_values=[]
    for z in sorted(set(edges)):
        if not z_values or z-z_values[-1]>.00005:
            z_values.append(z)
    def exterior(z):
        ext=cross(outer_faces,z)
        if not ext:
            ext=cross(outer_faces,np.clip(z,outer_faces[:,:,1].min()+.00002,outer_faces[:,:,1].max()-.00002))
        return [ext[0][0],ext[-1][1]]
    outer_values=np.array([exterior(z) for z in z_values])
    features=simplify(np.c_[outer_values[:,0],z_values],.00006)[:,1].tolist()
    features+=simplify(np.c_[outer_values[:,1],z_values],.00006)[:,1].tolist()
    features+=np.round(inner[:,1],5).tolist()
    z_values=sorted(set(features))
    def hole_width(z):
        if z<min(inner[:,1])-.00001 or z>max(inner[:,1])+.00001:
            return 0.
        rows=np.array(sorted(inner[inner[:,0]>=-.000001],key=lambda x:x[1]))
        return float(np.interp(z,rows[:,1],rows[:,0]))
    for l,h in zip(z_values,z_values[1:]):
        if h-l<.00004:continue
        lx,rx=exterior(l)
        L,R=exterior(h)
        w,W=hole_width(l),hole_width(h)
        if max(w,W)<.0001:
            panel([(lx,l),(rx,l),(R,h),(L,h)],15.3255,15.3355,blue,'503435')
        else:
            panel([(lx,l),(-w,l),(-W,h),(L,h)],15.3255,15.3355,blue,'503435')
            panel([(w,l),(rx,l),(R,h),(W,h)],15.3255,15.3355,blue,'503435')
    remove.update(old_floor)

    # Build stock railing runs on the finished, sectioned V23 wood deck. OBJ
    # sets which branches surround the platforms and where access is interrupted.
    deck=target_decks(by)
    upper_floor=floor_faces(deck,8.5855)
    red_floor=floor_faces(deck,6.3355)
    guides=[]
    def add_rail(a,b,y,label,i=None):
        d=b-a
        length=float(np.linalg.norm(d))
        code,span=next((k,r) for k,r,lim in [(800,1,1.4),(801,2,2.65),(802,3,4.25),
                                              (803,5,6.5),(806,9,9.3)] if length<=lim)
        old_id=16232 if i is None else i
        p=deepcopy(by[old_id])
        p.set('id',str(code));p.set('instanceId',str(nid() if i is None else i))
        center=(a+b)/2
        set_vec(p,'position',(center[0],y-.003,center[1]))
        set_vec(p,'rotation',(0,degrees(atan2(*d))%360,0))
        set_vec(p,'scale',(1,1.003,length/span))
        p.find('color').set('hex',RAIL)
        if i is not None:
            replace[i]=p
        else:
            add(p,label)
    def rail_route(path,y,label,old_ids=None):
        segments=[]
        for a,b in zip(path,path[1:]):
            d=b-a
            lengths=np.linspace(0,1,max(1,ceil(np.linalg.norm(d)/8.9))+1)
            segments.extend((a+d*l,a+d*h) for l,h in zip(lengths,lengths[1:]) if np.linalg.norm(d)*(h-l)>.028)
        guides.append((label,y,segments))
        for j,(a,b) in enumerate(segments):
            i=old_ids.pop(0) if old_ids else None
            add_rail(a,b,y,label,i)
    def top_edge(z,s):
        x=cross(upper_floor,z)
        if not x:
            x=cross(upper_floor,z+0.00004)
        if not x:
            raise ValueError(f'No upper edge at {z}')
        return x[-1][1] if s>0 else x[0][0]
    def side_route(lo,hi,s):
        z=np.unique(np.round(upper_floor[:,:,1],5))
        # At joins, snap to the supported side of adjacent panels.
        z=np.unique(np.r_[lo,hi,z[(z>lo+.00007)&(z<hi-.00007)]])
        nodes=[]
        for qz in z:
            if lo+.00003<qz<hi-.00003:
                p,q=top_edge(qz-.000025,s),top_edge(qz+.000025,s)
                if abs(p-q)>.045:
                    nodes.extend([(p,qz),(q,qz)])
                    continue
                side_x=(p+q)/2
            else:
                side_x=top_edge(qz+(.000035 if qz==lo else -.000035),s)
            nodes.append((side_x,qz))
        p=simplify(nodes,.025)
        d=np.diff(p,axis=0)
        n=s*np.c_[-d[:,1],d[:,0]]/np.linalg.norm(d,axis=1)[:,None]
        sm=n[:-1]+n[1:]
        fac=np.sum(sm*n[1:],axis=1)
        n=np.vstack((n[0],sm/np.maximum(fac[:,None],.28),n[-1]))
        return p+.065*n
    upper_label='upper_platform_rail'
    upper_ids=[i for i in range(16216,16243) if i in by and by[i].get('id') in ('800','801','804','806')
               and abs(vec(by[i])[1]-8.5695)<.01 and i not in (16236,16237)]
    for s in (-1,1):
        aft_path=side_route(-36.56,-34.4445,s)
        # The OBJ tail ends at the ladder. Extend only to the walkable margin in V23.
        run=np.vstack(([[s*.50,-36.45]],aft_path[0],aft_path[1:]))
        rail_route(run,8.5855,upper_label,upper_ids)
        for lo,hi in [(-33.8445,-24.885),(-20.083,-7.4205),(-6.8205,5.72)]:
            rail_route(side_route(lo,hi,s),8.5855,upper_label,upper_ids)
    remove.update(upper_ids)
    # Keep the original inside staircase runs, but move their feet onto the
    # landing margin. The OBJ rails have returns at these entries.
    for s,i in [(-1,16236),(1,16237)]:
        rail_route(np.array([[3.031*s,1.52],[3.031*s,3.09]]),8.5855,upper_label,[i])

    # Conform the RGB 255 stern rail to the six-sided curvature of the
    # completed stern platform. Keep the OBJ's .915-wide offset access gap.
    red_label='stern_255_rail'
    s_path=np.array([[2.982,-44.905],[3.323,-44.81],[3.637,-44.630],
                      [3.902,-44.387],[4.346,-43.638],[4.439,-43.273],[4.439,-42.7815]])
    red_ids=list(range(16180,16195))
    assert {col(by[i]) for i in red_ids}=={'FF0000'}
    rail_route(np.vstack(([[1.398,-44.905]],s_path)),6.3355,red_label,red_ids)
    rail_route(np.vstack(([[.483,-44.905]],s_path*[-1,1])),6.3355,red_label,red_ids)
    remove.update(red_ids)

    data=splice(SNAP.read_bytes(),replace,remove,added,group_add,ship)
    # Use the original metadata and parts outside the explicit replacements.
    output_candidate=D/'candidate.na'
    output_candidate.write_bytes(data)
    _,new_ship,after,updated_groups=read_parts(output_candidate)
    assert after.keys()==(by.keys()-remove)|added.keys()
    assert all(signature(after[i])==signature(by[i]) for i in by.keys()-remove-replace.keys())
    assert all(signature(after[i])==signature(p) for i,p in replace.items())
    for k,ids in updated_groups.items():
        assert ids==(groups[k]-remove)|set(group_add[k])
    assert signature(after[640])==signature(by[640])
    for upper_flag,support in [(False,ring(by[14988],True)),(True,ring(by[621],True))]:
        fitted=ring(after[621],upper_flag)
        assert np.max(np.min(np.linalg.norm(fitted[:,None,:]-support[None,:,:],axis=2),axis=1))<.00001
    for i in set(added)|{621}:
        p=after[i]
        if p.get('id') not in ('0','701'):continue
        v,f=ng.mesh(p)
        assert np.isfinite(v).all()
        assert ng.volume(v,f)>0,(i,p.get('id'),ng.volume(v,f))
    # The finished floor sits against the actual polygonal cylinder, with a
    # measured 1 mm allowance hidden under the original pedestal.
    blue_top=[]
    for i in batches[blue]:
        v,f=ng.mesh(after[i])
        blue_top.extend(v[f][np.all(abs(v[f][:,:,1]-15.3355)<.000003,axis=1)][:,:,[0,2]])
    blue_top=np.asarray(blue_top)
    sample_z=np.linspace(min(inner[:,1])+.02,max(inner[:,1])-.02,167)
    edges=[]
    for z in sample_z:
        spans=cross(blue_top,z)
        assert len(spans)==2,(z,spans)
        limit=hole_width(z)
        assert abs(spans[0][1]+limit)<.000025 and abs(spans[1][0]-limit)<.000025
        expected=exterior(z)
        edges.extend([abs(spans[0][0]-expected[0]),abs(spans[-1][-1]-expected[1])])
    assert max(edges)<.00015,max(edges)
    # Check the support beneath all the new rail span centers at dense intervals.
    unsupported=[]
    for label,y,segments in guides:
        t=red_floor if y<8 else upper_floor
        for a,b in segments:
            for pt in np.linspace(a,b,max(3,ceil(np.linalg.norm(b-a)/.065))):
                intervals=[i for d in (-.00008,0,.00008) for i in cross(t,pt[1]+d)]
                if not any(l-.0002<=pt[0]<=h+.0002 for l,h in intervals):
                    unsupported.append((label,pt.round(5).tolist()))
    assert not unsupported,unsupported[:25]
    print('Verified parts',len(after),'changed',len(replace),'added',len(added),'removed',len(remove),flush=True)
    counts={k:len(v) for k,v in batches.items()}
    print('Additions by zone',counts,flush=True)
    for label in ('fore_mast','aft_masthead','aft_lower_aerials','aft_small_mast','main_aerial_spans'):
        assert all(after[i].get('id') in ('0','701') for i in batches[label])
    OUT.write_bytes(data)
    report={'base':fp(SNAP),'result':fp(OUT),'parts':len(after),'added_by_area':counts,
            'replaced':sorted(replace),'removed':sorted(remove),'rail_spans':sum(len(s) for _,_,s in guides),
            'blue_hole_center':cz.tolist(),'yellow_upper_diameter':ru*2,'yellow_lower_diameter':rl*2,
            'source':fp(SRC)}
    (D/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    preview_file(after,by,deck,red_floor,upper_floor,guides,base,added)

if __name__=='__main__':
    build()



