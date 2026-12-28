"""Extract prefab-local static geometry; requires UnityPy only for extraction."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler

def xyz(v):
    return np.array([v.x,v.y,v.z],dtype=float)

def trs(t):
    q=t.m_LocalRotation
    x,y,z,w=q.x,q.y,q.z,q.w
    r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    m=np.eye(4)
    m[:3,:3]=r@np.diag(xyz(t.m_LocalScale))
    m[:3,3]=xyz(t.m_LocalPosition)
    return m

def export(game,out,build_id):
    source=Path(game)/"NavalArt_Data/resources.assets"
    out=Path(out);(out/"meshes").mkdir(parents=True,exist_ok=True)
    env=UnityPy.load(str(source),str(Path(game)/"NavalArt_Data/globalgamemanagers"))
    manager=next(o.read() for o in env.objects if o.type.name=="ResourceManager")
    resources=dict(manager.m_Container)
    result={}
    for pid in range(1670):
        key=f"parts/{pid}"
        if key not in resources:
            result[str(pid)]=dict(status="missing_prefab")
            continue
        arrays={};nodes=[];issues=[]
        def walk(go,parent,path,active=True):
            comps=[c.component.deref() for c in go.m_Component if c.component]
            transform=next(c.read() for c in comps if c.type.name=="Transform")
            matrix=np.eye(4) if path=="root" else parent@trs(transform)
            active=active and go.m_IsActive
            record=dict(name=go.m_Name,path=path,source_local_trs=trs(transform).tolist(),matrix=matrix.tolist(),active=bool(active),colliders=[])
            renderers=[c.read() for c in comps if c.type.name=="MeshRenderer"]
            enabled=active and any(r.m_Enabled for r in renderers)
            for c in comps:
                name=c.type.name
                if name=="SkinnedMeshRenderer":
                    issues.append(path+":skinned_mesh_not_baked")
                if "Collider" in name:
                    obj=c.read()
                    detail=dict(type=name,enabled=bool(getattr(obj,"m_Enabled",True)))
                    for attr in ("m_Center","m_Size"):
                        v=getattr(obj,attr,None)
                        if v is not None:detail[attr]=xyz(v).tolist()
                    for attr in ("m_Radius","m_Height","m_Direction","m_IsTrigger"):
                        v=getattr(obj,attr,None)
                        if v is not None:detail[attr]=v
                    record["colliders"].append(detail)
                if name not in ("MeshFilter","MeshCollider"):continue
                obj=c.read();ref=getattr(obj,"m_Mesh",None)
                if not ref:continue
                try:
                    h=MeshHandler(ref.read());h.process()
                    vertices=np.asarray(h.m_Vertices,dtype=float)
                    faces=np.asarray([f for group in h.get_triangles() for f in group],dtype=np.int64).reshape(-1,3)
                    if not len(faces):continue
                    transformed=vertices@matrix[:3,:3].T+matrix[:3,3]
                    if np.linalg.det(matrix[:3,:3])<0:faces=faces[:,[0,2,1]]
                    if not np.isfinite(transformed).all() or faces.min()<0 or faces.max()>=len(vertices):
                        raise ValueError("invalid geometry")
                    prefix=f"mesh{len([k for k in arrays if k.endswith('_vertices')])}"
                    arrays[prefix+"_vertices"]=transformed
                    arrays[prefix+"_faces"]=faces
                    record.setdefault("meshes",[]).append(dict(key=prefix,kind="render" if name=="MeshFilter" else "collider",
                        enabled=bool(enabled if name=="MeshFilter" else active and getattr(obj,"m_Enabled",True)),
                        vertices=len(vertices),triangles=len(faces),mesh_path_id=ref.path_id))
                except Exception as e:issues.append(path+":"+name+":"+str(e))
            nodes.append(record)
            for j,child in enumerate(transform.m_Children):
                walk(child.read().m_GameObject.read(),matrix,path+"/"+str(j),active)
        try:
            walk(resources[key].read(),np.eye(4),"root")
            file=out/"meshes"/f"{pid:04d}.npz"
            if arrays:np.savez_compressed(file,**arrays)
            result[str(pid)]=dict(status="exported" if arrays else "no_static_mesh",file="meshes/"+file.name if arrays else None,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest() if arrays else None,nodes=nodes,issues=issues)
        except Exception as e:
            result[str(pid)]=dict(status="error",issues=[str(e)])
        if pid%100==0:print(pid,flush=True)
    index=dict(schema=1,game_build=build_id,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        coordinates="prefab root local frame; root asset placement TRS excluded, descendant TRS applied; metres",
        parts=result,limitations=["static/rest-pose meshes only","primitive colliders described, not tessellated","runtime deformation and motion not baked"])
    (out/"geometry-index.json").write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf8")
    print({s:sum(r["status"]==s for r in result.values()) for s in {r["status"] for r in result.values()}},flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("game");p.add_argument("out");p.add_argument("--build-id",required=True);a=p.parse_args();export(a.game,a.out,a.build_id)

