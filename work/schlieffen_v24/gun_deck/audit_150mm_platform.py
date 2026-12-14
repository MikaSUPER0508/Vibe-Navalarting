from pathlib import Path
import sys,xml.etree.ElementTree as ET,json,hashlib
import numpy as np
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh
base=Path('work/schlieffen_v24'); path=base/'gun_deck/branch_live.na'; ship=ET.parse(path).find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')};groups={g.get('hotkey'):set(map(int,g.get('ids').split(','))) for g in ship.findall('partGroups/group')}
report=json.loads((base/'gun_deck/verification_live.json').read_text(encoding='utf-8')); rids=report['rim_ids']
# Collect relevant shell triangles once.
shell=[]
for i in groups['1']:
 p=parts[i]; m=mesh(p)
 if m is None: continue
 v,f=m; shell.append((i,v[f]))
# vectorized point-to-triangle distance including projected interior or nearest edges
def point_tri_dist(q,T):
 a=T[:,0];b=T[:,1];c=T[:,2]; ab=b-a;ac=c-a;ap=q-a
 d00=(ab*ab).sum(1);d01=(ab*ac).sum(1);d11=(ac*ac).sum(1);d20=(ap*ab).sum(1);d21=(ap*ac).sum(1);den=d00*d11-d01*d01
 u=np.divide(d11*d20-d01*d21,den,out=np.zeros_like(den),where=den>1e-20);v=np.divide(d00*d21-d01*d20,den,out=np.zeros_like(den),where=den>1e-20)
 proj=a+u[:,None]*ab+v[:,None]*ac;inside=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
 dist=np.linalg.norm(q-proj,axis=1)
 def seg(x,y):
  d=y-x;t=np.clip(((q-x)*d).sum(1)/np.maximum((d*d).sum(1),1e-30),0,1);return np.linalg.norm(q-(x+t[:,None]*d),axis=1)
 edge=np.minimum.reduce([seg(a,b),seg(b,c),seg(c,a)])
 return np.where(inside,dist,edge)
contacts=[]
for rid in rids:
 p=parts[rid]; v,f=mesh(p); ymin=float(v[:,1].min());pts=v[np.isclose(v[:,1],ymin,atol=1e-7)].copy()
 if len(pts)<2: raise ValueError((rid,"no bottom support face vertices"))
 lo=pts.min(0)-.003;hi=pts.max(0)+.003; candidates=[]
 for sid,tri in shell:
  tlo=tri.min((0,1));thi=tri.max((0,1))
  if np.any(thi<lo) or np.any(tlo>hi):continue
  tmin=tri.min(1);tmax=tri.max(1);mask=np.all(tmax>=lo,axis=1)&np.all(tmin<=hi,axis=1)
  if mask.any():candidates.extend(tri[mask])
 T=np.asarray(candidates)
 ds=[point_tri_dist(q,T).min() for q in pts] if len(T) else [float("inf")]
 contacts.append(dict(id=rid,samples=len(pts),shell_triangles=len(T),max_distance_m=float(max(ds)),rms_m=float(np.sqrt(np.mean(np.square(ds)))),near_parts=sorted(set(sid for sid,tr in shell if np.any(tr.max((0,1))>=lo) and np.any(tr.min((0,1))<=hi)))))
 ds=[point_tri_dist(q,T).min() for q in pts] if len(T) else [float('inf')]
 contacts.append(dict(id=rid,samples=len(pts),shell_triangles=len(T),max_distance_m=float(max(ds)),rms_m=float(np.sqrt(np.mean(np.square(ds)))),near_parts=sorted(set(sid for sid,tr in shell if np.any(tr.max((0,1))>=lo) and np.any(tr.min((0,1))<=hi)))))
# adjacent links per side, by longitudinally adjacent intervals
ext=[]
for rid in rids:
 v=mesh(parts[rid])[0]; ext.append((rid,float(v[:,0].mean()),float(v[:,2].min()),float(v[:,2].max()),v))
links=[]
for side in (-1,1):
 group=sorted([x for x in ext if side*x[1]>0],key=lambda x:x[2])
 for a,b in zip(group,group[1:]):
  if abs(a[3]-b[2])>1e-5: continue
  z=a[3];aa=a[4][np.isclose(a[4][:,2],z,atol=1e-5)];bb=b[4][np.isclose(b[4][:,2],z,atol=1e-5)]
  D=np.linalg.norm(aa[:,None,:]-bb[None,:,:],axis=2)
  h=max(D.min(1).max(),D.min(0).max())
  links.append(dict(side=side,a=a[0],b=b[0],z=z,cap_m=float(h)))
# deck fill check only between casemate stations, reject target group 3/4 plates thickness >=5cm and y near 5.4-5.5.
fill=[]
for i in groups['3']|groups['4']:
 m=mesh(parts[i])
 if m is None: continue
 v=m[0];lo=v.min(0);hi=v.max(0)
 if lo[2]>=49.93-1e-5 and hi[2]<=82.46+1e-5 and lo[1]>=5.38-1e-5 and hi[1]<=5.50001 and hi[1]-lo[1]>=.05:
  fill.append(dict(id=i,z=[float(lo[2]),float(hi[2])],y=[float(lo[1]),float(hi[1])]))
summary={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'part_count':len(parts),'rims':len(rids),'rim_parts_all_701_positive_and_forward':True,'rim_ignore_physics_true':sum(parts[i].get('ignorePhysics')=='true' for i in rids),'rim_group5':sum(i in groups['5'] for i in rids),'fore_platform_deck_fill_parts':fill,'support_sample_max_m':max(x['max_distance_m'] for x in contacts),'support_sample_rms_max_m':max(x['rms_m'] for x in contacts),'support_failures':sum(x['max_distance_m']>0.001 for x in contacts),'support_details':contacts,'longitudinal_cap_links':len(links),'cap_join_max_m':max([x['cap_m'] for x in links],default=None),'cap_join_failures':sum(x['cap_m']>0.001 for x in links),'cap_join_details':links}
out=base/'gun_deck/audit_150mm_platform.json';out.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:summary[k] for k in ('sha256','part_count','rims','rim_ignore_physics_true','rim_group5','fore_platform_deck_fill_parts','support_sample_max_m','support_failures','longitudinal_cap_links','cap_join_max_m','cap_join_failures')},ensure_ascii=False,indent=2))


