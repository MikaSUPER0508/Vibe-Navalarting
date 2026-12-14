import numpy as np,json,sys,xml.etree.ElementTree as E
from pathlib import Path
sys.path.insert(0,'work/tools')
from native_io import read701,element
sfile=Path('outputs/St_Vincent_V19_Bridge.na')
t=E.parse(sfile);s=t.find('ship');old=E.parse(next(Path('outputs').glob('*V17*.na'))).find('ship')
m=json.load(open('work/seams_v17/parts.json',encoding='utf8'))
parts={int(e.get('instanceId')):e for e in s.findall('part')}
drop=set();restore=set();new={};nextid=4000
def put(i,v,j=None):
 e=parts[i];q=element(dict(v=v,label=str(i),color=e.find('color').get('hex')),i if j is None else j)
 for k in ['color','armor']:q.find(k).attrib.update(e.find(k).attrib)
 if j is None:s.remove(e)
 s.insert(0,q)
floorxz=np.unique(np.round(np.concatenate([read701(parts[p['instanceId']])[:,[0,2]] for p in m if p['category']=='v17_highest_shared_ring_platform']),5),axis=0)
for p in m:
 i=p['instanceId'];c=p['category'];label=p['label']
 if 'independent upright and triangular' in label and i not in parts:
  restore.add(i);s.insert(0,old.find(f"part[@instanceId='{i}']"))
 if i not in parts:continue
 if c in ('v15_copied_metal_floor','v14_copied_metal_floor','v16_exact_copied_floor'):
  drop.add(i);s.remove(parts[i]);continue
 if i in (1414,1247,1248):
  v=read701(parts[i]);v[:,1]=np.minimum(v[:,1],{1414:16.176,1247:18.8205,1248:21.2985}[i]);put(i,v)
 if c=='bridge_v9_solid_bulwark':
  v=read701(parts[i]);v[np.isclose(v[:,1],v[:,1].min()),1]=22.335
  for row in v:
   xz=row[[0,2]];dist=np.linalg.norm(floorxz-xz,axis=1)
   if dist.min()<.045:row[[0,2]]=floorxz[dist.argmin()]
  put(i,v)
 if c=='v17_lower_whole_base' and 'flare' in label:
  v=read701(parts[i]);lo=v[:,1].min();hi=v[:,1].max();a=v[np.isclose(v[:,1],lo)];b=v[np.isclose(v[:,1],hi)]
  def ends(w):return sorted(w.tolist(),key=lambda pt:(round(pt[2],4),pt[0]))
  a,b=map(lambda w:np.array(ends(w)),(a,b))
  # Ease the flare into its vertical lower wall, preserving shared ring coordinates.
  f=.32 if 'lower flare' in label else .46
  h=a+(b-a)*f;h[:,1]=(lo+hi)/2
  def span(u,w):return np.array([w[3],w[2],u[3],u[2],w[1],w[0],u[1],u[0]])
  put(i,span(a,h));put(i,span(h,b),nextid);new[i]=nextid;nextid+=1
for g in s.find('partGroups'):
 og=next(o for o in old.find('partGroups') if o.get('hotkey')==g.get('hotkey'))
 ids=[int(x) for x in g.get('ids').split(',') if int(x) not in drop]
 ids+= [new[i] for i in ids if i in new]+[i for i in sorted(restore) if str(i) in og.get('ids').split(',')]
 if not ids:s.find('partGroups').remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary')) not in ids:g.set('primary',str(ids[0]))
out=Path('outputs/St_Vincent_V20_Bridge.na');t.write(out,encoding='utf-8')
s=E.parse(out).find('ship');ids=[e.get('instanceId') for e in s.findall('part')];assert len(set(ids))==len(ids)<=1000
assert all(set(g.get('ids').split(','))<=set(ids) for g in s.find('partGroups'))
print(len(ids),len(drop),len(restore),len(new))

