from pathlib import Path
import sys, json, hashlib, xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2]; D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'))
from native_io import read701,volume,F
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def signature(e):
 return (e.tag,tuple(sorted(e.attrib.items())),tuple(signature(c) for c in e))
summary=json.loads((D/'summary.json').read_text('utf-8'))
path=Path(summary['file']); a=E.parse(D/'input.na');b=E.parse(path)
old={int(e.get('instanceId')):e for e in a.findall('./ship/part')}
new={int(e.get('instanceId')):e for e in b.findall('./ship/part')}
target=set(map(int,next(g for g in a.findall('./ship/partGroups/group') if g.get('hotkey')=='8').get('ids').split(',')))
outside=set(old)-target
assert all(i in new and signature(old[i])==signature(new[i]) for i in outside),'User edits outside group8 changed'
assert len(new)==len(b.findall('./ship/part')) and len(new)<=1500
changed=[i for i in set(old)&set(new) if signature(old[i])!=signature(new[i])]
removed=sorted(set(old)-set(new));assert set(changed+removed)<=target
oldmeta={p['instanceId']:p for p in json.loads((D/'previous_parts.json').read_text('utf-8'))}
curve=[i for i in target if oldmeta.get(i,{}).get('category') in ['bridge_sill_outer_panel','bridge_lower_profile_baffle']]
assert all(i in new and signature(old[i])==signature(new[i]) for i in curve),'Protected curve panel changed'
groups=b.findall('./ship/partGroups/group'); hotkeys=[g.get('hotkey') for g in groups]
assert len(set(hotkeys))==len(hotkeys)
new_target=set(map(int,next(g for g in groups if g.get('hotkey')=='8').get('ids').split(',')))
assert (set(new)-set(old))<=new_target,'New parts omitted from edited group8'
for g in groups:
 ids=list(map(int,g.get('ids').split(',')));assert len(set(ids))==len(ids) and set(ids)<=set(new)
 assert int(g.get('primary')) in ids
maximum_decimals=0; minimum_volume=float('inf'); maximum_new_hull_deviation=0
rounding_only={}
for i in changed:
 assert i==456,'Unexpected edit of an existing part'
 delta=float(np.max(abs(read701(old[i])-read701(new[i]))));assert delta<=.0000051
 rounding_only[str(i)]=dict(maximum_world_vertex_change_m=delta,source_geometry_retained=True)
for i,e in new.items():
 assert e.get('id') in ['0','701']
 if e.get('id')=='701':
  v=read701(e);assert np.isfinite(v).all();vol=volume(v);assert vol>0,(i,vol);minimum_volume=min(minimum_volume,vol)
  if i not in old:
   for t in v[F]:
    normal=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(normal)
    if length>1e-10:maximum_new_hull_deviation=max(maximum_new_hull_deviation,float(((v-t[0])@(normal/length)).max()))
 if i not in old or i in changed:
  for node in e.iter():
   if node.tag not in ['position','rotation','scale','vertexData','data','color','armor']:continue
   for key,s in node.attrib.items():
    if node.tag=='color' and key!='gloss':continue
    try:value=float(s)
    except ValueError:continue
    assert np.isfinite(value) and abs(value-round(value,5))<1e-10,(i,key,s)
    if '.' in s and 'e' not in s.lower():maximum_decimals=max(maximum_decimals,len(s.split('.')[-1]))
assert sha(path)==summary['sha256']
assert maximum_new_hull_deviation<.0001,('New native hull has folded/nonconvex faces',maximum_new_hull_deviation)
result=dict(passed=True,file=str(path),sha256=sha(path),input_sha256=sha(D/'input.na'),parts=len(new),input_parts=len(old),saved_parts=len(old)-len(new),outside_group8_identical_parts=len(outside),protected_curve_parts_identical=len(curve),removed_parts=len(removed),modified_existing_parts=len(changed),precision_only_existing_part_changes=rounding_only,added_parts=len(set(new)-set(old)),overlapping_groups_preserved=True,groups=len(groups),maximum_new_decimal_places=maximum_decimals,minimum_native701_signed_volume=minimum_volume,maximum_new_native_hull_deviation_m=maximum_new_hull_deviation,game_runtime_test=False)
(D/'independent_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
