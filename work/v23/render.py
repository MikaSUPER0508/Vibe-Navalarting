from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
d=np.load('work/v23/compare.npz')
canvas=Image.new('RGB',(1600,1050),'#f1f3f4');pen=ImageDraw.Draw(canvas)
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',25)
for column,name in enumerate(['source','result']):
 tris=d[name];normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]);ln=np.linalg.norm(normal,axis=1);normal/=np.maximum(1e-14,ln[:,None])
 for row,(cam,center,scale) in enumerate([([.85,.31,.51],[0,19,-.8],11),([.98,.15,.35],[0,17,.1],25)]):
  cam=np.array(cam);cam/=np.linalg.norm(cam);right=np.cross([0,1,0],cam);right/=np.linalg.norm(right);up=np.cross(cam,right)
  uv=(tris-center)@np.array([right,-up,cam]).T;pts=uv[:,:,:2]*scale+[400,240]
  im=Image.new('RGB',(790,475),'#e1e8eb');draw=ImageDraw.Draw(im)
  for k in np.argsort(uv[:,:,2].mean(1)):
   if ln[k]<1e-9:continue
   n=normal[k] if normal[k]@cam>0 else -normal[k]
   light=.46+.36*max(0,n@np.array([-.4,.79,.46]))+.14*max(0,n@cam)
   rgb=tuple((np.array([166,185,194])*light).astype(int));draw.polygon([tuple(x) for x in pts[k]],fill=rgb)
  canvas.paste(im,(5+column*800,42+row*507))
 pen.text((20+column*800,7),['Reference OBJ','V23 NavalArt save'][column],font=font,fill='#263741')
canvas.save('outputs/St_Vincent_V23_comparison.png')
