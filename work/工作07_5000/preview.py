import sys, xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw, ImageFont
w=Path('work/工作07_5000');sys.path[:0]=['work/schlieffen_v4','NavalArt_Agent_Kit/navalart-native-shipwright/scripts'];from native_geometry import mesh,rotation;from delivery import raster
fn=Path(sys.argv[1]);r=ET.parse(fn).find('ship'); stock={};
for path in [Path('work/schlieffen_v17_upper/stock.npz'),w/'funnels/stock.npz']:
 z=np.load(path);stock.update({k:z[k] for k in z.files})
for f in (w/'funnels').glob('stock*.npy'):stock[f.stem[5:]]=np.load(f)
OBJ=np.load('work/schlieffen_v17_upper/reference.npz'); src=np.concatenate([OBJ[k] for k in OBJ.files if k.startswith('gsb')]);print('source/reference objects',len(OBJ.files),'source tris',len(src));
tris=[];colors=[]; skipped=Counter();
for p in r.findall('part'):
 geom=mesh(p);code=p.get('id');
 if geom is not None:v,f=geom;t=v[f]
 elif code in stock:
  t=stock[code];sc=np.array([float(p.find('scale').get(k)) for k in 'xyz']);po=np.array([float(p.find('position').get(k)) for k in 'xyz']);t=t*sc@rotation(p.find('rotation')).T+po
 else:skipped[code]+=1;continue
 h=p.find('color').get('hex','7A7A7A');col=[int(h[j:j+2],16) for j in (0,2,4)];tris.append(t); colors.append(np.tile(col,(len(t),1)))
T,C=np.concatenate(tris),np.concatenate(colors);views=[('After deckhouse, starboard', [0,12.,-27.6],[.91,.50,-.52],38,(7,20,-36,-18)),('After deckhouse, port', [0,12.,-27.6],[-.91,.51,.45],38,(7,20,-36,-18)),('Fore funnel', [0,20,12.3],[.86,.4,-.44],20,(13,32,3,21)),('Fore bridge', [0,20,29],[.86,.45,.45],14,(7,37,19,40))]; can=Image.new('RGB',(1000,4*270),'#152433');d=ImageDraw.Draw(can)
for row,(label,center,view,s,(lo,hi,back,front)) in enumerate(views):
 for col,(tri,rgb,title) in enumerate([(src,None,'OBJ'),(T,C,'NavalArt')]):
  mask=(tri[:,:,2].max(1)>=back)&(tri[:,:,2].min(1)<=front)&(tri[:,:,1].max(1)>=lo)&(tri[:,:,1].min(1)<=hi);temp=tri[mask];color=rgb[mask] if rgb is not None else np.tile([117,130,138],(len(temp),1));tile=raster(temp,color,np.array(center),view,[0,0,-1],(500,245),s);can.paste(tile,(col*500,row*270+24));d.text((col*500+7,row*270+5),title+'  /  '+label,fill='white')
can.save(fn.with_suffix('.png'));print('skipped',skipped)

