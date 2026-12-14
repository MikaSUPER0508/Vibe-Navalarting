from balance import *
from shapely.geometry import MultiPoint,box
from shapely.ops import unary_union
FV={i:verts(u) for i,u in f.items() if u.get('id')=='701'}
boxids=set(map(int,json.load(open('../schlieffen_v49/Schlieffen_V49_check.json'))['box']))&p.keys()
print('box',len(boxids),min(FV[i][:,1].min() for i in boxids),max(FV[i][:,1].max() for i in boxids))
assert not boxids.intersection(r.edits)
print('edited',len(r.edits),len(pairs),len(FV))
for ceiling in [5.38,7.71]:
 U=[i for i in r.edits if V[i][:,1].max()>=ceiling and V[i][:,1].max()<ceiling+.2]
 def plan(v):return MultiPoint(v[:,[0,2]]).convex_hull
 before=unary_union([plan(V[i]) for i in U])
 after=unary_union([plan(v) for i,v in FV.items() if i not in ext and v[:,1].max()>=ceiling and v[:,1].min()<8.2 and i in V.keys()|set(pairs.values())|set(caps)])
 uncovered=before.difference(after.buffer(.0002))
 print('gap',ceiling,uncovered.area,uncovered.bounds)
lower=[i for i in FV if (FV[i][:,1].max()<-2.51 and FV[i][:,0].min()<0<FV[i][:,0].max() and i not in ext)]
for i in ext:
 v0=FV[i];lo=v0.min(0);hi=v0.max(0)
 if lo[1]>0:
  collisions=[n for n,v in FV.items() if n not in ext and f[n].get('ignorePhysics')!='true' and (v.min(0)<hi).all() and (v.max(0)>lo).all()]
  if collisions:print('collision',i,collisions[:8])
 else:
  assert hi[1]<-2.52
  for y in np.linspace(lo[1],hi[1],11):
   for z in np.linspace(lo[2],hi[2],21):
    found=False
    for j in lower:
     v=FV[j]
     if v[:,2].min()<=z<=v[:,2].max() and v[:,1].min()<=y<=v[:,1].max() and np.min(abs(v[:,0]))>max(abs(lo[0]),abs(hi[0])):
      found=True;break
    assert found,(i,y,z)
print('checked')


assert len(boxids)==113
rr=Revision(out)
err=[]
for i in r.edits:
 for k in ([0,1] if i in pairs else [int(abs(V[i][1,0])>abs(V[i][0,0]))]):
  j=pairs[i] if k==1 and i in pairs else i
  err.extend(np.linalg.norm(FV[j][k::2]-V[i][k::2],axis=1))
  assert memberships(rr,j)==memberships(r,i)
  assert all(p[i].find(t).attrib==f[j].find(t).attrib for t in ('color','armor'))
assert max(err)<.001
for i in boxids:assert ET.tostring(f[i])==ET.tostring(p[i])
for i in list(r.edits)+list(r.additions):
 v0=FV[i];lo=v0.min(0);hi=v0.max(0)
 for j in boxids:
  q=FV[j]
  if (q.min(0)<hi).all() and (q.max(0)>lo).all():
   assert MultiPoint(v0[:,[0,2]]).convex_hull.intersection(MultiPoint(q[:,[0,2]]).convex_hull).area<1e-6,(i,j)
for i in ids:
 assert p[i].find('armor').get('value')=='100' and (FV[i][:,0]*FV[pairs[i]][:,0]<0).all()
for i in V:
 if p[i].find('armor').get('value')=='60' and V[i][:,2].mean()>80:assert i not in r.edits
print('max',max(err))
after=report(rr.parts)
assert .5<after['static_waterline_y_m']<.6 and abs(after['mass_t']-T)<.05 and abs(after['HP']-78000)<1
assert np.linalg.norm(np.array(after['mass_minus_buoyancy_m'])[[0,2]])<.001 and after['mass_minus_buoyancy_m'][1]<-.2
assert (SAVES/'Schlieffen_V52.na').read_bytes()==r.raw
dst=SAVES/out.name
if not dst.exists():
 with dst.open('xb') as fp:fp.write(out.read_bytes())
assert dst.read_bytes()==out.read_bytes()
print(dst)
