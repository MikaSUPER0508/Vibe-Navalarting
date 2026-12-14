
from survey_v20 import *
from validate_v8 import exterior
np.set_printoptions(precision=4,suppress=True)
bow=np.concatenate([v[f] for i in groups['Bow Hull'] for v,f in [meshes[i]]])
ys=[-4.38,-4.18,-3.9,-3.51,-3.01,-2.36,-2.34,-1.8,-1.7325,-1.5,-.82,0,.2,1,2,3]
for z in [53.00002,55.46998,55.47002,56,58.4985,60,62,62.64,63,64,65,66,67]:
 q=np.c_[ys,[z]*len(ys)]
 print(z,'ORG',np.round(exterior(q,bow,1),3),'OBJ',np.round(exterior(q,A.T,1),3))
print('port IDs')
for i in groups['Bow Hull']:
 v,f=meshes[i]
 if v[:,2].min()>=55.46 and v[:,1].max()>5.18:
  print(i,round(v[:,0].mean(),2),v.min(0).round(3),v.max(0).round(3))
print('tip roof')
for i in [11244,11260,11375,11230,11498,12110,12111,11263,11267]:
 print(i,meshes[i][0])

