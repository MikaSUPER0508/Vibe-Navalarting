from physics import *
from shapely.geometry import MultiPoint,box
import itertools
out=D/'Schlieffen_V52.2.na'
rr=Revision(out);f=rr.parts
d=json.load(open(D/'Schlieffen_V52.2_check.json',encoding='utf8'))
trim=d['trim'];boxids=set(map(int,json.load(open('../schlieffen_v49/Schlieffen_V49_check.json',encoding='utf8'))['box']))&p.keys()
E={i:verts(u) for i,u in f.items() if u.get('id')=='701'}
print(len(E),len(f))
assert all(ET.tostring(p[i])==ET.tostring(f[i]) for i in boxids)
assert all(i in p and p[i].get('id')=='701' and not p[i].get('ignorePhysics') for i in d['changed'])
errs=[]
for i in d['changed']:
 if i in trim:continue
 if 270317<=i<=270460:
  w=np.vstack([E[i],E[d['added'][2*(i-270317)]],E[d['added'][2*(i-270317)+1]]])
  errs.extend(np.min(np.linalg.norm(V[i][:,None,:]-w[None,:,:],axis=2),axis=1))
  assert abs(w[:,1].min()-2.70)<.00001
 else:errs.extend(np.linalg.norm(E[i]-V[i],axis=1))
 assert memberships(rr,i)==memberships(r,i)
 assert all(p[i].find(k).attrib==f[i].find(k).attrib for k in ['armor','color'])
assert max(errs)<.00001
print('max displacement',max(errs))
for i in d['added']+d['changed']:
 v=E[i];lo=v.min(0);hi=v.max(0)
 for j in boxids:
  u=E[j]
  if (u.min(0)<hi-.0001).all() and (u.max(0)>lo+.0001).all():
   if MultiPoint(v[:,[0,2]]).convex_hull.intersection(MultiPoint(u[:,[0,2]]).convex_hull).area>1e-5:
    print('overlap',i,j)
for i in trim:
 lo=E[i].min(0);hi=E[i].max(0)
 assert hi[1]<-2.52 or lo[1]>2.7
 if lo[1]>0:
  for j,u in E.items():
   if j!=i and (u.min(0)<hi).all() and (u.max(0)>lo).all():print('upper clash',i,j)
 else:
  # actual inner containment, piecewise planar triangles, interpolate at y,z
  from shapely.ops import unary_union
  for s in [-1,1]:
   areas=[]
   for j,v in V.items():
    if j in trim or v[:,1].max()>-2.51 or v[:,2].max()<lo[2] or v[:,2].min()>hi[2] or v[:,1].min()>hi[1] or v[:,1].max()<lo[1]:continue
    for tri in v[ng.mesh(p[j])[1]]:
     if min(s*tri[:,0])<=0:continue
     edge=[];xlim=max(abs(lo[0]),abs(hi[0]))+.02
     for aa,bb in zip(tri,np.roll(tri,-1,axis=0)):
      if s*aa[0]>=xlim:edge.append(aa[1:])
      if (s*aa[0]>=xlim)!=(s*bb[0]>=xlim):edge.append((aa+(bb-aa)*(s*xlim-aa[0])/(bb[0]-aa[0]))[1:])
     if len(edge)>=3:areas.append(MultiPoint(edge).convex_hull)
   missing=box(*lo[1:],*hi[1:]).difference(unary_union(areas).buffer(.0001))
   assert missing.area<.0001,(i,missing.bounds,missing.area)
print('OK')
