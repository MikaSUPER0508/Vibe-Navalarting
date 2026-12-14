from pathlib import Path
import sys,numpy as np,json
from PIL import Image,ImageDraw
w=Path(__file__).resolve().parent
sys.path[:0]=[str(w),'work/schlieffen_v4']
from supervisor_check import parts,tr,fm,data
from delivery import raster
allp=parts(Path(sys.argv[1]) if len(sys.argv)>1 else w/'merged.na')
def color(p):
 h=p.find('color').get('hex');return [int(h[k:k+2],16) for k in (0,2,4)]
stock={};source={}
for loc,z in [('fore',16.2405),('aft',-13.3155)]:
 for side in [1,-1]:
  box=np.array([side*4.0,18.6,z]); pieces=[]; candidate=[]
  ref=[]
  for i,p in allp.items():
   pos=np.array([float(p.find('position').get(a)) for a in 'xyz']);
   if abs(pos[2]-z)>16 or abs(pos[1]-19)>11:continue
   t=tr(p)
   if t is None:continue
   filt=(t[:,:,1].max(1)>15.45)&(t[:,:,1].min(1)<22.4)&(side*t[:,:,0]).max(1).__gt__(.8)&(t[:,:,2].max(1)>z-2.35)&(t[:,:,2].min(1)<z+2.35)
   if np.any(filt):
    t=t[filt];candidate.append((t,color(p))); role=fm.get(i,'foundation');
    if side==1 and loc=='fore' and ((9930<=i<=10040) or (('shell' in role or 'coaming' in role or 'return' in role or 'hood' in role or 'cheek' in role or 'searchlight' in role) and float(p.find('position').get('x'))>0)):
     v=t.reshape(-1,3);print(i,p.get('id'),role,np.round(v.min(0),3),np.round(v.max(0),3))
  for k in data.files:
   if not k.startswith('gsb'):continue
   t=data[k];f=(t[:,:,1].max(1)>15.45)&(t[:,:,1].min(1)<22.4)&((side*t[:,:,0]).max(1)>.8)&(t[:,:,2].max(1)>z-2.35)&(t[:,:,2].min(1)<z+2.35)
   if np.any(f):ref.append((t[f],[113,126,130]));
  def pair(ls):return np.concatenate([t for t,_ in ls]),np.concatenate([np.tile(c,(len(t),1)) for t,c in ls])
  stock[loc,side]=pair(candidate); source[loc,side]=pair(ref)
im=Image.new('RGB',(1200,4*220));draw=ImageDraw.Draw(im)
for row,(loc,side) in enumerate(stock):
 z=16.2405 if loc=='fore' else -13.3155
 for col,(cache,view,label) in enumerate([(source,[side,.30,.76],'OBJ quarter'),(stock,[side,.30,.76],'Save quarter'),(stock,[side,.03,.0],'Save outboard'),(stock,[side*.04,.07,.99],'Save fore')]):
  t,c=cache[loc,side];ctr=np.array([side*4.05,18.85,z]); tile=raster(t,c,ctr,view,[-side*.74,0,side] if col in [0,1] else ([0,0,side] if col==2 else [1,0,0]),(300,204),39);im.paste(tile,(col*300,row*220+16));draw.text((col*300+4,row*220),f'{loc} {side:+d}  {label}', fill='white')
im.save(w/('lamps_review_'+(Path(sys.argv[1]).stem if len(sys.argv)>1 else 'merged')+'.png'))
