from core40 import *
import csv
def model(c):
 d={}
 for i,x in c.items():
  k=x.get('id')
  if k in ('701','0'):
   v,f=ng.mesh(x);t=v[f]
  else:t=stock(x,db[k])
  d[i]=(t,t.min((0,1)),t.max((0,1)))
 return d
def touch(a,b,eps=.00095):
 # triangle plane separation and all edge cross products, including coplanar edge normals
 if len(a)>len(b):a,b=b,a
 bl=b.min(1);bh=b.max(1)
 for start in range(0,len(a),48):
  q=a[start:start+48]
  ii,jj=np.where(((q.min(1)[:,None]-eps<=bh)&(q.max(1)[:,None]+eps>=bl)).all(2))
  if not len(ii):continue
  A=q[ii];B=b[jj]
  X=np.roll(A,1,axis=1)-A;Y=np.roll(B,1,axis=1)-B
  u=np.cross(X[:,0],X[:,1])[:,None];w=np.cross(Y[:,0],Y[:,1])[:,None]
  dirs=np.concatenate([u,w,np.cross(X[:,:,None],Y[:,None,:]).reshape(len(X),9,3),np.cross(u,X),np.cross(w,Y)],axis=1)
  pa=dirs@A.transpose(0,2,1);pb=dirs@B.transpose(0,2,1)
  if (np.maximum(pa.min(2)-pb.max(2),pb.min(2)-pa.max(2))<=eps*np.linalg.norm(dirs,axis=2)+1e-14).all(1).any():return True
 return False
def audit(src):
 c=read_path(src)[1]
 d=model(c);keys=list(d)
 ls=np.array([q[1] for q in d.values()]);hs=np.array([q[2] for q in d.values()])
 adj={};loose=[];pairs=[];identical={}
 for i,(t,l,h) in d.items():
  if h[1]<8.04:continue
  token=np.unique(t.reshape(-1,3).round(5),axis=0).tobytes()
  if token in identical:pairs.append((i,identical[token]))
  identical[token]=i
  if i in adj:continue
  candidates=[keys[j] for j in np.where(((l-.001<=hs)&(h+.001>=ls)).all(1))[0] if keys[j]!=i]
  for j in sorted(candidates,key=lambda j:len(d[j][0])):
   if touch(t,d[j][0]):
    adj[i]=j;adj.setdefault(j,i);break
  else:loose.append(i)
 print('review',len(loose),loose[:80],'duplicates',pairs[:20],flush=True)
 log('mesh_contacts',dict(examined=len(identical)+len(pairs),loose=loose,identical=pairs,contacts=adj))
 with (H/'V40_parts.csv').open('w',encoding='utf-8-sig',newline='') as f:
  out=csv.writer(f);out.writerow(['实例','原版编号','颜色','材质','忽略物理','X下界','Y下界','Z下界','X上界','Y上界','Z上界','抽取的接触件'])
  for i,(t,l,h) in d.items():
   x=c[i];out.writerow([i,x.get('id'),color(x),x.find('color').get('deckType',''),x.get('ignorePhysics','false'),*l.round(6),*h.round(6),adj.get(i,'')])
if __name__=='__main__':audit(final)
