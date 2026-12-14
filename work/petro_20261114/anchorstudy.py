from hull_study import *
for r in C:
 if r['lo'][2]>95 and r['area']>.1:print(r['id'],r['faces'],round(r['area'],2),np.round(r['lo'],3),np.round(r['hi'],3))
T=V[F[C[0]['ix']]];out=T[(T[:,:,2].min(1)>97)&(T[:,:,2].max(1)<112)&(T[:,:,1].min(1)>2)]
np.save(D/'anchor_triangles.npy',out)
print('anchortri',len(out))
