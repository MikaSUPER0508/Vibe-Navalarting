import collections,csv,json,re,struct
from pathlib import Path
from functools import lru_cache
import UnityPy
import numpy as np
from UnityPy.helpers.MeshHelper import MeshHandler

g=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
out=Path(__file__).parent
e=UnityPy.load(str(g/'globalgamemanagers'),str(g/'resources.assets'))
rm=next(o.read().m_Container for o in e.objects if o.type.name=='ResourceManager')
with (g/'Localization/parts.csv').open(encoding='utf-8-sig',newline='') as f:
    names={r[0][1:]: r[1:3] for r in csv.reader(f) if r and re.fullmatch(r'n\d+',r[0]) and len(r)>=3}
@lru_cache(maxsize=None)
def script(file_id,path_id,file):
    return file.objects[path_id].read().m_ClassName if file_id==0 else None
def behavior(o):
    p=o.parse_as_object(check_read=False).m_Script
    return script(p.m_FileID,p.m_PathID,o.assets_file) or p.read().m_ClassName
def attr(o):
    b=o.get_raw_data()
    off=28
    def string():
        nonlocal off
        n=struct.unpack_from('<I',b,off)[0]
        assert n<len(b), (n,len(b))
        s=b[off+4:off+4+n].decode()
        off=(off+4+n+3)&~3
        return s
    string()
    off+=4
    id=struct.unpack_from('<i',b,off)[0]
    off+=4
    base,mod=string(),string()
    inv,fools,density,vol,weight,hp,year,cl,wtype,deck=struct.unpack_from('<iI4f4i',b,off)
    assert cl in range(8),(id,cl,b.hex())

    return dict(id=id,base=base,mod=mod,inventory=inv,seasonal=bool(fools),density=density,volume=vol,weight=weight,year=year,cl=cl,deck=deck)
def vec(a):
    return np.array([a.x,a.y,a.z],float)
def mat(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def inspect(go):
    result=[]
    def walk(go,basis=np.eye(3),origin=np.zeros(3),root=True,active=True):
        comps=[x.component.deref() for x in go.m_Component if x.component]
        tr=next((o.read() for o in comps if o.type.name in {'Transform','RectTransform'}),None)
        if tr is None: return
        if not root:
            origin=origin+basis@vec(tr.m_LocalPosition)
            basis=basis@mat(tr.m_LocalRotation)@np.diag(vec(tr.m_LocalScale))
        active=active and (root or bool(go.m_IsActive))
        result.append((go,comps,basis,origin,active))
        for ch in tr.m_Children:
            walk(ch.read().m_GameObject.read(),basis,origin,False,active)
    walk(go)
    return result
@lru_cache(maxsize=256)
def vertices(file,path):
    m=file.objects[path].read()
    mh=MeshHandler(m);mh.process()
    return np.asarray(mh.m_Vertices)
def measure(nodes):
    lows,highs,meshes,colliders,issues,boxes=[],[],[],set(),[],[]
    for go,comps,basis,origin,active in nodes:
        if not active:continue
        renderer=next((o for o in comps if o.type.name=='MeshRenderer'),None)
        for o in comps:
            kind=o.type.name
            if kind.endswith('Collider'):
                colliders.add(kind)
                if kind=='BoxCollider':
                    box=o.read()
                    c=vec(box.m_Center)
                    half=vec(box.m_Size)/2
                    center=basis@c+origin
                    ext=np.abs(basis)@half
                    boxes.append([go.m_Name,bool(box.m_Enabled),(center-ext).round(6).tolist(),(center+ext).round(6).tolist()])
            if kind=='MeshFilter' and renderer is not None:
                m=o.read().m_Mesh
            elif kind=='SkinnedMeshRenderer':
                m=o.read().m_Mesh
            else: continue
            if not m: continue
            mr=m.deref()
            try:
                v=vertices(mr.assets_file,mr.path_id)
                if not len(v):continue
                v=v@basis.T+origin
                lows.append(v.min(axis=0))
                highs.append(v.max(axis=0))
                meshes.append(mr.peek_name())
            except Exception as exc:
                issues.append(f'{go.m_Name}: {type(exc).__name__} {exc}')
    return dict(lo=np.min(lows,axis=0).round(6).tolist() if lows else None,
                hi=np.max(highs,axis=0).round(6).tolist() if highs else None,
                meshes=sorted(set(meshes)),colliders=sorted(colliders),boxes=boxes,issues=issues)
rows=[]
for n,p in rm:
    if not n.startswith('parts/'): continue
    if p.type.name!='GameObject':
        rows.append(dict(path=n,kind=p.type.name))
        continue
    root=p.read()
    scripts=[(behavior(o),o) for c in root.m_Component if c.component for o in [c.component.deref()] if o.type.name=='MonoBehaviour']
    a=next((attr(o) for k,o in scripts if k=='PartAttribute'),None)
    if a is None:
        rows.append(dict(path=n,kind='no attr',prefab=root.m_Name,scripts=[k for k,o in scripts]))
        continue
    row=dict(path=n,prefab=root.m_Name,**a,name=names.get(root.m_Name,names.get(str(a['id']),['',''])),scripts=[k for k,o in scripts])
    if a['cl'] not in {1,4,5,7}:
        nodes=inspect(root)
        row['components']=dict(collections.Counter(behavior(o) for go,comps,*_ in nodes for o in comps if o.type.name=='MonoBehaviour'))
        if not any(k=='Module' or k.startswith(('Module_','Weapon_')) for k in row['components']):
            row.update(measure(nodes))
    rows.append(row)
(out/'raw.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print('raw',len(rows),'classes',collections.Counter(r.get('cl',r.get('kind')) for r in rows))
print('geometries',sum(r.get('lo') is not None for r in rows),'issues',sum(bool(r.get('issues')) for r in rows))
print('numeric mismatch',[(r['path'],r['id']) for r in rows if 'id' in r and r['path'].split('/')[-1].isdigit() and int(r['path'].split('/')[-1])!=r['id']][:30])
print('duplicate eligible',[(k,v) for k,v in collections.Counter(r['id'] for r in rows if 'lo' in r).items() if v>1])



