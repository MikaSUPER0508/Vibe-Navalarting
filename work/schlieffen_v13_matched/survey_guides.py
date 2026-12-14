import re
import zipfile
from collections import defaultdict
import numpy as np
from base import HERE, PROJECT

with zipfile.ZipFile("E:/施里芬.zip") as z:
    mtl=z.read(next(i for i in z.namelist() if i.endswith(".mtl"))).decode("utf8")
    obj=z.read(next(i for i in z.namelist() if i.endswith(".obj"))).decode("utf8")
aliases={}
for chunk in mtl.split("newmtl ")[1:]:
    name=chunk.splitlines()[0].strip()
    match=re.search(r"map_Kd .*?/(.*?)(?:_a_|\.jpg|\.png)",chunk)
    if match:
        aliases[name]=match.group(1)
vertices=[]
parts=defaultdict(list)
mat=objname=gp=None
for line in obj.splitlines():
    if line.startswith("v "):
        vertices.append([float(a)*15 for a in line.split()[1:]])
    elif line.startswith("o "):
        objname=line[2:]
    elif line.startswith("g "):
        gp=line[2:]
    elif line.startswith("usemtl "):
        mat=aliases.get(line[7:])
    elif line.startswith("f ") and (mat and ("firelead" in mat or "bollard" in mat or "cleat" in mat)):
        f=[int(tok.split("/")[0]) for tok in line.split()[1:]]
        for k in range(1,len(f)-1):
            parts[(mat,gp,objname)].append((f[0],f[k],f[k+1]))
points=np.asarray(vertices)
data={}
for (m,g,o),f in parts.items():
    f=np.asarray(f)
    tri=points[np.where(f<0,f,f-1)]
    data[m+"__"+o]=tri
    v=tri.reshape(-1,3)
    print(m,g,o,len(tri),v.min(0).round(3),v.max(0).round(3),v.mean(0).round(3))
np.savez_compressed(HERE/"source_guides.npz",**data)
f=np.load(PROJECT/"work/alaska_v35/stock.npz")
print('key', [x for x in f.files if any(n in x for n in ('538','1099','1100','1101'))])
for i in (538,1099,1100,1101):
    v=f[f"v{i}"]
    print("native",i,len(v),v.min(0),v.max(0))

