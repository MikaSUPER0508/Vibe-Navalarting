from pathlib import Path
import sys

import numpy as np

from review_v5 import HERE, STOCK, read, part_mesh, world
from native_geometry import native701_sides, rotation


def vertex_normals(part,v,f,fallback,stock):
    if part.get('id')=='701':
        _,per_corner,table=native701_sides(v)
        return table[per_corner]
    if part.get('id')+'_n' in stock:
        scale=np.array([float(part.find('scale').get(a)) for a in 'xyz'])
        return ((stock[part.get('id')+'_n']/scale)@rotation(part.find('rotation')).T)[f]
    return np.repeat(fallback[:,None,:],3,axis=1)


def export(target, *, model=HERE/'955A_V5.na', coamings=None, sail_mesh=HERE/'SailMesh.npz'):
    parts,groups=read(model)
    materials={}
    stock=dict(np.load(STOCK))
    if coamings:
        stock.update(dict(np.load(coamings)))
    curve=np.load(sail_mesh)
    with target.open('w',encoding='ascii',newline='\n') as obj:
        print('mtllib '+target.with_suffix('.mtl').name,file=obj)
        vi,ni=1,1
        for group,ids in groups.items():
            print('o '+group.replace(' ','_').replace('-','_'),file=obj)
            for i in ids:
                p=parts[i]
                if p.get('id')=='1669':
                    v,f,n=world(p,curve['v']),curve['f'],curve['n']
                else:
                    v,f,s=part_mesh(p,stock)
                    n=vertex_normals(p,v,f,s,stock)
                norm=np.linalg.norm(n,axis=2)
                n=n/np.maximum(norm[:,:,None],1e-12)
                normal_table,k=np.unique(n.reshape(-1,3).round(7),axis=0,return_inverse=True)
                c=p.find('color').get('hex')[:6]
                mat='Paint_'+c
                rgb=[int(c[j:j+2],16)/255 for j in (0,2,4)]
                materials[mat]=tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb)
                print('usemtl '+mat,file=obj)
                obj.writelines('v %.8f %.8f %.8f\n'%tuple(a) for a in v)
                obj.writelines('vn %.7f %.7f %.7f\n'%tuple(a) for a in normal_table)
                obj.writelines('f '+' '.join(f'{a}//{b}' for a,b in zip(row,per))+'\n'
                                for row,per in zip(f+vi,k.reshape(-1,3)+ni))
                vi+=len(v)
                ni+=len(normal_table)
    with target.with_suffix('.mtl').open('w',encoding='ascii') as stream:
        for name,c in materials.items():
            print(f'newmtl {name}\nKd {c[0]:.6f} {c[1]:.6f} {c[2]:.6f}'
                  '\nKs 0.08 0.08 0.08\nNs 34\nillum 2\n',file=stream)
    print('OBJ vertices',vi-1,'normals',ni-1,'materials',len(materials))


if __name__=='__main__':
    export(Path(sys.argv[1]))
