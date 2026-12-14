from assembly import *
from preview import render,font
from probe import vec
from PIL import Image,ImageDraw
from validation import bounds_clip

def mesh_na(path):
    _,_,by,_=read_parts(path)
    t,c,ids=[],[],[]
    for i,p in by.items():
        if p.get('id') not in ('701','0'):continue
        v,f=ng.mesh(p)
        if not bounds_clip(v[None,:,:],[-5,13.5,6.5],[5,17.8,19.1])[0]:continue
        if v.min(0)[1]>17.80:continue
        rgb=[int(p.find('color').get('hex')[j:j+2],16) for j in (0,2,4)]
        t.extend(v[f]);c.extend([rgb]*len(f));ids.extend([i]*len(f))
    return np.array(t),np.array(c),np.array(ids)

def mesh_source():
    f=bounds_clip(M,[-5,13.5,6.5],[5,17.8,19.1]) & (M[:,:,1].max(1)<17.84)
    t=M[f]
    paint=np.tile((145,165,175),(len(t),1))
    return t,paint,np.arange(len(t),dtype=int)

def main():
    cases=[
       ('forward',(0.66,.18,.59),[.4,15.65,16.86],153,(1320,635)),
       ('sides',(1,.24,.10),[0.6,15.58,13.3],105,(1320,610)),
       ('port_aft',(-.74,.25,-.63),[-3.3,15.80,8.34],188,(1100,620)),
       ('starboard_aft',(.74,.25,-.63),[3.3,15.80,8.34],188,(1100,620)),
       ('top',(.33,1.,.28),[0.5,16.15,14.4],105,(1320,720))]
    settr=[('OBJ',mesh_source()),('V20',mesh_na(BASE)),('V21',mesh_na(OUT))]
    for name,view,center,scale,size in cases:
        sheet=Image.new('RGB',(size[0],3*(size[1]+30)), '#E7EFF4')
        d=ImageDraw.Draw(sheet)
        for j,(label,(t,c,ids)) in enumerate(settr):
            im,own=render(t,c,ids,size,view,np.asarray(center),scale)
            d.text((12,j*(size[1]+30)+2),label,font=font(18),fill='#243746')
            sheet.paste(im,(0,j*(size[1]+30)+30))
        sheet.thumbnail((1080,1750))
        sheet.save(HERE/f'{name}.png')
    print('5 rendered validation views')

if __name__=='__main__':
    main()

