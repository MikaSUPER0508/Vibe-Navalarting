from localize import *
from hashlib import sha256
from PIL import Image,ImageDraw
print('ring tail')
for i in range(16187,16201):
    if i in by:print(desc(i))
print('metadata',ship.attrib,[e.tag for e in ship if e.tag!='part'])
print('bridge around')
for i,e in by.items():
    x,y,z=vec(e)
    if abs(x)>4.5 or not 10.3<z<19.1 or not 9.8<y<17.2:continue
    if e.get('id')=='701':
        v,_=ng.mesh(e)
        note=tag.get(i,'')
        if np.ptp(v[:,1])<.15 and 'rim' not in note and 'bridge' not in note:continue
    print(desc(i))
