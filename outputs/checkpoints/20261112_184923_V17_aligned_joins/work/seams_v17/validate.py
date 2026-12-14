from pathlib import Path
import json,hashlib,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F,volume
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=json.loads((D/'summary.json').read_text('utf-8'));patch=json.loads((D/'merged_patch.json').read_text('utf-8'));f=Path(s['file'])
old={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};tree=E.parse(f);nodes=tree.findall('./ship/part');new={int(e.get('instanceId')):e for e in nodes}
meta={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))}
def sig(e):return (e.tag,tuple(sorted(e.attrib.items())),tuple(sig(c) for c in e))
changed=set(s['removed_ids']+s['replaced_ids']);assert len(new)==len(nodes)<=1500
assert sha(f)==s['sha256'] and sha(D/'input.na')==s['input_sha256']
untouched=set(old)-changed;assert all(i in new and sig(old[i])==sig(new[i]) for i in untouched)
windows=[i for i in old if meta[i].get('category') in ['bridge_window','lower_bridge_window','bridge_porthole','bridge_side_porthole']]
assert all(i in new and sig(old[i])==sig(new[i]) for i in windows),'Retained window/porthole changed'
for i in [1413]+list(range(1415,1427)):
 assert i in new and sig(old[i])==sig(new[i]),('V16 continuous front/shoulder regressed',i)
minimum=1e99;maximum_new_deviation=0;maxdec=0;types={}
for i,e in new.items():
 typ=e.get('id');assert typ in ['0','701'];types[typ]=types.get(typ,0)+1
 for node in e.iter():
  if node.tag not in ['position','rotation','scale','vertexData','data','armor','color']:continue
  for key,text in node.attrib.items():
   if node.tag=='color' and key!='gloss':continue
   try:value=float(text)
   except ValueError:continue
   assert np.isfinite(value) and abs(value-round(value,5))<1e-10,(i,node.tag,key,text)
   if '.' in text and 'e' not in text.lower():maxdec=max(maxdec,len(text.split('.')[-1]))
 if typ=='701':
  v=read701(e);assert np.isfinite(v).all();vol=volume(v);assert vol>0,(i,vol);minimum=min(minimum,vol)
  if i not in old or i in s['replaced_ids']:
   dev=0
   for t in v[F]:
    n=np.cross(t[1]-t[0],t[2]-t[0]);ln=np.linalg.norm(n)
    if ln>1e-10:dev=max(dev,float(((v-t[0])@(n/ln)).max()))
   assert dev<.0001,('Folded new native hull',i,dev);maximum_new_deviation=max(maximum_new_deviation,dev)
 else:
  data=e.find('data');assert data is not None
  assert float(data.get('length'))>0 and float(data.get('height'))>0
  assert float(data.get('frontWidth'))>=0 and float(data.get('backWidth'))>=0
groups=tree.findall('./ship/partGroups/group');assert len(groups)<=10 and len(set(g.get('hotkey') for g in groups))==len(groups)
ids=set()
for g in groups:
 values=list(map(int,g.get('ids').split(',')));assert len(values)==len(set(values)) and set(values)<=set(new);assert int(g.get('primary')) in values;ids.update(values)
assert ids==set(new)
detached=[]
for a in patch['additions']:
 if set(map(int,a.get('source_ids',[])))&set(range(521,550)):
  e=new[int(a['id'])]
  if e.get('id')=='701':
   v=read701(e);assert v[:,0].min()>15 and v[:,0].max()<35
  else:assert 15<float(e.find('position').get('x'))<35
  detached.append(int(a['id']))
result=dict(passed=True,sha256=sha(f),input_sha256=s['input_sha256'],parts=len(new),native_types=types,unchanged_original_parts=len(untouched),windows_and_portholes_unchanged=len(windows),V16_front_and_shoulders_unchanged=True,detached_base_replacements_still_at_user_X25=detached,maximum_decimal_places=maxdec,minimum_native701_volume=minimum,maximum_new_native_F_deviation_m=maximum_new_deviation,groups=len(groups),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
