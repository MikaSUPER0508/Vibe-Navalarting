from pathlib import Path
import sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize,unary_union
w=Path('work/工作07_5000');sys.path[:0]=['work/schlieffen_v4','NavalArt_Agent_Kit/navalart-native-shipwright/scripts'];from sections import cut,components
from native_geometry import mesh
s=ET.parse(next((w/'input').glob('Sch*.na'))).find('ship');ps={int(p.get('instanceId')):p for p in s.findall('part')}
t=np.load('work/schlieffen_v17_upper/reference.npz');a=t['gsb038_schlieffen_1944_midback_59__26'];cs=components(a);c=cs[4]
for p in [poly for poly in polygonize(unary_union([LineString(seg[:,[0,2]].round(5)) for seg in cut(a,1,9.1)])) if 90<poly.area<200]:
 print('hull',p.area,list(p.simplify(.001).exterior.coords))
tri=c[(abs(c[:,:,1]-12.7785)<.0001).all(1)]; deck=unary_union([Polygon(f[:,[0,2]].round(5)) for f in tri]);print('floor',deck.simplify(.0004).wkt)
for i in [9603,9604,*range(9750,9756),9807,9818,12394,12416,12427,12428,12442,12443,12456,12465]:
 p=ps[i];m=mesh(p);print(i,p.get('id'),p.find('color').attrib, None if m is None else np.array([m[0].min(0),m[0].max(0)]).round(3).tolist())
from collections import Counter
print('Wood',Counter(tuple(p.find('color').attrib.items()) for p in ps.values() if p.find('color') is not None and 'Wood' in str(p.find('color').attrib)).most_common(4))
print('primary',[(g.get('hotkey'),g.get('primary')) for g in s.findall('partGroups/group')])
for j in range(440,452):
 d=components(t['gsb038_schlieffen_1944_midback_59__25'])[j].reshape(-1,3);print('stair',j,d.min(0),d.max(0))
