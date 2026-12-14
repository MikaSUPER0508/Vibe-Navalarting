from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image,ImageDraw
D=Path(__file__).parent
data=np.load(D/'obj.npz')
V=data['v']
parts=[k for k in data.files if k.startswith('rsd')]
def components(f,tol=.0002):
    v,inv=np.unique(np.round(V[f.ravel()]/tol).astype('int64'),axis=0,return_inverse=True)
    t=inv.reshape(-1,3)
    parent=np.arange(len(v))
    def root(i):
        while parent[i]!=i: i=parent[i]
        return i
    for a,b,c in t:
        a,b,c=map(root,(a,b,c))
        parent[b]=a;parent[c]=a
    groups=defaultdict(list)
    for i,(a,b,c) in enumerate(t): groups[root(a)].append(i)
    return [np.asarray(g) for g in sorted(groups.values(),key=len,reverse=True)]
def paint(tri,colors,u,w,filename,depth=None,scale=9,limits=None):
    u=np.array(u);w=np.array(w)
    dep=np.cross(u,w) if depth is None else np.array(depth)
    x=tri@u; y=tri@w; z=tri@dep
    if limits is None:
        a,b,c,d=x.min(),x.max(),y.min(),y.max()
    else: a,b,c,d=limits
    good=(x.max(1)>=a)&(x.min(1)<=b)&(y.max(1)>=c)&(y.min(1)<=d)
    x,y,z,tri,colors=[m[good] for m in (x,y,z,tri,np.asarray(colors))]
    im=Image.new('RGB',(round((b-a)*scale)+24,round((d-c)*scale)+24),(20,28,41))
    draw=ImageDraw.Draw(im)
    px=(x-a)*scale+12;py=(d-y)*scale+12
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-14)
    shade=.64+.31*abs(normals@np.array([.58,.78,.23]))
    rgb=np.clip(colors*shade[:,None]+9,0,255).astype('uint8')
    for j in np.argsort(z.mean(1)):
        draw.polygon(list(zip(px[j],py[j])),fill=tuple(rgb[j]))
    im.save(D/filename)
def main():
    all_t=[];all_c=[]; cache={}
    rng=np.random.default_rng(76)
    for k in parts:
        f=data[k];print('\n',k)
        for i,ix in enumerate(components(f)):
            pp=V[f[ix]]
            minp=pp.min((0,1));maxp=pp.max((0,1))
            cache[k.split('_')[3]+str(i)]=f[ix]
            if len(ix)>=32 or ('bow' in k and maxp[2]>51 and minp[1]<6):
                print(f'{i:3d} {len(ix):5d}',minp.round(3),maxp.round(3))
            col=np.array([146,171,189]) if i==0 else rng.integers(70,240,3)
            all_t.extend(pp);all_c.extend([col]*len(ix))
    np.savez_compressed(D/'components.npz',**cache)
    for sign in [1,-1]:
        paint(np.array(all_t),all_c,[0,0,sign],[0,1,0],f'source_side{sign}.png',scale=10)
    paint(np.array(all_t),all_c,[0,0,1],[1,0,0],'source_top.png',scale=10)
    paint(np.array(all_t),all_c,[0,0,-1],[0,1,0],'source_bow.png',scale=50,limits=(-69,-50,-.8,7.8))
if __name__=='__main__': main()

