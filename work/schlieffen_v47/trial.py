from stairs import *
def meshof(u):
 k=u.get('id')
 if k=='701' or k=='0':
  v,f=ng.mesh(u);a=v[f]
 else:a=stock(u,db[k])
 return a,a.min((0,1)),a.max((0,1))
def query(a,M,omit=()):
 t,l,h=a
 return [j for j,(T,L,H) in M.items() if j not in omit and np.all(l<=H+.0001) and np.all(L<=h+.0001) and touch(t,T,.00001)]
if __name__=='__main__':
 c=Revision(K/'stairs.na').parts
 M={i:mes for i,mes in m.items() if i not in r.removed}
 for i in r.additions:M[i]=meshof(c[i])
 for i in tags['stairs']+tags['ladders']+tags['landing']+tags['guards']:
  print(i,query(M[i],M,[i]))
