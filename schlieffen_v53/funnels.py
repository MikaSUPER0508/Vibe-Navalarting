from check import *
from objinfo import db
from build import stockpart,box,put,added,edits,setv,fmt,tags as groups54
import hashlib
base=Path('v53_base.na')
assert out.read_bytes()==base.read_bytes()
added.clear();edits.clear();groups54.clear()
import build
build.p=q
def clone(u):return ET.fromstring(ET.tostring(u))
def shift(i,v):
 u=clone(q[i]);R=ng.rotation(u.find('rotation'))
 local=(v-xyz(u))@R/xyz(u,'scale')
 for a,row in zip(ng.PRE,local):
  for k,t in zip('xyz',row):u.find('vertexData').set(a+k,fmt(t))
 assert np.max(abs(ng.mesh(u)[0]-v))<1e-7
 edits[i]=u
def main(front):
 start=43000 if front else 43172
 source=db['10434' if front else '3604'].reshape(-1,3)
 y,Y=sorted(set(source[:,1]))[:2]
 a=np.unique(source[source[:,1]==y],axis=0)
 a=a[a[:,0]>=-.00001];a=a[a[:,2].argsort()]
 assert len(a)==14
 for j in range(13):
  i=start+j;v=ng.mesh(q[i])[0]
  v[[0,1,4,5],1]=Y
  shift(i,v)
  w=v.copy();w[[2,3,6,7]]=v[[0,1,4,5]]
  for n,k in [(0,j+1),(4,j)]:
   x,yy,z=a[k]
   for m,sign in enumerate([-1,1]):w[n+m]=[max(.000075,x)*sign-.000004,yy,z]
  col='65757B' if front and j!=6 else '10151A'
  u=ng.make_vertex_hull(1,w,color=col,armor=19,physics=True,decimals=8)
  put(u,'flare')
 for i in (list(range(275995,276017))+[276017,276020,276022] if front else list(range(276024,276036))+[276050,276051]):
  if i not in q:continue
  v=ng.mesh(q[i])[0]
  if v[:,1].min()>Y:continue
  if i==276020:
   v[[0,2],1:]=[10.52,14.149970]
   v[[1,3],1:]=[Y,14.149970]
   v[[4,6],1:]=[10.51994,14.149869]
   v[[5,7],1:]=[Y,14.08352]
  if i==276017:v[[5,7],1]=Y
  v[:,1]=np.maximum(v[:,1],Y)
  shift(i,v)
 bottom,rad,z0,z1=(10.100,2.6325,9.705,14.9025) if front else (10.051,2.5815,-12.024,-7.4745)
 center=(bottom+y)/2
 for z,ang in [(z0,0),(z1,180)]:
  stockpart(789,[0,center,z],[0,ang,0],[rad/1.5,(y-bottom)/3,rad/1.5],'414D53','foot')
 u=box([0,center,(z0+z1)/2],[rad*2,y-bottom,z1-z0],0,'414D53','foot')
 u.attrib.pop('ignorePhysics');u.find('armor').set('value','19')
 for level in [11.685,13.285]:
  shade='56636A' if front else '39454C'
  loz,hiz=[xyz(q[start+j])[2] for j in [21,20]]
  for end in (loz,hiz):stockpart(717,[0,level,end],[0,0,0],[6.37,.64,6.37],shade,'bands')
  for side in [-1,1]:
   x=side*3.162
   put(ng.make_round_hull(1,[x,level,loz],.023,[x,level,hiz],.023,color=shade,armor=5,physics=False,decimals=8),'bands')
 for sign in [-1,1]:
  z=12.18672 if front else -9.8325
  for y0,y1 in [(bottom,14.115),(14.115,18.15)]:
   stockpart(797,[3.213*sign,y0,z],[0,90*sign,0],[1,(y1-y0)/5.015,1],'6B777D','ladder')
  for x,zp,r in ([(3.079,11.135,.054),(2.997,9.065,.047)] if front else [(3.07,-10.98,.054)]):
   put(ng.make_round_hull(1,[sign*x,bottom,zp],r,[sign*x,18.15,zp],r,color='4E5C62',armor=5,physics=False,decimals=8),'pipes')
main(True);main(False)
from slots import panels,pieces
for i in panels:
 for j,w in enumerate(pieces(i)):
  u=ng.make_vertex_hull(i,w,color='838383',armor=float(q[i].find('armor').get('value')),physics=q[i].get('ignorePhysics')!='true',decimals=8)
  if j==0:edits[i]=u
  else:put(u,'ventWeb')
def write():
 raw=base.read_bytes().decode()
 def xml(u):
  ET.indent(u,space='  ',level=2);return ET.tostring(u,encoding='unicode').rstrip().replace('\n','\r\n')
 for i,u in edits.items():
  start=raw.rindex('<part ',0,raw.index('instanceId="'+str(i)+'"'));end=raw.index('</part>',start)+7
  raw=raw[:start]+xml(u)+raw[end:]
 raw=raw.replace('    <partGroups>', ''.join('    '+xml(u)+'\r\n' for u in added.values())+'    <partGroups>')
 group=raw.index('<group name="上层建筑"');pos=raw.index('"',raw.index('ids="',group)+5)
 raw=raw[:pos]+','+','.join(map(str,added))+raw[pos:]
 file=Path('Schlieffen_V54.na');file.write_bytes(raw.encode())
 Path('tags54.json').write_text(json.dumps(dict(tags=groups54,edits=list(edits)),indent=2))
 print({k:len(v) for k,v in groups54.items()},len(edits))
if __name__=='__main__':write()
