from mast_survey import *
for g in ['HP_MidBack_6','HP_MidBack_7','HP_MidBack_2']:
 for t in connected(T[(G==g)&clip(T,[-8,8,-24],[8,42,11])]):
  a,b=t.min((0,1)),t.max((0,1))
  if a[2]<-10 and b[2]>1 and b[1]>24 and b[1]-a[1]<14 and max(abs(a[0]),abs(b[0]))<8:
   v=np.unique(t.reshape(-1,3),axis=0)
   k=np.argsort(v[:,2]); print(g,len(t),a.round(3),b.round(3),v[k[:3]].mean(0).round(3),v[k[-3:]].mean(0).round(3))
