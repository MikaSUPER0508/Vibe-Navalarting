from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
import trimesh
d=np.load(D/'source_mesh.npz');v=d['v'];f=d['f'];objects=d['objects']
rows=[];allc=[];allf=[]
for obj in dict.fromkeys(objects):
    ids=np.where(objects==obj)[0]
    m=trimesh.Trimesh(v,f[ids],process=True)
    labels=trimesh.graph.connected_component_labels(m.face_adjacency,node_count=len(m.faces))
    for label in np.unique(labels):
        ff=m.faces[labels==label];vv=m.vertices[np.unique(ff)]
        row=dict(id=len(rows),object=str(obj),faces=len(ff),bounds=[vv.min(0).tolist(),vv.max(0).tolist()])
        rows.append(row);allc.extend([row['id']]*len(ff));allf.extend(m.vertices[ff].tolist())
(D/'components.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
np.savez_compressed(D/'components.npz',triangles=np.array(allf),components=np.array(allc))
print('TOTAL',len(rows))
for row in sorted(rows,key=lambda x:-x['faces'])[:75]:print(row)
