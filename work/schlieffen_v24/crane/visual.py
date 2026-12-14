from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE=Path(__file__).resolve().parent
WORK=HERE.parent.parent

C=np.array([7.50,-13.92])
DIR=np.array([-.357, .934]); SIDE=DIR[::-1]*np.array([1,-1])
def coords(t):
    d=t[:,:,[0,2]]-C
    return np.stack([d@SIDE,t[:,:,1],d@DIR],axis=-1)

def draw_all():
    src=np.load(WORK/'schlieffen_v17_upper/reference.npz')
    q=np.concatenate([coords(src[k]) for k in src if 'midback' in k])
    ok=(np.abs(q[:,:,0]).max(axis=1)<2.5)& (q[:,:,2].min(1)>-3.5)&(q[:,:,2].max(1)<21)&(q[:,:,1].min(1)>7.84)&(q[:,:,1].max(1)<20.1)
    q=q[ok]
    stock=np.load(HERE/'stock.npz')
    data={'OBJ':q,**dict(stock)}
    w,h=360,195
    im=Image.new('RGB',(w*3,h*5),(238,238,238));d=ImageDraw.Draw(im)
    for j,(name,t) in enumerate(data.items()):
        ox,oy=(j%3)*w,(j//3)*h
        t=t.copy()
        if name=='OBJ':
            t[:,:,1]-=7.88
        else:
            t[:,:,1]-=t[:,:,1].min()
            if np.abs(t[:,:,2].min())>np.abs(t[:,:,2].max()):t[:,:,2]*=-1
        order=np.argsort(t[:,:,0].mean(axis=1))
        lo=t.min((0,1));hi=t.max((0,1))
        s=min((w-18)/(hi[2]-lo[2]),(h-25)/(hi[1]-lo[1]))
        p=np.stack([ox+6+(t[:,:,2]-lo[2])*s,oy+h-8-(t[:,:,1]-lo[1])*s],-1)
        for k in order:
            col=int(90+65*(t[k,:,0].mean()-lo[0])/(hi[0]-lo[0]))
            d.polygon([tuple(u) for u in p[k]],fill=(col,col,col))
        d.text((ox+3,oy+2),str(name),fill='black')
    im.save(HERE/'forms.png')

def draw_obj_parts():
    import sys
    sys.path.insert(0,str(WORK/'schlieffen_v4'))
    from sections import components
    src=np.load(WORK/'schlieffen_v17_upper/reference.npz')
    key='gsb038_schlieffen_1944_midback_59__28'
    cs=components(src[key])
    ids=[84,85,86,87,90,92,155,156,159,160,192,193,194,250,274,275,959,979,981,1006,1011,1013,1016,1018]
    w,h=360,195
    im=Image.new('RGB',(w*4,h*6),(238,238,238));d=ImageDraw.Draw(im)
    for n,j in enumerate(ids):
        t=coords(cs[j]);ox,oy=(n%4)*w,(n//4)*h
        lo=t.min((0,1));hi=t.max((0,1)); sx=(w-16)/(hi[2]-lo[2] or 1); sy=(h-26)/(hi[1]-lo[1] or 1);s=min(sx,sy)
        pp=np.stack([ox+8+(t[:,:,2]-lo[2])*s,oy+h-8-(t[:,:,1]-lo[1])*s],-1)
        for k in range(len(pp)):d.polygon([tuple(q) for q in pp[k]],fill=(116,126,130))
        d.text((ox+3,oy+2),f'{j} {len(cs[j])}',fill='black')
    im.save(HERE/'obj_parts.png')

if __name__=='__main__':
    draw_all();draw_obj_parts()
