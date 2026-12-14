from phys import *
def group(i):
 v=V[i];x,y,z=xyz(p[i])
 if i>=277194 or abs(z)>93.61 or v[:,1].min()<2.809 or v[:,1].max()>7.75 or p[i].find('armor').get('value') not in ['350','150']:return
 if not np.allclose(v[::2,1:],v[1::2,1:],atol=.0001,rtol=0) or np.ptp(np.sign(v[::2,0])) or min(abs(v[:,0]))<1:return
 return ('full' if min(v[:,0])<0<max(v[:,0]) else 'side',int(p[i].find('armor').get('value')))
groups0={i:group(i) for i in V if group(i)}
def thin(i):
 v=V[i]
 if group(i)[0]=='full':
  for k in (0,1):
   w=v.copy();w[1-k::2,0]=v[k::2,0]-np.sign(v[k::2,0])*.12
   if k:pairs[i]=part(r,w,i)
   else:r.mesh(i,w)
 else:
  w=v.copy();k=int(abs(v[1,0])>abs(v[0,0]))
  assert np.all(abs(v[k::2,0])>abs(v[1-k::2,0]))
  w[1-k::2,0]=v[k::2,0]-np.sign(v[k::2,0])*.12
  r.mesh(i,w)
if __name__=='__main__':
 print(Counter(groups0.values()))
 for g in sorted(set(groups0.values())):
  for i,t in groups0.items():
   if t==g:thin(i)
  print(g,report(p|r.edits|r.additions))
