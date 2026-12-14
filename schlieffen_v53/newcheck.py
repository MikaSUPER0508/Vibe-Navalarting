from check import *
q53=q
q=read('Schlieffen_V54.na')
changes=json.load(open('tags54.json'))
extra={i:k for k,v in changes['tags'].items() for i in v}
for i in list(extra)+changes['edits']:
 T[i]=mesh(q[i]);B[i]=bounds(T[i])
keys=np.array(list(B));lo,hi=np.array(list(B.values())).transpose(1,0,2)
def hits(i):
 l,h=B[i]
 return [int(j) for j in keys[((lo<=h+.001)&(hi>=l-.001)).all(1)] if j!=i and touch(T[i],T[j])]
if __name__=='__main__':
 for i in list(extra)+changes['edits']:
  u=q[i]
  if u.get('id')=='701':
   v,f=ng.mesh(u);gap=v[:4].mean(0)-v[4:].mean(0);normal=np.cross(v[3]-v[0],v[2]-v[1])
   if gap[2]<=0 or normal[2]*(normal@gap)<=0 or ng.volume(v,f)<=0:print('bad',i,gap,ng.volume(v,f))
 for i in extra:
  h=hits(i)
  if extra[i]!='flare' or not h:print(i,extra[i],h)
