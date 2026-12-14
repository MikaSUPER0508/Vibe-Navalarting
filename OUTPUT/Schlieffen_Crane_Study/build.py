import sys,json,hashlib,collections
from pathlib import Path
import xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as G
stock=np.load('stock.npz')
name='施里芬右舷吊机76'
folder=Path(name);folder.mkdir(exist_ok=True)
file=folder/(name+'.napart')
root=E.Element('root');r=E.SubElement(root,'customPart',author='Codex',description='施里芬右舷吊机 · 底座中心为原点 · 吊臂指向+Z',Parts='76')
C='5B666D';L='859299';D='354047';B='242B30';M='707F88'
parts=[];ropes={};joins=[]
def add(p):
 r.append(p);parts.append(p);return len(parts)
def rod(a,b,d,c=C,e=None):
 return add(G.make_round_hull(len(parts)+1,a,d/2,b,(e or d)/2,c,8,5,False,7))
def sec(z,l,h,w,x=0):
 return [[x+s*w/2,y,z] for s in [-1,1] for y in [h,l]]
def beam(a,b,c=C):
 return add(G.make_vertex_hull(len(parts)+1,sec(*b)+sec(*a),c,6,5,False,7))
def box(x,y,z,w,h,l,c=C):
 return beam((z-l/2,y-h/2,y+h/2,w,x),(z+l/2,y-h/2,y+h/2,w,x),c)
def vec(a):return dict(zip('xyz',[G.fmt(x,7) for x in a]))
def obj(k,o,ang,sc,c,rope=None):
 p=G._base(len(parts)+1,k,c,0,5,False)
 if rope:E.SubElement(p,'rope',**rope)
 for tag,t in zip(['position','rotation','scale'],[o,ang,sc]):E.SubElement(p,tag,**vec(t))
 E.SubElement(p,'color',hex=c,gloss='6');E.SubElement(p,'armor',value='5')
 return add(p)
def cable(a,b,d=.034):
 u,v=np.array(a),np.array(b);x,y,z=v-u
 data={key+k:G.fmt(val,7) for key,t in [('start',u),('end',v)] for k,val in zip('XYZ',t)}
 i=obj(251,(u+v)/2,[-np.degrees(np.arctan2(y,np.hypot(x,z)))%360,np.degrees(np.arctan2(x,z))%360,0],[1]*3,B,dict(data,diameter=str(d),sides='12'))
 ropes[i]=[a,b,d]
def ladder(a,b,k=794):
 x,y,z=np.subtract(b,a);pitch=np.degrees(np.arctan2(z,y));roll=-np.degrees(np.arctan2(x,np.hypot(y,z)))
 obj(k,a,[pitch%360,0,roll%360],[1,np.linalg.norm([x,y,z])/stock[str(k)][:,:,1].max(),1],L)
def axle(y,z,w,d,c=D):
 return rod((-w/2,y,z),(w/2,y,z),d,c)
# foundation
for y,h,w,t,c in [(0,.12,2.42,2.42,D),(.12,.22,2.25,2.25,M),(.22,.42,1.95,1.95,C),(.42,2.13,1.75,1.18,C),(2.13,2.25,1.64,1.64,D),(2.25,2.37,1.77,1.77,L)]:
 rod((0,y,0),(0,h,0),w,c,t)
box(0,2.43,0,2.32,.12,2.3,M)
box(0,2.55,1,2.44,.12,.28,D)
# gallery, control station
box(-.28,2.765,-.05,1.35,.55,1.28,C)
box(-.28,3.205,-.05,1.38,.33,1.31,B)
box(-.28,3.41,-.05,1.53,.08,1.46,L)
for z in [-.68,.58]:box(.4,3.18,z,.065,.42,.065,M)
box(.83,1.01,.62,.78,1.2,.84,M)
box(.83,1.66,.62,.88,.1,.92,D)
box(.83,.345,.62,.87,.13,.97,D)
ladder((1.115,.215,-.42),(1.115,2.49,-.42))
# fork and I-section boom
for s in [-1,1]:
 beam((.93,2.44,2.84,.18,s*1.12),(1.87,2.79,3.44,.39,s*.855),M)
stations=[(1.87,2.79,3.44,2.1),(13.73,8.65,9.82,.74),(18.53,8.28,8.98,.48)]
chains=[]
for a,b in zip(stations,stations[1:]):
 def cross(q):
  z,l,h,w=q
  return [(z,l,l+.075,w),(z,l+.075,h-.075,w),(z,h-.075,h,w)]
 chains.append([beam(u,v,c) for u,v,c in zip(cross(a),cross(b),[L,C,M])])
for i,j in zip(*chains):joins.append((i,j))
beam((18.53,8.28,8.98,.48),(19.72,8.06,8.76,.42),C)
beam((18.02,8.02,8.36,.24),(19.5,7.99,8.19,.24),D)
# rear frame
for s in [-1,1]:
 beam((-1.73,4.08,4.39,.13,s*.99),(1.05,2.54,2.82,.13,s*1.06),M)
 rod((s*.81,.20,-.70),(s*.99,4.21,-1.72),.095,C)
 rod((s*.81,.20,-.70),(s*1.02,2.5,-.03),.082,D)
axle(4.23,-1.72,2.24,.24)
# catwalk
points=[(1.32,2.79,1.04),(.98,5.62,6.32),(.66,8.45,11.64),(.55,9.55,13.73),(.42,8.62,18.57)]
for a,b,k in zip(points,points[1:],[797,797,794,797]):ladder(a,b,k)
ladder((-1.32,2.79,1.04),(-1.00,4.58,4.32))
# machinery 
obj(539,(0,4.60,3.14),[332,0,0],[.79,.7,1.2],D)
obj(1037,(0,.22,-1.34),[0,90,0],[.89,1,.86],C)
box(0,.15,-1.32,2.18,.14,.94,M)
beam((2.12,3.52,3.61,1.98),(4.4,4.75,4.84,1.79),M)
beam((3.15,4.14,4.93,.57,.48),(4.14,4.66,5.46,.57,.48),D)
# sheaves
axle(2.66,1.06,2.59,.255,D)
for s in [-1,1]:
 rod((s*1.28,2.66,1.06),(s*1.34,2.66,1.06),.18,L)
 rod((s*.48,4.23,-1.72),(s*.87,4.23,-1.72),.51,C)
axle(9.57,13.07,.81,.53,D)
axle(8.57,19.2,.53,.59,D)
axle(4.76,3.79,.57,.69,C)
# rigging
for s in [-1,1]:
 for x,y,t,h in [(.53,4.06,.1,9.41),(.63,4.09,.18,9.44),(.73,4.4,.26,9.75),(.83,4.43,.34,9.78)]:
  cable((s*x,y,-1.72),(s*t,h,13.07),.033)
 cable((s*.72,.73,-1.47),(s*.78,4.19,-1.91),.046)
 cable((s*.19,4.95,3.79),(s*.19,9.69,13.07),.038)
 cable((s*.16,9.77,13.07),(s*.16,8.81,19.24),.034)
# hangers
cable((0,8.26,19.24),(0,7.9,19.24),.049)
axle(7.83,19.24,.17,.29,M)
rod((0,7.75,19.24),(0,7.47,19.26),.067,D)
rod((0,7.47,19.26),(0,7.41,19.09),.067,D)
rod((0,7.41,19.09),(0,7.56,19.02),.058,D)
cable((0,8.52,16.94),(0,7.8,16.94),.045)
for s in [-1,1]:rod((0,8.12,16.94),(0,7.79,16.94+s*.24),.038,D)
rod((0,7.79,16.7),(0,7.79,17.18),.045,D)

axle(2.76,1.1,3.2,.17,M)
assert len(parts)==76
def xyz(p,k):return np.array([float(p.find(k).get(s)) for s in 'xyz'])
def geometry(q):
 global checks
 out={};vs={};checks=[]
 assert len(q)==76
 for i,p in enumerate(q,1):
  k=p.get('id');assert int(p.get('instanceId'))==i and p.get('ignorePhysics')=='true'
  if k=='251':
   t=p.find('rope');a,b=[[float(t.get(j+x)) for x in 'XYZ'] for j in ['start','end']];d=float(t.get('diameter'))
   assert np.allclose([*a,*b,d],np.r_[*ropes[i][0],*ropes[i][1],ropes[i][2]],atol=1e-7,rtol=0)
   v,f=G.mesh(G.make_round_hull(i,a,d/2,b,d/2,decimals=7))
  elif k in ['0','701']:
   v,f=G.mesh(p);assert G.volume(v,f)>0
   if k=='701':
    vs[i]=v;t=v[f[:2]];nz=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2]
    assert nz.min()>0 and v[:4,2].mean()>v[4:,2].mean() and G.convex_error(v,f)<1e-5
    checks.append(i)
  else:
   v=stock[k].reshape(-1,3)*xyz(p,'scale')@G.rotation(p.find('rotation')).T+xyz(p,'position');f=np.arange(len(v)).reshape(-1,3)
  out[str(i)+'_'+p.find('color').get('hex')]=v[f]
 errs=[np.linalg.norm(vs[i][:4]-vs[j][4:],axis=1).max() for i,j in joins]
 for a,b,c in chains:
  for i,j in [(a,b),(b,c)]:errs.extend(np.linalg.norm(vs[i][::2]-vs[j][1::2],axis=1))
 assert max(errs)<.001
 return out,float(max(errs))
def bounds(out):
 w=np.concatenate(list(out.values()));l=w.min((0,1));h=w.max((0,1))
 return {key+k:G.fmt(x,7) for key,t in [('Size',h-l),('Center',(h+l)/2)] for k,x in zip('XYZ',t)}
r.attrib.update(bounds(geometry(r)[0]));E.indent(root);E.ElementTree(root).write(file,encoding='utf-8',xml_declaration=True)
q=E.parse(file).find('customPart');out,err=geometry(q)
assert all(q.get(k)==v for k,v in bounds(out).items())
np.savez('actual.npz',**out)
report=dict(hash=hashlib.sha256(file.read_bytes()).hexdigest(),counts=collections.Counter(p.get('id') for p in q),forward701=checks,joinMaxM=err,ropes=ropes,bounds=bounds(out))
Path('readback.json').write_text(json.dumps(report,indent=2));print(report['counts'],err)

