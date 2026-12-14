import os,sys
from pathlib import Path
W=Path(__file__).resolve().parent
os.chdir(W.parent/'schlieffen_v52_3')
sys.path.insert(0,os.getcwd())
from current import *
from collections import defaultdict
W=Path(__file__).resolve().parent
src=W/'input.na'
r=Revision(src);p=r.parts
boxes=json.load(open(W/'boxes.json'))
boxes.update({k:t['colliders'][0] for k,t in json.load(open(W/'modboxes.json')).items()})
def bounds(u):
 k=u.get('id');xyz0=xyz(u);R=ng.rotation(u.find('rotation'))*xyz(u,'scale')
 if k=='701':
  t=u.find('vertexData')
  a=np.array([[float(t.get(l+c)) for c in 'xyz'] for l in ng.PRE])
  center=(a.min(0)+a.max(0))/2;size=np.ptp(a,axis=0)
 elif k=='0':
  t=u.find('data');center=np.zeros(3)
  size=[max(float(t.get(x+'Width'))+max(0,float(t.get(x+'Spread'))) for x in ['front','back']),float(t.get('height')),float(t.get('length'))]
 else:
  center,size=boxes.get(k) or (np.zeros(3),np.zeros(3))
 y=xyz0[1]+R[1]@center;h=abs(R[1])@size/2
 return y-h,y+h,float(stats(u,spec)[1])
def arr(q):return np.array([bounds(u) for u in q.values()])
def wet(a,y):return a[:,2]*np.clip((y-a[:,0])/np.maximum(a[:,1]-a[:,0],1e-12),0,1)
def line(a,m):
 lo,hi=-12,12
 for _ in range(42):
  y=(lo+hi)/2
  if wet(a,y).sum()>m:hi=y
  else:lo=y
 return y
if __name__=='__main__':
 a=arr(p);print(calibrated(p));print(line(a,50160))
 d=defaultdict(lambda:np.zeros(3))
 for i,v,v1,v2 in zip(p,a,wet(a,.26),wet(a,-3.7)):
  d['upper' if 277929<=i<=277946 else p[i].get('id')]+=np.array([v[2],v1,v2])
 print([(k,x.round(1)) for k,x in d.items() if x[1]>0])
 print(wet(a,.26).sum(),wet(a,-3.7).sum())
 print([(i,bounds(p[i])) for i in (277929,277935,277941)])



