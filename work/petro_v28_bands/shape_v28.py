from survey_v28 import *
from math import degrees,atan2
from mast_survey import connected
from PIL import Image,ImageDraw
from preview import render
s=np.load(D/'parts.npz')
for k in ('1513','1514','1515','1518','1519','1520','1521','1522','1524','1530','1536'):
    v=s['v'+k];f=s['f'+k]
    top=np.unique(v[abs(v[:,1]-.02)<.000002][:,[0,2]].round(7),axis=0)
    r=np.linalg.norm(top,axis=1)
    print('STOCK',k,'magnitude',np.unique(r.round(4)).tolist())
    if k in ('1518','1519','1524','1530','1536'):
        q=top[r>r.max()-.01]
        print('ANGLES OUTER',[round(float(i),4) for i in np.unique(np.degrees(np.arctan2(q[:,1],q[:,0])).round(5))])
    if k=='1514':print('TOP EDGE',top)
for z,name in [(0,'fore'),(-22.5,'aft')]:
    print('OBJ',name)
    t=T[clip(T,[-2.65,13.9,z-3.75],[2.65,17.55,z+3.75])]
    cand=t[(t[:,:,1].min(1)>13.95)&(t[:,:,1].max(1)<17.5)]
    for y in BANDS:
        near=cand[np.any(abs(cand[:,:,1]-y)<.021,axis=1)]
        v=np.unique(near.reshape(-1,3),axis=0)
        v=v[abs(v[:,1]-y)<.026]
        ys,c=np.unique(v[:,1].round(4),return_counts=True)
        print('BAND',y,list(zip(ys.tolist(),c.tolist())))
        for y0 in ys:
            q=v[abs(v[:,1]-y0)<.00006]
            print(y0,q.min(0).round(6).tolist(),q.max(0).round(6).tolist())
cols=['1513','1514','1515','1517','1518','1519','1520','1521','1522','1523','1524','1525','1526','1527','1528','1529','1530','1531']
img=Image.new('RGB',(1180,500),(46,62,74))
for j,k in enumerate(cols):
    v=s['v'+k];f=s['f'+k]
    w=np.ptp(v,axis=0).max()
    t=v[f]
    p,_=render(t,np.tile([150,172,181],(len(t),1)),np.ones(len(t),int),(196,166),(.07,-1,.04),v.mean(0),min(143/w,185))
    x,y=(j%6)*196,(j//6)*166
    img.paste(p,(x,y));ImageDraw.Draw(img).text((x+12,y+9),k,fill='white')
img.save(D/'catalog.jpg',quality=89)
