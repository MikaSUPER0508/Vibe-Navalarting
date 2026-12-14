from survey_v32 import *
from PIL import Image,ImageDraw,ImageFont
import review_v8 as W
from build_v31 import GROUP
keys=('midfront4','midfront11','midfront12','midfront15','midfront16','midfront29','midfront31',
      'midfront159','midfront2','midback4','midback8','midback100','midfront188','midfront189','midfront61','midfront62')
pallet=np.array([[229,89,77],[251,203,70],[119,199,79],[74,186,227],[236,123,213],[205,125,53],
                 [100,213,163],[208,198,235],[232,148,215],[248,156,86],[96,224,209],
                 [185,173,84],[233,164,110],[195,152,76],[113,212,175],[130,183,92]])
layers=[]
colors=[]
base=[]
centers=[]
for k in BV.C:
    if not k.startswith(('midfront','midback')): continue
    v=BV.V[BV.C[k]]
    if len(v)<8 or v[:,:,1].max()<4: continue
    v=v[v[:,:,1].max(1)>3.45]
    if k in keys:
        j=keys.index(k); layers.extend(v); colors.extend([pallet[j]]*len(v))
        centers.append((j,v.reshape(-1,3).mean(0)))
    else:base.extend(v)
sc=[(np.array(base+layers),np.concatenate([np.tile([94,106,113],(len(base),1)),np.array(colors)])),
    (geo,np.tile([103,121,134],(len(geo),1)))]
views=[([.72,.65,.22],[0,9.3,17.4],[22.,12.],32),
       ([-.66,.66,-.32],[0,9.3,-22.5],[20.,11.5],30)]
im_all=[]
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
for eye,center,view,res in views:
    cam=W.view(eye,center,view)
    u,w,d,box=cam
    side=[]
    for j,data in enumerate(sc):
        im,buf=W.raster(data,cam,32)
        rgb=np.asarray(im).copy();rgb[~np.isfinite(buf)]=[207,217,225]
        im=Image.fromarray(rgb)
        pen=ImageDraw.Draw(im)
        pen.text((8,9),'OBJ platforms' if j==0 else 'Latest V31',fill='#1f2b35',font=font)
        if j==0:
            targets=[]
            for k,c in centers:
                x,y=(c@u-box[0])*32,(box[3]-c@w)*32
                if 0<x<im.width-40 and 0<y<im.height-18:
                    targets.append((k,x,y))
            for k,x,y in targets:
                col=tuple(pallet[k].tolist()); tx=keys[k].replace('midfront','F').replace('midback','A')
                pen.rectangle((x-4,y-4,x+len(tx)*8+4,y+18),fill='#151f27')
                pen.text((x,y-2),tx,fill=col,font=font)
        side.append(im)
    im_all.append(side)
width=max(sum(a.width for a in s) for s in im_all)
height=sum(s[0].height for s in im_all)
all=Image.new('RGB',(width,height),(24,33,40)); y=0
for a,b in im_all:
    all.paste(a,(0,y)); all.paste(b,(a.width,y)); y+=a.height
all.thumbnail((1900,1300),Image.Resampling.LANCZOS)
all.save(D/'Platform_Survey.png')


