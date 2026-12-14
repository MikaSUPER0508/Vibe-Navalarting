from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701
s=json.loads((D/'summary.json').read_text('utf8'));b={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};a={int(e.get('instanceId')):e for e in E.parse(s['file']).findall('./ship/part')};rows=[]
for i in range(221,229):
 v=read701(a[i]);old=read701(b[i]);assert np.max(abs(v-old))==0;rows.append(dict(id=i,maximum_geometry_change_m=float(np.max(abs(v-old))),front_surface_z=float(v[:,2].max()),clearance_in_front_of_new_wall_m=float(v[:,2].max()-3.00729)))
assert min(r['clearance_in_front_of_new_wall_m'] for r in rows)>.01
report=dict(sha256=s['sha256'],passed=True,ports_unchanged=True,minimum_front_surface_clearance_m=min(r['clearance_in_front_of_new_wall_m'] for r in rows),rows=rows,game_runtime_test=False);(D/'porthole_proof.json').write_text(json.dumps(report,indent=2),'utf8');print(json.dumps(report,indent=2))
