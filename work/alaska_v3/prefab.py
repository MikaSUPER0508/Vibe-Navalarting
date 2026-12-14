from pathlib import Path
import json
import os
import sys

from survey import D,np

sys.path.insert(0,str(D/"deps"))
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler


def vec(a):
    return np.array([a.x,a.y,a.z],float)


def mat(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def extract():
    data=Path(os.environ.get("NAVALART_DATA","D:/Steam/steamapps/common/NavalArt/NavalArt_Data"))
    env=UnityPy.load(str(data/"globalgamemanagers"),str(data/"resources.assets"))
    resources=next(p.read().m_Container for p in env.objects if p.type.name=="ResourceManager")
    triangles=[]
    meshes=[]

    def walk(node,basis,origin,is_root=False):
        if not node.m_IsActive:
            return
        cs=[c.component.deref() for c in node.m_Component if c.component]
        trs=next(c.read() for c in cs if c.type.name=="Transform")
        if not is_root:
            origin=origin+basis@vec(trs.m_LocalPosition)
            basis=basis@mat(trs.m_LocalRotation)@np.diag(vec(trs.m_LocalScale))
        if any(c.type.name=="MeshRenderer" and c.read().m_Enabled for c in cs):
            for c in cs:
                if c.type.name!="MeshFilter":
                    continue
                m=c.read().m_Mesh
                if not m:
                    continue
                mesh=m.read()
                mh=MeshHandler(mesh)
                mh.process()
                points=np.asarray(mh.m_Vertices)@basis.T+origin
                fs=[face for group in mh.get_triangles() for face in group]
                tri=points[np.asarray(fs)]
                meshes.append({"object":node.m_Name,"mesh":mesh.m_Name,"minimum":points.min(0).tolist(),
                               "maximum":points.max(0).tolist(),"offset":origin.tolist(),"triangles":len(fs)})
                triangles.append(tri)
        for child in trs.m_Children:
            walk(child.read().m_GameObject.read(),basis,origin)

    catalog={}
    all_tri={}
    for part in (255,192,249,302):
        meshes.clear()
        triangles.clear()
        root=next(p.read() for n,p in resources if n==f"parts/{part}")
        walk(root,np.eye(3),np.zeros(3),True)
        catalog[str(part)]=meshes.copy()
        all_tri[str(part)]=np.concatenate(triangles)
    print(json.dumps(catalog,ensure_ascii=False,indent=2))
    np.savez_compressed(D/"weapon_preview.npz",**all_tri)
    (D/"weapon_mesh.json").write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    extract()
