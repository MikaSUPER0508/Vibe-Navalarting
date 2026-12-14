from shapes import *
out=K/'Schlieffen_V44.na'
steel='6B777B';edge='707B7F';shade='5C676B';dark='34383B'
r.removed.update(i for i in p if 260015<=i<=260061 and i not in [260017,260055,260056])
def panel(v,col=steel):
 a=np.asarray(v)
 try:w=orient(a)
 except ValueError:w=orient(a[[0,6,2,4,3,5,1,7]])
 return part(r,w,260035,col)
def slab4(q,y,Y,col=steel):
 return panel([[x,h,z] for x,z in q for h in [y,Y]],col)
def block(x,X,y,Y,z,Z,col=steel):
 return slab4([(x,z),(X,z),(X,Z),(x,Z)],y,Y,col)
def cross(x,X,a,col):
 return panel([[w,y,z] for y,z in a for w in [x,X]],col)
def drum(x,y,z,d,L,rot=270,curve=1,col=steel):
 u=clone(p[260043]);setv(u,'position',[x,y,z]);setv(u,'rotation',[rot,0,0])
 u.find('data').attrib.update(length=str(L),height=str(d),frontWidth=str(d),backWidth=str(d),upCurve=str(curve),downCurve=str(curve))
 u.find('color').set('hex',col);return r.add(u,('0',))
# actual wing boundary and matching underside return in OBJ
v=np.unique(cs[173].reshape(-1,3).round(5),axis=0)
def arc(y,x):
 a=v[(v[:,1]==y)&(v[:,0]>=x)][:,[0,2]]
 return a[a[:,1].argsort()]
outer=arc(8.7885,4.509);inner=arc(8.688,4.5045)
assert len(outer)==len(inner)==11
roof=[];rims=[];chains=[]
def path(q,h):
 chain=[]
 for a,b in zip(q,q[1:]):
  i=rail(r,a,b,8.7885,h);u=r.additions[i];u.find('scale').set('x','0.67')
  u.find('color').attrib.update(p[274178].find('color').attrib);chain.append(i)
 chains.append(chain)
roof.append(block(-1.5075,1.5075,8.688,8.7885,-70.3335,-64.3005,edge))
for s in [-1,1]:
 def side(q,y,Y,col=edge):return slab4(np.array(q)*[s,1],y,Y,col)
 roof.append(side([(1.5075,-70.62),(4.509,-70.62),(4.509,-66.0195),(1.5075,-66.0195)],8.688,8.7885))
 roof.append(side([(1.4565,-70.62),(1.5075,-70.62),(1.5075,-70.3335),(1.4565,-70.3335)],8.688,8.7885))
 # Pair opposite arc points into five trapezoids, finite terminal edge
 for j in range(5):
  a,b=outer[j:j+2];d,e=outer[10-j],outer[9-j]
  if j==4:b=b+[0,-.0001];e=e+[0,.0001]
  q=[a,b,e,d]
  roof.append(side(q,8.688,8.7885))
 for j in range(10):
  rims.append(side([outer[j],outer[j+1],inner[j+1],inner[j]],8.5875,8.688,shade))
 for j in [0,-1]:
  a,b=outer[j],inner[j]
  rims.append(side([(1.5075,a[1]),a,b,(1.5075,b[1])],8.5875,8.688,shade))
 # Follow 10 facets with equal inward offset, leave ladder access
 q=outer.copy();q[:,0]=4.509+(q[:,0]-4.509)*.9805;q[:,1]=-68.31975+(q[:,1]+68.31975)*.9805
 path(np.vstack(([1.515,q[0,1]],q,[1.47,q[-1,1]]))*[s,1],.735)
 path([(1.47*s,q[-1,1]),(1.47*s,-65.502)],1.0395)
 path([(1.47*s,-64.8495),(1.47*s,-63.848)],1.0395)
 i=260055 if s==1 else 260056
 u=r.edits[i]=clone(p[i]);setv(u,'position',[s*1.56,5.5,-65.1825]);setv(u,'scale',[1,3.2885/3.015,1])
path([(-1.515,q[0,1]),(-1.515,-70.284),(1.515,-70.284),(1.515,q[0,1])],1.0395)
# Lower sill and pillars. Keep outer eaves separate from the recessed grille.
a=verts(p[260012]);a[a[:,1]>6.7,1]=6.65;r.mesh(260012,a)
block(-1.5075,1.5075,8.5875,8.7885,-64.3005,-59.301,edge)
for s in [-1,1]:
 for j in [179,180,181,184,186,188]:
  l,h=cs[j].min((0,1)),cs[j].max((0,1))
  block(s*l[0],s*h[0],6.7515,8.5875,l[2],h[2])
 # shaded backing between stanchions
 block(s*1.377,s*1.3965,6.7515,8.5875,-64.3005,-59.412,dark)
block(-1.3965,1.3965,6.7515,8.5875,-59.432,-59.412,dark)
louvers=[]
for lo,hi in [(cs[j][:,:,1].min(),cs[j][:,:,1].max()) for j in [177,176,175,174]]+[(8.5875,8.7885)]:
 # mitred U returns. Source thin tips have a 12 mm closed edge here.
 for s in [-1,1]:
  q=[(1.5075,lo),(1.692,lo),(1.692,lo+.012),(1.5075,hi)]
  louvers.append(panel([[s*x,y,z] for x,y in q for z in [-64.3005,-59.301+(x-1.5075)*.186/.1845]],edge))
 a=[(lo,-59.301,1.5075),(lo,-59.115,1.692),(lo+.012,-59.115,1.692),(hi,-59.301,1.5075)]
 louvers.append(panel([[s*x,y,z] for y,z,x in a for s in [-1,1]],edge))
# raked aft screen with eight separate vanes
cross(-1.407,1.407,[(7.236,-69.219),(7.236,-69.254),(8.688,-70.203),(8.688,-70.168)],dark)
for j in range(193,201):
 a=np.unique(cs[j].reshape(-1,3)[:,1:].round(5),axis=0)
 l,m,h=a[a[:,0].argsort()]
 # vane slopes out from the screen, lower edge is forward of the lip
 z=lambda y:-69.254-(y-7.236)*.949/1.452
 y=m[0];Y=h[0];Z=min(l[1],z(y)-.052)
 louvers.append(cross(-1.407,1.407,[(y,z(y)),(y,Z),(y+.012,Z),(Y,z(Y))],edge))
# simplified large deck fittings
for s in [-1,1]:
 x=s*2.29155;z=-63.313
 drum(x,6.513,z,1.10,1.07,0,1,shade)
 for t in [-1,1]:
  drum(x,6.513,z+t*.58,1.471,.09,0)
  Z=z+t*.685
  block(x-.55,x+.55,5.5,5.61,Z-.16,Z+.16)
  panel([[X,y,w] for X,y in [(x-.53,5.61),(x+.53,5.61),(x+.07,6.57),(x-.07,6.57)] for w in [Z-.06,Z+.06]],steel)
 for x,z in [(.924,-69.851),(.7965,-64.33125),(2.3385,-70.14975)]:
  block(s*x-.55,s*x+.55,8.7885,9.3825,z-.389,z+.389,steel)
for x,z,y,Y in [(0,-60.729,8.7885,9.588),(0,-58.2345,5.5,6.879),(-2.685,-68.4585,5.5,6.86),(2.685,-68.4585,5.5,6.86)]:
 drum(x,(y+Y)/2,z,1.599,round(Y-y,6),270,.32)
r.edits[3]=clone(p[3])
for tag in ['position','rotation','vertexData','scale']:r.edits[3].find(tag).attrib.update(old[3].find(tag).attrib)
c=r.commit(out)
print(len(c),len(r.removed),len(r.additions),len(roof))




