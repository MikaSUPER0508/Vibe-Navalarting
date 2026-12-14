
from survey_v20 import *
from validate_v8 import exterior
np.set_printoptions(precision=5,suppress=True)
for j in ['Bow Hull','Hull Midbody','Stern Hull']:
 print(j)
 for i in groups[j]:
  v,f=meshes[i]
  if j=='Bow Hull' and v[:,2].max()>=55.4699 and v[:,1].min()<-.8 and v[:,0].mean()>=-1e-6:
   th,bi,_,_=R.thickness_axis(v)
   print(i,v.min(0).round(4),v.max(0).round(4),round(th,4),bi)
  if j=='Stern Hull' and v[:,2].min()<=-64.9 and v[:,2].max()>=-66.36 and v[:,1].max()>3.51 and v[:,0].max()>5:
   print(i,v.min(0).round(4),v.max(0).round(4))
print('detail')
for i in [11134,11137,11139,11141,11143,11145,11148,11150,11151,11154,11156,11158,11160,11162,11297,11510,11433,11434,11435,11194,11264,11331,11352,11367,11476,11477,11478,11508]:
 print(i,meshes[i][0])

