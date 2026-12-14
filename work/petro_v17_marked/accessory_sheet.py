from basis17 import *
from PIL import Image,ImageDraw,ImageFont
stem=sys.argv[1] if len(sys.argv)>1 else 'accessory_options'
meta=json.loads((D/(stem+'.json')).read_text('utf8'))
src=np.load(D/(stem+'.npz'))
board=Image.new('RGB',(1320,1350),'#30383f');draw=ImageDraw.Draw(board)
view=np.array([.44,.63,.62]);view/=np.linalg.norm(view)
right=np.cross([0,1,0],view);right/=np.linalg.norm(right)
up=np.cross(view,right)
for key in src.files:
    k=int(key); tri=src[key].copy(); tri[:,:,2]*=(-1 if np.count_nonzero(tri[:,:,2]>np.median(tri[:,:,2]))<0 else 1)
    base=np.array([110+k%6*220,42+k//6*111])
    dims=meta[k]['dim']
    for offset,sign in [(-50,1),(55,-1)]:
        t=tri.copy(); t[:,:,2]*=sign
        p=t@np.array([right,-up]).T
        mid=(p.max((0,1))+p.min((0,1)))/2
        p=(p-mid)*(96/max(np.ptp(p.reshape(-1,2),axis=0)))+base+[offset,0]
        norms=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        norms/=np.maximum(np.linalg.norm(norms,axis=1)[:,None],1e-12)
        for i in np.argsort((t@view).mean(1)):
            s=int(110+130*abs(norms[i]@np.array([.3,.85,.3])))
            draw.polygon([tuple(pt) for pt in p[i]],fill=(s,s,s))
    draw.text(tuple(base+[-98,44]),f'{k}   {dims}   {meta[k]["faces"]}',fill='white')
board.crop((0,0,1320,111*((len(src.files)+5)//6))).save(D/(stem+'.jpg'),quality=93)

