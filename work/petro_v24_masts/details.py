from mast_survey import *
from inspect_deck import target_decks
C={}
for name,lo,hi,*_ in BOXES:
 m=clip(T,lo,hi)
 data=[]
 for g in sorted(set(G[m])):
  for t in connected(T[m & (G==g)]):
   v=t.reshape(-1,3);a,b=v.min(0),v.max(0)
   if max(b-a)>=.095:data.append((t,g,a,b))
 data.sort(key=lambda a:len(a[0]),reverse=True)
 C[name]=data
def describe(name,selector):
 print(name)
 for j,(t,g,a,b) in enumerate(C[name],1):
  if selector(j,g,a,b):
   v=np.unique(t.reshape(-1,3),axis=0);mean=v.mean(0)
   _,s,V=np.linalg.svd(v-mean,full_matrices=False)
   u=V[0];m=(v-mean)@u;end=np.array([mean+u*m.min(),mean+u*m.max()]);r=np.linalg.norm(v-mean-m[:,None]*u,axis=1)
   print(j,g,len(t),a.round(3),b.round(3),end.round(3).tolist(),round(float(np.median(r)),4),flush=True)
describe("fore",lambda j,g,a,b: g=='HP_MidBack_2' and (a[1]>=33 or b[1]>35) or g=='HP_MidBack_6' and a[1]>34.5)
describe('aft_upper',lambda j,g,a,b: g in ['HP_MidBack_2','HP_MidBack_6','HP_MidBack_7'] and a[1]>23.6 and b[2]<-18.1 and b[0]-a[0]<2.5 and a[0]>-2)
describe('aft_truss',lambda j,g,a,b: g in ['HP_MidBack_2','HP_MidBack_6'] and a[1]<22 and b[1]>12 and -17.55<a[2]<-11 and max(abs(a[0]),abs(b[0]))<2.1)
describe('aft_small',lambda j,g,a,b: g in ['HP_MidBack_2','HP_MidBack_6'] and 11.0<a[1]<17 and a[2]>-29.5 and b[2]<-25.9 and max(abs(a[0]),abs(b[0]))<1.5)
print('OBJ DECK RAIL COMPONENTS')
for g in ('HP_MidBack_6','HP_MidBack_7','HP_MidBack_2'):
 m=(G==g)&clip(T,[-8,6.15,-45.5],[8,9.64,5])
 for t in connected(T[m]):
  a,b=t.min((0,1)),t.max((0,1));d=b-a
  if (d[1]<.10 and max(d[[0,2]])>.29 and a[1]>6.4) or (d[1]>.2 and max(d[[0,2]])<.10 and b[1]>8.5):print(g,len(t),a.round(4),b.round(4),flush=True)
