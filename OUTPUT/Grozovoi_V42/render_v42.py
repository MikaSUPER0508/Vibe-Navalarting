from build_v42 import *
from deliver_v38 import render
from PIL import Image,ImageDraw,ImageFont

IMAGE=D/'Grozovoi_V42_Underwater_Bow.png'
def render_pair():
    patches=[]
    for file in (BASE,MODEL):
        _,s,p=read(file)
        selected=group_ids(s)['Bow Hull']+group_ids(s)['Hull Midbody']
        geometry=[]; colors=[]
        for i in selected:
            if p[i].get('id')!='701':continue
            v,f=N.mesh(p[i])
            t=v[f]
            t=t[(t[:,:,1].min(1)<.45)&(t[:,:,2].max(1)>50.)]
            if len(t):
                color=p[i].find('color').get('hex')
                geometry.extend(t)
                colors.extend([[int(color[j:j+2],16) for j in (0,2,4)]]*len(t))
        patches.append((np.array(geometry),np.array(colors)))
    page=Image.new('RGB',(1460,834),'#E1E9EF')
    draw=ImageDraw.Draw(page)
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
    draw.text((12,9),'雷暴 V42  艏部水下分段',font=font(26),fill='#253C4A')
    views=[('左舷水下线型',(-1,-.13,.10),[0,-2.45,58.5],[19.5,8.7]),
           ('右舷水下斜视',(1,-.56,.57),[0,-2.55,58.2],[17.4,8.2])]
    for row,(label,camera,center,span) in enumerate(views):
        for col,scene in enumerate(patches):
            x=10+col*725
            y=54+row*385
            draw.text((x+2,y),('V41 红标  ' if col==0 else 'V42 修整后  ')+label,font=font(18),fill='#253C4A')
            image=render(scene,camera,np.array(center),span,(716,355))
            page.paste(image,(x,y+25))
    page.save(IMAGE,optimize=True)
    write_json(D/'Preview.json',{'sha256':digest(MODEL),'image_sha256':digest(IMAGE),'image':IMAGE.name})
if __name__=='__main__':render_pair()
