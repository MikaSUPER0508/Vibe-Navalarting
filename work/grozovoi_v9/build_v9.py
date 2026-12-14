from pathlib import Path
import sys
import copy
import json

import numpy as np

D9=Path(__file__).resolve().parent
sys.path.insert(0,str(D9.parent/'grozovoi_v8'))
import refit as R
import build_v8 as V8
from validate_v8 import exterior, closest, plant, samples
from rim import distance

B=R.B
N=R.N
ET=R.ET
SRC=R.T
SAVED=R.SAVED
INPUT=D9/'Marked_V8.na'
CLEAN=R.MODEL
OUT=D9.parents[1]/'outputs'/'Grozovoi_V9'
MODEL=OUT/'Grozovoi_V9.na'
ARMOR=R.HULL
BOW_Z=56.7
CAP_Z=-64.24
AFT_Z=-52.
Y=2.6
TIP=68.3908

def verts(s,i):
    return R.actual(s.parts[i])[0]

def setup():
    R.INPUT=INPUT
    R.OUT=OUT
    R.MODEL=MODEL
    s=R.Ship()
    clean={int(p.get('instanceId')):p for p in ET.parse(CLEAN).findall('./ship/part')}
    reds=[i for i,p in s.parts.items() if p.find('color').get('hex')=='FF0000']
    assert len(reds)==85
    for i in reds:
        s.parts[i].find('color').set('hex',clean[i].find('color').get('hex'))
    V8.install_adapter(s)
    return s,reds

def pchip(xs,ys,qs):
    x=np.asarray(xs); y=np.asarray(ys); q=np.asarray(qs)
    h=np.diff(x); m=np.diff(y)/h
    d=np.r_[m[0],np.zeros(len(m)-1),m[-1]]
    for i in range(1,len(d)-1):
        if m[i-1]*m[i]>0:
            x1,x2=2*h[i]+h[i-1],h[i]+2*h[i-1]
            d[i]=(x1+x2)/(x1/m[i-1]+x2/m[i])
    j=np.clip(np.searchsorted(x,q,side='right')-1,0,len(m)-1)
    t=np.clip((q-x[j])/h[j],0,1)
    return (2*t**3-3*t**2+1)*y[j]+(t**3-2*t**2+t)*h[j]*d[j]+(-2*t**3+3*t**2)*y[j+1]+(t**3-t**2)*h[j]*d[j+1]

def bow_rim_at(z):
    sp,_=B.cut(SRC,z)
    p=sp.reshape(-1,3)
    p=p[(p[:,0]>=0)&(p[:,1]>2.4)]
    x=p[:,0].max()
    return np.array([x,p[abs(p[:,0]-x)<2e-5,1].max(),z])

def bw_start():
    orig=SAVED['side20']
    low=np.array([np.interp(Y,orig[:,1],orig[:,0]),Y,BOW_Z])
    return np.r_[[low],orig[orig[:,1]>Y]]

def median_bow(z,y):
    q=np.array([[y+dy,z+dz] for dz,dy in [(0,0),(0,.038),(0,-.038),(-.11,0),(.11,0),(-.22,.045),(.22,-.045)]])
    values=exterior(q,BOW_TRI,1.)
    if not np.isfinite(values[0]):
        return 0.001
    m=values[np.isfinite(values)]
    return .39*values[0]+.61*float(np.median(m))

def recess(z,y,t,top):
    # Fit the opening in the side projection. The tapered longitudinal
    # section tracks the source pocket and leaves the anchor shank passage.
    center=61.62-.24*(y-4.22)
    span=.68+.52*np.exp(-((y-4.07)/.52)**2)
    r=np.hypot((z-center)/span,(y-4.19)/1.12)
    t0=np.clip((r-.17)/.83,0,1)
    weight=1-t0*t0*(3-2*t0)
    return weight*np.interp(y,[3.03,3.55,4.18,4.76,5.31],[.43,.61,.84,1.00,1.03])

BOW_TRI=SRC[(SRC[:,:,2].max(1)>56.65)&(SRC[:,:,1].max(1)>2.5)&(SRC[:,:,0].max(1)>0)]

def bow(s,detail):
    group='Bow Hull'
    ids=[]
    for name in (group,'Anchor Recesses'):
        ids.extend(i for i in s.groups[name] if verts(s,i)[:,1].max()>2.6006)
    # Keep the two source deck chain apertures and their inner walls in the deck group.
    for i in ids:
        s.remove(i,'Regularize the exterior shell, anchor pocket bevel and sheer')
    old=np.array(detail['bow_rows'])
    line=old[:,-1,:]
    zx,xp=line[:,2],line[:,0]
    st=sorted(set(np.round(np.r_[56.7,57.38,58.10,58.67,59.23,59.73,60.02,60.32,60.60,60.87,
               61.13,61.39,61.65,61.91,62.19,62.44,62.73,63.05,63.54,64.14,64.78,65.39,
               66.01,66.52,66.89,67.24,67.57,67.85,68.06,68.25,68.34,TIP,zx[1:]],7)))
    rimz=np.array([56.7,57.6,58.45,59.3,60.15,60.95,61.82,62.66,63.5,64.35,65.12,
                   65.83,66.44,67.02,67.48,67.89,68.18,TIP])
    rim=np.array([bow_rim_at(z) for z in rimz])
    first=bw_start()
    rim[0]=first[-1]
    levels=np.r_[0,.17,.28,(first[1,1]-Y)/(first[-1,1]-Y),.41,.52,.64,.74,.83,.91,1.]
    levels=np.unique(np.round(levels,7))
    tstart=(first[:,1]-Y)/(first[-1,1]-Y)
    sx=pchip(rimz,rim[:,0],st)
    sy=pchip(rimz,rim[:,1],st)
    sy[-1]=6.0840
    # the knuckle in the source sweeps forward as it rises off the lower prow.
    # Use its near-linear rake below the original tip and hold a narrow closed edge.
    qrows=[]
    before,after=59.26,63.39
    frame_a=np.array([median_bow(before,Y+t*(bow_rim_at(before)[1]-Y)) for t in levels])
    frame_b=np.array([median_bow(after,Y+t*(bow_rim_at(after)[1]-Y)) for t in levels])
    for i,(z,rx,ry) in enumerate(zip(st,sx,sy)):
        bottom=Y+max(0.,z-zx[-1])/.5533
        bx=np.interp(z,zx,xp) if z<=zx[-1] else .00031
        if z>=TIP-1e-5:
            rx=max(rx,.002)
            bx=.0003
        row=[]
        for j,t in enumerate(levels):
            y=bottom+(ry-bottom)*t
            x=median_bow(z,y)
            if i==0:
                x=np.interp(t,tstart,first[:,0])
            else:
                if before<z<after and .02<t<.96:
                    fair=np.interp(z,[before,after],[frame_a[j],frame_b[j]])
                    # Keep the fair flare across the mouth instead of carrying
                    # over individual bevel triangles from the source.
                    fitted=fair-recess(z,y,t,ry)
                    x=.74*fitted+.26*np.clip(x,fitted-.28,fitted+.28)
                mix=np.clip((t-.88)/.12,0,1)
                x=(1-mix)*x+mix*rx
            if t==0:x=bx
            if t==1:x=rx
            if i>0:
                x=np.clip(x,.0003,max(rx,.0004))
            if z>=TIP-1e-5:x=min(x,.0025)
            row.append([x,y,z])
        qrows.append(row)
    qrows=np.array(qrows)
    init=qrows.copy()
    # Filter changes in the source triangulation without rounding away the pocket.
    for i in range(1,len(st)-1):
        for j in range(1,len(levels)-1):
            z=st[i]
            yy=qrows[i,j,1]
            zlin=np.interp(z,st[i-1:i+2:2],init[i-1:i+2:2,j,0])
            ylin=np.interp(yy,qrows[i,j-1:j+2:2,1],init[i,j-1:j+2:2,0])
            in_pocket=59.7<z<63.05 and 2.8<yy<5.12
            tz,ty=(.17,.19) if in_pocket else (.52,.34)
            xx=qrows[i,j,0]+tz*np.clip(zlin-init[i,j,0],-.39,.39)+ty*np.clip(ylin-init[i,j,0],-.34,.34)
            qrows[i,j,0]=np.clip(xx,.0003,max(qrows[i,-1,0],.0004))
    # Make the band shared with the V8 lower hull exact even where an added station
    # falls between its older, longer extrusion segments.
    qrows[-1,:,0]=np.linspace(.0003,.002,len(levels))
    for i,(a,b) in enumerate(zip(qrows,qrows[1:])):
        for j in range(len(levels)-1):
            p=np.array([a[j],b[j],b[j+1],a[j+1]])
            n='Anchor Recesses' if 59.40<p[:,2].mean()<63.45 and 2.85<p[:,1].mean()<5.4 else group
            # Away from the chain passages the opposite sides are one solid
            # band. A shallow shell preserves the open deck above the anchor.
            if j < len(levels)-3 and p[:,1].max()<5.15 and p[:,0].min()>.0004:
                def end(row):
                    upper,lower=row[j+1],row[j]
                    return np.array([upper,upper*[-1,1,1],lower,lower*[-1,1,1]])
                try:
                    s.solid(np.r_[end(b),end(a)],n,'Fair solid bow band',ARMOR)
                    continue
                except ValueError:
                    pass
            for sign in (-1,1):
                o=p*[sign,1,1]
                inn=o.copy()
                inn[:,0]-=sign*np.minimum(.058,np.abs(o[:,0])*.70)
                if j==len(levels)-2:
                    inn[2:,0]=o[2:,0]-sign*np.minimum(.142,np.abs(o[2:,0])*.68)
                    inn[2:,1]+=.007
                try:
                    v=np.array([o[2],inn[2],o[1],inn[1],o[3],inn[3],o[0],inn[0]])
                    s.solid(v,n,'Symmetric bow shell and recessed liner',ARMOR)
                except ValueError:
                    for ix in ([0,1,3],[3,1,2]):
                        w=o[ix]
                        s.patch(w,inn[ix],n,ARMOR)
    end=qrows[-1]
    for a,b in zip(end,end[1:]):
        q=np.array([a*[-1,1,1],a,b,b*[-1,1,1]])
        s.patch(q,q-[0,0,.018],group,ARMOR)
    s.details['bow_upper_rows']=qrows.tolist()
    s.details['bow_shared_input']=first.tolist()

def cap_profile(z,rim_x,rim_y):
    seg,_=B.cut(SRC,z)
    pos=np.asarray(seg)
    frac=np.unique(np.r_[0.,.20,.39,.56,.72,.85,.94,1.,
        np.array([.13,.27,.48,.70])/rim_x if -66.5<z<-65.1 else []])
    trim=[]
    for f in frac:
        x=rim_x*f
        y=B.cross_values(pos,0,x,1)
        if not len(y): y=B.cross_values(pos,0,x+.004,1)
        trim.append(np.min(y) if len(y) else np.nan)
    yy=np.array(trim)
    valid=np.flatnonzero(np.isfinite(yy))
    yy=np.interp(np.arange(len(yy)),valid,yy[valid])
    for j in (0,1):
        if yy[j]>yy[2]+.28:
            yy[j]=yy[2]-(2-j)*(.064 if z<-65.2 else .13)
    yy=np.maximum.accumulate(yy)
    yy[-1]=rim_y
    return np.c_[frac*rim_x,np.minimum(yy,rim_y),np.full(len(frac),z)]

def cap(s,detail):
    name='Stern Hull'
    ids=[i for i in s.groups[name] if verts(s,i)[:,2].min()<-64.27 and verts(s,i)[:,2].max()<CAP_Z+.015]
    assert len(ids)>130
    for i in ids:s.remove(i,'Replace triangulated transom and return with shared curvature frames')
    prev=np.array(detail['stern_rows'][-1])
    raw_z=np.array([-67.327,-67.30,-67.24,-67.12,-67.,-66.8,-66.55,-66.35,-66.18,-65.83,-65.40,-64.95,CAP_Z])
    rim=[]
    for z in raw_z:
        seg,_=B.cut(SRC,z)
        q=seg.reshape(-1,3);p=q[np.argmax(q[:,0])]
        rim.append(p[:2])
    rim=np.array(rim)
    rim[-1]=prev[-1,:2]
    zrow=np.array([CAP_Z,-64.59,-64.93,-65.27,-65.61,-65.94,-66.23,-66.44,-66.65,
                   -66.86,-67.06,-67.21,-67.30,-67.327])
    x,y=[pchip(raw_z,rim[:,j],zrow) for j in range(2)]
    rows=[np.r_[[[-prev[0,0],prev[0,1],CAP_Z]],prev]]
    regular=[cap_profile(z,w,h) for z,w,h in zip(zrow[1:],x[1:],y[1:])]
    # Longitudinal monotone rocker, with a fair transverse return. Keep the
    # deck edge and original counter profile as constraints.
    keel_z=np.array([-67.327,-67.15,-66.87,-66.52,-66.15,-65.82,-65.43,-65.12,-64.8,-64.5,CAP_Z])
    keel_y=np.array([3.62,2.985,2.49,2.01,1.47,1.0,.44,-.06,-.54,-.94,prev[0,1]])
    for i,row in enumerate(regular):
        z= row[0,2]
        floor=float(pchip(keel_z,keel_y,z))
        frac=row[:,0]/row[-1,0]
        raw=row[:,1].copy()
        curve=floor+(row[-1,1]-floor)*(.21*frac+.79*frac**2.05)
        row[:,1]=.62*curve+.38*np.maximum(raw,floor)
        row[0,1]=floor
        row[-1,1]=y[i+1]
        # The small recess in the source counter sits across the centerline.
        # Keep its mouth and fade to the surrounding shell over a rounded bevel.
        rho=np.hypot(row[:,0]/.52,(z+65.86)/.61)
        t=np.clip((rho-.15)/.85,0,1)
        row[:,1]+=.64*(1-t*t*(3-2*t))
    # Sharing the midline edge avoids a groove at the aft rise.
    start=np.r_[[[.0,prev[0,1],CAP_Z]],prev]
    rows=[start]+list(regular)
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        for p in B.pair_outline(a,b) if len(a)!=len(b) else (
                np.array([a[k],b[k],b[k+1],a[k+1]]) for k in range(len(a)-1)):
            if np.ptp(p[:,1])<1e-5 and np.ptp(p[:,0])<1e-5: continue
            for sign in (-1,1):
                q=p*[sign,1,1]
                d=np.array([0,.080,0])
                try:
                    s.patch(q,q+d,name,ARMOR)
                except ValueError:
                    if len(q)!=4:raise
                    for ix in ([0,1,3],[3,1,2]):
                        t=q[ix]
                        if np.linalg.norm(B.normal(t))<2.e-8:continue
                        s.patch(t,t+d,name,ARMOR)
        for sign in (-1,1):
            p,q=a[-1],b[-1]
            rim=np.array([p,q,q+[-.100,.005,0],p+[-.100,.005,0]])*[sign,1,1]
            s.patch(rim,rim-[0,.075,0],name,R.DECK)
    # A real transom face closes the thin shell at the final deck edge.
    a=rows[-1]
    for sign in (-1,1):
        for p,q in zip(a,a[1:]):
            r=np.array([p,q,q+[0,.038,0],p+[0,.038,0]])*[sign,1,1]
            if np.linalg.norm(B.normal(r[:3]))>1.e-8:
                s.patch(r,r+[0,0,.032],name,ARMOR)
    s.details['stern_cap_rows']=[r.tolist() for r in rows]

def stern_run(s,detail):
    group='Stern Hull'
    rows=[np.array(r) for r in detail['stern_rows']]
    ids=[]
    for name in (group,'Shafts and Rudder'):
        for i in s.groups[name]:
            v=verts(s,i)
            if i>=3603 and v[:,2].min()>=CAP_Z-.001 and v[:,2].max()<=AFT_Z+.001:
                if name==group or abs(v[:,0]).max()<.6:
                    ids.append(i)
    for i in ids:s.remove(i,'Replace the marked aft bands and adjacent stern run')
    q=[r.copy() for r in rows]
    for i in range(1,len(rows)-2):
        z=rows[i][0,2]
        for j in range(1,len(q[i])-2):
            base=rows[i][j,:2]
            target=np.array([np.interp(z,[rows[i+1][0,2],rows[i-1][0,2]],[rows[i+1][j,k],rows[i-1][j,k]]) for k in (0,1)])
            q[i][j,:2]=base+.38*np.clip(target-base,-.105,.105)
    for a,b in zip(q,q[1:]):
        part=a[0,2]<=-58.5 and b[0,2]>=-62.8
        B.sym_side(s,a,b,group,solid=True,steering_plane=part)
        B.bottom_bridge(s,a,b,'Shafts and Rudder' if part else group)
    s.details['stern_run_rows']=[r.tolist() for r in q]

def seat_struts(s):
    for i in list(s.groups['Shafts and Rudder']):
        if s.parts[i].get('id')!='701':
            continue
        v=verts(s,i)
        if abs(v[:,0]).max()<3. or v[:,2].max()>-59.3:
            continue
        root=v[:,1] > -1.2
        v[root,1]+=.43
        s.solid(v,'Shafts and Rudder','Extend shaft bracket roots into the re-lofted hull',instance=i)

def screens(s):
    group='Upper Screens'
    ids=[]
    for i in s.groups[group]:
        v=verts(s,i)
        if np.max(abs(v[:,0]))>6.55 and v[:,2].max()>14.8 and v[:,2].min()<24.54 and (v[:,1].max()<5. or v[:,2].min()>22.23):
            ids.append(i)
    for i in ids:s.remove(i,'Rebuild both screen-to-hull roots with continuous outer contours')
    # Replace both sides of the three marked hull belts. The 23 m frame has
    # a duplicated lower panel; its outer edge shares the panel above.
    full_rows=[]
    for i in (110,120,130):
        v=verts(s,i)
        full_rows.append(v)
        s.remove(i,'Replace the three marked upper hull belts at the screen root')
    screen=np.array([[6.699,3.4785,14.8665],[6.6975,3.4785,19.5015],
                     [6.6375,3.5565,22.2328],[6.651,3.5565,24.528]])
    tops=np.array([4.5465,4.824,4.8615,3.92])
    lower=np.array([SAVED[f'side{i}'][-1] for i in range(8,12)])
    knots=sorted(set(screen[:,2].tolist()+[13,18,23,27]))
    anchors=np.array([13.,18.,23.,27.])
    lower2=np.array([[abs(full_rows[0][6,0]),full_rows[0][6,1]],
                     [abs(full_rows[0][2,0]),full_rows[0][2,1]],
                     [abs(full_rows[1][2,0]),full_rows[1][2,1]],
                     [abs(full_rows[2][2,0]),full_rows[2][2,1]]])
    for z0,z1 in zip(knots,knots[1:]):
        def belt(z):
            btm=[np.interp(z,anchors,lower2[:,i]) for i in range(2)]
            top=[np.interp(z,anchors,lower[:,i]) for i in range(2)]
            return np.array([[top[0],top[1],z],[-top[0],top[1],z],
                             [btm[0],btm[1],z],[-btm[0],btm[1],z]])
        s.solid(np.r_[belt(z1),belt(z0)],'Hull Midbody','Continuous upper belt joins below the screen')
    for z0,z1 in zip(knots,knots[1:]):
        if z0<screen[0,2] or z1>screen[-1,2]:continue
        for sign in (-1,1):
            def edge(z):
                l=np.array([np.interp(z,anchors,lower[:,i]) for i in [0,1]]+[z])
                b=np.array([np.interp(z,screen[:,2],screen[:,i]) for i in [0,1]]+[z])
                u=b.copy();u[1]=np.interp(z,screen[:,2],tops)
                return np.array([l,b,u])*[sign,1,1]
            a,b=edge(z0),edge(z1)
            for k in (0,1):
                q=np.array([a[k],b[k],b[k+1],a[k+1]])
                s.patch(q,q-[sign*.046,0,0],group,ARMOR)
    # The light forward shoulder and sloping face remain separate. Refit the
    # exact matching port and starboard transition blocks on their source wall.
    for i in (1041,1042,1043,1044,1049,1050):
        if i in ids:
            # Reinsert the steep upper shoulders, which are above the lower solid wall.
            original=next(p for p in ET.parse(INPUT).findall('./ship/part') if int(p.get('instanceId'))==i)
            s.place(copy.deepcopy(original),group,'Connect the retained tall screen shoulder')
    s.details['screen_station_z']=knots

def run():
    s,reds=setup()
    previous=json.loads((D9.parent/'grozovoi_v8'/'build_v8.json').read_text('utf-8'))['details']
    bow(s,previous)
    stern_run(s,previous)
    cap(s,previous)
    screens(s)
    seat_struts(s)
    print('marked touched',len(set(reds)&(set(s.removed)|set(s.changed))),'/',len(reds),flush=True)
    assert not (set(reds)-set(s.removed)-set(s.changed))
    data=dict(input=R.digest(INPUT),input_count=s.start,parts=len(s.parts),marked=reds,removed=s.removed,
              changed=s.changed,added=s.added,details=s.details,groups={g:len(i) for g,i in s.groups.items()})
    s.finish()
    root=ET.parse(MODEL)
    root.find('ship').set('description','Grozovoi V9 | Rebuilt V8 marked zones, faired stem and transom, and smooth anchor pockets')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    data['sha256']=R.digest(MODEL)
    (D9/'build_v9.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    print(MODEL,len(s.parts),data['groups'],flush=True)

if __name__=='__main__':
    run()

