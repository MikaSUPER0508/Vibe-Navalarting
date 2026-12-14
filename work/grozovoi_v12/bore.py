
from build_v12 import *
_,ps,g=read(MODEL)
report=json.loads((D/'first.json').read_text('utf8'))['details']['cylinders']
vals=[('hawse_1',make_frame([1.486,4.199,61.392],[-.169,-.505,.847]),.032,.296),('hawse_-1',make_frame([-1.486,4.199,61.392],[.169,-.505,.847]),.032,.296),('deck_1',make_frame([1.975,5.486,59.553],[-.05,1,-.071]),.009,.364),('stern',make_frame([0,1.787,-65.688],[0,-.434,-.901]),.028,.346)]
for name,frame,cap,ra in vals:
    r=ra*.84
    x=np.linspace(-r,r,14)
    pts=np.array([p for p in np.array(np.meshgrid(x,x)).reshape(2,-1).T if np.linalg.norm(p)<r])
    print(name,len(pts))
    for group,ids in g.items():
        if group not in ('Deck','Bow Hull','Anchor Recesses','Stern Hull'):continue
        tri=[]
        for i in ids:
            if i==report[name]['pipe']:continue
            v,f=R.actual(ps[i])
            q=local(v,frame)
            if np.all(q.min(0)<[r,r,cap+.1]) and np.all(q.max(0)>[-r,-r,cap-.5]):
                tt=exterior(pts,q[f][:,:,[2,0,1]],1.)
                z=tt[np.isfinite(tt)]
                if len(z) and z.max()>cap-.50:tri.append((i,len(z),round(float(z.min()),3),round(float(z.max()),3)))
        print(group,sorted(tri,key=lambda a:-a[3])[:15])

