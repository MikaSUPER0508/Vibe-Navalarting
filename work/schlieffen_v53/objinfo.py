import json,numpy as np,collections
D=json.load(open('keys.json'));db=np.load('source.npz')
if __name__=='__main__':
 g=collections.defaultdict(list)
 for k,(n,m,c,*a) in D.items():
  l=np.array(a[:3]);h=np.array(a[3:]);d=h-l
  if l[0]>10 and 4.9<l[1]<8.2 and 3<d[2]<12 and .5<d[0]<5 and .05<d[1]<.45:print(k,n,c,l.round(2),h.round(2))
  if d[1]<.33 and max(d[0],d[2])>.45 and l[1]>4.9:g[tuple(np.round((l+h)[[0,2]]/2,1))].append(k)
 for a in g.values():
  if len(a)>=5: print(a[0],D[a[0]][0],len(a),np.round(D[a[0]][3:],2),np.round(D[a[-1]][4],2))
 print(np.unique(db['9095'].reshape(-1,3),axis=0).round(3)[::4])
