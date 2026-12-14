from pathlib import Path
import sys, xml.etree.ElementTree as E, numpy as np
sys.path[:0]=["C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts","work/schlieffen_v4"]
from native_geometry import mesh, F
from sections import cut,crossings
s=E.parse("OUTPUT/Schlieffen_V24_Repairs/input.na").find("ship")
P={int(p.get("instanceId")):p for p in s.findall("part")}
ids=list(map(int,s.find("partGroups/group").get("ids").split(",")))
V={i:mesh(P[i])[0] for i in ids}
col=lambda i:P[i].find("color").get("hex")
red=[i for i in ids if col(i)=="FF0000"]
srcfile=np.load("work/schlieffen_v10_fair_hull/source_hull.npz")

T=np.concatenate([srcfile[f] for f in ('bow_1_0.0','midfront_255_0.0')])
X=np.stack(list(V.values()))
for i in red+[3,40]:
 if i not in V: print('absent',i);continue
 v=V[i]
 print('PART',i,col(i),v[[1,3,5,7]].round(5))
 for j in [1,3,5,7]:
  d=np.linalg.norm(X-v[j],axis=-1).min(axis=1)
  print(j,[(k,round(d[n],6)) for n,k in enumerate(V) if k!=i and d[n]<.2])
tgtids=[i for i,v in V.items() if v[:,2].max()>69 and v[:,2].min()<111 and v[:,1].max()>2.99 and v[:,1].min()<7.8]
Tg=np.concatenate([V[i][F[[4,5,6,7]]] for i in tgtids])
print('z,',' y=3.0775+,3.5,4.28,4.8,5.4,5.5+,5.9')
for z in (72,74,76,77.11335,78.2,80,81.5,82.46,84,86,87.06,89,91,93,95,97,99,101,102.0,104,106,109):
 s,t=cut(T,2,z),cut(Tg,2,z)
 y=[3.07752,3.5,4.28,4.8,5.4,5.50002,5.9]
 print(z,'obj',np.round([max(v,default=999) for v in crossings(s,1,y,0)],3),
       'na',np.round([max(v,default=999) for v in crossings(t,1,y,0)],3))
print('NEIGHBORS')
for i in tgtids:
 v=V[i]
 if v[:,1].min()<2.9 or v[:,1].max()>6.5:continue
 print(i,col(i),v[[5,7,1,3]].round(4).tolist())

for z in [77.11334,80,82.46,84,86,87.06,88,89,90,91,93,99,102]:
 sec=cut(T,2,z)
 Q=np.unique(sec.reshape(-1,3).round(5),axis=0)
 print('OBJ SECTION',z,Q[(Q[:,0]>=7)&(Q[:,1]>3.06)&(Q[:,1]<5.88)][:,:2].tolist())
print("LOWER")
for i in [802,803,804,11911,11912,11913,11914,11921,11922,11923,11924]:
 print(i,col(i),V[i][[1,3,5,7]].round(6).tolist())
