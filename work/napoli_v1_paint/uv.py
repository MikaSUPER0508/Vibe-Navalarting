from base import *
V=[];U=[];T=[];M=[];mat={}
for l in z.read(z.namelist()[-1]).decode().splitlines():
 if l.startswith('newmtl'):k=l.split()[1]
 if l.startswith('map_Kd'):mat[k]=l.split()[1]
for l in z.read(z.namelist()[-2]).decode().splitlines():
 if l.startswith('v '):V.append(l.split()[1:])
 elif l.startswith('vt '):U.append(l.split()[1:3])
 elif l.startswith('usemtl'):m=mat.get(l.split()[1],'')
 elif l.startswith('f ') and 'isc017' in m and ('hull_a' in m or 'deckhouse_a' in m):
  T.append([x.split('/')[:2] for x in l.split()[1:]]);M.append(int('deckhouse' in m))
t=np.array(T,int)-1
v=np.array(V,float)[t[:,:,0]];u=np.array(U,float)[t[:,:,1]]
for i in [0,1]:
 a=v[np.array(M)==i].reshape(-1,3);print(a.min(0),a.max(0),len(a))
np.savez('uv',v=v,u=u,m=M)
