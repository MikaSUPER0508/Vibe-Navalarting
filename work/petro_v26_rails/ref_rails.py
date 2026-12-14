from survey import *
names=['HP_MidBack_6','HP_MidBack_2','HP_MidBack_3']
for region,l,u,levels in [('aft',[-4,24.45,-22],[4,25.6,-14.8],[24.50,24.67,25.32]),('bridge',[-5.4,10.86,.8],[5.4,19.25,11.2],[11.851,14.101,16.351,18.601])]:
 print('REG',region)
 for y in levels:
  print('Y',y)
  # Horizontal guardrails in the source, with exact bounds and XZ nodes.
  for g in names[:1]:
   m=clip(T,l,u)&(G==g)&np.all(abs(T[:,:,1]-y)<.044,axis=1)
   for t in connected(T[m]):
    v=np.unique(t.reshape(-1,3),axis=0);a,b=v.min(0),v.max(0)
    if max(b[[0,2]]-a[[0,2]])>.2:print(len(t),a.round(4).tolist(),b.round(4).tolist(),
                                           np.unique(v[:,[0,2]].round(4),axis=0).tolist() if len(t)<=24 else None)
print('NATIVE LEVELS')
_,_,b,_=read_parts(BASE)
for y in (10.8355,13.0855,15.3355,17.5855):
 ids=[]
 for i,p in b.items():
  c=vec(p)
  if p.get('id') not in ('701','0') or not 1.8<c[2]<9.8 or abs(c[1]-y)>.4 or col(p) not in ['503435','687C88']:continue
  v,f=ng.mesh(p);va,vu=v.min(0),v.max(0)
  if abs(vu[1]-y)<.012:ids.append((i,va[[0,2]].round(4).tolist(),vu[[0,2]].round(4).tolist()))
 print('N',y,ids)
