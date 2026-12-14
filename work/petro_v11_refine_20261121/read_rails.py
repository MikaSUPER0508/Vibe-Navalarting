from pathlib import Path
import sys
import json
import hashlib

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'_read_assets'))
sys.path.append(r'D:\GPT\2026-10-28\navalart-na-3000-vanguard-napoli-prussia\work\pylibs')
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

GAME=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
ASSETS=GAME/'resources.assets'
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(ASSETS))
requested={str(n) for n in range(800,816)}|{'6','894','1194','228','175'}
found={}
for ob in env.objects:
    if ob.type.name=='ResourceManager':
        data=ob.read()
        for name,ptr in data.m_Container:
            k=name.rsplit('/',1)[-1]
            if k in requested and name.lower().startswith('parts/'):
                try:
                    found[k]=ptr.read()
                except Exception as exc:
                    print('unresolved',name,repr(exc))
print('prefabs via resource manager',list(found))
if set(found)!=requested:
    for ob in env.objects:
        if ob.type.name!='GameObject':continue
        # A GameObject peek reads the serialized name without reading all assets.
        name=ob.peek_name()
        if name in requested and name not in found:
            found[name]=ob.read()
            print(name,ob.path_id)
assert set(found)==requested, sorted(requested-set(found))

def vector(x):
    return np.array([x.x,x.y,x.z],float)

def matrix(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def get_components(go):
    return [(ptr.type.name,ptr.read()) for ptr in (x.component for x in go.m_Component)
            if ptr and ptr.type.name in ('Transform','MeshFilter','BoxCollider')]

def recurse(go, R=np.eye(3), o=np.zeros(3), root=False):
    components=get_components(go)
    transform=next(v for k,v in components if k=='Transform')
    if not root:
        o,R=o+R@vector(transform.m_LocalPosition),R@matrix(transform.m_LocalRotation)@np.diag(vector(transform.m_LocalScale))
    result=[]
    for k,c in components:
        if k=='BoxCollider':
            print('  collider',go.m_Name,vector(c.m_Center),vector(c.m_Size))
        if k!='MeshFilter' or not c.m_Mesh:continue
        mesh=c.m_Mesh.read();handler=MeshHandler(mesh);handler.process()
        vertices=np.array(handler.m_Vertices)@R.T+o
        print('  bounds',go.m_Name,mesh.m_Name,len(vertices),vertices.min(0),vertices.max(0))
        triangles=np.array([f for sub in handler.get_triangles() for f in sub],int)
        if np.linalg.det(R)<0:triangles=triangles[:,[0,2,1]]
        result.append((vertices,triangles))
    for child in transform.m_Children:
        result.extend(recurse(child.read().m_GameObject.read(),R,o))
    return result

records={}
cache={}
for k,go in sorted(found.items(),key=lambda kv:int(kv[0])):
    print('id',k,go.m_Name)
    vv=recurse(go,root=True)
    vertices=np.concatenate([v for v,_ in vv])
    ff=[];offset=0
    for v,f in vv:
        ff.append(f+offset)
        offset+=len(v)
    cache['v'+k]=vertices
    cache['f'+k]=np.concatenate(ff)
    lo=vertices.min(0);hi=vertices.max(0)
    records[k]=dict(minimum=lo.tolist(),maximum=hi.tolist(),length_along_z=float(hi[2]-lo[2]),
                    model_height=float(hi[1]-lo[1]),width_x=float(hi[0]-lo[0]))
(D/'rail_prefab_measurements.json').write_text(json.dumps(dict(asset=str(ASSETS),measurements=records),indent=2),'utf8')
np.savez_compressed(D/'local_native_preview_mesh.npz',**cache)
