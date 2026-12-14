import sys, pathlib, numpy as np, xml.etree.ElementTree as ET, json, collections
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
from shapely import set_precision
D=pathlib.Path(__file__).resolve().parent
ROOT=D.parents[2]; TOP=D.parent; SRC=TOP/'input'; NA=next(SRC.glob('Schlieffen*.na')); STUDY=list(SRC.glob('学习*.na'))
sys.path.insert(0,str(ROOT/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts')); import native_geometry as ng
def tree(f=NA): return ET.parse(f).find('ship')
def parts(s):return {int(x.get('instanceId')):x for x in s.findall('part')}
def xyz(p,n):return np.array([float(p.find(n).get(a)) for a in 'xyz'])
def v(p):return ng.mesh(p)[0]
def getsrc():
 dd=np.load(ROOT/'work/schlieffen_v17_upper/reference.npz');return np.concatenate([dd[k] for k in dd if k.startswith('gsb038_schlieffen_1944_midfront')]);
def regs(t,y):
 s=t[np.max(abs(t[:,:,1]-y),axis=1)<.016]; ps=[Polygon(q[:,[0,2]]) for q in s if abs(np.cross(q[1]-q[0],q[2]-q[0])[1])>.0001]; return unary_union(ps).buffer(.001).buffer(-.001).simplify(.009,preserve_topology=True)
def objects(a):return [q for q in getattr(a,'geoms',[a]) if q.area>.02]
if __name__=='__main__':
 base=tree(); ps=parts(base); t=getsrc(); vs=[(i,p,v(p)) for i,p in ps.items() if p.get('id')=='701' and xyz(p,'position')[1]>5 and xyz(p,'position')[2]>18 and xyz(p,'position')[2]<55];
 for y in (10.38,12.78,15.18,17.25,19.98,20.73,22.28,23.41,24.78,27.78,30.18):
  a=regs(t,y); print('SOURCE',y,[(round(x.area,1),np.array(x.bounds).round(1).tolist()) for x in objects(a) if x.area>.5 and x.bounds[3]>16]);
 for i,p,a in vs:
  if i in (11950,11989,11995,12035,12136) or (a[:,1].max()>19 and abs(xyz(p,'position')[0])<.5):
   print(i,p.find('color').get('hex'), np.round(a.min(0),2), np.round(a.max(0),2))

