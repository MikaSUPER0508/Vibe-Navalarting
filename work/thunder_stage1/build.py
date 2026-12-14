from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, sys
import xml.etree.ElementTree as E
import numpy as np
from study import D, V, data

from meshops import compact,normal,unit,simplify,pair_faces,inward_offsets,merge_straight_strips,jacobian_min
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as N

C=np.load(D/'components.npz')
OUT=D.parents[1]/'outputs'/'雷暴_第一阶段'
OUT.mkdir(parents=True,exist_ok=True)
HULL='788994'
DECK='535F67'
IRON='454D52'
DARK='4A565E'
HULL_KEYS=['stern0','midback0','midfront1','bow0']
RIMS=['stern7','stern9','stern14','stern15','stern42','stern43','midback6','midback7','midfront6','midfront7','bow16','bow17']
ANCHOR_L=[8,23,25,50,52,63,220,241,242]
ANCHOR_R=[7,22,24,49,51,62,221,240,243]
qa={}; meta={}

def faces(keys):
    return np.concatenate([C[k] for k in keys])

def xmlsha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def origin_xml(title,description):
    root=E.Element('root')
    ship=E.SubElement(root,'ship',author='11596',description=title+'｜'+description,
                      alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
    return root,ship

class Ship:
    def __init__(self,title,description):
        self.title=title
        self.root,self.ship=origin_xml(title,description)
        self.groups=defaultdict(list)
        self.metadata=[]

    def add(self,part,group,source):
        self.ship.append(part)
        self.groups[group].append(int(part.get('instanceId')))
        self.metadata.append({'group':group,'source':source})

    @property
    def next_id(self):
        return len(self.ship)+1

    def wedge(self,ext,inner,group,source,col):
        assert len(ext) in (3,4)
        if len(ext)==3:
            # Preserve a true triangular boundary without coincident corners.
            a,b,c=ext; i,j,k=inner
            ext=np.array([a,b,(a+c)/2,c])
            inner=np.array([i,j,(i+k)/2,k])
        v=np.concatenate([ext,inner])
        part=N.make_vertex_hull(self.next_id,v,color=col,armor=12,decimals=6)
        self.add(part,group,source)

    def round(self,a,b,ra,rb,group,source,col=HULL):
        p=N.make_round_hull(self.next_id,a,ra,b,rb,color=col,armor=12,decimals=6)
        self.add(p,group,source)

    def finish(self):
        groups=E.SubElement(self.ship,'partGroups')
        for j,(name,ids) in enumerate(self.groups.items(),1):
            E.SubElement(groups,'group',name=name,hotkey=str(j%10),primary=str(ids[0]),ids=','.join(map(str,ids)))
        E.indent(self.root)
        p=OUT/(self.title+'.na')
        E.ElementTree(self.root).write(p,encoding='utf-8',xml_declaration=True)
        print(p.name,len(self.metadata), {k:len(v) for k,v in self.groups.items()},flush=True)
        meta[p.name]=self.metadata
        return p

def label_hull(p,f):
    t=p[f]; h=t.mean(1); n=unit(normal(t))
    y=h[:,1];z=h[:,2]
    threshold=np.interp(z,[-68,-46,-1,23,27,38.99,39.001,48,58,64,68.4],
                        [2.52,3.17,3.17,3.17,3.17,3.9,3.9,4.3,4.97,5.49,5.74])
    labels=np.where((n[:,1]>.64)&(y>threshold),'甲板','船体外壳')
    # Keep the sloped walls and floor of the anchor recess on the hull side.
    recess=(z>59.7)&(z<63.4)&(abs(h[:,0])>1.)&(y<5.22)
    labels[recess]='船体外壳'
    return labels

def label_upper(p,f):
    t=p[f]
    return np.where(unit(normal(t))[:,1]>.84,'deck','wall')

def jac_check(v, n_ext):
    # Both corresponding triangles must retain their orientation in the inner skin.
    if len(v)==6:
        return min(np.dot(unit(normal(v[:3])),n_ext[0]),
                   np.dot(unit(normal(v[3:])),n_ext[0]))>.30
    return np.min(np.einsum('ij,ij->i',
        unit(normal(v[4:][[[0,1,2],[2,1,3]]])),n_ext))>.30

def surface(ship,keys,group,col,depth,tol=0,lock=None,labels_fn=None,expected_faces=0,select=None,reverse=True,vertical=False):
    fs=faces(keys)
    if select is not None:
        fs=fs[select(V[fs])]
    if reverse: fs=fs[:,::-1]
    p,f,_=compact(V,fs)
    labels=np.full(len(f),group) if labels_fn is None else labels_fn(p,f)
    count0=len(f)
    if tol:
        locked=np.zeros(len(p),bool) if lock is None else lock(p)
        f,labels=simplify(p,f,labels,locked,tol,expected_faces)
    units=pair_faces(p,f,labels)
    if group=='甲板凸起':
        units=merge_straight_strips(p,units)
    offsets=inward_offsets(p,f,depth)
    if vertical: offsets[:]=[0,-depth,0]
    fixed=0
    made=0
    def put(ids,label,ix):
        nonlocal fixed,made
        ext=p[ids]
        n_ext=unit(normal(ext[:3]))[None,:]
        if len(ids)==4:
            n_ext=np.concatenate([n_ext,unit(normal(ext[[2,1,3]]))[None,:]])
        inward=offsets[ids].copy()
        faces_for_vertex=[[0],[0,1],[0,1],[1]] if len(ids)==4 else [[0],[0],[0]]
        for j,touch in enumerate(faces_for_vertex):
            if np.max(n_ext[touch]@inward[j])>-max(depth*.035,.00025):
                inward[j]=-depth*unit(n_ext[touch].sum(0))
        if not jac_check(np.r_[ext,ext+inward],n_ext) or jacobian_min(ext,ext+inward)<-1e-8:
            inward[:]=-min(depth,.045)*unit(n_ext.sum(0)); fixed+=1
        if jacobian_min(ext,ext+inward)<-1e-8 and len(ids)==4:
            for i in ix:put(f[i].tolist(),label,(i,))
            return
        if group=='船体外壳':
            part_group='舷侧锚窝' if label!='甲板' and (ext[:,2].min()>=58.5 and ext[:,2].max()<=64.2 and ext[:,1].min()>=2.55 and ext[:,1].max()<=5.32) else label
        else:
            part_group=group
        color=DECK if label in ('甲板','deck','甲板凸起') else col
        try:
            ship.wedge(ext,ext+inward,part_group,'+'.join(keys),color)
            made+=1
        except ValueError:
            if len(ids)==4:
                for i in ix:put(f[i].tolist(),label,(i,))
            else:raise
    for ids,label,ix in units:put(ids,label,ix)
    info={'source_faces':count0,'surface_faces':len(f),'pieces':made,'offset_fallback':fixed}
    qa['+'.join(keys)]=info
    print(group,','.join(keys),info,flush=True)

def top_faces(t):
    return unit(normal(t))[:,1]<-.63

def hull_lock(p):
    x,y,z=p.T
    # Preserve native ties at the modular bow/stern seams and the entire anchor area.
    stations=np.min(abs(z[:,None]-np.asarray([-45.4995,0,39])),axis=1)<.004
    return stations|((z>58.3)&(z<63.9)&(y>2.5))|(z>67.7)|(z<-66.7)

def capstan(ship,key,group,col):
    v=V[C[key]].reshape(-1,3); lo=v.min(0);hi=v.max(0)
    a=(lo+hi)/2;b=a.copy();a[1]=lo[1];b[1]=hi[1]
    r=(hi[0]-lo[0]+hi[2]-lo[2])/8
    ship.round(a,b,r,r,group,key,col)

def make_hull():
    ship=Ship('雷暴_船体','第一阶段，OBJ ×15，原坐标；船壳、同色甲板与凸缘、双舷锚窝与铁锚')
    surface(ship,HULL_KEYS,'船体外壳',HULL,.115,.215,hull_lock,label_hull,1010)
    for key in RIMS:
        surface(ship,[key],'甲板凸起',DECK,.10,.004,select=top_faces,vertical=True)
    for ids,group in [(ANCHOR_L,'左舷铁锚'),(ANCHOR_R,'右舷铁锚')]:
        surface(ship,[f'bow{i}' for i in ids],group,IRON,.014)
    for k in ('bow2','bow3'):
        capstan(ship,k,'舰艏绞盘',IRON)
    from upper import horizontal_section
    sonar=V[C['bow15']]
    rings=[]
    for y in (-5.556,-5.47,-5.217,-4.824):
        points=horizontal_section(sonar,y+(.001 if y<-4.825 else -.001))
        center=(points.max(0)+points.min(0))/2
        radius=float(np.mean(np.ptp(points,axis=0))/2)
        rings.append(([float(center[0]),y,float(center[1])],radius))
    for (a,ra),(b,rb) in zip(rings,rings[1:]):
        ship.round(a,b,ra,rb,'水下外形','bow15',HULL)
    return ship


def make_upper():
    from upper import block_layers,funnel,rod_from_source
    ship=Ship('雷暴_上层建筑毛胚-','第一阶段，OBJ ×15，与船体共用坐标；各层主体、双烟囱、平台和基座')
    tiers=[
        ('前部舰桥','midfront0',[3.56,5.985,7.797,8.45,9.42,10.393,11.985]),
        ('前部舰桥','midfront118',[10.485,13.018,15.743]),
        ('前桅及平台','midfront2',[14.48,15.74,15.793]),
        ('后部甲板室','midback1',[3.56,5.8,5.955,6.99]),
        ('后部甲板室','midback103',[5.942,8.235]),
        ('中央外伸平台','midback90',[3.437,3.646,5.901]),
        
        ('首尾甲板结构','stern12',[3.637,5.844]),
    ]
    for group,key,levels in tiers:
        block_layers(ship,V[C[key]],levels,group,key,HULL,DECK)
    surface(ship,['midfront5'],'前部舰桥',HULL,.068,.19,
            labels_fn=label_upper,expected_faces=50,select=lambda t:np.abs(unit(normal(t))[:,1])<.84)
    surface(ship,['bow1'],'首尾甲板结构',HULL,.085,.25,expected_faces=90,labels_fn=label_upper)
    def platform_deck(t):
        return top_faces(t)&(t[:,:,1].max(1)<6.06)
    surface(ship,['midback2'],'中央外伸平台',DECK,.15,.10,select=platform_deck,vertical=True)
    for key in ('midback74','midback75','midback76','midback77','midback101'):
        t=V[C[key]]
        lo=5.84 if key=='midback101' else float(t[:,:,1].min())
        hi=float(t[:,:,1].max())
        block_layers(ship,t,[lo,hi],'中央外伸平台',key,HULL,None)
    for key in ('midfront3','midback3'):
        funnel(ship,V[C[key]],key,HULL,DARK)
    for k in ('midfront436','midback278','midback290','midback291'):
        rod_from_source(ship,V[C[k]],k,'桅杆主体',HULL)
    for k in ['bow34','midfront98','stern41','midback65','midback66']:
        capstan(ship,k,'设备基座',HULL)
    return ship

def main():
    hull=make_hull()
    upper=make_upper()
    total=len(hull.metadata)+len(upper.metadata)
    print('TOTAL',total,flush=True)
    if total>2000 and '--diagnose' not in sys.argv:
        raise ValueError(f'Piece count {total} exceeds 2000')
    paths=hull.finish(),upper.finish()
    report={'source':'雷暴.obj','sha256':xmlsha(D/'雷暴.obj'),'transform':'[X,Y,Z]*15 about OBJ origin (m); shared native coordinates, +Z bow',
            'parts':{p.name:{'count':len(meta[p.name]),'sha256':xmlsha(p)} for p in paths},
            'components':qa,'total':total}
    (D/'manifest.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    (D/'pieces.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':
    main()






