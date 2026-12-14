from pathlib import Path
import pickle,json,numpy as np
W=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work');D=Path(__file__).parent;p=pickle.loads((W/'parsed.pkl').read_bytes());V=p['v']*15
cs={g['group']:g['components'] for g in json.loads((D/'components.json').read_text('utf-8'))};out=[]
def add(group,component,label,color):
 f=p['groups'][group]['faces'][cs[group][component]['indices']];inds,inv=np.unique(f.ravel(),return_inverse=True)
 out.append(dict(name=label,vertices=V[inds].tolist(),faces=inv.reshape(-1,3).tolist(),color=[x/255 for x in color]))
for gi,ci in [(63,5),(455,0),(63,8),(63,32)]:add(gi,ci,f'original_hull_{gi}_{ci}',[99,62,58])
for gi,ci in [(455,40),(455,39),(455,124),(455,123)]:add(gi,ci,f'original_shaft_{gi}_{ci}',[94,81,62])
for gi,ci in [(455,100),(455,99),(63,24),(63,25)]:add(gi,ci,f'original_fairing_{gi}_{ci}',[99,85,68])
for gi in [120,121,123,124]:
 for ci in range(5):add(gi,ci,f'original_propeller_{gi}_{ci}',[153,139,76])
for gi,ci in [(63,14),(63,15),(63,30),(63,31),(455,53),(455,54),(455,67),(455,68)]:add(gi,ci,f'original_strut_{gi}_{ci}',[109,77,69])
(D/'preview_meshes.json').write_text(json.dumps(out),'utf-8')
