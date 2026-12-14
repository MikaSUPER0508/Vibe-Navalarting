from refit import *
from rim import rim_plates

SOURCE_BOW_JOIN=56.7
AFT_JOIN=-52.
TRANSOM_JOIN=-64.24
BOW_BAND=2.6
STATION_SOURCE=D.parent/'grozovoi_v1'/'build.json'

def install_adapter(ship):
    ship.outer=defaultdict(list)
    ship.vertex=lambda v,group,col:ship.solid(v,group,'Shared frame hull plating',col)
    def patch(e,i,group,col):
        e,i=np.asarray(e),np.asarray(i)
        if len(e)==3:
            a,b,c=e; j,k,l=i
            vv=np.array([a,b,(a+c)/2,c,j,k,(j+l)/2,l])
        else:
            vv=np.r_[e[[0,1,3,2]],i[[0,1,3,2]]]
        return ship.solid(vv,group,'Shared frame hull plating',col)
    ship.patch=patch

def exact_z_set(ship, group, low, high):
    vals=[]
    for i in ship.groups[group]:
        v,_=N.mesh(ship.parts[i])
        if v[:,2].min()>=low-1.e-5 and v[:,2].max()<=high+1.e-5 and v[:,2].max()>low+.002:
            vals.append(i)
    return vals

def aligned_row(rows,z):
    xy=np.array([r[:11,:2] for r in rows if len(r)==11])
    stations=np.array([r[0,2] for r in rows if len(r)==11])
    order=np.argsort(stations)
    return np.array([[np.interp(z,stations[order],xy[order,j,i]) for i in (0,1)]+[z] for j in range(11)])

def rebuild_stern(ship, old_rows):
    group='Stern Hull'
    aft_rows=[r for r in old_rows if r[0,2]<=AFT_JOIN+1.e-6]
    assert [r[0,2] for r in aft_rows]==[-52.,-55.5,-58.5,-60.7,-62.8,-64.24]
    # The saved source transom and forward seam have more control points than the regular strips.
    # Preserve those sections and use the same cambered deck silhouette between them.
    drop=ship.groups[group][66:140]
    assert all(i in exact_z_set(ship,group,TRANSOM_JOIN,AFT_JOIN) for i in drop)
    gear=[1683,1693,1697,1707]
    assert all(i in ship.groups['Shafts and Rudder'] for i in gear)
    for i in drop+gear:
        ship.remove(i,'Re-loft aft plating and the center skeg')
    keel_base=B.SAVED['side2']
    fractions=keel_base[:7,0]/keel_base[6,0]
    tops=(keel_base[7:10,1]-keel_base[6,1])/(keel_base[-1,1]-keel_base[6,1])
    zs=[-52.,-53.75,-55.5,-57.15,-58.5,-60.7,-62.8,-63.52,-64.24]
    rows=[aft_rows[0]]
    for z in zs[1:-1]:
        q,_=B.fair_stern_row(z,fractions,tops)
        a=aligned_row(aft_rows,z)
        if z<-62.8:
            end=np.asarray(aft_rows[-1])
            # Sample the real cap profile at the relevant lateral or vertical shoulder.
            edge=np.array([end[min(np.argmin(np.linalg.norm(end[:,:2]-q[j,:2],axis=1)),len(end)-1)] for j in range(11)])
            w=min((z+62.8)/(-1.44),.55)
            target=q.copy()
            target[1:10,:2]=(1-w)*q[1:10,:2]+w*edge[1:10,:2]
            # Deck corner must interpolate on the exact existing side-deck seam.
            target[-1,:2]=(1-w)*aft_rows[-2][-1,:2]+w*end[-1,:2]
            q=target
        else:
            q[-2:,:2]=a[-2:,:2]
        # Round the skeg shoulder and outboard bilge while keeping the original keel rise and hull shoulder.
        weights=np.array([.00,.18,.12,.22,.24,.19,.12,.13,.08,.00,.00])
        p=q.copy()
        for j in range(1,len(q)-1):
            if q[j+1,0]-q[j-1,0]<1.e-5:
                continue
            reg=np.interp(q[j,0],q[[j-1,j+1],0],q[[j-1,j+1],1])
            q[j,1]=p[j,1]+weights[j]*np.clip(reg-p[j,1],-.19,.19)
        rows.append(q)
    rows.append(aft_rows[-1])
    for a,b in zip(rows,rows[1:]):
        rudder=a[0,2]<=-58.5 and b[0,2]>=-62.8
        B.sym_side(ship,a,b,group,solid=True,steering_plane=rudder)
        B.bottom_bridge(ship,a,b,'Shafts and Rudder' if rudder else group)
    ship.details['stern_stations']=zs
    ship.details['stern_rows']=[r.tolist() for r in rows]

def rebuild_bow(ship, old_rows):
    group='Bow Hull'
    count=(len(old_rows)-1)*len(old_rows[0])
    ids=ship.groups[group][:count]
    assert len(ids)==130 and max(actual(ship.parts[i])[0][:,1].max() for i in ids)<=BOW_BAND+.001
    for i in ids:
        ship.remove(i,'Re-loft forebody with faired longitudinal chines')
    rows0=np.array(old_rows)
    levels=rows0[0,:,1]
    top=rows0[:,-1]
    tip=rows0[-1,:,2]
    fractions=(top[:,2]-SOURCE_BOW_JOIN)/(tip[-1]-SOURCE_BOW_JOIN)
    fractions[0],fractions[-1]=0,1
    ps=np.sort(np.r_[fractions,.292,.676])
    rows=[]
    for p in ps:
        if p<1e-10 or p>1-1e-10:
            rows.append(rows0[0 if p<.5 else -1].copy())
            continue
        q=np.array([B.swept_bow_row(y,rows0[0,i,0],p) for i,y in enumerate(levels)])
        for j,y in enumerate(levels[:-1]):
            half=min(.102,p*.62,(1-p)*.52)
            d=np.linspace(-half,half,9)
            width=np.array([B.swept_bow_row(y,rows0[0,j,0],p+s)[0] for s in d])
            # An area-weighted local fit fairs the plank line without pulling the raked stem off its reference.
            fit = np.polynomial.polynomial.polyfit(d,width,2,w=np.exp(-(d/(half*.77))**2))
            q[j,0]+=.80*np.clip(fit[0]-q[j,0],-.052,.052)
            q[j,0]=min(q[j,0],rows[-1][j,0]-.00003)
        q[-1,0]=np.interp(p,fractions,top[:,0])
        rows.append(q)
    for a,b in zip(rows,rows[1:]):
        B.sym_side(ship,a,b,group,solid=True)
        B.bottom_bridge(ship,a,b,group)
    ship.details['bow_station_fractions']=list(ps)
    ship.details['bow_rows']=[q.tolist() for q in rows]

def vec2(poly,z):
    return np.array([np.interp(z,poly[:,2],poly[:,i]) for i in (0,1)]+[z])

def screens(ship):
    assert all(i in ship.groups['Upper Screens'] for i in (1568,1569,1570))
    for i in (1568,1569,1570):
        ship.remove(i,'Replace asymmetrical screen root facings')
    floor_edge=np.array([SAVED[f'side{i}'][-1] for i in range(8,12)])
    wall=np.array([[6.699,3.4785,14.8665],[6.6975,3.4785,19.5015],
                   [6.6375,3.5565,22.2328],[6.651,3.5565,24.528]])
    # Force the existing doubled hull band to meet the following frame in world space.
    v,_=actual(ship.parts[120])
    front=np.isclose(v[:,2],23.)
    high=front&(v[:,1]>3.45)
    assert high.sum()==2
    v[high,1]=floor_edge[2,1]
    ship.solid(v,'Hull Midbody','Close V4 top of hull at shared 23 m deck station',instance=120)
    face_knots=sorted(set(wall[:,2].tolist()+[18.,23.]))
    for s in (-1,1):
        for za,zb in zip(face_knots,face_knots[1:]):
            a=vec2(floor_edge,za);b=vec2(floor_edge,zb)
            c=vec2(wall,zb);d=vec2(wall,za)
            q=np.array([a,b,c,d])*[s,1,1]
            ship.plate(q,[-s*.048,0,0],'Upper Screens','Hull-colored mirrored fascia over deck edge')
    edited=[]
    for id in (1550,1552,1553,1554,1555,1556,1557,1560):
        p=ship.parts[id]
        v,_=actual(p)
        z0,z1=v[:,2].min(),v[:,2].max()
        f=v[:4].copy();a=v[4:].copy()
        if abs(f[0,2]-z1)>.0001 or abs(a[0,2]-z0)>.0001:
            # The closed polygon layout may choose a different leading native face.
            j0=np.flatnonzero(abs(v[:,2]-z0)<.0001)
            j1=np.flatnonzero(abs(v[:,2]-z1)<.0001)
            assert len(j0)==len(j1)==4
            def ordered(indices):
                pts=v[indices]
                ix=np.lexsort((-pts[:,1],abs(pts[:,0])))
                q=pts[ix]
                return q[[0,2,1,3]]
            a,f=ordered(j0),ordered(j1)
        s=np.sign(v[:,0].mean())
        sweep=[z0]+[z for z in face_knots if z0+.0001<z<z1-.0001]+[z1]
        def row(z):
            q=a+(f-a)*((z-z0)/(z1-z0)); q[:,2]=z
            a0,b0=vec2(floor_edge,z),vec2(wall,z)
            xx=min(a0[0],b0[0])-.0065
            outer=np.abs(q[:,0])>5.9
            q[outer,0]=s*np.minimum(np.abs(q[outer,0]),xx)
            return q
        for j,(za,zb) in enumerate(zip(sweep,sweep[1:])):
            an,bn=row(za),row(zb)
            new=ship.solid(np.r_[bn,an],'Deck','Inset deck under the wall fascia',color=DECK,instance=id if j==0 else None)
            edited.append(new)
    ship.details['screen_fascia_stations']=face_knots
    ship.details['screen_floor_parts']=edited

def shaft_rings():
    xyz=np.unique(T.reshape(-1,3).round(7),axis=0)
    rings=[]
    for lo,hi in [(-55.91,-55.82),(-56.24,-56.15)]:
        pts=xyz[(xyz[:,2]>lo)&(xyz[:,2]<hi)&(xyz[:,1]<-2.41)&(xyz[:,1]>-3.42)&(xyz[:,0]>3.66)&(xyz[:,0]<4.57)]
        assert pts.shape==(8,3),pts
        center=pts.mean(0)
        r=np.linalg.norm(pts-center,axis=1).mean()
        rings.append((center,r))
    return rings

def install_shafts(ship):
    (end1,r1),(end2,r2)=shaft_rings()
    direction=B.unit(end2-end1)
    arr=[]
    for s,ids in [(-1,[3599,3598,3597]),(1,[3600,3601,3602])]:
        v=np.array([s,1.,1.])
        # Both terminal rings are sampled directly from the source mesh. All three
        # native 0 segments use the same axis so adjacent end rings coincide.
        def point(z):
            return end1+(z-end1[2])/direction[2]*direction
        rows=[(point(-34.45),.141),(point(-39.00),.362),(end1,r1),(end2,r2)]
        for i,(a,b) in enumerate(zip(rows,rows[1:])):
            ship.round(a[0]*v,b[0]*v,a[1],b[1],'Align native shaft and its exit collar to the OBJ ring',ids[i])
        arr.append((ids,[[p.tolist(),float(r)] for p,r in rows]))
        i_support=2721 if s<0 else 2728
        # Follow the complete chord of the source bracket into the bearing. The
        # narrow trailing portion and the broader forward web share a section.
        lead=np.array([[3.681,-.648,-59.4915],[3.3885,-.7905,-59.5005],
                       [4.116,-2.8545,-60.249],[3.9495,-2.8965,-60.261]])
        waist=np.array([[3.606,-.514,-60.726],[3.365,-.593,-60.73],
                        [4.1625,-2.847,-60.7125],[3.8955,-2.9115,-60.7185]])
        rear=np.array([[3.5505,-.372,-61.6245],[3.3525,-.416,-61.623],
                       [4.133,-2.855,-61.6305],[3.868,-2.904,-61.6305]])
        trailing=np.array([[3.537,-.344,-62.052],[3.348,-.39,-62.052],
                           [4.0335,-2.88,-62.0595],[3.94,-2.898,-62.0595]])
        rails=[lead,waist,rear,trailing]
        for j,(f,b) in enumerate(zip(rails,rails[1:])):
            ship.solid(np.r_[f,b]*v,'Shafts and Rudder','Refit full source strut chord and bearing root',
                       instance=i_support if j==0 else None)
    stockv,_=actual(ship.parts[2730])
    stockz=stockv[:,2].mean()
    ship.round([0,-1.70,stockz],[0,-.51,stockz],.192,.232,'Taper steering stock into the skeg',2730,ignore=False)
    ship.details['shaft_stations']=arr

def clear_collinear_folds(ship):
    rings=([0,1,3,2],[4,5,7,6],[0,2,6,4],[1,3,7,5],[0,1,5,4],[2,3,7,6])
    repaired=[]
    for g,ids in ship.groups.items():
        for i in ids:
            p=ship.parts[i]
            if p.get('id')!='701':
                continue
            v,_=actual(p)
            j0=B.jacobian_min(v[:4],v[4:])
            if j0>=-1.e-8:
                continue
            delta={}
            for face in rings:
                for j,m in enumerate(face):
                    a,b,c=face[(j-1)%4],face[(j+1)%4],face[(j+2)%4]
                    center=(v[a]+v[b])/2
                    if np.linalg.norm(v[m]-center)>1.e-6:
                        continue
                    axis=B.unit(v[b]-v[a])
                    outward=center-v[c]
                    outward=B.unit(outward-(outward@axis)*axis)
                    delta[m]=center+.000014*outward
            assert len(delta)==2,(i,j0,delta)
            for j,vertex in delta.items():
                v[j]=vertex
            ship.solid(v,g,'Remove numerical fold at a collinear native corner',instance=i)
            repaired.append(i)
    ship.details['collinear_corners_repaired']=repaired

def build():
    s=Ship()
    install_adapter(s)
    st=json.loads(STATION_SOURCE.read_text('utf8'))['stations']
    rebuild_stern(s,[np.array(r) for r in st['stern']])
    rebuild_bow(s,[np.array(r) for r in st['bow']])
    screens(s)
    install_shafts(s)
    plan=json.loads((D/'anchors_fit.json').read_text('utf8'))['chosen']
    install_anchors(s,plan)
    rims=rim_plates(s)
    for i,(v,g,_,_) in rims.items():
        s.solid(v,g,'Reverse misplaced bow sheer rim thickness inward',instance=i)
    s.details['bow_rim_extrusion_corrected']=list(rims)
    clear_collinear_folds(s)
    s.finish()
    desc=dict(source_sha256=digest(INPUT),output_sha256=digest(MODEL),
              source_obj_sha256=digest(D.parent/'thunder_stage1/雷暴.obj'),
              initial_parts=s.start,parts=len(s.parts),changed=s.changed,removed=s.removed,added=s.added,
              group_counts={k:len(v) for k,v in s.groups.items()},details=s.details)
    (D/'build_v8.json').write_text(json.dumps(desc,indent=2),encoding='utf8')
    print('V8 with',len(s.parts),'parts',desc['group_counts'],flush=True)

if __name__=='__main__':
    build()

