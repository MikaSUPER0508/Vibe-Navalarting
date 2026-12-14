from pathlib import Path
q=Path('../schlieffen_v44/preview.py').read_text()
s='''from check import *
from PIL import Image,ImageDraw,ImageFont
def tris(parts):
 for i,(t,l,h) in M.items():
  if (h<ctr-rangev).any() or (l>ctr+rangev).any():continue
  yield t,np.array(list(bytes.fromhex(color(c[i]))),float)
'''
s+=q[q.index('def unit'):q.index("if __name__")].replace('1500;h=820','1040;h=650').replace('t-[0,7.53,-65.1]','t-ctr').replace('@mat*85','@mat*zoom')
s+='''
out=Image.new('RGB',(2080,1300),'white')
for n,(xyz0,az,alt,zoom) in enumerate([([9.45,7.5,43],110,27,94),([-6.25,7.1,-37.8],-118,32,89),([10,8.7,-.35],101,45,60),([-12,5.9,-73.2],-112,38,79)]):
 ctr=np.array(xyz0);rangev=np.array([5,5,8])*(88/zoom)
 pic=render(c,az,alt);out.paste(pic,(n%2*1040,n//2*650))
out.save('V47.png');out.resize((950,594),Image.Resampling.LANCZOS).save('thumb.png')
'''
Path('preview.py').write_text(s)
