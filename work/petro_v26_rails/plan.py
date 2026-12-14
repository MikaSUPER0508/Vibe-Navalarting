from survey import *
from build_v25 import in_plan
from PIL import ImageColor
levels=(10.8355,13.0855,15.3355,17.5855,24.3355)
b=read_parts(BASE)[2]
mesh={}
for i,p in b.items():
 c=vec(p)
 if abs(c[0])>9 or not (7<c[1]<28 and -24<c[2]<22):continue
 m=load_mesh(p,stock)
 if m:
  v,f=m;mesh[i]=v[f]
def tris_at(t,y,tol=.000045):
 return t[np.all(abs(t[:,:,1]-y)<tol,axis=1)][:,:,[0,2]]
def deck_at(y):
 ds=[]
 target='557B40' if y>24 else '503435'
 for i,t in mesh.items():
  if col(b[i])!=target:continue
  if y<24 and (t[:,:,2].min()>13.1 or t[:,:,2].max()<.5):continue
  q=tris_at(t,y)
  if len(q):ds.append(q)
 return np.concatenate(ds)
def slice_segs(t,y):
 out=[]
 for tri in t[(t[:,:,1].min(1)<=y)&(t[:,:,1].max(1)>=y)]:
  cross=[]
  for a,c in zip(tri,np.roll(tri,-1,axis=0)):
   if a[1]<y<c[1] or c[1]<y<a[1]:
    p=a+(c-a)*(y-a[1])/(c[1]-a[1]);cross.append(p[[0,2]])
  if len(cross)==2:out.append(cross)
 return np.array(out)
def draw():
 frames=Image.new('RGB',(1560,1200),(37,48,58));d=ImageDraw.Draw(frames)
 for j,y in enumerate(levels):
  x0=(j%3)*520;y0=(j//3)*600
  center=-18.2 if j==4 else 6.65
  sc=70 if j==4 else 48
  def pos(p):
   return x0+260+p[0]*sc,y0+310+(p[1]-center)*sc
  for tri in deck_at(y):
   if abs(tri[:,1].mean()-center)<5.5 and abs(tri[:,0].mean())<5.8:
    d.polygon([pos(p) for p in tri],fill='#815c57')
  for i,t in mesh.items():
   code=int(b[i].get('id'))
   if t[:,:,1].min()>y+1.1 or t[:,:,1].max()<y+.23 or t[:,:,2].min()>center+5.8 or t[:,:,2].max()<center-5.8:continue
   if abs(vec(b[i])[0])>6 or abs(vec(b[i])[2]-center)>5.5:continue
   for h in ([y+.21,y+.68] if j==4 else [y+.45,y+.79]):
    line=slice_segs(t,h)
    rgb='#616f79' if code not in (*range(800,834),1277,1278,1279,1280) else '#aeedff'
    for a,c in line:
     if all(abs(p[0])<5.35 and abs(p[1]-center)<5.5 for p in (a,c)):d.line([pos(a),pos(c)],fill=rgb,width=1)
  if y<24:
   h=y+1.0215
  else:h=24.504
  m=(G=='HP_MidBack_6')&np.all(abs(T[:,:,1]-h)<.029,axis=1)
  for t in T[m]:
   if abs(t[:,0].mean())<5.3 and abs(t[:,2].mean()-center)<5.5:
    d.polygon([pos(p) for p in t[:,[0,2]]],fill='#ffbd55')
  for x in range(-5,6):
   d.text(pos((x,center-5.4)),str(x),fill='white')
  for z in range(round(center)-5,round(center)+6):
   d.text(pos((-5.3 if y<24 else -3.35,z)),str(z),fill='white')
  d.text((x0+12,y0+17),str(y),fill='white')
 frames.save(D/'deck_plan.jpg',quality=88)
if __name__=='__main__':draw()

