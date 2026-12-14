from shape import *
from PIL import ImageDraw
stock=np.load('letters.npz')
def shell(p,s):
 v,f=g.mesh(p)
 t=v[f];t=t[(t[:,:,0]*s>3.6).all(1)]
 t=t[abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,0])>1e-7]
 def at(y,z):
  out=np.zeros_like(y,dtype=float)
  for a,b,c in t:
   u,w=np.linalg.solve(np.array([b-a,c-a])[:,1:].T,np.array([y-a[1],z-a[2]]))
   ok=(u>=-1e-6)&(w>=-1e-6)&(u+w<=1+1e-6)
   out[ok]=s*(a[0]+u[ok]*(b[0]-a[0])+w[ok]*(c[0]-a[0]))
  assert out.min()>3
  return out
 return at
def xyz(q,key):return np.array([float(q.find(key).get(a)) for a in 'xyz'])
def samples(c):
 t=stock[c][stock[c+'f']]
 t=t[(t[:,:,2]<.001).all(1)]
 return (np.array([[i,j,16-i-j] for i in range(17) for j in range(17-i)])/16@t).reshape(-1,3)*[1,1,0]
def make():
 letters=[];size=.98;gap=.175
 widths=[np.ptp(stock[c][:,0])*size for c in 'NAPOLI']
 for s in [1,-1]:
  at=shell(P[130],s)
  cursor=-(sum(widths)+gap*5)/2
  for c,w in zip('NAPOLI',widths):
   h=-108+s*(cursor+w/2)*.972;cursor+=w+gap
   slope=.248-.00825*(2.68-2.16)/1.04
   dy=(.172-.0495*(h+111)/6)/1.04
   angles=np.degrees([np.arctan(dy/np.hypot(1,slope)),np.arctan2(s,-slope),0])%360
   ro=g.rotation(E.Element('r',**dict(zip('xyz',map(str,angles)))))
   pts=samples(c)*size@ro.T
   err=[]
   for j in [0,1]:
    loc=np.array([0,2.27,h])+ro@np.array([-.0176,-.011,0])*j
    q=pts+loc
    err.extend(at(q[:,1],q[:,2])-s*q[:,0])
   rear=min(err)-.002
   for j in [1,0]:
    loc=np.array([s*rear,2.27,h])+ro@np.array([-.0176,-.011,0])*j
    depth=(max(err)-rear+.0016+(.002 if not j else 0))/.0104
    p=g._base(14100+len(letters),ord(c)+1102,'000000',0,0,False)
    for k,vec in [('position',loc),('rotation',angles),('scale',[1,1,1])]: E.SubElement(p,k,**dict(zip('xyz',map(str,np.round(vec,7)))))
    E.SubElement(p,'color',hex='111317' if j else '937026')
    E.SubElement(p,'armor',value='5')
    p.find('scale').attrib.update(x=str(size),y=str(size),z=str(round(depth,6)))
    letters.append(p)
 return letters
def inspect_name(ship):
 im=Image.new('RGB',(2400,1020),'#D9D9D5');draw=ImageDraw.Draw(im)
 for row,s in enumerate([1,-1]):
  at=shell(ship.findall('part')[130],s);track=[];checks=[]
  for p in ship.findall('part'):
   if not 14100<=int(p.get('instanceId'))<14124:continue
   loc=xyz(p,'position')
   if loc[0]*s<0:continue
   c=chr(int(p.get('id'))-1102);M=xyz(p,'scale')[:,None]*g.rotation(p.find('rotation')).T
   assert p.get('ignorePhysics')=='true'
   if col(p)=='937026':track.append((loc[2]*s,c))
   for z,k in [(0,-1),(.01,1)]:
    q=(samples(c)+[0,0,z])@M+loc
    e=k*(q[:,0]*s-at(q[:,1],q[:,2]))
    checks.append(e.min());assert e.min()>0,(s,c,e.min())
   for t in (stock[c]@M+loc)[stock[c+'f']]:
    draw.polygon([((z+108)*s*500+1200,(3.2-y)*500+row*510) for x,y,z in t],fill='#'+col(p))
  label=''.join(c for z,c in sorted(track));print(s,label,min(checks));assert label=='NAPOLI'
 im.resize((1200,510),Image.Resampling.LANCZOS).save('names.jpg',quality=97)
if __name__=='__main__':
 ship.extend(make());inspect_name(ship)

