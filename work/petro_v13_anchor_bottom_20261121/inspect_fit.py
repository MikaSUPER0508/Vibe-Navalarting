from basis import *
from align_liner import SUPPORT_IDS,sill_path,sill_at
from verify_deck import cross_section


def actual_support_points(e):
    v,f=actual_mesh(e)
    return np.unique(np.round(v,7),axis=0),v[f]


def inspect_shape(label,by,tray):
    stations=np.linspace(102.50022,106.9998,520)
    nos,shell=sill_path(by)
    width,height,n=sill_at(nos,shell,stations)
    sample=np.c_[height,stations]
    xx=outside_x(sample,tray)
    dz=xx-width
    ok=np.isfinite(xx)
    weights=np.array([[a/36,b/36,1-(a+b)/36] for a in range(37) for b in range(37-a)])
    surface={}
    for i in (22,14302):
        v,f=actual_mesh(by[i]);part=v[f]
        t=part[np.all(part[:,:,0]>1,axis=1)]
        p=np.concatenate([weights@tri for tri in t])
        liner=outside_x(p[:,[1,2]],tray)
        k=np.isfinite(liner)
        diff=p[:,0]-liner
        good=k&(p[:,1]>np.interp(p[:,2],nos[:,2],nos[:,1])+.004)
        surface[i]=dict(positive_offset_mm=float(max(0,np.max(diff[good]))*1000),
                        exposed_samples=int((diff[good]>.004).sum()), tested=int(good.sum()))
    out=dict(fit_mm=dict(samples=len(stations),uncovered=int((~ok).sum()),
                         min=float(dz[ok].min()*1000),max=float(dz[ok].max()*1000),
                         percentile95=float(np.quantile(abs(dz[ok]),.95)*1000)),
             overlapping_blue_faces=surface)
    supports={}
    for i in SUPPORT_IDS:
        v,t=actual_support_points(by[i]);d=np.sign(v[:,0].mean())
        face=t[np.all(d*t[:,:,0]>1,axis=1)]
        sample_y=np.linspace(v[:,1].min()+.002,v[:,1].max()-.002,10)
        each=[]
        for yz in sample_y:
            sec=cross_section(t,yz)
            if sec.is_empty:
                continue
            z=np.linspace(sec.bounds[1]+1e-4,sec.bounds[3]-1e-4,32)
            p=np.c_[np.full(len(z),yz),z]
            g=outside_x(p,face,d)-outside_x(p,tray,d)
            g=g[np.isfinite(g)]
            if len(g):
                each.append([round(yz,4),round(float(g.min()),4),round(float(np.median(g)),4),round(float(g.max()),4)])
        supports[i]=each
    out['support_x_slices_m']=supports
    print(label,'contact / 701 lands',out['fit_mm'],out['overlapping_blue_faces'])
    for i in (62,65):print('support',i,supports[i])
    return out


def main():
    _,by,part,(v,f,k)=inputs()
    out={'before':inspect_shape('before',by,v[f])}
    for candidate in sys.argv[1:]:
        _,parts=load(D/f'{candidate}.na')
        v,f,k=read_freeform(D/f'{candidate}_mesh.txt',parts[int(part.get('instanceId'))])
        out[candidate]=inspect_shape(candidate,parts,v[f])
    write_json(D/'fit_diagnostic.json',out)


if __name__=='__main__':
    main()
