from model import *
import hashlib
added={};edits={};tags=collections.defaultdict(list)
def put(u,tag):
 i=max(p)+1+len(added);u.set('instanceId',str(i));added[i]=u;tags[tag].append(i)
 return u
def fmt(x):return f'{x:.8f}'.rstrip('0').rstrip('.') or '0'
def setv(u,k,v):u.find(k).attrib.update({a:fmt(b) for a,b in zip('xyz',v)})
def stockpart(k,o,rot,scale,color,tag):
 u=ET.fromstring(ET.tostring(p[64000]));u.set('id',str(k));u.find('armor').set('value','5')
 u.find('color').set('hex',color)
 for a,v in [('position',o),('rotation',np.mod(rot,360)),('scale',scale)]:setv(u,a,v)
 return put(u,tag)
def box(o,size,yaw,color,tag):
 w,h,l=size
 u=ng.make_round_hull(1,[0,0,0],w/2,[0,0,l],w/2,color=color,physics=False,armor=5,decimals=8)
 u.find('data').attrib.update(upCurve='0',downCurve='0',height=fmt(h))
 setv(u,'position',o);setv(u,'rotation',[0,yaw%360,0])
 return put(u,tag)
def vec(a):return np.array([a[0],0,a[1]])
def yaw(d):return np.degrees(np.arctan2(d[0],d[2]))
def window(o,d,w,h,tag,back=True,angle=0):
 ang=yaw(d);c=np.cos(np.radians(angle));s=np.sin(np.radians(angle))
 normal=d*c-[0,s,0]
 if back:
  box(o+d*.009,[w+.075,h+.08,.032],ang,'11171A','black')
 stockpart(54,o+normal*(.037 if back else .013),[-90+angle,ang,0],[w/2.002,.39,h/2.002],'7C888E',tag)
def wall(i,dist,w,y,h,side):
 v=ng.mesh(p[i])[0];pts=v[v[:,0]*side>0][:,[0,2]]
 a,b=pts[pts[:,1].argmin()],pts[pts[:,1].argmax()]
 t=(b-a)/np.linalg.norm(b-a);d=vec([t[1],-t[0]])*side
 o=vec(a+dist*t)+[0,y,0]
 window(o,d,w,h,'wall',p[i].find('color').get('hex')!='10151A')
def rail(a,b,k=1299,i=None):
 delta=b-a;length=np.linalg.norm(delta);ang=yaw(delta)%360
 if i is not None:
  u=ET.fromstring(ET.tostring(p[i]));edits[i]=u
  setv(u,'position',(a+b)/2);setv(u,'rotation',[0,ang,0]);setv(u,'scale',[1,1,length/10])
 else:stockpart(k,(a+b)/2,[0,ang,0],[1,.975,length/2],'707D83','rails')
def platform(s):
 z=33.83;ang=-s*(90+3.3311)
 o=np.array([(15.16207-(z-30.73)*.058204-.026)*s,5.406,z])
 o[1]=5.423
 R=ng.rotation(ET.Element('rotation',x='0',y=str(ang),z='0'))
 u=stockpart(352,o+R@[0,0,-1.015],[0,ang+180,0],[3.49,2.0,2.03],'5D6C72','platform')
 points=[]
 for sign in [-1,1]:
  phi=ang if sign<0 else ang-90
  rr=ng.rotation(ET.Element('rotation',x='0',y=str(phi),z='0'))
  scale=np.array([3.402/2.475,.97,1.974/2.475])
  if sign>0:scale=scale[::-1]
  ref=o+[0,.5585,0]
  stockpart(825,ref-rr@([1.24,0,1.24]*scale),[0,phi,0],scale,'707D83','rails')
  points.append(o+R@[sign*3.402,.05,0])
 if s<0:points.reverse()
 for j,point,sign in [(10196,points[0],-1),(10197,points[-1],1)]:
  i=j+(30 if s<0 else 0)
  u=p[i];end=xyz(u)+ng.rotation(u.find('rotation'))[:,2]*sign*s*5*xyz(u,'scale')[2]
  target=point.copy();target[1]=end[1]
  rail(*( (end,target) if sign*s<0 else (target,end)),i=i)
def hood(s,x,z,l):
 w=1.48;center=np.array([s*x,0,z]);top=7.51
 box(center+[0,(5.498+top)/2,0],[w,top-5.498,l],0,'171D21','box')
 box(center+[0,top+.047,0],[w+.115,.094,l+.115],0,'515D64','lid')
 for d,wid,depth in [([1,0,0],l,w),([-1,0,0],l,w),([0,0,1],w,l),([0,0,-1],w,l)]:
  d=np.array(d);window(center+d*(depth/2)+[0,7.085,0],d,wid-.036,.794,'boxGrille',False)
def trunk(s):
 x=8.31*s
 def wedge(bottom,top):
  v=np.array([[x+a*.74,y,z] for idx in [1,2] for y,z in [(t[0],t[idx]) for t in (bottom,top)] for a in [-1,1]])
  put(ng.make_vertex_hull(1,v,color='20282D',physics=False,armor=5,decimals=8),'trunk')
 wedge((5.498,-46.38,-49.29),(6.95,-46.89,-49.29))
 wedge((6.95,-49.065,-49.29),(9.16,-49.065,-49.85))
 stockpart(892,[x,8.055,-47.9775],[0,0,90],[2.21/3,1.48/3,2.175/3],'20282D','bend')
 window(np.array([x,8.055,-49.57]),np.array([0,0,-1]),1.354,2.165,'trunkGrille',False,np.degrees(np.arctan(.56/2.21)))
for s in [-1,1]:
 platform(s)
 for i,r,w in [(12376,2.91,3.46),(12380,6.1,3.46),(12381,1.03,1.85),(12383,1.33,2.39),(12385,1.33,2.39),(12387,.90,1.59)]:wall(i,r,w,9.055,1.68,s)
 wall(42007,6.24,1.79,11.575,1.68,s);wall(11953,1.09,1.93,11.6,1.68,s)
 hood(s,8.26,-40.815,2.97);hood(s,5.25,-56.35,1.90);trunk(s)
 for x,y,z,k,sc in [(3.23,22.388,30.21,313,[.34,.66,.34]),(3.99,22.388,29.25,1252,[.54,1.13,.54]),(4.25,27.788,23.68,1252,[.54,1.13,.54]),(3.86,8.039,5.71,1252,[.88,.64,.88]),(9.83,5.5,-2.37,1074,[.69,.51,.69]),(9.84,5.5,1.86,1074,[.69,.51,.69]),(8.27,5.5,33.94,1074,[.69,.51,.69])]:
  stockpart(k,[s*x,y-.0005-stock[str(k)][:,:,1].min()*sc[1],z],[0,0,0],sc,'6B777B','small')
 i=276569 if s<0 else 276570
 u=ET.fromstring(ET.tostring(p[i]));edits[i]=u
 setv(u,'position',[s*8.21,xyz(u)[1],15.48])
stockpart(1074,[.51,5.4995,-51.59],[0,0,0],[.69,.51,.69],'6B777B','small')
stockpart(1074,[-.7,7.84235,63.82],[0,0,0],[.69,.51,.69],'6B777B','small')
def save():
 raw=src.read_bytes().decode()
 def xml(u):
  ET.indent(u,space='  ',level=2);return ET.tostring(u,encoding='unicode').rstrip().replace('\n','\r\n')
 for i,u in edits.items():
  start=raw.rindex('<part ',0,raw.index('instanceId="'+str(i)+'"'));end=raw.index('</part>',start)+7
  raw=raw[:start]+xml(u)+raw[end:]
 raw=raw.replace('    <partGroups>', ''.join('    '+xml(u)+'\r\n' for u in added.values())+'    <partGroups>')
 group=raw.index('<group name="上层建筑"');pos=raw.index('"',raw.index('ids="',group)+5)
 raw=raw[:pos]+','+','.join(map(str,added))+raw[pos:]
 out=Path('Schlieffen_V53.na');out.write_bytes(raw.encode())
 Path('tags.json').write_text(json.dumps(dict(tags=tags,edits=list(edits)),indent=2))
 print({k:len(v) for k,v in tags.items()})
if __name__=='__main__':save()


