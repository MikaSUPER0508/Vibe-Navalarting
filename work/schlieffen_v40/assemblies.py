from contact import *
m=model(read_path(final)[1])
keys=list(m)
ls=np.array([q[1] for q in m.values()]);hs=np.array([q[2] for q in m.values()])
parent={i:(-1 if m[i][1][1]<8.04 else i) for i in m}
parent[-1]=-1
def find(i):
 while i!=parent[i]:
  parent[i]=parent[parent[i]];i=parent[i]
 return i
for i,(t,l,h) in m.items():
 if h[1]<8.04:continue
 candidates=[keys[j] for j in np.where(((l-.001<=hs)&(h+.001>=ls)).all(1))[0] if keys[j]!=i]
 for j in sorted(candidates,key=lambda j:len(m[j][0])):
  a=find(i);b=find(j)
  if a==b:continue
  if touch(t,m[j][0]):parent[max(a,b)]=min(a,b)
groups={}
for i in m:
 j=find(i)
 if j!=-1:groups.setdefault(j,[]).append(i)
print(len(groups),[(i,len(g),g[:6]) for i,g in groups.items()][:26])
log('components',groups)
