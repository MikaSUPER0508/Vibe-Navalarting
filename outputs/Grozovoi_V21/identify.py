
from survey_v21 import *
import review_v8 as W
from PIL import Image,ImageDraw
g='Stern Hull'
records=[]
for i,(v,f) in mesh.items():
 if group.get(i)!=g:continue
 if v[:,2].min()<-59.38 and v[:,2].max()>-62.25 and v[:,1].min()<-1.3 and v[:,0].mean()>2.8:
  records.append(i)
np.random.seed(166)
pal={i:np.random.randint(64,230,3).astype(float) for i in records}
t=[];c=[]
for i,(v,f) in mesh.items():
 t.extend(v[f]);c.extend([pal.get(i, [103.,113.,122.])]*len(f))
cs=(np.array(t),np.array(c))
eye=np.array([1,-.095,.03])
view=W.view(eye,[3.1,-1.0,-61.7],[8,3.1])
im,depth=W.raster(cs,view,100)
dr=ImageDraw.Draw(im)
u,w,d,ext=view
for i in records:
 v=mesh[i][0]
 p=v.mean(0)
 if -62.2<=p[2]<=-59.4:
  x=(p@u-ext[0])*100;y=(ext[3]-p@w)*100
  if not (0<=y<im.height):continue
  dr.text((x,y),str(i),fill=tuple(pal[i].astype(int)))
im.save(D/'stern_identify.png')
for i in records:
 v,f=mesh[i]
 print(i,v.min(0).round(4),v.max(0).round(4))

