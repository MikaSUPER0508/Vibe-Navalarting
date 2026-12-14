from audit import *
from full import raster
from PIL import ImageDraw,ImageFont
from hashlib import sha256
out=K/'Schlieffen_V45.na'
assert c.keys()-p.keys()==pa.keys() and not p.keys()-c.keys()
edit=[]
for i,u in p.items():
 a=clone(c[i])
 if color(a)!=color(u):edit.append(i)
 a.find('color').set('hex',color(u))
 assert [(x.tag,x.attrib) for x in a.iter()]==[(x.tag,x.attrib) for x in u.iter()],i
assert all(c[i].get('ignorePhysics')=='true' and c[i].get('id')=='701' for i in pa)
assert not set(pa)-set(np.unique(np.load('result.npy')//256).tolist())
worst=check();assert max(worst)[0]<.001
print('edit',len(edit))
for i,u in c.items():
 if u.get('id')=='701':base.check_forward(i,*ng.mesh(u))
def hashfile(f):return sha256(f.read_bytes()).hexdigest()
d=dict(source=str(SAVES/'Schlieffen_V44.na'),source_hash=hashfile(K/'input.na'),sha256=hashfile(out),original=len(p),final=len(c),changed_colors=len(edit),new=len(pa),max_back_mm=1000*max(worst)[0],vertex_hulls=sum(u.get('id')=='701' for u in c.values()),overlay_by_color=Counter(color(c[i]) for i in pa))
print(d)
(K/'audit.json').write_text(json.dumps(d,indent=1,ensure_ascii=False),encoding='utf8')
idx=raster(c,13)
im=Image.new('RGB',(3000,1340),'#E6EEF0');draw=ImageDraw.Draw(im)
def label(x,y,t,size,col='#173544'):
 draw.text((x,y),t,font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size),fill=col)
label(80,35,'施里芬    /    SCHLIEFFEN    V45',56)
for n,(col,name) in enumerate(zip(['10151A','283137','65757B','F9F9F4'],['近黑','深灰','蓝灰','暖白'])):
 x=1820+270*n;draw.rectangle((x,52,x+73,95),fill='#'+col,outline='#BDC8CB');label(x+90,52,name,33)
for j,a in enumerate(idx):
 ids,inv=np.unique(a//256,return_inverse=True)
 colors=np.array([list(bytes.fromhex(color(c[i]))) if i in c else [230,238,240] for i in ids],np.uint8)
 pic=colors[inv.reshape(a.shape)];pic[a==0]=[230,238,240]
 y=139+567*j
 im.paste(Image.fromarray(pic).resize((3000,530),Image.Resampling.LANCZOS),(0,y))
 draw.line((80,y-10,2920,y-10),fill='#A6BAC1',width=2)
 label(80,y+5,['左舷   /   PORT','右舷   /   STARBOARD'][j],37)
 label(2715,y+7,'舰艏向右   →',30)
label(80,1267,'V45 存档回读   ·   0 / 701 号件基础色投影   ·   两舷同向展示',30)
im.save('Schlieffen_V45.png');im.resize((1200,536),Image.Resampling.LANCZOS).save('proof.png')

