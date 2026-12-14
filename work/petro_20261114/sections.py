from pathlib import Path
import numpy as np,json,trimesh
D=Path('work/petro_20261114');d=np.load(D/'source.npz');v=d['v'];f=d['f'];C=json.loads((D/'components.json').read_text('utf8'))
m=trimesh.Trimesh(v,f[C[0]['ix']],process=True);m.remove_unreferenced_vertices();print('main',m.is_watertight,m.volume,len(m.vertices),len(m.faces));m.export(D/'hull_source.ply')
for z in [-114,-110,-100,-90,-70,-50,0,50,80,100,115,119]:
 p=m.section([0,0,1],[0,0,z]);print('z',z)
 if p is None:continue
 for x in p.discrete:
  print(len(x),np.round(x[:,:2],3).tolist())
