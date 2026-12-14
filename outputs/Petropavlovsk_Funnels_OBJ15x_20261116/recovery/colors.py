from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
from PIL import Image
P=Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克 (2)')
maps={};name=''
for l in (P/'彼得罗巴甫洛夫斯克.mtl').read_text(encoding='utf-8-sig').splitlines():
    if l.startswith('newmtl '):name=l.split()[1]
    elif l.startswith('map_Kd '):maps[name]=l.split(maxsplit=1)[1]
s=np.load(D/'source.npz');v=s['v'];f=s['f'];uv=s['uv'];uf=s['uf'];m=s['materials'];c=v[f].mean(1)
sel=(abs(c[:,0])<2.5)&(abs(c[:,2])<3.6)&(c[:,1]>11)&(c[:,1]<18.3)
vals=[]
for mat in np.unique(m[sel]):
    mask=sel&(m==mat)&np.all(uf>=0,axis=1)
    if mat not in maps:continue
    img=np.array(Image.open(P/maps[mat]).convert('RGB'));q=uv[uf[mask]].mean(1)%1
    col=img[np.clip(((1-q[:,1])*img.shape[0]).astype(int),0,img.shape[0]-1),np.clip((q[:,0]*img.shape[1]).astype(int),0,img.shape[1]-1)]
    vals.extend(col.tolist());print(mat,maps[mat],len(col),np.median(col,axis=0))
val=np.array(vals);(D/'source_colors.json').write_text(json.dumps(dict(median=np.median(val,axis=0).tolist(),percentile_60=np.percentile(val,60,axis=0).tolist()),indent=2),encoding='utf-8')
