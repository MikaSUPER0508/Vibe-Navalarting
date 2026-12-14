from pathlib import Path
import sys,json,xml.etree.ElementTree as E,numpy as np
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
B={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};C={int(e.get('instanceId')):e for e in E.parse(D/'candidate.na').findall('./ship/part')};old=json.loads((D.parent/'petro_v7_obj_loft'/'parts.json').read_text('utf8'));new=json.loads((D/'parts.json').read_text('utf8'))
def frame(e,which):
 v=N.read701(e);idx=[0,2,6,4] if v[[0,2,6,4],0].mean()>0 else [1,3,7,5];f=N.F[[6,7]] if idx[0]==0 else N.F[[4,5]];q=v[idx];norm=np.zeros_like(v)
 for face in f:
  a,b,c=v[face];n=np.cross(b-a,c-a)
  for j in face:norm[j]+=n
 norm=norm[idx];norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-20);choices=[]
 for k in [0,1]:
  a=[k,(k+1)%4];b=[(k+2)%4,(k+3)%4];choices.append((abs(q[a[0],1]-q[a[1],1])+abs(q[b[0],1]-q[b[1],1]),a,b))
 _,a,b=max(choices,key=lambda x:x[0]);back,fore=(a,b) if q[a,0].mean()>q[b,0].mean() else (b,a);ids=back if which=='back' else fore;ids=sorted(ids,key=lambda i:q[i,1]);return q[ids],norm[ids]
def evaluate(meta,elems,u):
 left=[];right=[]
 for p in meta:
  if p['zone'] not in ['diagonal_bow','tip_edge'] or p.get('bow_level',0)<13:continue
  a,b=p.get('u_interval',p.get('station'))
  if abs(b-u)<1e-6:left.append(frame(elems[p['instanceId']],'fore'))
  if abs(a-u)<1e-6:right.append(frame(elems[p['instanceId']],'back'))
 angles=[]
 for qa,na in left:
  for qb,nb in right:
   lo=max(qa[0,1],qb[0,1]);hi=min(qa[1,1],qb[1,1])
   if hi-lo<.003:continue
   for y in [lo+(hi-lo)*.1,(lo+hi)/2,hi-(hi-lo)*.1]:
    a=np.array([np.interp(y,qa[:,1],na[:,k]) for k in range(3)]);b=np.array([np.interp(y,qb[:,1],nb[:,k]) for k in range(3)]);angles.append(float(np.degrees(np.arccos(np.clip(a@b/max(np.linalg.norm(a)*np.linalg.norm(b),1e-20),-1,1)))))
 return dict(samples=len(angles),max_degrees=max(angles),median_degrees=float(np.median(angles)),p95_degrees=float(np.percentile(angles,95)))
keep_old=[p for p in old if p['instanceId'] in C];result={str(u):dict(before=evaluate(old,B,u),after=evaluate(keep_old+new,C,u)) for u in [.75,.875]};(D/'join_normals.json').write_text(json.dumps(result,indent=2),'utf8');print(json.dumps(result,indent=2))
