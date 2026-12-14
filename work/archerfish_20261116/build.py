from pathlib import Path
import sys,json,hashlib,collections,math
import xml.etree.ElementTree as E
from functools import lru_cache
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np,trimesh
import native_geometry as N
from scipy.interpolate import PchipInterpolator
from scipy.spatial import ConvexHull

d=np.load(D/'hull_source.npz');V=d['v'];F=d['f'];M=trimesh.Trimesh(V,F,process=False)
ZMIN,ZMAX=V[:,2].min(),V[:,2].max()

@lru_cache(None)
def profile(z):
    zz=float(np.clip(z,ZMIN+1e-6,ZMAX-1e-6))
    s=trimesh.intersections.mesh_plane(M,[0,0,1],[0,0,zz])
    a,b=s[:,0],s[:,1];lo,hi=s[:,:,1].min(),s[:,:,1].max()
    # The only completed surfaces are the exterior body/casing/deck. Real source
    # flood apertures are interpolated between their rim heights, never convexified.
    ys=np.unique(np.r_[np.linspace(lo,hi,800),s[:,:,1].ravel()])
    good=abs(a[:,1]-b[:,1])>1e-10;a1=a[good];b1=b[good]
    t=(ys[:,None]-a1[None,:,1])/(b1[None,:,1]-a1[None,:,1])
    xx=a1[None,:,0]+t*(b1[None,:,0]-a1[None,:,0])
    mask=(t>=-1e-7)&(t<=1+1e-7)
    xx=np.where(mask,np.abs(xx),np.nan)
    # np.nanmax has empty rows where an aperture cuts the entire casing.
    valid=mask.any(1);width=np.empty(len(ys));width[:]=np.nan
    width[valid]=np.nanmax(xx[valid],axis=1)
    for i in (0,len(ys)-1):
        near=s[:,:,0][abs(s[:,:,1]-ys[i])<1e-7]
        if len(near):width[i]=max(abs(near))
    ok=np.isfinite(width);width=np.interp(ys,ys[ok],width[ok])
    # A pressure-hull transverse arc is convex; door recesses interrupt that arc
    # in the source. Close only those local apertures. Keep the concave casing
    # shoulder, the non-convex aft skeg and the fore flared upper body untouched.
    if zz < -38:
        start=max(lo,-1.60) if -44.84<zz<-41.5 else lo
        stop=hi
    else:
        start=lo;stop=min(hi,.24 if zz>37 else 1.09)
    sel=(ys>=start)&(ys<=stop)
    if sel.sum()>3:
        pts=np.c_[width[sel],ys[sel]]
        hull=ConvexHull(np.r_[pts,pts*[-1,1]])
        pp=np.r_[pts,pts*[-1,1]][hull.vertices]
        aa,bb=pp,np.roll(pp,-1,axis=0)
        good=abs(bb[:,1]-aa[:,1])>1e-10;aa,bb=aa[good],bb[good]
        tt=(ys[sel,None]-aa[None,:,1])/(bb[None,:,1]-aa[None,:,1])
        val=aa[None,:,0]+tt*(bb[None,:,0]-aa[None,:,0])
        val=np.where((tt>=-1e-7)&(tt<=1+1e-7),val,-np.inf)
        width[sel]=np.maximum(width[sel],val.max(1))
    # Long casing flood slots are consistently at these source heights. Their
    # smooth closed foundation follows their two outer rims, not their recess.
    if zz>-38 and lo<1.09 and hi>1.65:
        fill=(ys>1.09)&(ys<1.65)
        width[fill]=np.interp(ys[fill],[1.09,1.65],np.interp([1.09,1.65],ys,width))
    return ys,width,s

@lru_cache(None)
def raw_section(z):
    ys,width,s=profile(float(z));bot,top=ys[0],ys[-1]
    low=ys<=min(.6,top)
    main=ys[np.where(low)[0][np.argmax(width[low])]] if low.any() else bot
    if z>33:main=-1.1115
    # Smoothly parameterized bottom, fixed middle heights, and the rounded deck
    # shoulder share one monotone table. Coincident levels simply form wedges.
    main=float(np.clip(main,bot,top))
    lower=bot+(main-bot)*np.sin(np.linspace(0,math.pi/2,14))**2
    edge=max(main,top-.48)
    fixed=np.clip(np.array([-.9,-.65,-.4,-.15,0.,.25,.405,.60,.78,.948,1.08,1.20,1.30,1.45,1.65,1.9,2.15,2.45,2.75]),main,edge)
    upper=np.linspace(edge,top,6)[1:]
    y=np.r_[lower,fixed,upper]
    y=np.maximum.accumulate(y)
    x=np.interp(y,ys,width)
    return np.c_[x,y,np.full(len(y),z)]

def section(z):
    ring=raw_section(z).copy()
    # The six bow tube-door recesses and anchor pocket interrupt longitudinal
    # source strips. Their smooth closed foundation is fitted only between sound
    # neighboring stations; bottom and deck sheer heights remain source-derived.
    if 31.1505<z<43.9515:
        zz=np.array([25.0545,27.4935,29.304,31.1505,36.9795,38.466,39.939,43.9515,45.171,46.3])
        xx=np.array([raw_section(float(q))[:,0] for q in zz])
        ring[:,0]=PchipInterpolator(zz,xx,axis=0)(z)
    return ring

def simplify(Z,R,tolerance=.012):
    keep={0,len(Z)-1}
    keep.update(np.where((R[:,:,0].max(1)>=R[:,:,0].max()-1e-8)|(R[:,:,1].max(1)>=R[:,:,1].max()-1e-8))[0].tolist())
    def split(a,b):
        if b<=a+1:return
        t=(Z[a+1:b]-Z[a])/(Z[b]-Z[a])
        fit=R[a][None,:,:]*(1-t[:,None,None])+R[b][None,:,:]*t[:,None,None]
        errors=np.linalg.norm(R[a+1:b,:,:2]-fit[:,:,:2],axis=2).max(1)
        k=int(np.argmax(errors))+a+1
        if errors.max()>tolerance:
            keep.add(k);split(a,k);split(k,b)
    kk=sorted(keep)
    for a,b in zip(kk,kk[1:]):split(a,b)
    ids=sorted(keep);return Z[ids],R[ids]

def stations():
    # Source stations come from the repeated pressure-hull rings, with additional
    # samples at the curved stems and skeg. Dense tiny UV-rim stations are excluded.
    vals,counts=np.unique(np.round(V[:,2],5),return_counts=True)
    keys=vals[counts>=24]
    chosen=[]
    for z in keys:
        if not chosen or z-chosen[-1]>.20:chosen.append(z)
    z=np.unique(np.r_[ZMIN,ZMAX,np.arange(-47.25,-40.,.45),np.arange(-40.,36.,1.7),np.arange(36.,46.,.7),46.3,46.6,46.9,47.1,47.25,47.35,47.4,47.425,chosen,-44.8395,-44.553,-43.6845,-43.077,-42.498,-41.247])
    z=z[(z>=ZMIN)&(z<=ZMAX)]
    # Keep real contour changes while avoiding unnecessary 5mm sliver strips.
    out=[z[0]]
    for q in z[1:-1]:
        if q-out[-1]>.08:out.append(q)
    out.append(z[-1])
    critical=V[(V[:,1]>=V[:,1].max()-1e-6)|(abs(V[:,0])>=abs(V[:,0]).max()-1e-6),2]
    return np.unique(np.round(np.r_[out,critical],6))

def makecell(a,b,j,k=None):
    k=j+1 if k is None else k
    # Front upper/lower right-left, back upper/lower right-left, native F order.
    q=np.array([b[k],b[k]*[-1,1,1],b[j],b[j]*[-1,1,1],a[k],a[k]*[-1,1,1],a[j],a[j]*[-1,1,1]])
    return q

def label(a,b,j):
    q=makecell(a,b,j);y=q[:,1].mean();z=q[:,2].mean()
    if j==len(a)-2:return '甲板与圆弧包边','35393C'
    if y<0:return '水下船体','5E533C'
    return '水上船壳',('577282' if z>=12 else '34383C')

def ranges(a,b):
    j=0
    while j<len(a)-1:
        k=j+1;group,color=label(a,b,j)
        while k<len(a)-1 and label(a,b,k)==(group,color):
            end=k+1;err=0.
            for ring in (a,b):
                y=ring[j:end+1,1];x=ring[j:end+1,0]
                expected=np.interp(y,[y[0],y[-1]],[x[0],x[-1]]) if y[-1]>y[0]+1e-10 else np.full(len(y),x[0])
                err=max(err,float(max(abs(x-expected))))
            if err>1e-6:break
            k=end
        yield j,k,group,color
        j=k

def main():
    Z=stations();R=np.array([section(float(z)) for z in Z]);original_stations=len(Z);Z,R=simplify(Z,R);rows=[]
    root=E.Element('root');ship=E.SubElement(root,'ship',author='11596',description='射水鱼 V1 | OBJ ×15 原生船体与甲板 | 不含舰桥武器 | 离线几何验证',alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
    bygroup=collections.defaultdict(list)
    for i in range(len(Z)-1):
        a,b=R[i],R[i+1]
        for j,end,group,color in ranges(a,b):
            q=makecell(a,b,j,end)
            if N.volume(q,N.F)<1e-8:continue
            k=len(rows)+1
            # Common binary grid and pivot retain identical shared edges in the
            # game's float32 coordinates, including after XML serialization.
            q=np.round(q*32768)/32768
            if N.volume(q,N.F)<1e-8:continue
            pivot=np.round(q.mean(0)*8)/8
            local=(q-pivot).astype(np.float32)
            fmt=lambda x:format(float(np.float32(x)),'.9g')
            p=E.SubElement(ship,'part',id='701',instanceId=str(k))
            E.SubElement(p,'vertexData',**{pre+ax:fmt(local[n,t]) for n,pre in enumerate(N.PRE) for t,ax in enumerate('xyz')},sym='None')
            E.SubElement(p,'position',**{ax:fmt(pivot[t]) for t,ax in enumerate('xyz')});E.SubElement(p,'rotation',x='0',y='0',z='0');E.SubElement(p,'scale',x='1',y='1',z='1');E.SubElement(p,'color',hex=color,gloss='0');E.SubElement(p,'armor',value='16')
            rows.append(dict(instanceId=k,station=i,band=j,band_end=end,group=group,geometry='full_width_shared_section',color=color));bygroup[group].append(k)
    pg=E.SubElement(ship,'partGroups')
    for n,(name,ids) in enumerate(bygroup.items()):E.SubElement(pg,'group',name=name,hotkey=str(n+1),primary=str(ids[0]),ids=','.join(map(str,ids)))
    E.indent(root,space='  ');out=D/'candidate.na';E.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    np.savez_compressed(D/'grid.npz',Z=Z,R=R)
    (D/'parts.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
    report=dict(parts=len(rows),groups={k:len(v) for k,v in bygroup.items()},station_count=len(Z),original_station_count=original_stations,station_fit_tolerance_m=.012,bands=R.shape[1]-1,source_scale=15,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),bounds=[R.min((0,1)).tolist(),R.max((0,1)).tolist()],skipped=[],game_runtime_test=False,scope='Exterior hull/casing/deck; no weapons, bridge, rails, propeller blades or functioning equipment. Source flood apertures, bow door/root recesses and small texture details simplified.')
    (D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
