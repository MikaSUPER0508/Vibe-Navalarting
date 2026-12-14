
from survey_v20 import *
from validate_v8 import exterior
np.set_printoptions(precision=5,suppress=True)
def gtris(g):
 return np.concatenate([v[f] for i in groups[g] for v,f in [meshes[i]]])
ds=gtris('Deck'); bs=gtris('Bow Hull')
dr=ds[(ds[:,:,2].min(1)>=52.99)&(ds[:,:,1].max(1)>5)]
for z in [53.001,55.4699,55.4701,56,58.4984,58.4986,60.9524,62.9,63.1801,65,66.2206,67.2151,68.3026,68.389]:
 d=A.section_lines(dr,2,z);b=A.section_lines(bs,2,z)
 d=np.unique(d.reshape(-1,3).round(5),axis=0);b=np.unique(b.reshape(-1,3).round(5),axis=0)
 d=d[(d[:,0]>=0)&(d[:,1]>5)];b=b[(b[:,0]>=0)&(b[:,1]>4.9)]
 d=d[np.argsort(d[:,0])];b=b[np.argsort(b[:,0])]
 print(z,'deck',d[-6:,:2].tolist(),'bow',b[-7:,:2].tolist())
for g in ['Deck','Bow Hull','Anchor Recesses']:
 print(g)
 for i in groups[g]:
  v,f=meshes[i]
  if v[:,2].max()<=55.46 or v[:,1].max()<5.06 or v[:,0].mean()<-.00001:continue
  nn=A.B.normal(v[f]);ny=(nn/np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-9))[:,1]
  print(i,v.min(0).round(3),v.max(0).round(3),str(parts[i].find('color').get('hex')), 'up',round(float(ny.max()),2))

