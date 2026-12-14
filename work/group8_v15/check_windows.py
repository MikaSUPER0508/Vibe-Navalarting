from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F,digest
s=json.loads((D/'summary.json').read_text('utf8'));before={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};after={int(e.get('instanceId')):e for e in E.parse(s['file']).findall('./ship/part')};meta={p['instanceId']:p for p in json.loads((D/'previous_parts.json').read_text('utf8'))}
def solids(table):
 out=[]
 for i,e in table.items():
  if e.get('id')!='701' or e.find('color').get('hex').upper() in ['000000','010101','111517']:continue
  v=read701(e);planes=[]
  for t in v[F]:
   n=np.cross(t[1]-t[0],t[2]-t[0]);a=np.linalg.norm(n)
   if a>1e-10:planes.append((n/a,float(t[0]@(n/a))))
  n=np.array([p[0] for p in planes]);b=np.array([p[1] for p in planes]);out.append((i,v.min(0),v.max(0),n,b))
 return out
B=solids(before);A=solids(after)
def burial(points,S):
 out=[]
 for p in points:
  hits=[]
  for i,lo,hi,n,b in S:
   if np.any(p<lo-.00001) or np.any(p>hi+.00001):continue
   distance=float((n@p-b).max())
   if distance<-.00002:hits.append((i,-distance))
  out.append(hits)
 return out
rows=[];new_occlusion=[]
for i,e in before.items():
 cat=meta.get(i,{}).get('category','')
 if cat not in ['bridge_window','lower_bridge_window'] or e.get('id')!='701':continue
 v=read701(e);c=v.mean(0);n=np.linalg.svd(v-c)[2][-1];n*=1 if n@(c-np.array([0,c[1],-2.5]))>=0 else -1;dots=v@n;surface=v[dots>dots.max()-.0001];center=surface.mean(0);points=np.r_[center[None],center+(surface-center)*.98];bb=burial(points,B);aa=burial(points,A)
 regress=[]
 for j,(b,a) in enumerate(zip(bb,aa)):
  old=max([d for _,d in b],default=0);new=max([d for _,d in a],default=0)
  if new>old+.0001:regress.append(dict(sample=j,previous_burial_m=old,candidate_burial_m=new,blockers=a))
 row=dict(id=i,category=cat,samples=len(points),original_surface_burial_m=[max([d for _,d in h],default=0) for h in bb],candidate_surface_burial_m=[max([d for _,d in h],default=0) for h in aa],new_occlusion=regress);rows.append(row)
 if regress:new_occlusion.append(row)
report=dict(sha256=s['sha256'],passed=not new_occlusion,method='Original black-window outward face center and 98-percent corners tested against actual native701 F half-spaces; compare original and candidate solid burial, 0.1mm tolerance.',windows_checked=len(rows),newly_occluded_windows=len(new_occlusion),rows=rows,game_runtime_test=False)
(D/'window_visibility.json').write_text(json.dumps(report,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2));print('issues',[(r['id'],r['new_occlusion']) for r in new_occlusion])
