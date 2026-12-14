from pathlib import Path
import numpy as np
from shapely.geometry import MultiPoint,Polygon,Point
import xml.etree.ElementTree as ET
d=Path('work/工作07_5000/funnels'); data=np.load('work/schlieffen_v17_upper/reference.npz');parts={int(p.get('instanceId')):p for p in ET.parse('C:/Users/11596/Downloads/Schlieffen-V22.na').findall('./ship/part')}
for key,ids in [(42,range(12868,12888)),(26,range(13064,13078))]:
 t=data[next(k for k in data if k.endswith('__'+str(key)))].reshape(-1,3)
 for i in ids:
  q=parts[i].find('position');h=np.array([float(q.get('x')),float(q.get('z'))]);v=t[(abs(t[:,1]-23.682)<.01)&(np.linalg.norm(t[:,[0,2]]-h,axis=1)<.30)][:,[0,2]];u=np.unique(v.round(4),axis=0)
  if len(u)<4:print(i,len(u));continue
  poly=MultiPoint(u).convex_hull; ori=np.array(poly.minimum_rotated_rectangle.exterior.coords)[:4]; major=ori[1]-ori[0]; major/=np.linalg.norm(major); c=(u.min(0)+u.max(0))/2;cc=np.linalg.eigh(np.cov((u-c).T))[1][:,-1];vv=u-c;ax=np.array([cc,[-cc[1],cc[0]]]);dm=2*np.max(np.abs(vv@ax.T),axis=0);print(i,len(u),c.round(3),dm.round(3),cc.round(3))

