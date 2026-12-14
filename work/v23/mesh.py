from pathlib import Path
import numpy as np,collections,json
v=[];faces=[];mats=[];mat=''
for l in Path('work/group8_v15/reference.obj').read_text(encoding='utf-8-sig').splitlines():
 q=l.split()
 if not q:continue
 if q[0]=='v':v.append(list(map(float,q[1:4])))
 if q[0]=='usemtl':mat=q[1]
 if q[0]=='f':
  ids=[int(x.split('/')[0])-1 for x in q[1:]]
  for k in range(1,len(ids)-1):faces.append([ids[0],ids[k],ids[k+1]]);mats.append(mat)
v=np.array(v)+[0,-5.808002,.7892512];faces=np.array(faces)
_,inv=np.unique(np.round(v,5),axis=0,return_inverse=True);p=list(range(len(v)))
def root(i):
 while i!=p[i]:p[i]=p[p[i]];i=p[i]
 return i
for a,b,c in inv[faces]:
 a,b,c=root(a),root(b),root(c);p[b]=p[c]=a
comp=collections.defaultdict(list)
for i,f in enumerate(faces):comp[root(inv[f[0]])].append(i)
def bounds(ix):
 u=v[faces[ix]].reshape(-1,3);return u.min(0),u.max(0)
if __name__=='__main__':
 print(len(faces),len(comp),v.min(0),v.max(0))
 for ix in sorted(comp.values(),key=len,reverse=True)[:75]:
  a,b=bounds(ix);print(ix[0],len(ix),a.round(1),b.round(1))
