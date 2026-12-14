from pathlib import Path
import pickle,json
import numpy as np
from PIL import Image
W=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work');D=Path(__file__).parent
p=pickle.loads((W/'parsed.pkl').read_bytes());cs={g['group']:g['components'] for g in json.loads((D/'components.json').read_text('utf-8'))}
out=[]
for group,component,label in [(455,40,'outer_thin_positive'),(455,39,'outer_thin_negative'),(455,124,'inner_thin_positive'),(455,123,'inner_thin_negative'),(455,100,'outer_fairing_positive'),(455,99,'outer_fairing_negative'),(63,24,'inner_fairing_positive'),(63,25,'inner_fairing_negative')]:
 g=p['groups'][group];inds=cs[group][component]['indices'];uv=p['uv'][g['fuv'][inds]];mat=p['materials'][g['mat']];path=W/'source'/mat['map_Kd'];im=np.array(Image.open(path).convert('RGB'));h,w=im.shape[:2]
 # Sample interior barycentric points on UV triangles. Tile wrapping follows
 # the original material and texture-v origin is bottom left.
 weights=np.array([[1/3]*3,[.6,.2,.2],[.2,.6,.2],[.2,.2,.6]])
 pos=np.einsum('sf,tfc->tsc',weights,uv).reshape(-1,2)%1
 pix=im[np.minimum((1-pos[:,1])*h,h-1).astype(int),np.minimum(pos[:,0]*w,w-1).astype(int)]
 med=np.median(pix,axis=0).round().astype(int)
 out.append(dict(label=label,group=group,component=component,texture=str(path),uv_samples=len(pos),median_rgb=med.tolist(),median_hex=''.join(f'{x:02X}' for x in med),p10=np.quantile(pix,.1,axis=0).round().astype(int).tolist(),p90=np.quantile(pix,.9,axis=0).round().astype(int).tolist()))
(D/'shaft_colors.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
