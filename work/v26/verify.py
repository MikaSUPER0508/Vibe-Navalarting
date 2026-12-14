exec(open('work/v26/info.py').read().split('for s in [A,B]')[0])
from native_io import F
ss=E.parse('outputs/St_Vincent_V26_Compact.na').find('ship');tris=np.concatenate([get(e)[F] for e in ss.findall('part')])
def hits(y,z):
 xyz=tris;yz=xyz[:,:,1:];u=yz[:,1]-yz[:,0];v=yz[:,2]-yz[:,0];d=np.array([y,z])-yz[:,0];det=u[:,0]*v[:,1]-u[:,1]*v[:,0];ok=np.abs(det)>1e-9
 det[~ok]=1;alpha=(d[:,0]*v[:,1]-d[:,1]*v[:,0])/det;beta=(u[:,0]*d[:,1]-u[:,1]*d[:,0])/det
 return int(np.sum(ok&(alpha>=0)&(beta>=0)&(alpha+beta<=1)))
print([hits(y,-.5) for y in (16.55,19.15,21.65)])
print([(g.get('name'),len(g.get('ids').split(','))) for g in ss.find('partGroups')])
