from common import *
from PIL import Image
from scipy.signal import fftconvolve
from scipy.ndimage import label,find_objects

ATTACH=Path.home()/'AppData/Local/Temp/codex-clipboard-06594e10-be26-4513-bd10-396d640437f9.png'
VIEW=PRIOR/'after'/'anchor_starboard.png'


def match_screenshot(screenshot,ref):
    best=(-1.,0,0,0)
    for scale in np.unique(np.r_[np.arange(.76,1.31,.02),1.]):
        wh=tuple(np.round(np.array(screenshot.size)*scale).astype(int))
        thumb=np.array(screenshot.resize(wh,Image.Resampling.BILINEAR).convert('RGB'))/255
        mask=((thumb[:,:,2]>.59)&(thumb[:,:,0]<.2)&(thumb[:,:,1]>.28))
        g=thumb.mean(2)
        keep=(~mask).astype(float)
        g=(g-g[~mask].mean())*keep
        corr=fftconvolve(ref,g[::-1,::-1],mode='valid')
        mean=fftconvolve(ref,keep[::-1,::-1],mode='valid')
        std2=fftconvolve(ref*ref,keep[::-1,::-1],mode='valid')-mean*mean/keep.sum()
        corr/=np.sqrt(np.maximum(std2,1e-10)*np.sum(g*g))
        position=np.unravel_index(np.argmax(corr),corr.shape)
        result=(float(corr[position]),scale,int(position[0]),int(position[1]))
        best=max(best,result)
    return best


def cast_mesh(origin,direction,triangles):
    e=triangles[:,1]-triangles[:,0]
    f=triangles[:,2]-triangles[:,0]
    p=np.cross(direction,f)
    det=np.sum(e*p,axis=1)
    valid=abs(det)>1e-10
    det=np.divide(1.,det,out=np.zeros_like(det),where=valid)
    q=origin-triangles[:,0]
    u=np.einsum('ij,ij->i',q,p)*det
    ss=np.cross(q,e)
    vv=ss@direction*det
    t=np.einsum('ij,ij->i',f,ss)*det
    ok=np.flatnonzero(valid&(u>-1e-7)&(vv>-1e-7)&(u+vv<1+1e-7)&(t>0))
    if len(ok):
        hit=ok[np.argmin(t[ok])]
        return float(t[hit]), origin+direction*t[hit]
    return np.inf,None


def main():
    screenshot=Image.open(ATTACH).convert('RGB')
    before=np.asarray(Image.open(VIEW).convert('L'),dtype=float)/255
    score,sc,y,x=match_screenshot(screenshot,before)
    print('template fit',score,sc,y,x,screenshot.size)
    rgb=np.asarray(screenshot);blue=(rgb[:,:,2]>155)&(rgb[:,:,0]<40)&(rgb[:,:,1]>70)
    labels,n=label(blue)
    boxes=[]
    for q in find_objects(labels):
        if q is None:continue
        b,a=q
        if a.stop-a.start>30 and b.stop-b.start>30:
            boxes.append((a.start,b.start,a.stop,b.stop))
    print('markup rectangles',boxes)
    root,by=load(SOURCE)
    aid=PRIOR_BUILD['anchor']['new_1669']
    v,f,_=read_freeform(PRIOR/'candidate_freeform_mesh.txt',by[aid]);tt=v[f]
    hardware=[]
    for i in PRIOR_BUILD['anchor']['position_unchanged_equipment']:
        result=actual_mesh(by[i])
        if result:
            vv,ff=result;hardware.append(vv[ff])
    hardware=np.concatenate(hardware)
    d=np.array([1.9, -104.8, 6.4])-np.array([14.,-97.,13.]);d/=np.linalg.norm(d)
    rr=np.cross(d,[0,0,1]);rr/=np.linalg.norm(rr)
    up=np.cross(rr,d)
    out=[]
    for x0,y0,x1,y1 in boxes:
        visible=[]
        for sx in np.linspace(x0+3,x1-3,13):
            for sy in np.linspace(y0+3,y1-3,13):
                u=sx*sc+x;w=sy*sc+y
                cam=np.array([14.,-97.,13.])+(u-799.5)*12/1600*rr+(534.5-w)*12/1600*up
                q=cam[[0,2,1]]*[1,1,-1];dr=d[[0,2,1]]*[1,1,-1]
                dist,hit=cast_mesh(q,dr,tt)
                e_dist,_=cast_mesh(q,dr,hardware)
                if hit is not None and dist<e_dist:
                    visible.append(hit)
        if visible:
            v0=np.array(visible)
            out.append(dict(box=[x0,y0,x1,y1],visible_points=len(v0),lo=v0.min(0).tolist(),
                            hi=v0.max(0).tolist(),median=np.median(v0,axis=0).tolist()))
    print('world boxes',out)
    write_json(D/'anchor_markup.json',dict(match_correlation=score,scale=sc,offset=[x,y],markup=out))


if __name__=='__main__':
    main()
