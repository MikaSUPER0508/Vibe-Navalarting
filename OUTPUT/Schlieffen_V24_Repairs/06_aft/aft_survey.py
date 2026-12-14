from pathlib import Path
import sys
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union as union
H = Path(__file__).resolve().parent
B = H.parent
W = B.parents[1]/"work"
sys.path[:0] = [str(B),str(W/"schlieffen_v4"),str(Path.home()/".codex/skills/navalart-native-shipwright/scripts")]
from source import load_source
from sections import components
from native_geometry import mesh
from audit_na import load_model
MID="gsb038_schlieffen_1944_midback_59"
STERN="gsb038_schlieffen_1944_stern_24"
SRC=load_source(objects={MID,STERN})
M=load_model(B/"input.na")
def cmp(n,m):return components(next(v for (k,a),v in SRC.items() if k==n and a.startswith(m)))
def f(t):return np.asarray(t).round(4).tolist()
def bounds(t):
 return str(f(t.min((0,1))))+".."+str(f(t.max((0,1))))
def levels(t):
 v=np.unique(np.round(t.reshape(-1,3),4),axis=0)
 for y in np.unique(v[:,1]):
  a=v[v[:,1]==y][:,[0,2]]
  if len(a)>=2: print(y,len(a),f(a))
def selection(rect):
 lo,hi=np.array(rect)
 for i,p in M.parts.items():
  q=mesh(p)
  if q is None:continue
  vv=q[0]
  if np.all(vv.min(0)<hi) and np.all(vv.max(0)>lo) and vv.max(0)[1]>lo[1]:
   print(i,p.get("id"),p.find("color").get("hex"),f(vv.min(0)),f(vv.max(0)))
if __name__=="__main__":
 print("SOURCE VENT")
 cs=cmp(MID,"5a5d")
 for i in [5,161,162,163,164]:print(i,len(cs[i]),bounds(cs[i]));levels(cs[i])
 for i in [64,65]:print(i,len(cmp(STERN,"a428")[i]));levels(cmp(STERN,"a428")[i])
 print("SOURCE PLATFORM")
 for (n,m),t in SRC.items():
  if n!=MID:continue
  for i,c in enumerate(components(t)):
   a,b=c.min((0,1)),c.max((0,1));d=b-a
   if a[2]>=-26 and b[2]<=-19 and a[1]>=11.55 and b[1]<=15.95 and max(d[0],d[2])>.60:print(m[:8],i,len(c), bounds(c))
 print("V24 VENT");selection(([-7,5.57,-75],[7,9,-58]))
 print("V24 PLATFORM");selection(([-6.25,11.55,-25.3],[6.25,14.4,-19.8]))

