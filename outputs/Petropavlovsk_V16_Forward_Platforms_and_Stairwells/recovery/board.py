from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'petro_funnels_20261116/_deps'))
from PIL import Image,ImageDraw,ImageFont
import os
D=Path(__file__).resolve().parent/'renders'
views=[('bridge','前部上层建筑'),('platforms','平台与围板 · 局部剖视'),('low_rail','1 米矮栏杆'),('fore_braces','舰首第一道挡浪板内撑'),('funnel_foundation','一号烟囱基底 · 移开上部显示'),('stairwell','13.08 米层梯口 · 局部剖视')]
board=Image.new('RGB',(1350,744),'#293138');d=ImageDraw.Draw(board);f=ImageFont.truetype(os.path.join(os.environ['WINDIR'],'Fonts','msyh.ttc'),18)
for i,(img,txt) in enumerate(views):
 p=Image.open(D/(img+'.png')).convert('RGB');p.thumbnail((446,332));x=(i%3)*450;y=(i//3)*372
 board.paste(p,(x+(450-p.width)//2,y+33));d.text((x+12,y+5),txt,font=f,fill='white')
board.save(D/'V16_细部.jpg',quality=93)

