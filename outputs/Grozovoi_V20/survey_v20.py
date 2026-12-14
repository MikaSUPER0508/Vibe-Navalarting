import sys,shutil
from pathlib import Path
import numpy as np
from collections import Counter,defaultdict
D=Path("OUTPUT/Grozovoi_V20").resolve()
D.mkdir(exist_ok=True)
sys.path.insert(0,str(D.parent/"Grozovoi_V19"))
import refit_v19 as R
A=R.A
P=D/"input_marked_V19.na"
LIVE=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V19.na"
if not P.exists():shutil.copyfile(LIVE,P)
assert A.digest(P)==A.digest(LIVE)
_,parts,groups=R.read(P)
_,old,og=R.read(R.MODEL)
membership={i:g for g,ids in groups.items() for i in ids}
meshes={i:R.geom(p) for i,p in parts.items()}
marks=defaultdict(list)
for i,p in parts.items():
 col=p.find("color").get("hex")
 if col in R.MARK:marks[col].append(i)
def inspect():
 print(A.digest(P),len(parts),Counter(p.get("id") for p in parts.values()),len(set(parts)&set(old)))
 print(Counter(p.find("color").get("hex") for p in parts.values()))
 for c,ids in marks.items():
  print(c,len(ids))
  for i in ids:
   v,f=meshes[i]
   print(i,membership[i],v.min(0).round(4),v.max(0).round(4))
 for name in ("Bow Hull","Anchor Recesses","Deck","Deck Edges","Stern Hull"):
  t=[i for i in groups[name] if (meshes[i][0][:,2].max()>65 or meshes[i][0][:,2].min()<-66)]
  print(name,len(t),t[:90])
if __name__=="__main__":inspect()

