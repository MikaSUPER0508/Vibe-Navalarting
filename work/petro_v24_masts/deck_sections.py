from mast_survey import *
from inspect_deck import target_decks
_,_,b,_=read_parts(SNAP)
def floor_faces(deck,y):
 return np.concatenate([v[f][np.all(abs(v[f][:,:,1]-y)<.00004,axis=1)][:,:,[0,2]] for _,(a,h,p,v,f) in deck.items() if abs(h[1]-y)<.00004 and col(p)=='503435'])
def cross(t,z):
 points=[]
 for v in t[np.logical_and(t[:,:,1].min(1)<=z,t[:,:,1].max(1)>=z)]:
  intersects=[]
  for a,b in zip(v,np.roll(v,-1,axis=0)):
   if abs(a[1]-b[1])<1e-10:continue
   if min(a[1],b[1])-1e-9<=z<=max(a[1],b[1])+1e-9:intersects.append(a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]))
  if len(intersects)>1:points.append([min(intersects),max(intersects)])
 merged=[]
 for l,h in sorted(points):
  if not merged or l>merged[-1][1]+.00002:merged.append([l,h])
  else:merged[-1][1]=max(h,merged[-1][1])
 return merged
def survey_deck():
 de=target_decks(b)
 t=floor_faces(de,8.5855)
 print('CURRENT DECK SECTIONS')
 for z in sorted(set(np.round(np.arange(-38,6.01,.5),3)).union([-36.735,-18.6735,-6.8205,4.512,-43.2795])):
  print(z,np.asarray(cross(t,z)).round(4).tolist())
if __name__=='__main__':survey_deck()
