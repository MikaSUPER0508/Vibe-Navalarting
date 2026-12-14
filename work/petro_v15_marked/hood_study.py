from base import *
from study import T,OB,MAT,split_components
for z in [0,-22.5]:
 mask=(abs(T[:,:,0]).max(1)<1.96)&(abs(T[:,:,2]-z).max(1)<3.7)&(T[:,:,1].min(1)>18.7)&(T[:,:,1].max(1)<22.7)&np.char.startswith(MAT,'4902')
 ix=np.flatnonzero(mask)
 for k in split_components(T[ix]):
    t=T[ix[k]];v=np.unique(t.reshape(-1,3),axis=0)
    if v[:,0].min()<-.03 or len(k)!=16:continue
    print(z,len(v),np.round(v.min(0),2),np.round(v.max(0),2),np.round(v,3).tolist() if v[:,1].min()>20.8 and z==0 else '')
 print('colors',Counter(color(by[int(i)]) for i,s in tags.items() if s.startswith('funnel_') and 'hood' in s and int(i) in by))

