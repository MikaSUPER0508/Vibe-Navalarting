import sys
from pathlib import Path
from subprocess import run
import numpy as np

from base import CANDIDATE,HERE,read_full
from verify import open_paths
import json

p=HERE/"hawse_obj.py"
initial=p.read_text(encoding="utf8")
try:
    for offset in (0.11,.125,.14):
        p.write_text(initial.replace("center[0]-=.17",f"center[0]-={offset}").replace("well_depth*t**1.15","well_depth*t**1.06"),encoding="utf8")
        run([sys.executable,str(HERE/"build_v13.py")],check=True)
        _,parts,g,m=read_full(CANDIDATE)
        config=json.loads((HERE/"build.json").read_bytes())
        floors=np.asarray(config["pockets"][0]["measured_depth_m"])
        probes=open_paths(m,config)[0]["radial_probes"]
        print(offset,"depth",np.quantile(floors,[0.,.5,1.]),probes,flush=True)
finally:
    p.write_text(initial,encoding="utf8")

