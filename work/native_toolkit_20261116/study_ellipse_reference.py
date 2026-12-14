from pathlib import Path
import json,hashlib,sys,math
import xml.etree.ElementTree as ET
BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE/'_deps'),r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts']
import numpy as np
import native_geometry as ng

src=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts\素材3\素材3.napart')
raw=src.read_bytes(); (BASE/'inputs/reference_3.napart').write_bytes(raw)
root=ET.fromstring(raw); parts=root.findall('./customPart/part'); meshes=[ng.mesh(p) for p in parts]; v=np.concatenate([m[0] for m in meshes])
pts=sorted(set(map(tuple,np.round(v[:,[0,2]],8))))
def turn(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
low=[];high=[]
for p in pts:
 while len(low)>=2 and turn(low[-2],low[-1],p)<=1e-10:low.pop()
 low.append(p)
for p in reversed(pts):
 while len(high)>=2 and turn(high[-2],high[-1],p)<=1e-10:high.pop()
 high.append(p)
hull=np.array(low[:-1]+high[:-1]); center=(hull.min(0)+hull.max(0))/2
q=hull-center; coef=np.linalg.lstsq(q*q,np.ones(len(q)),rcond=None)[0]; axes=1/np.sqrt(coef)
report=dict(source=str(src),sha256=hashlib.sha256(raw).hexdigest(),parts=len(parts),type_counts={k:sum(p.get('id')==k for p in parts) for k in ['0','701']},
 actual_bounds=[v.min(0).tolist(),v.max(0).tolist()],fit_center_xz=center.tolist(),fit_semiaxes_xz=axes.tolist(),
 eccentricity=float(math.sqrt(1-(min(axes)/max(axes))**2)),fit_max_equation_error=float(abs((q*q*coef).sum(1)-1).max()),
 height=float(v[:,1].max()-v[:,1].min()),outer_hull_points=len(hull),minimum_signed_volume=min(ng.volume(*m) for m in meshes))
(BASE/'reference_3_analysis.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(report,ensure_ascii=False,indent=2))
