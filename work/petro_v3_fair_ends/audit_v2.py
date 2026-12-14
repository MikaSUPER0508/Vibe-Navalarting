from pathlib import Path
import json,numpy as np,sys,xml.etree.ElementTree as E
sys.path.insert(0,'work/tools');import native_io as N
D=Path('work/petro_v3_fair_ends');P=json.loads(Path('work/petro_v2_3000/parts.json').read_text('utf8'));print('parts',len(E.parse(D/'input.na').findall('./ship/part')))
# Trilinear hexahedral map determinants, from binary cube index ordering.
q=np.array([[0,0,0],[1,0,0],[0,1,0],[1,1,0],[0,0,1],[1,0,1],[0,1,1],[1,1,1]],float)
def dets(v):
 out=[]
 for x,y,z in [(a,b,c) for a in [.05,.5,.95] for b in [.05,.5,.95] for c in [.05,.5,.95]]:
  t=np.array([x,y,z]);d=np.zeros((3,3))
  for j in range(8):
   for k in range(3):d[:,k]+=v[j]*(1 if q[j,k] else -1)*np.prod([(t[m] if q[j,m] else 1-t[m]) for m in range(3) if m!=k])
  out.append(np.linalg.det(d))
 return np.array(out)
bad=[]
for p in P:
 if not p['label'].startswith('Hull station'):continue
 v=np.array(p['v']);a=dets(v)
 if a.min()<-.000001 and a.max()>.000001:bad.append(dict(instanceId=p['instanceId'],min=float(a.min()),max=float(a.max()),z=[float(v[:,2].min()),float(v[:,2].max())],y=[float(v[:,1].min()),float(v[:,1].max())]))
(D/'v2_fold_audit.json').write_text(json.dumps(bad,indent=2),'utf8');print('folded',len(bad));print(bad[:15])
