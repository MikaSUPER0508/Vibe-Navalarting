from pathlib import Path
from collections import defaultdict,Counter
from zipfile import ZipFile
import xml.etree.ElementTree as E
import json,sys,hashlib
D=Path(__file__).resolve().parent
BASE=D.parent/'thunder_stage1'
REF=D.parents[1]/'outputs'/'雷暴_第一阶段_修订'
OUT=D.parents[1]/'outputs'/'雷暴_船体重制'
OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(BASE))
import build as B
from build import HULL,DECK,V,C,N
from meshops import compact,simplify,pair_faces,inward_offsets,jacobian_min,normal,unit
from survey import T
from trim import clip
from loft import AFT,FORE,STATIONS,Y_LEVELS,DECK_FRACTIONS,profile,raw_nodes,limits,outer_section,intervals,line_values,deck_raw
from orientation import orient
import numpy as np

OLD=REF/'雷暴_船体.na'
NAME='雷暴_船体_重制.na'
CAP=2000
OTHER_NAMES=['雷暴_上层建筑毛胚-.na','雷暴_烟囱.na']
UNDER=HULL
records=[]
seams=[]
oldmap=[]
hull_panels=[]
deck_panels=[]
end_panels=[]

def fmt(x):
    return format(float(np.float32(x)),'.9g') if x else '0'

class Hull(B.Ship):
    def add701(self,v,group,source,color,old=None):
        v=orient(v)
        if old is None:
            p=E.Element('part',id='701',instanceId=str(self.next_id))
            E.SubElement(p,'vertexData',sym='None')
            for tag,values in [('position',[0,0,0]),('rotation',[0,0,0]),('scale',[1,1,1])]:
                E.SubElement(p,tag,**dict(zip('xyz',map(str,values))))
            E.SubElement(p,'color',hex=color,gloss='0')
            E.SubElement(p,'armor',value='12')
        else:
            p=E.fromstring(E.tostring(old))
            p.set('instanceId',str(self.next_id))
        pivot=np.round(v.mean(0)*4)/4
        pos=p.find('position')
        for i,k in enumerate('xyz'):pos.set(k,fmt(pivot[i]))
        dat=p.find('vertexData')
        target=v.astype(np.float32)
        loc=(v-pivot).astype(np.float32)
        # Choose the closest float32 local candidate to the common global corner.
        for _ in range(3):
            world=loc+pivot.astype(np.float32)
            better=np.nextafter(loc,np.where(world<target,np.float32(np.inf),np.float32(-np.inf)))
            accept=abs(better+pivot.astype(np.float32)-target)<abs(world-target)
            loc=np.where(accept,better,loc)
        for j,k in enumerate(N.PRE):
            for i,a in enumerate('xyz'):
                dat.set(k+a,fmt(loc[j,i]))
        if N.volume(v,N.F)<1e-9:raise ValueError(('Degenerate 701',group,source,v,N.volume(v,N.F)))
        self.add(p,group,source)
        return self.next_id-1,v

    def finish(self):
        B.OUT=OUT
        return super().finish()

def wedge(ship,ext,inner,group,source,col):
    if len(ext)==3:
        a,b,c=ext;i,j,k=inner
        ext=np.array([a,b,(a+c)/2,c]);inner=np.array([i,j,(i+k)/2,k])
    return ship.add701(np.r_[ext,inner],group,source,col)

def width_wedge(ship,q,group,source,col):
    if len(q)==3:
        # Split an inter-station edge to keep the authored station nodes exact.
        offsets=np.flatnonzero(abs(q[:,2]-np.roll(q[:,2],1))>1e-7)
        if len(offsets):
            q=np.roll(q,-int(offsets[0]),axis=0)
        a,b,c=q
        q=np.array([a,b,(a+c)/2,c])
    else:
        q=np.array([q[0],q[1],q[3],q[2]])
    vs=np.r_[q,q*[-1,1,1]]
    if N.volume(vs,N.F)<0:
        vs=vs[[1,0,3,2,5,4,7,6]]
    return ship.add701(vs,group,source,col)

def slab(ship,q,group,source,col,local_y=None):
    n=unit(normal(q[:3]))
    if n[1]<0:q=q[::-1]
    if len(q)==4:q=q[[0,1,3,2]]
    below=q.copy()
    if local_y is None:
        below[:,1]-=.08
    else:
        below[:,1]=local_y(q[:,2])
    return wedge(ship,q,below,group,source,col)

def pair_levels(a,b,end_join=False):
    if end_join:
        return intervals(a,b)
    return [[(0,i),(1,i),(1,i+1),(0,i+1)] for i in range(len(a)-1)]


def fore_deck_width(z):
    edge_x,_=limits(z)
    return edge_x-.0195*np.clip((z-52.96)/2.04,0,1)

def roof_deck_height(z,x):
    # Interpolate the deck run below the small raised outer rim.
    width=fore_deck_width(z)
    if z>=53 and abs(x-width)<1e-5:
        return deck_raw(z,width-.000002)
    return deck_raw(z,x)

def deck_cell(ship,q,base,group,source,col):
    if normal(q[:3])[1]<0:
        q=q[::-1];base=base[::-1]
    if len(q)==4:
        order=[0,1,3,2];q=q[order];base=base[order]
    v=np.r_[q,base]
    if jacobian_min(q,base)<-1e-8 or N.volume(v if len(q)==4 else np.array([q[0],q[1],(q[0]+q[2])/2,q[2],base[0],base[1],(base[0]+base[2])/2,base[2]]),N.F)<1e-9:
        base=q-[0,.063,0]
    ident,_=wedge(ship,q,base,group,source,col)
    return ident


def core(ship):
    side_rows=[]
    for z in STATIONS:
        raw=z in (AFT,FORE)
        top=limits(z)[1]-(.115 if z>38 else .06)
        yy=raw_nodes(z,'side') if raw else Y_LEVELS
        yy=np.r_[yy[yy<top-.001],top]
        if not raw:
            # Resample the same normalized height in the flared forecastle.
            yy[-2]=1.12+(top-1.12)*.56
        side_rows.append(outer_section(float(z),yy,raw))
    for i,z in enumerate(STATIONS[:-1]):
        a,b=side_rows[i:i+2];ref=[a,b]
        for ids in pair_levels(a[:,1],b[:,1],i in (0,len(STATIONS)-2)):
            q=np.array([ref[j][k] for j,k in ids])
            ident,v=width_wedge(ship,q,'船壳放样','共享横截面',HULL)
            hull_panels.append((ident,q))

    for i,(za,zb) in enumerate(zip(STATIONS,STATIONS[1:])):
        a0,a1=side_rows[i:i+2]
        z0=float(za);z1=float(zb)
        rows=[]
        for z in (z0,z1):
            width=fore_deck_width(z)
            if z in (AFT,FORE):
                xs=raw_nodes(z,'deck')
                xs=np.unique(np.r_[xs[xs<width-.000001],width])
            else:
                xs=DECK_FRACTIONS*width
            x=np.array([-x for x in xs[:0:-1]]+list(xs))
            if z not in (AFT,FORE):x=x[abs(x)>1e-6]
            y=np.array([roof_deck_height(z,abs(q)) for q in x])
            rows.append(np.c_[x,y,np.full(len(x),z)])
        for ids in pair_levels(rows[0][:,0],rows[1][:,0],i in (0,len(STATIONS)-2)):
            q=np.array([rows[j][k] for j,k in ids])
            below=q.copy()
            for j,(x,y,z) in enumerate(q):
                bottom=a0[-1] if abs(z-z0)<1e-9 else a1[-1]
                below[j,0]=x*min(1.,bottom[0]/fore_deck_width(float(z)))
                below[j,1]=min(y-.012,bottom[1])
            ident=deck_cell(ship,q,below,'甲板','共同舷弧及横向梁拱',DECK)
            deck_panels.append((ident,q))
        if z0>=53:
            for sign in [-1,1]:
                outer=[]; inner=[]
                for z,wall in [(z0,a0[-1]),(z1,a1[-1])]:
                    x,y=limits(z);w=fore_deck_width(z)
                    outer.append([[sign*x,y,z],[sign*w,y,z]])
                    inner.append([[sign*wall[0],wall[1],z],[sign*w,roof_deck_height(z,w)-.008,z]])
                q=np.array([outer[0][0],outer[1][0],outer[1][1],outer[0][1]])
                v=np.array([inner[0][0],inner[1][0],inner[1][1],inner[0][1]])
                ident=deck_cell(ship,q,v,'甲板','艏部外侧凸缘及甲板共边',DECK)
                deck_panels.append((ident,q))
    return side_rows


def make_end(t,forward,tol):
    z=FORE if forward else AFT
    out=[]
    for tri in t:
        c=clip(tri,2,z,forward)
        for j in range(1,len(c)-1):out.append(c[[0,j,j+1]])
    out=np.round(np.array(out),8)
    p,f,_=compact(out.reshape(-1,3),np.arange(out.size//3).reshape(-1,3))
    labels=B.label_hull(p,f)
    xx,y,zz=p.T
    keep=abs(zz-z)<1e-7
    if forward:
        keep|=((zz>59.0)&(zz<63.25)&(y>2.74)&(abs(xx)>.62))|(zz>67.7)
    else:
        keep|=(zz<-65.9)&(y>1.9)
    return p,*simplify(p,f,labels,keep,tol,100,18)

def patch(ship,p,f,labels,source,thick):
    n=unit(normal(p[f]))
    offsets=inward_offsets(p,f,thick)
    patch_pairs=pair_faces(p,f,labels)
    def key(v):
        return tuple(sorted(map(tuple,np.round(v,5))))
    lookup={key(p[ids]):j for j,(ids,_,_) in enumerate(patch_pairs)}
    handled=set()
    written=0
    def emit(ids,label,ix):
        nonlocal written
        ext=p[ids]
        fn=n[list(ix)]
        target=offsets[ids]
        if np.any(target@fn.T>-.00005) or jacobian_min(ext,ext+target)<-1e-8:
            target=np.zeros_like(ext)-unit(fn.sum(0))*min(thick,.04)
        if jacobian_min(ext,ext+target)<-1e-8 and len(ids)==4:
            for j in ix:emit(f[j].tolist(),label,(j,))
            return
        region=source
        if source=='艏柱与锚窝':
            mn=ext.min(0);mx=ext.max(0)
            if mn[2]>58.5 and mx[2]<64.2 and mn[1]>2.45 and mx[1]<5.35:
                region='舷侧锚窝'
        col=DECK if label=='甲板' else ('454D52' if source.endswith('铁锚') else HULL)
        group='甲板' if label=='甲板' else region
        if label=='甲板':
            deck_panels.append((ship.next_id,ext if len(ext)==3 else ext[[0,1,3,2]]))
        ident,_=wedge(ship,ext,ext+target,group,source,col)
        end_panels.append((ident,ext))
        written+=1
    for j,(ids,label,ix) in enumerate(patch_pairs):
        if j in handled:
            continue
        ext=p[ids]; mn=ext.min(0);mx=ext.max(0)
        # In these height bands, each lateral ray meets the exterior once.
        # Keep stern tunnels and the anchor-pocket walls as separate panels.
        mirror_zone=(source=='反曲艉底与艉封口' and mn[1]>-.9 and mx[1]<3.46)
        mirror_zone|=(source=='艏柱与锚窝' and mx[1]<2.64)
        if mirror_zone and mn[0]>.0001 and label=='船体外壳':
            partner=lookup.get(key(ext*[-1,1,1]))
            if partner is not None and partner>j:
                q=ext if len(ext)==3 else ext[[0,1,3,2]]
                if abs(normal(q[:3])[0])>1e-7:
                    try:
                        width_wedge(ship,q,source,source,HULL)
                    except ValueError:
                        pass
                    else:
                        handled.add(partner)
                        written+=1
                        continue
        emit(ids,label,ix)
    print(source,written,flush=True)

def raised_walls(ship,t):
    n=unit(normal(t))
    q=t[(t[:,:,2].min(1)>13.)&(t[:,:,2].max(1)<27.)&
        (t[:,:,1].max(1)>4.05)&(abs(n[:,1])<.61)]
    # The outer skin supplies both shape and its rebuilt thickness. Back faces
    # of the very thin OBJ walls would otherwise overlap it.
    keep=q.mean(1)[:,0]*unit(normal(q))[:,0]>0
    q=q[keep]
    p,f,_=compact(q.reshape(-1,3),np.arange(q.size//3).reshape(-1,3))
    patch(ship,p,f,np.full(len(f),'墙'),'甲板舷墙',.026)

def retained(ship):
    ship_xml=E.parse(OLD).getroot().find('ship')
    group_ids={}
    for g in ship_xml.findall('partGroups/group'):
        for i in map(int,g.get('ids').split(',')):
            group_ids[i]=g.get('name')
    for e in ship_xml.findall('part'):
        i=int(e.get('instanceId'))
        g=group_ids[i]
        if g not in ('甲板凸起','舰艏绞盘','水下外形'):
            continue
        target_group='船体附属件' if g in ('舰艏绞盘','水下外形') else g
        if e.get('id')=='701':
            v,_=N.mesh(e)
            ident,_=ship.add701(v,target_group,f'原实例#{i}',e.find('color').get('hex'),e)
        else:
            part=E.fromstring(E.tostring(e))
            ident=ship.next_id;part.set('instanceId',str(ident))
            ship.add(part,target_group,f'原实例#{i}')
        oldmap.append([i,ident,g])

def main():
    ship=Hull(NAME[:-3],'按原 OBJ ×15 重制；共用横截面放样，保留锚窝和真实甲板凸起')
    side_rows=core(ship)
    print('loft',len(ship.metadata),flush=True)
    for forward,tol,title in [(False,.272,'反曲艉底与艉封口'),(True,.21,'艏柱与锚窝')]:
        p,f,labels=make_end(T,forward,tol)
        patch(ship,p,f,labels,title,.11)
    raised_walls(ship,T)
    # Hide the sonar stem inside the rebuilt keel and seat its original dome.
    ship.round([0,-4.94,52.124],[0,-4.24,52.124],.25,.40,'船体附属件','声呐罩与龙骨连接',HULL)
    for name,ids in [('左舷铁锚',B.ANCHOR_L),('右舷铁锚',B.ANCHOR_R)]:
        a=V[B.faces([f'bow{i}' for i in ids])][:,::-1]
        p,f,_=compact(a.reshape(-1,3),np.arange(a.size//3).reshape(-1,3))
        f,labels=simplify(p,f,np.full(len(f),name),np.zeros(len(p),bool),.036,100,18)
        patch(ship,p,f,labels,name,.014)
    retained(ship)

    other={n:len(E.parse(REF/n).findall('./ship/part')) for n in OTHER_NAMES}
    total=sum(other.values())+len(ship.metadata)
    if total>CAP:
        raise ValueError(f'The combined count {total} exceeds {CAP}')
    assert len(ship.groups)<=10
    fp=ship.finish()
    print('total',total,flush=True)
    np.savez_compressed(D/'build_sections.npz',**{f'side{i}':a for i,a in enumerate(side_rows)})
    data={'sha256':B.xmlsha(fp),'input_sha256':B.xmlsha(OLD),'source_sha256':B.xmlsha(BASE/'雷暴.obj'),
          'hull_parts':len(ship.metadata),'unchanged_separate_parts':other,'combined_total':total,'stations':STATIONS.tolist(),
          'parts':ship.metadata,'old_to_new':oldmap}
    (D/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    main()













