from pathlib import Path
s=Path('build.py').read_text()
s=s[:s.index(' u=stockpart(789')]+''' o[1]=5.423
 R=ng.rotation(ET.Element('rotation',x='0',y=str(ang),z='0'))
 u=stockpart(352,o+R@[0,0,1.015],[0,ang,0],[3.49,2.0,2.03],'5D6C72','platform')
 points=[]
 for sign in [-1,1]:
  phi=ang if sign<0 else ang-90
  rr=ng.rotation(ET.Element('rotation',x='0',y=str(phi),z='0'))
  scale=np.array([3.41/2.475,.97,1.98/2.475])
  if sign>0:scale=scale[::-1]
  ref=o+[0,.5585,0]
  stockpart(825,ref-rr@([1.24,0,1.24]*scale),[0,phi,0],scale,'707D83','rails')
  points.append(o+R@[sign*3.41,.05,0])
 if s<0:points.reverse()
''' +s[s.index(' for j,point,sign'):]
s=s[:s.index(' box([x,6.224')]+''' def wedge(bottom,top):
  v=np.array([[x+a*.74,y,z] for idx in [1,2] for y,z in [(t[0],t[idx]) for t in (bottom,top)] for a in [-1,1]])
  put(ng.make_vertex_hull(1,v,color='20282D',physics=False,armor=5,decimals=8),'trunk')
 wedge((5.498,-46.38,-49.29),(6.95,-46.89,-49.29))
 wedge((6.95,-49.065,-49.29),(9.16,-49.065,-49.85))
 stockpart(892,[x,8.055,-47.9775],[0,0,90],[2.21/3,1.48/3,2.175/3],'20282D','bend')
 window(np.array([x,8.055,-49.57]),np.array([0,0,-1]),1.354,2.165,'trunkGrille',False,np.degrees(np.arctan(.56/2.21)))
''' +s[s.index('for s in [-1,1]:\n platform'):]
s=s.replace('def save():',''' for x,y,z,k,sc in [(3.23,22.388,30.21,313,[.34,.66,.34]),(3.99,22.388,29.25,1252,[.54,1.13,.54]),(4.25,27.788,23.68,1252,[.54,1.13,.54]),(3.86,8.039,5.71,1252,[.88,.64,.88]),(9.83,5.5,-2.37,1074,[.69,.51,.69]),(9.84,5.5,1.73,1074,[.69,.51,.69]),(8.27,5.5,33.94,1074,[.69,.51,.69])]:
  stockpart(k,[s*x,y-.0005-stock[str(k)][:,:,1].min()*sc[1],z],[0,0,0],sc,'6B777B','small')
 i=276569 if s<0 else 276570
 u=ET.fromstring(ET.tostring(p[i]));edits[i]=u
 setv(u,'position',[s*8.21,xyz(u)[1],15.48])
stockpart(1074,[.51,5.4995,-51.59],[0,0,0],[.69,.51,.69],'6B777B','small')
stockpart(1074,[-.7,7.84235,63.82],[0,0,0],[.69,.51,.69],'6B777B','small')
def save():''')
s=s.replace('wid-.014','wid-.036')
Path('build.py').write_text(s)
