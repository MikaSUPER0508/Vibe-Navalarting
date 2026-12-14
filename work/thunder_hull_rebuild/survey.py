from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'thunder_stage1'))
from build import V,C
from meshops import normal,unit
import numpy as np
from PIL import Image,ImageDraw
KEYS=['stern0','midback0','midfront1','bow0']
F=np.concatenate([C[k][:,::-1] for k in KEYS])
T=V[F]
def cut(t,s,axis=2):
    x=t[:,:,axis]
    crop=(x.min(1)<s)&(x.max(1)>=s)
    result={}
    for a,b in ((0,1),(1,2),(2,0)):
        ii=np.flatnonzero(crop&((x[:,a]<s)!=(x[:,b]<s)))
        p,q=t[ii,a],t[ii,b]
        u=(s-p[:,axis])/(q[:,axis]-p[:,axis])
        for i,v in zip(ii,p+u[:,None]*(q-p)): result.setdefault(i,[]).append(v)
    ids=[i for i,v in result.items() if len(v)==2]
    return np.asarray([result[i] for i in ids]),np.asarray(ids,int)
if __name__=='__main__':
    for k in KEYS:
        t=V[C[k][:,::-1]]
        n=unit(normal(t))
        ix=np.where((n[:,1]>.91)&(t.mean(1)[:,1]>2.5))[0]
        print(k,'bounds',t.min((0,1)),t.max((0,1)), 'up',len(ix))
    stations=[-66.8,-65,-62,-59,-56,-52,-45.5,-40,-32,-24,-16,-8,0,8,14.5,18,22,24,26,29,34,39,42,46,50,54,56.8,58.2,59.4,61,62.3,64,66,67.7]
    im=Image.new('RGB',(5*245,7*187),(20,28,40));d=ImageDraw.Draw(im)
    n=unit(normal(T))
    for j,z in enumerate(stations):
        x0=(j%5)*245+122;y0=(j//5)*187+96
        seg,ix=cut(T,z)
        d.text((x0-112,y0-91),f'Z={z}',fill='white')
        for q,i in zip(seg,ix):
            c=(112,158,185)
            if n[i,1]>.63 and q[:,1].mean()>2:c=(226,166,65)
            if n[i,1]<-.5 and q[:,1].mean()>2:c=(220,75,92)
            d.line([(x0+x*15,y0-y*13) for x,y,_ in q],fill=c,width=2)
    im.save(D/'sections.png')
    np.savez(D/'source.npz',t=T)

