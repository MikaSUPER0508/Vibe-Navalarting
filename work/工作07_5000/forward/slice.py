from probe import *
from shapely.ops import polygonize
from PIL import Image, ImageDraw
from shapely.geometry import MultiPoint

def cut(t,y):
 seg=[]
 for q in t[(t[:,:,1].min(1)<y)&(t[:,:,1].max(1)>y)]:
  ends=[]
  for a,b in zip(q,np.roll(q,-1,axis=0)):
   if (a[1]<y)!=(b[1]<y):ends.append((a+(b-a)*(y-a[1])/(b[1]-a[1]))[[0,2]])
  if len(ends)==2:seg.append(np.array(ends))
 return seg
if __name__=='__main__':
 t=getsrc(); ys=(8.5,9.5,10.5,15.3,15.85,16.20,17.7,22.8,24.2,24.9,25.6,26.9); img=Image.new('RGB',(4*310,3*500),'white');draw=ImageDraw.Draw(img)
 for j,y in enumerate(ys):
  segs=cut(t,y); xx=(j%4)*310+155;yy=(j//4)*500+24
  draw.text((xx-140,yy-21),str(y),fill='black');
  for a,b in segs:
   if min(a[1],b[1])<18 or max(a[1],b[1])>54:continue
   draw.line((xx+a[0]*14,yy+(a[1]-18)*13,xx+b[0]*14,yy+(b[1]-18)*13),fill='black',width=2)
  for z in (25,30,35,40,45,50): draw.text((xx+136,yy+(z-18)*13),str(z),fill='red')
 img.save(D/'slices.png')

