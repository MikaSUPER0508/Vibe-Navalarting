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
    selected=[1293,1294,1295,318,315,1051,796,794,539,1270,1042,1064,1065,1099,264,970,971,972,1036,1037,54,184,313,345,1515,1530,1557,717,311,797,792,892,310,786,817,821,825,346,350,352,351,731,732,789,1074,1079,1080,1081,1252,1275,1299,1300,1301,1148]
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








