from pathlib import Path
import sys,json,math,hashlib
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'));sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np,trimesh
import native_geometry as N
d=np.load(D/'components.npz');T=d['triangles'];C=d['components']
root=E.parse(D/'candidate.na').getroot();ship=root.find('ship');metadata=json.loads((D/'parts.json').read_text('utf-8'));rows=[];groups={};COLOR='5E533C'

def component(k):
    t=T[C==k];v,f=np.unique(t.reshape(-1,3),axis=0,return_inverse=True)
    return trimesh.Trimesh(v,f.reshape(-1,3),process=False)

def put(v,label,group,color=COLOR):
    v=np.round(np.array(v)*32768)/32768
    if N.volume(v,N.F)<1e-9:return
    k=len(metadata)+len(rows)+1
    p=N.make_vertex_hull(k,v,color=color,armor=16,decimals=7)
    ship.insert(list(ship).index(ship.find('partGroups')),p)
    rows.append(dict(instanceId=k,group=group,label=label,source_component=current,geometry='appendage_701'));groups.setdefault(group,[]).append(k)

def roundpart(a,ra,b,rb,label,group,color=COLOR):
    k=len(metadata)+len(rows)+1;p=N.make_round_hull(k,a,ra,b,rb,color=color,armor=16,decimals=7)
    ship.insert(list(ship).index(ship.find('partGroups')),p);rows.append(dict(instanceId=k,group=group,label=label,source_component=current,geometry='appendage_0'));groups.setdefault(group,[]).append(k)

def cuts(m,axis,value):
    x=np.zeros(3);x[axis]=1;p=np.zeros(3);p[axis]=value
    return trimesh.intersections.mesh_plane(m,x,p)

def intersect(s,axis,value):
    a,b=s[:,0],s[:,1];ok=abs(b[:,axis]-a[:,axis])>1e-12;a,b=a[ok],b[ok]
    t=(value-a[:,axis])/(b[:,axis]-a[:,axis]);ok=(t>=-1e-7)&(t<=1+1e-7)
    result=a[ok]+t[ok,None]*(b[ok]-a[ok])
    if not len(result):
        pts=s.reshape(-1,3);dist=abs(pts[:,axis]-value);result=pts[dist<=dist.min()+1e-7]
    return result

def plane(k,fore):
    global current;current=k;m=component(k);lo,hi=m.bounds[:,0]
    X=np.linspace(lo,hi,9 if fore else 7);rings=[]
    U=np.array([0,.12,.35,.65,.88,1.])
    for x in X:
        s=cuts(m,0,float(np.clip(x,lo+1e-5,hi-1e-5)));zlo,zhi=s[:,:,2].min(),s[:,:,2].max();zz=zlo+(zhi-zlo)*U
        upper=[];lower=[]
        for z in zz:
            pts=intersect(s,2,float(np.clip(z,zlo+1e-6,zhi-1e-6)))
            upper.append([x,pts[:,1].max(),z]);lower.append([x,pts[:,1].min(),z])
        rings.append((np.array(upper),np.array(lower)))
    if not fore:
        # Root is extended 9cm inside the reconstructed fixed skeg.
        for rr in rings[0]:rr[:,0]-=.09
    for side in (1,-1):
        for i in range(len(X)-1):
            au,al=rings[i];bu,bl=rings[i+1]
            for j in range(len(U)-1):
                v=np.array([bu[j+1],au[j+1],bl[j+1],al[j+1],bu[j],au[j],bl[j],al[j]])
                if side<0:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
                put(v,'前升降舵' if fore else '尾升降舵','升降舵与尾舵',color='577282' if fore else COLOR)

def rudder():
    global current;current=45;m=component(45);lo,hi=m.bounds[:,1];Y=np.linspace(lo,hi,9);U=np.array([0,.15,.4,.7,1.]);rings=[]
    for y in Y:
        s=cuts(m,1,float(np.clip(y,lo+1e-5,hi-1e-5)));zlo,zhi=s[:,:,2].min(),s[:,:,2].max();zz=zlo+(zhi-zlo)*U;ring=[]
        for z in zz:
            pts=intersect(s,2,float(np.clip(z,zlo+1e-6,zhi-1e-6)));width=max(abs(pts[:,0]));ring.append([width,y,z])
        rings.append(np.array(ring))
    for i in range(len(Y)-1):
        a,b=rings[i],rings[i+1]
        for j in range(len(U)-1):
            q=np.array([b[j+1],b[j+1]*[-1,1,1],a[j+1],a[j+1]*[-1,1,1],b[j],b[j]*[-1,1,1],a[j],a[j]*[-1,1,1]])
            put(q,'尾舵叶','升降舵与尾舵')
    roundpart([0,-1.54,-43.95],.10,[0,-3.28,-43.95],.10,'舵轴连接','升降舵与尾舵')

def bilge():
    global current;current=1335;m=component(current);lo,hi=m.bounds[:,2];Z=np.unique(np.r_[lo,hi,m.vertices[:,2]]);Z=np.sort(Z)
    # Source 60-triangle mesh uses only a handful of longitudinal shape stations.
    keep=[Z[0]]
    for z in Z[1:]:
        if z-keep[-1]>.08:keep.append(z)
    if hi-keep[-1]>.001:keep.append(hi)
    rings=[]
    for z in keep:
        s=cuts(m,2,float(np.clip(z,lo+1e-5,hi-1e-5)));xy=s[:,:,:2].reshape(-1,2);c=xy.mean(0);_,_,vh=np.linalg.svd(xy-c,full_matrices=False);axis=vh[0]
        if axis[0]<0:axis=-axis
        normal=np.array([-axis[1],axis[0]]);t=(xy-c)@axis;n=(xy-c)@normal
        inner=t.min()-.045;outer=t.max();nl,nh=n.min(),n.max()
        q=np.array([c+axis*outer+normal*nh,c+axis*inner+normal*nh,c+axis*outer+normal*nl,c+axis*inner+normal*nl]);q=np.c_[q,np.full(4,z)]
        rings.append(q)
    for a,b in zip(rings,rings[1:]):
        v=np.r_[b,a]
        if N.volume(v,N.F)<0:v=v[[1,0,3,2,5,4,7,6]]
        for side in (1,-1):
            vv=v.copy()
            if side<0:vv=vv*[-1,1,1];vv=vv[[1,0,3,2,5,4,7,6]]
            put(vv,'舭龙骨','舭龙骨')

def shafts():
    global current
    for current in (850,1165,847):
        m=component(current);lo,hi=m.bounds[:,2];fractions=np.array([0,.30,.65,1.]) if current==850 else (np.array([0,.75,1.]) if current==847 else np.array([0,1.]))
        stations=lo+(hi-lo)*fractions;rings=[]
        samples=[]
        for frac in [.05,.15,.3,.5,.65,.85]:
            zz=lo+(hi-lo)*frac;s=cuts(m,2,zz);xy=s[:,:,:2].reshape(-1,2)
            samples.append([zz,*((xy.max(0)+xy.min(0))/2),(np.ptp(xy[:,0])+np.ptp(xy[:,1]))/4])
        samples=np.array(samples);coef=np.polyfit(samples[:,0],samples[:,1:3],1)
        for z in stations:
            frac=(z-lo)/(hi-lo)
            if current in (1165,847):
                center=np.polyval(coef,z)
                radius=float(np.median(samples[:,3]))
                if current==847 and frac>.95:radius=.12
            else:
                center=np.array([np.interp(z,samples[:,0],samples[:,k]) for k in (1,2)])
                radius=float(np.interp(z,samples[:,0],samples[:,3]))
            rings.append((np.r_[center,z],float(radius)))
        for (a,ra),(b,rb) in zip(rings,rings[1:]):
            for side in (1,-1):roundpart(a*[side,1,1],ra,b*[side,1,1],rb,'推进轴与轴套','推进轴与轴套')
    # The small aft hub continues to the source propeller plane. Blades omitted.
    current=1768
    for side in (1,-1):
        roundpart([1.7394*side,-2.57534,-41.62],.18,[1.7394*side,-2.57534,-42.62],.10,'桨毂外形','推进轴与轴套')

plane(988,True);plane(46,False);rudder();bilge();shafts()
pg=ship.find('partGroups')
for name,ids in groups.items():E.SubElement(pg,'group',name=name,hotkey=str(len(pg)+1),primary=str(ids[0]),ids=','.join(map(str,ids)))
ship.set('description','射水鱼 V1 | OBJ ×15 原生船体、甲板、升降舵、尾舵、舭龙骨与轴系外形 | 不含舰桥武器 | 离线检查')
E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(metadata+rows,ensure_ascii=False,indent=2),'utf-8')
report=dict(appendage_parts=len(rows),groups={k:len(v) for k,v in groups.items()},total_parts=len(ship.findall('part')),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),limitations='Static native geometry only; planes/propeller hubs have no automatic control or propulsion. No propeller blades.',root_extensions_m=dict(aft_planes=.09,bilge_keels=.045),game_runtime_test=False)
(D/'appendages_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
