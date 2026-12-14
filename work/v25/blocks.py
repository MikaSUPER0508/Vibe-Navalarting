from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
import json
from native_io import F
tree=E.parse('outputs/St_Vincent_V25_Lite.na');s=tree.find('ship');P={int(e.get('instanceId')):e for e in s.findall('part')}
W={i:get(e) for i,e in P.items()};grp=s.find('partGroups');mem={i:tuple(g.get('hotkey') for g in grp if str(i) in g.get('ids').split(',')) for i in []}
for g in grp:
 for i in map(int,g.get('ids').split(',')):mem[i]=mem.get(i,())+(g.get('hotkey'),)
Q={};N={};areas={}
for i,w in W.items():
 if i<10000 or max(np.linalg.norm(w[[0,1,5,4]]-w[[2,3,7,6]],axis=1))>.003:continue
 q=w[[0,1,5,4]]
 if np.linalg.norm(q[2]-q[3])<.00005:q=q[:3]
 if len(q)!=4:continue
 n=np.cross(q[1]-q[0],q[2]-q[0]);ln=np.linalg.norm(n)
 if ln<1e-7:continue
 n/=ln;Q[i]=q;N[i]=n;areas[i]=ln/2+np.linalg.norm(np.cross(q[3]-q[0],q[2]-q[0]))/2
ids=list(Q);cent=np.array([Q[i].mean(0) for i in ids]);norms=np.array([N[i] for i in ids]);AA=np.array([areas[i] for i in ids]);done={};count=0;gid=45000
for ai,i in enumerate(ids):
 if i in done:continue
 a=Q[i];n=N[i];delta=cent-cent[ai];height=delta@n
 hits=np.where((np.arange(len(ids))>ai)&(abs(norms@n)>.996)&(abs(height)>.003)&(abs(height)<.19)&(np.linalg.norm(delta-height[:,None]*n,axis=1)<.085)&(AA/areas[i]>.75)&(AA/areas[i]<1.34))[0]
 for bj in sorted(hits,key=lambda t:abs(height[t])):
  j=ids[bj]
  if j in done or mem[i]!=mem[j] or P[i].find('color').attrib !=P[j].find('color').attrib:continue
  b=Q[j];dist=np.linalg.norm((a-cent[ai])[:,None]-(b-cent[bj])[None,:],axis=2);ix=dist.argmin(1)
  if len(set(ix))<4 or dist.min(1).max()>.055:continue
  b=b[ix];w=np.array([a[0],a[1],b[0],b[1],a[3],a[2],b[3],b[2]])
  try:e=element(dict(v=w,color=P[i].find('color').get('hex'),label='thick panel'),gid)
  except AssertionError:continue
  # Only accept convex native blocks with all eight original boundary corners.
  v=get(e);tt=v[F];nn=np.cross(tt[:,1]-tt[:,0],tt[:,2]-tt[:,0]);nn/=np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-20)
  if max(min(np.max((v-t[0])@z),-np.min((v-t[0])@z)) for t,z in zip(tt,nn))>.001:continue
  e.find('color').attrib.update(P[i].find('color').attrib);e.find('armor').attrib.update(P[i].find('armor').attrib)
  s.remove(P[i]);s.remove(P[j]);s.insert(0,e);done[i]=done[j]=gid;gid+=1;count+=1;break
for g in grp:
 a=list(dict.fromkeys(done.get(i,i) for i in map(int,g.get('ids').split(','))));g.set('ids',','.join(map(str,a)));g.set('primary',str(done.get(int(g.get('primary')),int(g.get('primary')))))
tree.write('outputs/St_Vincent_V25_Lite.na',encoding='utf-8')
print('paired panels',count,'parts',len(s.findall('part')))
