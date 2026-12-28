"""Load exported prefab geometry without Unity or game installation."""
from functools import lru_cache
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from native_geometry import mesh, rotation

@lru_cache(maxsize=4)
def _index(path, mtime_ns, size):
    return json.loads(Path(path).read_text(encoding="utf8"))

def load(root, part_id, kind="render", include_disabled=False):
    root=Path(root)
    path=root/"geometry-index.json"
    stat=path.stat()
    index=_index(str(path.resolve()),stat.st_mtime_ns,stat.st_size)
    entry=index["parts"][str(part_id)]
    if not entry.get("file"):
        raise ValueError("No static mesh: "+entry["status"])
    path=(root/entry["file"]).resolve()
    if root.resolve() not in path.parents:
        raise ValueError("mesh path escapes dataset")
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry["sha256"]:
        raise ValueError("mesh checksum mismatch")
    vertices=[];faces=[];offset=0
    with np.load(path,allow_pickle=False) as data:
        for node in entry["nodes"]:
            for item in node.get("meshes",[]):
                if item["kind"]!=kind or not (include_disabled or item["enabled"]):continue
                v=data[item["key"]+"_vertices"]
                f=data[item["key"]+"_faces"]
                if v.ndim!=2 or v.shape[1]!=3 or f.ndim!=2 or f.shape[1]!=3 or not np.isfinite(v).all():
                    raise ValueError("invalid mesh arrays")
                if not len(f) or f.min()<0 or f.max()>=len(v):
                    raise ValueError("invalid face indices")
                vertices.append(v);faces.append(f+offset);offset+=len(v)
    if not vertices:raise ValueError("No requested mesh; primitive colliders require separate construction")
    return np.concatenate(vertices),np.concatenate(faces),entry

def from_part(root, part, kind="render"):
    pid=int(part.get("id"))
    if pid in (0,701):
        if kind!="render":raise ValueError("procedural collider not implemented")
        v,f=mesh(part)
        return v,f,{"status":"procedural_0_701","issues":[]}
    if pid in (251,1669):
        raise ValueError("runtime geometry not implemented by this loader")
    v,f,entry=load(root,pid,kind)
    def vec(tag,default):
        e=part.find(tag)
        return np.array([float(e.get(k,default)) if e is not None else default for k in "xyz"])
    scale=vec("scale",1);position=vec("position",0)
    if not np.isfinite(scale).all() or not np.isfinite(position).all() or np.any(abs(scale)<1e-12):
        raise ValueError("invalid part transform")
    r=rotation(part.find("rotation")) if part.find("rotation") is not None else np.eye(3)
    v=(v*scale)@r.T+position
    if np.prod(scale)<0:f=f[:,[0,2,1]]
    if not np.isfinite(v).all():raise ValueError("nonfinite world mesh")
    return v,f,entry

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument("--id",type=int)
    source.add_argument("--save",type=Path)
    p.add_argument("--instance",type=int)
    p.add_argument("--kind",choices=["render","collider"],default="render")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.save:
        nodes=ET.parse(a.save).findall("ship/part")
        found=[x for x in nodes if x.get("instanceId")==str(a.instance)]
        if len(found)!=1:p.error("instance must identify one direct-ship part")
        v,f,e=from_part(a.root,found[0],a.kind)
    else:v,f,e=load(a.root,a.id,a.kind)
    np.savez_compressed(a.out,vertices=v,faces=f)
    print(json.dumps(dict(passed=True,vertices=len(v),triangles=len(f),min=v.min(0).tolist(),max=v.max(0).tolist(),
        kind=a.kind,issues=e.get("issues",[]),game_runtime_test=False),ensure_ascii=False))

if __name__=="__main__":
    main()
