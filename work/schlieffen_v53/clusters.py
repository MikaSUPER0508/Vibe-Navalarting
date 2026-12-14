from objinfo import *
G=collections.defaultdict(list)
for k,(n,m,c,*a) in D.items():
 l=np.array(a[:3]);h=np.array(a[3:]);d=h-l
 if d[1]<.22 and max(d[0],d[2])>.36 and l[1]>4.9 and c<=60 and n.startswith('gsb'):
  G[tuple(np.round((l+h)[[0,2]]/2,1))].append(int(k))
for v in G.values():
 if len(v)<3:continue
 a=np.array([D[str(i)][3:] for i in v]);l=a[:,:3].min(0);h=a[:,3:].max(0)
 if h[1]-l[1]<.27:continue
 print(v[0],len(v),D[str(v[0])][2],*l.round(2),':',*h.round(2))
