from base import WD
from PIL import Image,ImageDraw,ImageFont
import os
names=[('wave','三处挡浪板 · 艏部内撑'),('green_deck','围板与独立面层'),('purple_deck','无遮边平台'),('front_funnel','前烟囱口'),('rear_funnel','后烟囱口'),('hatch','梯道开口')]
im=Image.new('RGB',(1260,704),'#25313a');d=ImageDraw.Draw(im);font=ImageFont.truetype(os.path.join(os.environ['WINDIR'],'Fonts','msyh.ttc'),17)
for i,(name,label) in enumerate(names):
    q=Image.open(WD/'renders'/(name+'.png')).convert('RGB')
    q.thumbnail((418,316))
    x=i%3*420;y=i//3*352
    im.paste(q,(x+(418-q.width)//2,y+30))
    d.text((x+8,y+4),label,font=font,fill='white')
im.save(WD/'renders/details.jpg',quality=91)

