from pathlib import Path
import hashlib,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import audit_na,native_geometry as ng
from geometry import Obstacles

report=json.loads((HERE/'validation.json').read_text('utf-8'))
source=audit_na.load_model(HERE/'input/original.na')
final=audit_na.load_model(report['candidate'])
skip=set(report['changed_ids'])
for pid,p in source.parts.items():
    if p.get('id')!='0':continue
    d=p.find('data');c=p.find('color')
    if c is not None and c.get('hex')=='5E6161' and abs(float(d.get('height','0'))-.035)<1e-6 and abs(float(d.get('length','0'))-1.1)<1e-5:
        skip.add(pid)
meshes={pid:ng.mesh(p) for pid,p in source.parts.items() if p.get('id') in ('0','701')}
obstacles=Obstacles(meshes,skip=skip)
hits=[]
for pid in report['changed_ids']:
    v,f=ng.mesh(final.parts[pid]);a,b=v[:24].mean(0),v[24:].mean(0)
    collision=obstacles.intervals(a,b,xz_radius=.009,yhalf=.009,ycenter=0,clearance=0)
    if collision:hits.append(dict(rail=pid,obstacles=collision))
r=dict(passed=not hits,sha256=hashlib.sha256(Path(report['candidate']).read_bytes()).hexdigest(),
    moved_rods_checked=len(report['changed_ids']),native_geometry_collisions=hits,
    scope='Whole moved rods including radius versus current native 0/701 hulls; stanchion contacts excluded',
    other_native_mod_parts_preserved_without_decoded_geometry=491,game_runtime_test=False)
(HERE/'clearance.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(r,ensure_ascii=False,indent=2))
if hits:sys.exit(1)
