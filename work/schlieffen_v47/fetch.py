from pathlib import Path
import json
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

OUT=Path(__file__).parent
GAME=Path("D:/Steam/steamapps/common/NavalArt/NavalArt_Data")

def vec(v):
    return np.array([v.x,v.y,v.z])

def matrix(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def walk(node,m,o,root=False):
    if not node.m_IsActive:
        return
    cs=[c.component.deref() for c in node.m_Component if c.component]
    t=next(c.read() for c in cs if c.type.name=="Transform")
    if not root:
        o=o+m@vec(t.m_LocalPosition)
        m=m@matrix(t.m_LocalRotation)@np.diag(vec(t.m_LocalScale))
    if any(c.type.name=="MeshRenderer" and c.read().m_Enabled for c in cs):
        for c in cs:
            if c.type.name=="MeshFilter" and (ref:=c.read().m_Mesh):
                mh=MeshHandler(ref.read()); mh.process()
                v=np.asarray(mh.m_Vertices)@m.T+o
                f=np.array([f for group in mh.get_triangles() for f in group],dtype=int)
                if len(f):
                    yield v[f]
    for child in t.m_Children:
        yield from walk(child.read().m_GameObject.read(),m,o)

def run():
    env=UnityPy.load(str(GAME/"globalgamemanagers"),str(GAME/"resources.assets"))
    resources=dict(next(obj.read().m_Container for obj in env.objects if obj.type.name=="ResourceManager"))
    selected=(1063,1064,1065,1066,1067,1099,1100,1101,318,1245,314,1252,1036,1037,39,1270,794,797,1051,313,666,970,971,972,973,539,88,172,174)
    result={}
    inventory={}
    for i in selected:
        key=f"parts/{i}"
        if key not in resources:
            continue
        root=resources[key].read()
        arrays=list(walk(root,np.eye(3),np.zeros(3),True))
        if not arrays:
            continue
        f=np.concatenate(arrays)
        result[str(i)]=f
        pc=f.reshape(-1,3)
        counts={}
        for axis in range(3):
            counts[axis]=np.unique(np.abs(pc[:,axis]).round(3),return_counts=True)[0].size
        print(i,root.m_Name,len(f),pc.min(0).round(3).tolist(),pc.max(0).round(3).tolist(),counts)
        inventory[str(i)]=dict(name=root.m_Name,points=len(f),lo=pc.min(0).tolist(),hi=pc.max(0).tolist())
    np.savez_compressed(OUT/"stock.npz",**result)
    (OUT/"stock.json").write_text(json.dumps(inventory,indent=2),encoding="utf8")

if __name__=="__main__":
    run()


