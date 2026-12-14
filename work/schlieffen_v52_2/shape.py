from physics import *
previous=json.load(open('../schlieffen_v52_1/Schlieffen_V52.1_check.json',encoding='utf8'))
trim=previous['trim']
box=set(map(int,json.load(open('../schlieffen_v49/Schlieffen_V49_check.json',encoding='utf8'))['box']))&p.keys()
def frame(u,v):
 axes=[[1,0,0],[0,1,0],[0,0,1]]
 edges=[np.mean(v[np.array([i for i in range(8) if i&k])]-v[np.array([i for i in range(8) if not i&k])],axis=0) for k in (1,2,4)]
 best=np.prod(np.ptp(v,axis=0));ang=None
 for line in (edges[0],edges[1],edges[2]):
  for other in (*edges,axes[1],axes[2]):
   z=line/np.linalg.norm(line);x=np.cross(other,z)
   if np.linalg.norm(x)<1e-6:continue
   x/=np.linalg.norm(x);y=np.cross(z,x)
   M=np.column_stack([x,y,z]);vol=np.prod(np.ptp(v@M,axis=0))
   if vol>=best*.99999:continue
   if abs(M[1,2])>.999999:continue
   angles=np.degrees([-np.arcsin(M[1,2]),np.arctan2(M[0,2],M[2,2]),np.arctan2(M[1,0],M[1,1])])
   best=vol;ang=angles
 if ang is None:return u
 t=clone(u);rot=t.find('rotation')
 for k,w in zip('xyz',ang):rot.set(k,'%.8f'%(w%360))
 vs=(v-xyz(t))@ng.rotation(rot)
 for k,pt in zip(ng.PRE,vs):
  for ch,b in zip('xyz',pt):t.find('vertexData').set(k+ch,'%.8f'%b)
 assert np.max(abs(verts(t)-v))<.00001
 return t
decor=set(range(270317,270461))
def build(rad=.12):
 for i in sorted(decor):
  v=V[i];w=v.copy();t=v.copy()
  z=[78.68025,-86.31975,-45.32025,57.68025][(i-270317)//36]
  sel=np.hypot(v[:,0],v[:,2]-z)>5
  top=v[:,1]>v[:,1].mean()
  assert sel.sum()==top.sum()==4
  # preserve both vertical outlines and upper rim
  for j in range(8):
   k=j^4
   if not sel[j]:w[j]=v[k]+(v[j]-v[k])*(rad/2.45)
   else:t[j]=v[k]+(v[j]-v[k])*(.045/2.45)
  c=v.copy()
  c[sel]=w[np.where(sel)[0]^4]
  c[~sel]=t[np.where(~sel)[0]^4]
  c[~top,1]=v[:,1].max()-.045
  r.mesh(i,w);r.edits[i]=frame(r.edits[i],w)
  for piece in (t,c):
   j=part(r,piece,i);r.additions[j]=frame(r.additions[j],piece)
for i,v in V.items():
 if i in decor or i in box or i in trim or np.ptp(v[:,0])>5 or np.abs(v[:,0]).min()<2 or np.ptp(v[:,1])<.1:continue
 if int(p[i].find('armor').get('value')) not in (100,150,315,350,380,60):continue
 if np.max(abs(xyz(p[i],'rotation')))>1e-6:continue
 t=frame(p[i],v)
 if stats(t,spec)[0]<stats(p[i],spec)[0]-.5:r.edits[i]=t
if __name__=='__main__':
 print('raw',report(p));print('side',len(r.edits),report(p|r.edits));build()
 print('shell',report(p|r.edits|r.additions))
 print('bare',report({i:u for i,u in (p|r.edits|r.additions).items() if i not in trim}))

