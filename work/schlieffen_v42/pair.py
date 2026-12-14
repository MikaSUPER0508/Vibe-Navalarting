import sys
from pathlib import Path
K=Path(__file__).resolve().parent
sys.path.insert(0,str(K.parent/'schlieffen_v41'))
from job import *
from contact import touch
base.HERE=K
src=SAVES/target.name;f=K/'input.na';out=K/'Schlieffen_V42.na'
r=Revision(f);p=r.parts;ids=[i for i,u in p.items() if u.get('customPartId')=='1474']
assert len(ids)==76 and src.read_bytes()==r.raw
v=list(source_hull().values())[7].reshape(-1,3)
ring=np.unique(v[(abs(v[:,1]-8.094)<1e-5)&(abs(v[:,0]+7.45)<1.45)&(abs(v[:,2]+13.8)<1.42)],axis=0)
M=np.array([-1,1,1])
assert len(ring)==16 and np.linalg.norm((ring.mean(0)-M*xyz(p[1374]))[[0,2]])<.001
r.removed.update([*range(274331,274336),*range(274363,274371)])
r.mesh(9820,verts(p[9823])[[2,3,0,1,6,7,4,5]]*M)
pairs={}
for i in [1474]+ids:
 x=p[i];u=clone(x);k=x.get('id')
 setv(u,'position',xyz(x)*M);setv(u,'rotation',xyz(x,'rotation')*[1,-1,-1]%360)
 if i==1474:u.set('partName',x.get('partName').replace('右','左'))
 else:u.set('customPartId',str(pairs[1474]))
 if k=='701':
  a=x.find('vertexData');b=u.find('vertexData')
  for s,t in zip(('a','b','c','d','i','ii','iii','iv'),('c','d','a','b','iii','iv','i','ii')):
   for q in 'xyz':b.set(s+q,str(float(a.get(t+q))*(-1 if q=='x' else 1)))
 elif k=='251':
  for q in ['startX','endX']:u.find('rope').set(q,str(-float(x.find('rope').get(q))))
 elif k not in ['0','250']:setv(u,'scale',xyz(x,'scale')*M)
 pairs[i]=r.add(u,())
aft=json.loads((J/'aft.json').read_text())
for i in aft['rails']:
 u=clone(p[i]);a,b=posts(u)[:,[0,2]]
 if i in [274709,274749,274708,274748]:
  if i in [274709,274749]:a[1]=-8.141
  else:b[1]=-3.661
  d=b-a
  setv(u,'position',[(a[0]+b[0])/2,18.334,(a[1]+b[1])/2])
  setv(u,'rotation',[0,np.degrees(np.arctan2(*d))%360,0])
  setv(u,'scale',[.82,.87/1.0435,np.linalg.norm(d)/2])
 elif i in aft['curves'] or abs(xyz(u,'scale')[1]*1.0435-.77)<.0001:
  u.find('rotation').set('z','0')
  u.find('scale').set('y',str(.87/1.0435))
 else:continue
 r.edits[i]=u
c=r.commit(out)
def tips(u):
 return stock(u,np.array([[0.,1.0435,t] for t in [-1,1]]))
for i in aft['curves']:
 assert xyz(c[i],'rotation')[2]==0
 for j in [0,1]:
  assert min(np.linalg.norm(pt-tips(c[i])[j]) for k in aft['rails'] if k!=i for pt in tips(c[k]))<.001,i
print('clearance X',min(mn for mn in [verts(c[i])[:,0].min() for i in ids if c[i].get('id')=='701']))

db.update(dict(np.load(J/'stock.npz')))
m=survey_mesh(c)
err=0
for i in ids:
 j=pairs[i];k=p[i].get('id')
 if k=='251':
  def ends(u):return np.array([[float(u.find('rope').get(a+b)) for b in 'XYZ'] for a in ('start','end')])
  assert np.linalg.norm(ends(p[i])*M-ends(c[j]))<1e-6 and np.linalg.norm(ends(c[j]).mean(0)-xyz(c[j]))<.001
  continue
 if k in db and k not in ('0','701'):
  for l in [i,j]:
   t=stock(c[l],db[k]);m[l]=t,t.min((0,1)),t.max((0,1))
 a,b=[m[l][0].reshape(-1,3) for l in (i,j)]
 d=np.linalg.norm(a*M-b,axis=1).max()
 if d>.0001:
  aa=np.unique(a*M,axis=0);bb=np.unique(b,axis=0)
  d=max(np.linalg.norm(q[:,None]-aa,axis=2).min(1).max() for q in np.array_split(bb,len(bb)//64+1))
 assert d<.001,(i,d)
 err=max(err,d)
print('max error',err)
for j in pairs.values():
 if j not in m: continue
 t,l,h=m[j]
 for i,(a,b,e) in m.items():
  if i in pairs.values() or np.any(l>e) or np.any(b>h):continue
  if touch(t,a,.00001):print('contact',j,i,c[i].get('id'))
assert touch(m[9820][0],m[pairs[1393]][0])
assert not supports(c)[1]
print(len(c),sum(x.get('id')=='701' for x in c.values()))
(K/'pairs.json').write_text(json.dumps(pairs))

