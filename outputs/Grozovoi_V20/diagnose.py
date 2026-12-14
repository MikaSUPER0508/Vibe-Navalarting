
from survey_v20 import *
import json
np.set_printoptions(precision=4,suppress=True)
for g in groups: print(g,len(groups[g]))
print('extra',[(i,p.get('id'),membership.get(i)) for i,p in parts.items() if i not in old])
for g in ['Bow Hull','Stern Hull','Hull Midbody']:
 near=[(i,v) for i in groups[g] for v,f in [meshes[i]] if v[:,1].min()<.3 and v[:,1].max()>.13]
 thick=[(i,v) for i,v in near if (v[:,0].min()<-.03 and v[:,0].max()>.03)]
 print('water',g,len(near),len(thick),[i for i,v in near if not any(i==j for j,b in thick)][:50])
 groups4=Counter()
 for i,v in thick:
  n=sum(np.count_nonzero((v[a,1]-.2)*(v[b,1]-.2)<0) for bit in(1,2,4) for a,b in [R.band(v,bit)])
  groups4[n]+=1
 print(groups4)
for g in ['Bow Hull','Deck','Anchor Recesses']:
 with (D/(g+'_bounds.txt')).open('w') as f0:
  for i in groups[g]:
   v,f=meshes[i]
   if v[:,2].max()<52.98 or v[:,1].max()<3 or v[:,0].mean()<-.0001:continue
   print(i,parts[i].find('color').get('hex'),v.min(0).round(4),v.max(0).round(4),v.tolist(),file=f0)
print('white',[(i,membership.get(i),np.round(meshes[i][0].min(0),3),np.round(meshes[i][0].max(0),3)) for i in parts if parts[i].find('color').get('hex')=='E2E2E2'])
for i in [11820,11824,11709,11710,11542,11543,11570,12113,12119,12126,8706,11154,11508,8368,11136]:
 v,f=meshes[i];print(i,membership[i],v)

