from pathlib import Path
import sys, xml.etree.ElementTree as E, numpy as np
sys.path.insert(0,"C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts")
from native_geometry import mesh
for f in ["OUTPUT/Schlieffen_V24_Repairs/input.na","outputs/Schlieffen_V24/Schlieffen_V24.na"]:
 s=E.parse(f).find("ship")
 P={int(p.get("instanceId")):p for p in s.findall("part")}
 color=lambda p:p.find("color").get("hex")
 print(f, len(P))
 for i,p in P.items():
  if color(p)=="FF0000" or 41000<=i<=41007 or i in [3,40,42,1417,1418,1364,1365,11935,11947]:
   v,_=mesh(p); print(i, color(p),p.attrib, "\n", np.round(v,6))
