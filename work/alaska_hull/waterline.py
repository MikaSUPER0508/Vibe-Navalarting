from source import D, np, read_source
from study import Image, texture


def sample_waterline(obj):
    ids=np.arange(len(obj.faces))
    points=obj.vertices[obj.faces]
    tex=texture("usn_cgn_alaska_tx.jpg")
    h,w=tex.shape[:2]
    rng=np.random.default_rng(37)
    weights=rng.dirichlet([1,1,1],130)
    samples=[]
    for i in ids:
        if points[i,:,1].min()>3 or points[i,:,1].max()<-1.5:
            continue
        if np.max(np.abs(points[i,:,0]))<3:
            continue
        p=weights@points[i]
        uv=weights@obj.uv[i]
        col=tex[(np.mod(1-uv[:,1],1)*h).astype(int),(np.mod(uv[:,0],1)*w).astype(int)]
        samples.append(np.c_[p,col])
    return np.vstack(samples)

if __name__=="__main__":
    obj=read_source()[0][2]
    a=sample_waterline(obj)
    for bounds in [(-92,-81),(-70,-40),(-40,0),(0,40),(40,70),(70,89)]:
        print(bounds)
        b=a[(a[:,2]>=bounds[0])&(a[:,2]<bounds[1])]
        for y in np.arange(-.5,2.75,.125):
            q=b[(b[:,1]>=y)&(b[:,1]<y+.125),3:]
            if len(q):
                dark=(q.max(1)<75)&((q[:,0]-q[:,2])<35)
                red=q[:,0]-q[:,2]>45
                print(f'{y:5.3f} {len(q):4} {dark.mean():.2f} {red.mean():.2f} {np.median(q,axis=0).astype(int)}')
