from survey_v28 import *
from funnels_v28 import round_rod
from validate_v8 import exterior
from foundation_v21 import simplify_line

COLOR='475461'
ROYAL='Deck Edges'

def seat_func(tri,sign,offset):
    tg=tri[:,:,[1,0,2]]
    def get(z):
        cross=A.section_lines(tri,2,float(z)).reshape(-1,3)
        assert len(cross),(z,sign)
        edge=float((cross[:,0]*sign).max())
        x=sign*(edge-offset)
        q=np.array([[x,z]])
        y=float(exterior(q,tg,1)[0])
        assert np.isfinite(y),(x,z,sign)
        return np.array([x,y,z])
    return get

def edge_curve(seat,a,b,spacing):
    # Include curvature breakpoints, then insert posts along the straight runs.
    count=int(np.ceil((b-a)/.115))+1
    raw=np.array([seat(z) for z in np.linspace(a,b,count)])
    v=simplify_line(raw,.018)
    posts=[]
    for p,q in zip(v,v[1:]):
        steps=int(np.ceil(np.linalg.norm(p-q)/spacing))
        posts.extend(seat(p[2]+(q[2]-p[2])*n/steps) for n in range(steps))
    posts.append(seat(v[-1,2]))
    return np.array(posts)

def run_rail(s,tri,span,offset,height,levels,spacing,group,sign):
    a,b=span
    seat=seat_func(tri,sign,offset)
    posts=edge_curve(seat,a,b,spacing)
    # Only merge horizontal rods across stanchions that are on the same
    # spatial line to within a joint's radius.
    route=simplify_line(posts,.009)
    post_ids=[]
    for p in posts:
        post_ids.append(round_rod(s,p-[0,.014,0],p+[0,height,0],.031,COLOR,
                                  'Railing stanchion foot fitted to the real deck',group))
    rails=[]
    for y in levels:
        for p,q in zip(route,route[1:]):
            rails.append(round_rod(s,p+[0,y,0],q+[0,y,0],.023,COLOR,
                                   'Continuous rail following real deck sheer',group))
    return {'side':sign,'foot':posts.tolist(),'route':route.tolist(),'post_ids':post_ids,
            'rails':rails,'levels':levels,'span':span,'support':group,'offset_m':offset}

def rails(s):
    working=V.cat(prior,groups['Deck'])
    # Native solid screens span stations 14.87–25.87. The two separate
    # foredeck openings serve the new OBJ mooring bitts.
    main=[(-66.50,14.68),(26.09,51.68),(53.30,57.17),(58.91,66.63)]
    upper=V.cat(prior,T.v26['aft']['floor'])
    runs=[]
    for sign in (-1,1):
        for span in main:
            runs.append(run_rail(s,working,span,.145,1.108,(.376,.742,1.087),2.24,ROYAL,sign))
        # The OBJ's aft cabin platform has a shorter two-rail run on both
        # sides behind the solid wind shield.
        runs.append(run_rail(s,upper,(-38.72,-28.85),.095,.76,(.386,.704),1.88,GROUP,sign))
    return runs
