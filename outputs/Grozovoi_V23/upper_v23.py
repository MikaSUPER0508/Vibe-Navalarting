
from survey_v23 import *
from upper import ring,horizontal_section,matched_stations,chord
from validate_v8 import exterior
from verify_v19 import mesh as cat

SOURCE=__import__('build_v1')
HULL,DECK=S.HULL,S.DECK
DARK='333A40'
GROUP='Upper Screens'
def source(key):
    return SOURCE.V[SOURCE.C[key]]
def section(key,y,limit=12):
    return ring(horizontal_section(source(key),y),tol=.045,max_nodes=limit)

def floor_at(t,x,z):
    y=exterior(np.array([[x,z]]),t,1.)[0]
    if not np.isfinite(y):
        raise ValueError(('No weather-deck seat',x,z))
    return float(y-.022)

def loft(s,low,high,low_y,high_y,color,reason):
    zz=matched_stations(low,high)
    def rows(poly,zs,y):
        out=[]
        for z in zs:
            l,r=chord(poly,z)
            out.append(np.array([[r,y(r,z),z],[l,y(l,z),z]]))
        return np.array(out)
    a,b=rows(low,zz[0],low_y),rows(high,zz[1],high_y)
    ids=[]
    for k in range(len(a)-1):
        ids.append(s.solid(np.r_[b[k+1],a[k+1],b[k],a[k]],GROUP,reason,color))
    return ids

def flat(y):
    return lambda x,z:y

def superstructures(s):
    info={}
    deck=cat(s.parts,s.groups['Deck'])[:,:,[1,0,2]]
    aft_bottom=section('midback1',3.71,10)
    aft_wall=section('midback1',5.71,10)
    aft_perimeter=section('midback1',5.89,12)
    raised=section('midback1',6.72,12)
    raised=ring(np.vstack([raised,raised*np.array([-1.,1.])]),tol=.002,max_nodes=20)
    # The source platform and screen share a rounded forward footprint.
    # Retain the rear deck outline and carry the continuous ledge under the screen.
    elbow=float(raised[np.argmax(raised[:,0]),1])
    rim=raised[raised[:,1]>=elbow-1e-7].copy()
    rim[:,0]*=1.009
    rim[:,1]+=.033*(rim[:,1]-elbow)/(rim[:,1].max()-elbow)
    aft_perimeter=ring(np.vstack([aft_perimeter,rim]),tol=.002,max_nodes=20)
    info['aft_deckhouse']=loft(s,aft_bottom,aft_wall,lambda x,z:floor_at(deck,x,z),flat(5.732),
         HULL,'Aft deckhouse seated on the installed main deck')
    info['aft_deckhouse']+=loft(s,aft_wall,aft_perimeter,flat(5.732),flat(5.819),HULL,
                              'Continuous shoulder below the aft platform')
    info['aft_deckhouse']+=loft(s,aft_perimeter,aft_perimeter,flat(5.819),flat(5.953),
                              DECK,'Aft main platform deck')
    info['aft_upper_shell']=walls(s,raised,5.951,7.033,.085,HULL,
                         'Open upper shield around the aft platform')
    p=section('midback103',6.04)
    r=section('midback103',8.22)
    info['aft_cabin']=loft(s,p,r,flat(5.952),flat(8.235),HULL,'Raised aft cabin with source footprint')
    # The current forebridge from the weather deck through the bridge faces
    # stays installed. The OBJ adds its upper trunk and a lookout platform.
    low=section('midfront118',10.506,12)
    mid=section('midfront118',12.71,12)
    high=section('midfront118',15.731,12)
    info['fore_tower']=loft(s,low,mid,flat(10.485),flat(12.72),HULL,
                           'Upper bridge trunk seated on the existing forebridge')
    info['fore_tower']+=loft(s,mid,high,flat(12.72),flat(15.64),HULL,'Upper bridge tower')
    upper=section('midfront2',15.75,12)
    lower=section('midfront2',14.90,12)
    # The source underside flares outward over the trunk.
    info['lookout']=loft(s,lower,upper,flat(14.87),flat(15.64),HULL,'Flared underside of the lookout platform')
    info['lookout']+=loft(s,upper,upper,flat(15.64),flat(15.790),DECK,'Lookout platform deck')
    info['funnels']={key:funnel(s,key,seat) for key,seat in [('midfront3',5.981),('midback3',5.948)]}
    return info

def inset(poly,amount):
    c=poly.mean(0)
    d=poly-c
    return poly-amount*d/np.linalg.norm(d,axis=1)[:,None]

def walls(s,poly,y0,y1,depth,color,name):
    inner=inset(poly,depth)
    def sl(q,y):
        return np.c_[q[:,0], np.full(len(q),y),q[:,1]]
    return tube_band(s,sl(poly,y0),sl(poly,y1),sl(inner,y0),sl(inner,y1),color,name)

def tube_band(s,bot,top,ib,it,color,name):
    ids=[]
    for k in range(len(bot)):
        j=(k+1)%len(bot)
        outer=np.array([bot[k],bot[j],top[j],top[k]])
        inner=np.array([ib[k],ib[j],it[j],it[k]])
        ids.extend(Q.plate(s,outer,inner,GROUP,color,name))
    return ids

def funnel(s,key,seat):
    src=source(key)
    tr=src.copy()
    rake=.302
    tr[:,:,2]+=rake*(tr[:,:,1]-6.)
    q=ring(horizontal_section(tr,6.28),tol=.026,max_nodes=16)
    cz=(q[:,1].min()+q[:,1].max())*.5
    q[:,1]-=cz
    wide=q*np.array([1.7745/1.497,1.08])
    throat=q*np.array([1.27/1.497,.862])
    def ring_at(poly,level,tilt):
        u=poly[:,1]
        y=level+tilt*u
        z=cz+u-rake*(y-6.)
        return np.c_[poly[:,0],y,z]
    slope=.27455
    levels=[
        (q,seat,0.,.17),
        (q,10.022,slope,.15),
        (wide,10.333,slope,.39),
        (throat,10.596,.287,.082),
        (throat,11.082,.4005,.048),
    ]
    raw=[(ring_at(poly,y,sl),ring_at(inset(poly,t),y,sl)) for poly,y,sl,t in levels]
    ids=[]
    for k,((a,ia),(b,ib)) in enumerate(zip(raw,raw[1:])):
        col=HULL if k==0 else DARK
        ids.extend(tube_band(s,a,b,ia,ib,col,
            'Raked funnel trunk' if k==0 else 'Open cap and flared collar on the raked funnel'))
    # Use a recessed dark floor to give the hood a readable, open mouth.
    poly=inset(q,.20)
    def deck_ring(y):
        return ring_at(poly,y,slope)
    a,b=deck_ring(9.49),deck_ring(9.552)
    def world(x,u,lev):
        y=lev+slope*u
        return np.array([x,y,cz+u-rake*(y-6.)])
    for u0,u1 in zip(sorted(np.unique(poly[:,1].round(6)))[:-1],sorted(np.unique(poly[:,1].round(6)))[1:]):
        if u1-u0<.006:
            continue
        u0=max(u0,poly[:,1].min());u1=min(u1,poly[:,1].max())
        l0,r0=chord(poly,u0);l1,r1=chord(poly,u1)
        rows=[]
        for u,l,r in ((u1,l1,r1),(u0,l0,r0)):
            rows.extend([world(r,u,9.552),world(l,u,9.552),world(r,u,9.49),world(l,u,9.49)])
        ids.append(s.solid(np.array(rows),GROUP,'Dark recessed funnel floor',DARK))
    return {'ids':ids,'skewed_axis_z_at_y6':float(cz),'seat':seat,'stations':len(q),
            'mouth':raw[-1][1].tolist(),'outer_rim':raw[-1][0].tolist()}


