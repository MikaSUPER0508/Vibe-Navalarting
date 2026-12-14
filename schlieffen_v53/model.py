import sys,numpy as np,json,xml.etree.ElementTree as ET,collections
from pathlib import Path
sys.path.insert(0,'../../NavalArt_Agent_Kit/navalart-native-shipwright/scripts')
import native_geometry as ng
src=Path('live.na')
def read(path):
 ship=ET.parse(path).find('ship')
 p={int(u.get('instanceId')):u for u in ship.findall('part')}
 assert len(p)==len(ship.findall('part'))
 return p
p=read(src)
def xyz(u,t='position'):return np.array([float(u.find(t).get(a)) for a in 'xyz'])
stock=dict(np.load('stock.npz'))
def mesh(u):
 k=u.get('id')
 if k in ('0','701'):
  v,f=ng.mesh(u);return v[f]
 if k in stock:return (stock[k]*xyz(u,'scale'))@ng.rotation(u.find('rotation')).T+xyz(u)
def bounds(t):return np.array([t.min((0,1)),t.max((0,1))])
T={i:t for i,u in p.items() if (t:=mesh(u)) is not None}
B={i:bounds(t) for i,t in T.items()}
def region(l,h,keys=None):
 for i,(a,b) in B.items():
  if (keys==None or p[i].get('id') in keys) and (b>=l).all() and (a<=h).all():print(i,p[i].get('id'),p[i].find('color').get('hex'),a.round(2),b.round(2))
if __name__=='__main__':
 print(len(p),max(p),[(g.get('name'),len(g.get('ids').split(','))) for g in ET.parse(src).find('ship/partGroups')])
 region([14.6,5.25,30],[17.2,6.7,37.4])
 region([7.4,6.32,-42.4],[9.13,7.7,-39.2])

