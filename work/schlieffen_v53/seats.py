from check import *
def floors(x,y,z,dy=.8):
 return sorted([(round(y+dy-d,4),int(j)) for j in keys[(lo[:,0]<=x)&(hi[:,0]>=x)&(lo[:,2]<=z)&(hi[:,2]>=z)&(lo[:,1]<y+dy)&(hi[:,1]>y-dy)] if q[j].get('id') in ('0','701','789') for d in ng.ray_hits([x,y+dy,z],[0,-1,0],T[j]) if d<=dy*2],reverse=True)
if __name__=='__main__':
 g=np.load('../schlieffen_v47/bounds.npz')
 for k in ['gm010','gm011','gm003','gm016','gm008','gm009','gm535','gm536']:
  print(k)
  for a in g[k]:
   x,_,z=(a[:3]+a[3:])/2;y=a[1]
   if x<-.01 or any(np.linalg.norm(xyz(u)-[x,y,z])<.72 for u in p.values() if u.get('id') in ('313','1252')):continue
   print(np.round([x,y,z],2),floors(x,y,z)[:2])
 for i in [275418,275419,275420,275421,43062,276568,276579]:print(i,json.load(open('contacts.json'))[str(i)])
