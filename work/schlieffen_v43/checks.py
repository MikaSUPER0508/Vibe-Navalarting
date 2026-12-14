from build import *
from overlaps import overlap
from flash import scan
def poly(i):return MultiPoint(verts(c[i])[:,[0,2]]).convex_hull
def gaps(q,a):
 d=q.difference(a.buffer(.00099))
 return round(d.area,7)
print('overlaps',overlap(c,set(r.edits)|set(r.additions))[:10])
for name,(ids,q,block,y) in decks.items():
 a=unary_union([poly(i) for i in ids])
 print(name,a.area,gaps(q,a),gaps(a,q),a.intersection(block).area)
print('wall',[(i,j,round(poly(i).intersection(poly(j)).area,6)) for k in fix for i in fix[k] for j in walls if j in c and levels(j)[0]<levels(k)[1] and levels(j)[1]>levels(k)[0] and poly(i).intersection(poly(j)).area>.000001][:16])
for chain in links:
 def ends(i,h):
  u=c[i];return stock(u,np.array([[0.,h,t] for t in np.rint(db[u.get('id')].reshape(-1,3)[:,2].min())*np.array([1,-1])]))
 print(chain,max(np.linalg.norm(ends(i,h)[:,None]-ends(j,h),axis=2).min() for i,j in zip(chain,chain[1:]) for h in [0,1.0435]))
print('side',[(i,j,round(a,6)) for (i,j),a in scan(c).items() if xyz(c[i])[1]>10])

