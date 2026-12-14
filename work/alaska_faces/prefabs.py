from pathlib import Path
import json
import os
import sys

HERE=Path(__file__).resolve().parent
STAGE=HERE.parent/"alaska_v3"
sys.path.insert(0,str(STAGE))
from prefab import UnityPy, MeshHandler, mat, np, vec

TYPES=(28,275,278,279,282,306,809,810,811,1041)


def extract():
    path=Path(os.environ.get("NAVALART_DATA","D:/Steam/steamapps/common/NavalArt/NavalArt_Data"))
    env=UnityPy.load(str(path/"globalgamemanagers"),str(path/"resources.assets"))
    stock=dict(next(o.read().m_Container for o in env.objects if o.type.name=="ResourceManager"))
    summary={}
    triangles={}
    for key in TYPES:
        triangles[str(key)]=[]
        summary[str(key)]=[]

        def walk(go,r,t,root=False):
            if not go.m_IsActive:
                return
            cs=[n.component.deref() for n in go.m_Component if n.component]
            tr=next(n.read() for n in cs if n.type.name=="Transform")
            if not root:
                t=t+r@vec(tr.m_LocalPosition)
                r=r@mat(tr.m_LocalRotation)@np.diag(vec(tr.m_LocalScale))
            if any(c.type.name=="MeshRenderer" and c.read().m_Enabled for c in cs):
                for c in cs:
                    if c.type.name!="MeshFilter" or not (mp:=c.read().m_Mesh):
                        continue
                    m=mp.read()
                    mh=MeshHandler(m)
                    mh.process()
                    pp=np.asarray(mh.m_Vertices)@r.T+t
                    f=np.array([s for gg in mh.get_triangles() for s in gg])
                    triangles[str(key)].append(pp[f])
                    summary[str(key)].append(dict(name=go.m_Name,mesh=m.m_Name,
                        count=len(f),minimum=pp.min(0).tolist(),maximum=pp.max(0).tolist()))
            for ch in tr.m_Children:
                walk(ch.read().m_GameObject.read(),r,t)

        walk(stock[f"parts/{key}"].read(),np.eye(3),np.zeros(3),True)
        triangles[str(key)]=np.concatenate(triangles[str(key)])
    original=np.load(STAGE/"weapon_preview.npz")
    for key in original.files:
        triangles[key]=original[key]
    np.savez_compressed(HERE/"stock.npz",**triangles)
    (HERE/"stock_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:summary[k] for k in ("278","279","282","306")},ensure_ascii=False,indent=2))


if __name__=="__main__":
    extract()
