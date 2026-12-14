from basis17 import *
from study import T,OB,split_components
obj='rsc043_petropavlovsk_1957_midback_220'
indices=np.flatnonzero(OB==obj)
lows=T.min(1);highs=T.max(1)
allparts=[indices[ii] for ii in split_components(T[indices],5)]
options=json.loads((D/'accessory_options.json').read_text('utf8'))
regions={}
for j in range(6):
 row=options[j];ix=row['first_face'];ii=next(a for a in allparts if ix in a)
 verts=np.unique(np.round(T[ii].reshape(-1,3),4),axis=0)
 lo=verts.min(0);hi=verts.max(0)
 cross=np.unique(verts[:,:2],axis=0)
 print('\nbase',j,'axis',lo,hi,'cross',cross.tolist())
 matched=[]
 for a in allparts:
    if a is ii or not 2<=len(a)<=140:continue
    p=T[a].reshape(-1,3)
    low=p.min(0);high=p.max(0);d=high-low
    if np.any(low>hi+[1.2,.3,.15]) or np.any(high<lo-[1.2,.3,.15]):continue
    if d[2]>.5 or d[2]<.007 or d[0]>1.9 or d[1]>1.2:continue
    matched.append(a)
    print('near',len(a),int(a.min()),np.round([low,high],3).tolist())
 regions[str(j)]=T[np.concatenate([ii,*matched])]
np.savez_compressed(D/'accessory_regions.npz',**regions)

