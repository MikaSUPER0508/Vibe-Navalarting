from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701
m={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf-8'))};nodes={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
A=np.array([3.1965,3.0072932]);B=np.array([5.526,.3777922]);T=B-A;N=np.array([.74851551,.66311728]);N/=np.linalg.norm(N);d=float(A@N);out=[]
for i,p in m.items():
 if p.get('category')!='bridge_side_porthole' or i not in nodes:continue
 v=read701(nodes[i]);c=v.mean(0);side=1 if c[0]>0 else -1;normal=np.array([side*N[0],0,N[1]])
 t=float((np.array([abs(c[0]),c[2]])-A)@T/(T@T));r=dict(id=i,label=p.get('label'),center=c.tolist(),t=t,outward_distance=float((v@normal).max()-d),y_bounds=[float(v[:,1].min()),float(v[:,1].max())]);out.append(r)
 print(i,p.get('label'),'Y',round(c[1],3),'t',round(t,3),'distance',round(r['outward_distance'],5))
(D/'port_plane_inventory.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf-8')
