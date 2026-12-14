from pathlib import Path
import json
D=Path(__file__).parent
code=(D.parent/'tools/render_native.py').read_text('utf-8')
needle="for e in ET.parse(path).findall('./ship/part'):\n"
code=code.replace(needle,needle+"    if e.get('id') not in ['0','701']: continue\n")
exec(compile(code,str(__file__),'exec'))
# Bind the preview to the actual XML and cross-check newly constructed native
# coordinates against Blender's Euler transform rather than only one formula.
import numpy as np
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('shaft_native_geometry',D/'native_geometry.py');ng=module_from_spec(spec);spec.loader.exec_module(ng)
model=ET.parse(path);report=json.loads((D/'build_report.json').read_text('utf-8'));ids={p['instanceId'] for p in report['parts']};maximum=0.
if path.name=='final_candidate.na':
 final=json.loads((D/'final_build_report.json').read_text('utf-8'));ids=set(final['shaft_ids']+final['support_ids']+final['rudder_ids'])
for e in model.findall('./ship/part'):
 if int(e.get('instanceId')) not in ids:continue
 coords,faces=ng.mesh(e);ob=bpy.data.objects[e.get('instanceId')]
 # Preview mesh welding preserves order for the nondegenerate circular tubes.
 actual=np.array([[v.co.x,v.co.z,-v.co.y] for v in ob.data.vertices])
 distances=np.linalg.norm(actual[:,None,:]-coords[None,:,:],axis=2)
 maximum=max(maximum,float(distances.min(0).max()),float(distances.min(1).max()))
assert maximum<.00003,maximum
p=out/f'{a.prefix}_render.json';r=json.loads(p.read_text('utf-8'));r['unsupported_existing_native_parts_omitted_from_preview_only']=sorted({e.get('id') for e in model.findall('./ship/part') if e.get('id') not in ['0','701']});r['retained_native_and_mod_parts_preserved_in_save']=True;r['maximum_new_part_vertex_difference_vs_blender_m']=maximum
p.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf-8')
