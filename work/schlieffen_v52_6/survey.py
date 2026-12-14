from pathlib import Path
import sys,numpy as np,xml.etree.ElementTree as ET
sys.path.insert(0,'../../NavalArt_Agent_Kit/navalart-native-shipwright/scripts')
import native_geometry as ng
def load(path):
 ship=ET.parse(path).find('ship')
 p={int(u.get('instanceId')):u for u in ship.findall('part')}
 assert len(p)==len(ship.findall('part'))
 return p
p=load('input.na')
def xyz(u,key='position'):return np.array([float(u.find(key).get(k)) for k in 'xyz'])
def hull(p):
 ts=[]
 for i,u in p.items():
  if u.get('id') in ('0','701') and xyz(u)[2]<-110:
   v,f=ng.mesh(u);ts.append(v[f])
 return np.vstack(ts)
T=hull(p)
blade=np.load('stock.npz')['1428']
def contact(t,o,d):
 h=ng.ray_hits(o,d,t)
 return h[0] if len(h) else np.nan
def ring(rad,n=24):
 a=np.arange(n)*2*np.pi/n
 return np.stack([rad*np.cos(a),a*0,rad*np.sin(a)],axis=1)
if __name__=='__main__':
 print(len(p),max(p),len(T))
 for i in (181,182):
  u=p[i];R=ng.rotation(u.find('rotation'));o=xyz(u);d=R[:,1]
  print(i,o,d)
  for rad in [0,.2,.35,.495,.58,.665]:
   print(rad,np.round([contact(T,o+R@a,d) for a in ring(rad,12)],3))
 for rad in [0,.2,.35,.495,.58]:
  print(rad,np.round([1-contact(blade,[0,1,0]+a,[0,-1,0]) for a in ring(rad,12)],3))
