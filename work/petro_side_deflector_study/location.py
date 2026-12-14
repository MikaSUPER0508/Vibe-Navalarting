from live_diff import *
from survey_side import clip
from probe import vec
from preview import render
from PIL import Image
from collections import Counter
_,_,by,g=read_parts(D/'user_v21_uploaded.na')
green={i for i,p in by.items() if p.find('color') is not None and p.find('color').get('hex')=='00FF00'}
red={16,*range(15688,15693)}
t=[];c=[];ids=[]
for i,p in by.items():
    if p.get('id') not in ('0','701'):continue
    v,f=ng.mesh(p)
    if not clip(v[None,:,:],[-6,14,2],[6,27,20])[0]:continue
    co=p.find('color').get('hex')
    rgb=[int(co[k:k+2],16) for k in (0,2,4)]
    t.extend(v[f]);c.extend([rgb]*len(f));ids.extend([i]*len(f))
for n,v,ctr,sc in [('top',(0.43,1,.36),[0,19,11.2],80),('aft',(.75,.53,-.72),[0,20,8.55],87),('lower',(.74,.35,.89),[0,16.8,13],98)]:
    im,_=render(np.array(t),np.array(c),np.array(ids),(1120,800),v,np.array(ctr),sc)
    im.save(D/f'input_{n}.png')
for i in sorted(green|red):
    p=by[i];v,f=ng.mesh(p)
    print(i,'center',vec(p).round(4).tolist(),'mount',v[:4].round(5).tolist())
print('small ordinary aft green geometry/supports')
for i,p in by.items():
    if p.get('id') not in ('0','701'):continue
    if abs(vec(p)[2]+18)>6 or abs(vec(p)[1]-17.55)>2 or abs(vec(p)[0])>6:continue
    v,f=ng.mesh(p)
    if clip(v[None,:,:],[-.3,17.1,-19.3],[1.5,18.6,-16.7])[0]:
        print(i,p.get('id'),p.find('color').get('hex'),v.min(0).round(4),v.max(0).round(4))

