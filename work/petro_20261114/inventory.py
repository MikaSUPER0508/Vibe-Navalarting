from pathlib import Path
import numpy as np,json,collections
D=Path('work/petro_20261114');d=np.load(D/'source.npz');v=d['v'];f=d['f'];C=json.loads((D/'components.json').read_text('utf8'))
for r in C:
 if r['lo'][1]<0 and r['hi'][2]<-50 and r['area']>.1:print(r['id'],r['faces'],round(r['area'],2),np.round(r['lo'],3),np.round(r['hi'],3))
print('architectural >3 area',sum(r['area']>3 and r['hi'][1]>6 for r in C))
