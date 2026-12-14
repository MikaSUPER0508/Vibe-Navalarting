from detail import *
from PIL import Image,ImageDraw
im=Image.new('RGB',(1000,900),'white');g=ImageDraw.Draw(im)
for j,k in enumerate(['gm012_164','gm535_221','gm536_226','gm700_234','gm035_196']):
 v=np.array(d[k])*15;v-=(v.min(0)+v.max(0))/2
 for t,(a,b) in enumerate([(0,1),(2,1),(0,2)]):
  for x,y in v[:,[a,b]]:g.ellipse((161+t*320+x*97,89+j*180-y*97,163+t*320+x*97,91+j*180-y*97),fill='black')
im.save('points.png')
