from basis17 import *
from study import T,OB,split_components
obj=np.unique(OB[np.flatnonzero((T[:,:,0].min(1)>-2.5)&(T[:,:,0].max(1)<2.5)&(T[:,:,2].min(1)>43)&(T[:,:,2].max(1)<44)&(T[:,:,1].min(1)>4)&(T[:,:,1].max(1)<4.5))])
print(obj)
r=json.loads((D/'pair_options.json').read_text('utf8'))[0]
ids=np.flatnonzero(OB==r['name'])
allparts=[ids[i] for i in split_components(T[ids],5)]
sel=[]
for ii in allparts:
    t=T[ii];lo=t.min((0,1));hi=t.max((0,1));d=hi-lo
    if not ((lo>=np.array([-2.16,4.03,43.19])).all() and (hi<=np.array([2.16,4.46,44])).all()):continue
    print('object',int(ii.min()),len(ii),'bounds',np.round([lo,hi],4),'vertices' if d[0]>3 else '',np.unique(t[:,:,1:3].reshape(-1,2).round(5),axis=0).tolist() if d[0]>3 else '')
    print('verts',np.unique(t.reshape(-1,3).round(4),axis=0).tolist() if d[0]<.3 else '')
    sel.append(dict(ids=ii.tolist(),lo=lo,hi=hi))
report_json('accessory_exact.json',sel)

