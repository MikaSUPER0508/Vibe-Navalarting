from mast_survey import *
from inspect_deck import target_decks
_,_,b,_=read_parts(SNAP)
for y in (9.606,7.3545):
 print('Y',y)
 m=(G=='HP_MidBack_6')&clip(T,[-6,y-.016,-45.55],[6,y+.017,5])
 m &= np.all(abs(T[:,:,1]-y)<.020001,axis=1)
 for t in connected(T[m]):
  a,z=t.min((0,1)),t.max((0,1))
  if np.max(z[[0,2]]-a[[0,2]])<.18:continue
  if y<8 and z[2]>-42:continue
  if y>8 and a[2]<-37:continue
  points=np.unique(t.reshape(-1,3)[:,[0,2]].round(5),axis=0)
  print(len(t),a[[0,2]],z[[0,2]],'sections:',points.tolist())
d=target_decks(b)
for y in (6.3355,8.5855):
 pts=np.unique(np.concatenate([v[f] for _,(a,h,p,v,f) in d.items() if abs(h[1]-y)<.00002 and col(p)=='503435']).reshape(-1,3).round(5),axis=0)
 print('STOCK DECK',y,len(pts))
 if y<8:
  for z in sorted(set(pts[:,2])):
   if -45.5<z<-41.75:
    x=pts[(pts[:,1]==y)&(pts[:,2]==z),0]
    if len(x):print(z,x.tolist())
