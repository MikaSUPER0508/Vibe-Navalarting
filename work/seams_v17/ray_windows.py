from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F
s=json.loads((D/'summary.json').read_text('utf-8'));meta={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))}
before={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};after={int(e.get('instanceId')):e for e in E.parse(s['file']).findall('./ship/part')}
def meshes(table):
 tris=[];ids=[]
 for i,e in table.items():
  if e.get('id')!='701':continue
  tris.extend(read701(e)[F]);ids.extend([i]*len(F))
 t=np.array(tris);return t[:,0],t[:,1]-t[:,0],t[:,2]-t[:,0],np.array(ids)
B=meshes(before);A=meshes(after)
def hit(origin,direction,mesh):
 a,e1,e2,ids=mesh;h=np.cross(direction,e2);det=(e1*h).sum(1);valid=abs(det)>1e-12;inv=np.zeros(len(det));inv[valid]=1/det[valid]
 tvec=origin-a;u=(tvec*h).sum(1)*inv;q=np.cross(tvec,e1);v=(direction*q).sum(1)*inv;t=(e2*q).sum(1)*inv
 mask=valid&(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(t>1e-7)
 if not mask.any():return None
 idx=np.argmin(np.where(mask,t,np.inf));return int(ids[idx])
rows=[];bad=[]
for i,e in before.items():
 cat=meta[i].get('category')
 if cat not in ['bridge_window','lower_bridge_window','bridge_porthole','bridge_side_porthole'] or e.get('id')!='701':continue
 v=read701(e);c=v.mean(0);n=np.linalg.svd(v-c)[2][-1];n*=1 if n@(c-np.array([0,c[1],-2.5]))>=0 else -1
 dist=v@n;face=v[dist>dist.max()-.0001];center=face.mean(0);points=np.r_[center[None],center+(face-center)*.98]
 samples=[]
 for p in points:
  origin=p+n*.7;old=hit(origin,-n,B);new=hit(origin,-n,A);regress=old==i and new!=i
  sample=dict(point=p.tolist(),before_first_part=old,after_first_part=new,regression=regress);samples.append(sample)
  if regress:bad.append(dict(id=i,**sample))
 rows.append(dict(id=i,category=cat,visible_samples_before=sum(x['before_first_part']==i for x in samples),samples=samples))
report=dict(passed=not bad,sha256=s['sha256'],method='Compare actual native triangle ray visibility before/after; only previously visible window samples can regress. Interior sample burial is not used as a visibility proxy.',windows_checked=len(rows),previously_visible_samples=sum(r['visible_samples_before'] for r in rows),regressions=len(bad),issues=bad,rows=rows,game_runtime_test=False)
(D/'window_ray_visibility.json').write_text(json.dumps(report,indent=2),'utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ['rows','issues']},indent=2));print('issues',[(p['id'],p['after_first_part']) for p in bad])
