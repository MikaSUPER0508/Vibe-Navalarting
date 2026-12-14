from pathlib import Path
from audit_na import load_model
from native_geometry import mesh
from source import load_source
from sections import components
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
import numpy as np
A=Path(__file__).resolve().parents[1]
m=load_model(A/'input.na')
s=load_source(objects={'gsb038_schlieffen_1944_midfront_254'})
sf=components(s[('gsb038_schlieffen_1944_midfront_254','a1163b82-9034-4c95-98c2-b5a440c23456')])
def surface(ids,y):
 p=[]
 for i in ids:
  if i not in m.parts:continue
  v,f=mesh(m.parts[i]); ts=v[f]
  for t in ts[np.max(abs(ts[:,:,1]-y),axis=1)<.001]:
   shape=Polygon(t[:,[0,2]])
   if shape.area>1e-10:p.append(shape)
 return unary_union(p).buffer(.00001)
lower=surface(list(range(12020,12031))+list(range(62008,62012)),22.179)
upper=surface(range(12335,12350),27.579)
inner=surface([62001],22.179)
topbody=surface(range(12250,12258),27.579)
for j,t in enumerate(sf):
 if len(t)!=6:continue
 v=np.unique(t.reshape(-1,3),axis=0); yy=v[:,1]
 if len(v)!=8 or abs(yy.max()-22.2825)>.0001 and abs(yy.max()-27.6825)>.0001 or np.ptp(yy)<.151:continue
 pts=v[np.isclose(yy,yy.max()),:][:,[0,2]]
 if len(pts)!=4:continue
 d=np.linalg.norm(pts[:,None]-pts[None,:],axis=-1)
 a,b=np.unravel_index(np.argmax(d),d.shape); l=np.argsort(d[a]); p0=pts[l[:2]].mean(0); p1=pts[l[2:]].mean(0)
 if (np.linalg.norm(p0-[0,26.178])-np.linalg.norm(p1-[0,26.178]))>0:p0,p1=p1,p0
 line=LineString([p0,p1]); deck,body=(lower,inner) if yy.max()<23 else (upper,topbody)
 print(j,p0.round(3),p1.round(3),round(line.length,3),round(deck.intersection(line).length,3),round(body.intersection(line).length,3),round(np.ptp(yy),4))

