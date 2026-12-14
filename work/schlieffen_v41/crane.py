from job import *
r=Revision(first);p=r.parts
ids=[i for i,x in p.items() if x.get('customPartId')=='1474']
assert len(ids)==76
v=list(source_hull().values())[7].reshape(-1,3)
ring=np.unique(v[(abs(v[:,1]-8.094)<1e-5)&(abs(v[:,0]-7.45)<1.45)&(abs(v[:,2]+13.8)<1.42)],axis=0)
assert len(ring)==16
O=np.array([7.2,8.039,-13.5725]);P=ring.mean(0);P[1]=8.039
yaw=-21.
R=ng.rotation(ET.Element('rotation',x='0',y=str(yaw),z='0'))
def shift(a):return (a-O)@R.T+P
ropes={}
for i in [1474]+ids:
 x=p[i];u=clone(x);setv(u,'position',shift(xyz(x)))
 rot=xyz(x,'rotation');rot[1]=(rot[1]+yaw)%360;setv(u,'rotation',rot)
 if x.get('id')=='251':
  line=[]
  for k in ('start','end'):
   a=np.array([float(x.find('rope').get(k+q)) for q in 'XYZ'])
   b=shift(O+a);line.append(b)
   for n,q in enumerate('XYZ'):u.find('rope').set(k+q,str(round(b[n],8)))
  ropes[i]=np.array(line)
 r.edits[i]=u
r.removed.add(274358)
c=r.commit(second)
for i in ids:
 x=p[i]
 if x.get('id') in ('701','0'):assert np.linalg.norm(shift(verts(x))-verts(c[i]),axis=1).max()<.00001,i
 if i in ropes:
  t=np.array([[float(c[i].find('rope').get(k+q)) for q in 'XYZ'] for k in ['start','end']])
  assert np.max(abs(t-ropes[i]))<1e-6 and np.linalg.norm(t.mean(0)-xyz(c[i]))<.001
print(P,xyz(c[1448]),len(ropes))
save('crane',dict(group=1474,ids=ids,center=P.tolist(),yaw=yaw,ropes={i:a.tolist() for i,a in ropes.items()}))
