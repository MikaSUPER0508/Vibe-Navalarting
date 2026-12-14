from pathlib import Path
import sys,json,hashlib,collections,math
import xml.etree.ElementTree as E
from functools import lru_cache
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np,trimesh
import native_geometry as N
from scipy.interpolate import PchipInterpolator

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
    return ys,width,s

def section(z):
    ys,width,s=profile(float(z));bot,top=ys[0],ys[-1]
    low=ys<=min(.6,top)
    main=ys[np.where(low)[0][np.argmax(width[low])]] if low.any() else bot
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
    out.append(z[-1]);return np.array(out)

def makecell(a,b,j):
    # Front upper/lower right-left, back upper/lower right-left, native F order.
    q=np.array([b[j+1],b[j+1]*[-1,1,1],b[j],b[j]*[-1,1,1],a[j+1],a[j+1]*[-1,1,1],a[j],a[j]*[-1,1,1]])
    return q

def main():
    Z=stations();R=np.array([section(float(z)) for z in Z]);rows=[]
    root=E.Element('root');ship=E.SubElement(root,'ship',author='11596',description='射水鱼 V1 | OBJ ×15 原生船体与甲板 | 不含舰桥武器 | 离线几何验证',alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
    bygroup=collections.defaultdict(list)
    for i in range(len(Z)-1):
        a,b=R[i],R[i+1]
        for j in range(R.shape[1]-1):
            q=makecell(a,b,j)
            if N.volume(q,N.F)<1e-8:continue
            y=q[:,1].mean();z=q[:,2].mean()
            if j==R.shape[1]-2:group,color='甲板与圆弧包边','35393C'
            elif y<0:group,color='水下船体','5E533C'
            else:group,color='水上船壳',('577282' if z>=12 else '34383C')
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
            rows.append(dict(instanceId=k,station=i,band=j,group=group,geometry='full_width_shared_section',color=color));bygroup[group].append(k)
    pg=E.SubElement(ship,'partGroups')
    for n,(name,ids) in enumerate(bygroup.items()):E.SubElement(pg,'group',name=name,hotkey=str(n+1),primary=str(ids[0]),ids=','.join(map(str,ids)))
    E.indent(root,space='  ');out=D/'candidate.na';E.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    np.savez_compressed(D/'grid.npz',Z=Z,R=R)
    (D/'parts.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
    report=dict(parts=len(rows),groups={k:len(v) for k,v in bygroup.items()},station_count=len(Z),bands=R.shape[1]-1,source_scale=15,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),bounds=[R.min((0,1)).tolist(),R.max((0,1)).tolist()],skipped=[],game_runtime_test=False,scope='Exterior hull/casing/deck; no weapons, bridge, rails, propeller blades or functioning equipment. Source flood apertures and small texture details simplified.')
    (D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
