from base import *
from study import T,MAT,split_components
ix=np.flatnonzero((abs(T[:,:,0]).max(1)<.3)&(abs(T[:,:,2]+.87).max(1)<.4)&(T[:,:,1].min(1)>21)&np.char.startswith(MAT,'4902'))
for k in split_components(T[ix])[:1]:
 v=np.unique(T[ix[k]].reshape(-1,3),axis=0);print(v.round(4))

