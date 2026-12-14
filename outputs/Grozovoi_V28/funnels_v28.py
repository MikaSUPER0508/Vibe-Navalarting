from survey_v28 import *

PETRO=T.PETRO
RAKE=.302
SLOPE=.4005
FLOOR=9.552
FLOOR_SLOPE=.27455

def round_rod(s,a,b,r,color,reason,group=GROUP):
    return s.place(N.make_round_hull(0,a,r,b,r,color=color,
                     armor=5,gloss=.04,physics=False,decimals=8),group,reason)

def stack(s,key,info,rod_radius):
    ids=info['ids']
    count=info['stations']
    cz=info['skewed_axis_z_at_y6']
    shape=V.cat(prior,ids[:4*count])
    def coord(x,h,u,slope=SLOPE):
        y=h+slope*u
        return np.array([x,y,cz+u-RAKE*(y-6.)])
    def frame(v,slope):
        u=v[...,2]+RAKE*(v[...,1]-6.)-cz
        return np.stack([v[...,0],v[...,1]-slope*u,u],axis=-1)
    shear=frame(shape,SLOPE)
    shear_floor=frame(shape,FLOOR_SLOPE)

    def wall(h,p,d,sl=SLOPE):
        d=np.array(d,dtype=float)
        d/=np.linalg.norm(d)
        v=np.array([p[0],h,p[1]])
        dd=np.array([d[0],0,d[1]])
        ts=shear if sl==SLOPE else shear_floor
        hits=N.ray_hits(v,dd,ts)
        hits=hits[np.r_[True,np.diff(hits)>2e-5]] if len(hits) else hits
        assert len(hits)>=2,(key,h,v,dd,hits)
        # The first hit is the inner shell. Seat the rod/plate just inside the shell.
        dist=hits[0]+min(.023,(hits[1]-hits[0])*.39)
        return coord(v[0]+dd[0]*dist,h,v[2]+dd[2]*dist,sl)

    h=10.879
    bars=[]
    bar_seats=[]
    def steel(a,b,why,ends):
        i=round_rod(s,a,b,rod_radius,'151920',why)
        bars.append(i)
        bar_seats.append({'id':i,'wall_endpoints':[q.tolist() for q in ends]})

    # A cross tie and a set of five fan rods reproduce the hand-made Petro
    # arrangement, scaled to the tapered mouth instead of crossing the rim.
    tie_u=.63
    a,b=[wall(h,[0,tie_u],[sign,0]) for sign in (-1.,1.)]
    steel(a,b,'Cross tie inside the funnel cowl',[a,b])
    for j,x0 in enumerate((-.58,-.29,0.,.29,.58)):
        d=(x0*1.16,-1.8)
        end=wall(h,[x0,tie_u],d)
        root=coord(x0,h,tie_u+.007)
        steel(root,end,'Fanned round-steel brace inside the funnel cowl',[end])
    # The high end has two spreader struts to stop the cross tie wandering.
    for sign in (-1.,1.):
        end=wall(h,[sign*.61,tie_u],[sign*.56,1.6])
        steel(coord(sign*.61,h,tie_u-.007),end,'Forward round-steel cowl brace',[end])

    sheets=[]
    sheet_seats=[]
    sl=.27455
    top=10.49
    low=9.538
    wx=.028
    # A fore/aft baffle shares its edge with two cross-webs. Transverse
    # halves end on the centre baffle faces, leaving six open flue cells.
    centers=[]
    for h0 in (low,top):
        centers.append([[wall(h0,[x,0],[0,sgn],sl) for x in (-wx,wx)] for sgn in (-1,1)])
    floor,cap=centers
    low_side=np.array([floor[0][0],floor[1][0],cap[1][0],cap[0][0]])
    high_side=np.array([floor[0][1],floor[1][1],cap[1][1],cap[0][1]])
    sheets.extend(Q.plate(s,low_side,high_side,GROUP,'242A31','Continuous internal longitudinal flue divider'))
    for u in (-.82,.90):
        w=.026
        for sign in (-1.,1.):
            a,b,c,d=([coord(sign*wx,h0,p,sl),wall(h0,[0,p],[sign,0],sl)]
                       for h0,p in ((low,u-w),(top,u-w),(low,u+w),(top,u+w)))
            outer=np.array([a[0],a[1],b[1],b[0]])
            inner=np.array([c[0],c[1],d[1],d[0]])
            add=Q.plate(s,outer,inner,GROUP,'242A31','Seated transverse flue baffle from shell to centre divider')
            sheets.extend(add)
            sheet_seats.extend([a[1].tolist(),b[1].tolist(),c[1].tolist(),d[1].tolist()])
    return {'bars':bars,'baffles':sheets,'bar_seats':bar_seats,'wall_vertices':sheet_seats,
            'funnel_wall_ids':ids[:4*count],'recess_floor':ids[4*count:],
            'cowl_axis_at_y6':cz,'source':'inner baffles from divider layout; Petro-style radial bracing'}

def funnels(s):
    _,p,_=R.read(PETRO)
    reference=[32292,32293,32312,32315,32316]
    assert all(p[i].get('id')=='0' for i in reference)
    rr=float(p[reference[0]].find('data').get('frontWidth'))*.5
    assert all(abs(float(p[i].find('data').get('frontWidth'))*.5-rr)<.001 for i in reference)
    result={name:stack(s,name,entry,rr) for name,entry in meta['funnels'].items()}
    return {'reference_parts':reference,'reference_hash':A.digest(PETRO),
            'diameter_m':2*rr,'fittings':result}
