from upper_source import *
from live_diff import s
from probe import vec
from survey_side import clip
from hashlib import sha256
_,_,by,g=read_parts(D/'user_v21_uploaded.na')
deck=[]
for i,p in by.items():
    if p.get('id') not in ('701','0'):continue
    c=vec(p)
    if abs(c[0])>16 or abs(c[2]-12)>46 or not 14<c[1]<31:continue
    v,f=ng.mesh(p)
    mn,mx=v.min(0),v.max(0)
    if clip(v[None,:,:],[-4,21.87,4.0],[4.,22.25,15.5])[0] and (np.ptp(v[:,1])<=.38 or .18<c[1]-22.1<10 and mx[1]>24):
        deck.append((i,c.tolist(),mn.round(5).tolist(),mx.round(5).tolist(),p.find('color').get('hex')))
for row in deck:print(row)
for n in [17771,17772,17777,17778,17783,17784,17789,17790,17795,17796]:
    print(n,ng.mesh(by[n])[0].round(5).tolist())
# Coordinates of one adjacent higher OBJ fold (outside edge response in the section).
for z in [7.77,8.01,8.16]:
    g=section(A,2,z).reshape(-1,2,3)
    f=(g[:,:,0].min(1)>=1.62)&(g[:,:,0].max(1)<3.01)&(g[:,:,1].min(1)>22.9)&(g[:,:,1].max(1)<23.51)
    from profile import glom
    print('FOLD',z,glom(g[f][:,:,[0,1]]))

