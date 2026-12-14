
from refit_v22 import *
from verify_v19 import mesh
import review_v8 as W
import review as V
def scenes(path,highlight):
    _,body,group=R.read(path)
    tri,colors=[],[]
    for i,part in body.items():
        v,f=R.geom(part)
        c=np.array([102,111,118]) if i not in highlight else highlight[i%len(highlight)] if isinstance(highlight,list) else highlight[i]
        tri.extend(v[f])
        colors.extend([c]*len(f))
    return np.asarray(tri),np.asarray(colors)
if __name__=='__main__':
    b=json.loads((D/'Build.json').read_text('utf8'))
    before_keel={i:W.B.preview.color(colors[i]) for i in marks['FF0000']+marks['00FF00']}
    blocks=np.array([[185,144,102],[123,145,153],[164,158,120],[144,166,138]])
    hull={i:blocks[j%len(blocks)] for j,i in enumerate(b['keel']['new']+b['keel']['border'])}
    aft={i:blocks[j%len(blocks)] for j,i in enumerate(b['stern_deck']['spans'])}
    paint={i:[210,134,92] for i in b['stern_deck']['removed']}
    V.preview(D/'Grozovoi_V22_Structure.png',
        [('Marked V21',scenes(BASE,{**before_keel,**paint})),('V22',scenes(OUT,{**hull,**aft}))],
        [('Aft weather deck',[.45,1,-.57],[0,3.8,-62.2],[6.2,6.25],60),
         ('Lower stern through-sections',[.57,-.85,-.46],[0,-1.7,-59.9],[7.2,3.35],66)])

