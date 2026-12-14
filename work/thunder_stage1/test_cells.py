from build import OUT,N,D
import numpy as np, xml.etree.ElementTree as E, json
grid=np.array([[1,1,1],[0,1,1],[1,0,1],[0,0,1],[1,1,0],[0,1,0],[1,0,0],[0,0,0]])
checks=np.array([[a,b,c] for a in (.01,.25,.5,.75,.99) for b in (.01,.25,.5,.75,.99) for c in (.01,.5,.99)])
basis=np.where(grid[None,:,:],checks[:,None,:],1-checks[:,None,:])
A=np.stack([np.prod(basis[:,:,[(j+1)%3,(j+2)%3]],axis=-1)*(2*grid[:,j]-1) for j in range(3)],axis=-1)
for path in OUT.glob('*.na'):
    print(path.name)
    parts=E.parse(path).findall('./ship/part')
    meta=json.loads((D/'pieces.json').read_text('utf8'))[path.name]
    F=[i for i,p in enumerate(parts) if p.get('id')=='701']
    v=np.array([N.mesh(parts[i])[0] for i in F])
    j=np.linalg.det(np.einsum('psa,xsb->pxab',v,A))
    bad=np.flatnonzero(j.min(1)<-1e-8)
    print('Folded jac samples',len(bad),'vs',len(F),'range',j.min(),j.max())
    for i in bad[:18]:
        print(F[i]+1,round(j[i].min(),5),round(j[i].max(),5),np.round(v[i].mean(0),3),meta[F[i]])

