from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from zipfile import ZipFile
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
V10=PROJECT/"work/schlieffen_v10_fair_hull"
PATH=V10/"Source.obj"
ARCHIVE=Path("E:/施里芬.zip")

def trilon():
    out=HERE/"reference.npz"
    if out.exists():
        return dict(np.load(out))
    materials={}
    with ZipFile(ARCHIVE) as archive:
        m=archive.read(next(x for x in archive.namelist() if x.endswith(".mtl"))).decode("utf-8-sig")
        for group in m.split("newmtl ")[1:]:
            lines=group.splitlines()
            tex=next((line.split("/")[-1] for line in lines if line.startswith("map_Kd ")), "")
            materials[lines[0].strip()]=tex
    types={}
    vertices=[]
    panels=defaultdict(list)
    with PATH.open(encoding="utf-8-sig") as file:
        obj=material=""
        for s in file:
            if s.startswith("v "):
                vertices.append(list(map(float,s.split()[1:4])))
            elif s.startswith("o "):
                obj=s[2:].strip()
            elif s.startswith("usemtl "):
                material=s[7:].strip()
            elif s.startswith("f ") and obj.startswith(("gsb038","ggm126","ggs098","ggs003","ggs004","gga044","ggt014","gm065")):
                face=[int(v.split("/")[0])-1 for v in s.split()[1:]]
                for a,b in zip(face[1:-1],face[2:]):
                    panels[(obj,material)].append((face[0],a,b))
    v=np.asarray(vertices)*15.
    arrays={}
    for k,((obj,material),fs) in enumerate(panels.items()):
        label=f"{obj}__{k}"
        arrays[label]=v[fs]
        types[label]=materials.get(material,"")
    np.savez_compressed(out,**arrays)
    (HERE/"source_materials.json").write_text(json.dumps(types,ensure_ascii=False,indent=2),encoding="utf8")
    return arrays

def named(data,prefix):
    return np.concatenate([v for k,v in data.items() if k.startswith(prefix)])

def plane_regions(t,y,tol=.012):
    q=t[np.abs(t[:,:,1]-y).max(1)<tol]
    q=q[np.abs(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])[:,1])>.010]
    if not len(q):
        return []
    b=unary_union([Polygon(x[:,[0,2]]) for x in q]).buffer(.002).buffer(-.002)
    return [s for s in getattr(b,"geoms",[b]) if s.area>.18]

def basic():
    data=trilon()
    mat=json.loads((HERE/"source_materials.json").read_bytes())
    for k,t in data.items():
        if not k.startswith(("gsb038","gg")):
            continue
        v=t.reshape(-1,3)
        if k.startswith("gg"):
            print(k.split("__")[0],len(t),np.round(v.min(0),3),np.round(v.max(0),3))
        else:
            print(k,len(t),np.round(v.min(0),3),np.round(v.max(0),3),mat.get(k))
    for s in ("midfront","midback"):
        t=named(data,"gsb038_schlieffen_1944_"+s)
        y=t[:,:,1].mean(1)
        h=np.abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1])
        flat=(np.ptp(t[:,:,1],axis=1)<.014)&(h>.015)&(y>8.13)
        for elev in sorted(set(y[flat].round(2))):
            if np.sum(h[flat&(abs(y-elev)<.006)])*.5>1.15:
                p=[(round(q.area,2),list(np.round(q.bounds,2))) for q in plane_regions(t,elev) if q.area>.6]
                print("planes",s,elev,p[:24])

if __name__=="__main__":
    basic()

