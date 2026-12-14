from uv import *
from PIL import ImageDraw
a=np.load('ref.npy')
im=Image.new('RGB',(1500,780),'white')
for j,q in enumerate(a):
 for k in range(2):
  x=k*150*R;arr=q[-18*R:,x:x+150*R]
  im.paste(Image.fromarray(pal[arr]).resize((1500,180)),(0,(j*2+k)*195))
g=ImageDraw.Draw(im)
for i in range(4):
 y=i*195
 for x in range(0,1500,50):
  g.text((x,y+180),str(x//10-150+150*(i%2)),fill='black')
  for Y in range(y,y+180,10):g.point((x,Y),fill='#ee7777')
im.save('grid.png')
