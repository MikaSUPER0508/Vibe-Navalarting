from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"alaska_v3"))
from survey import geometry, load, native, np, Image, ImageDraw, raster
from layout import normals,unit


if __name__=="__main__":
    objs,_,t,_=geometry()
    stocks=np.load(HERE/"stock.npz")
    canvas=Image.new("RGB",(920,850),"#18202b")
    for j,key in enumerate(("278","282")):
        tri=stocks[key]
        n=normals(tri)
        area=np.linalg.norm(n,axis=1)*.5
        nx=unit(n)
        d=np.einsum("ij,ij->i",nx,tri[:,0])
        uniq,c=np.unique(np.c_[nx,d].round(3),axis=0,return_inverse=True)
        measure=np.bincount(c,weights=area)
        print("Radar",key)
        for i in np.argsort(measure)[-13:][::-1]:
            sub=tri[c==i].reshape(-1,3)
            print(uniq[i],round(measure[i],3),sub.mean(0).round(3),sub.min(0).round(3),sub.max(0).round(3))
        for k,eye in enumerate(([1,.35,1],[-1,.3,-1])):
            im,_=raster(tri,np.tile([149,164,173],(len(tri),1)),eye,[1,.1,1],[4.6,4.1],50)
            canvas.paste(im,(k*460,j*425+15))
    canvas.save(HERE/"radar_asset.png")
    _, ps=load(HERE/"input.na")
    q=[]
    for i,p in ps.items():
        if i==1728 or p.get("customPartId")!="1728":
            continue
        g=native.mesh(p)
        if g is None:
            continue
        w=g[0]
        if i<1684:
            print("Foot",i,w.min(0).round(6),w.max(0).round(6))
        q.append(w)
    print("Known member bounds",np.concatenate(q).min(0).round(6),np.concatenate(q).max(0).round(6))
