from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"Schlieffen_V24_Repairs"
WORK=HERE.parents[1]/"work"
sys.path[:0]=[str(PRIOR),str(WORK/"schlieffen_v4"),
             str(Path.home()/".codex/skills/navalart-native-shipwright/scripts")]
from audit_na import load_model
from native_geometry import mesh
from sections import components
from source import load_source

model=load_model(HERE/"input.na")
ids=(62000,62001,62002,62006,62007,140001,140002,*range(12250,12258),*range(62008,62012))
for i in ids:
    p=model.parts[i]
    v,_=mesh(p)
    print(i,p.get("id"), v.min(0).round(6),v.max(0).round(6))
    if p.get("id")=="0":
        print("   ",p.find("data").attrib,p.find("scale").attrib,p.find("rotation").attrib)

name="gsb038_schlieffen_1944_midfront_254"
source=load_source(PRIOR/"reference.obj",objects={name})
for (_,material), t in source.items():
    for index, c in enumerate(components(t)):
        a,b=c.min((0,1)),c.max((0,1))
        extent=b-a
        if len(c)>20 and 16<a[1]<33 and 18<a[2]<41 and 1.8<extent[0]<11 and 1.8<extent[2]<14 and b[1]<34:
            print("source",material[:8],index,len(c),a.round(4),b.round(4))

