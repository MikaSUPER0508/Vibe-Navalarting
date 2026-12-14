from pathlib import Path
import sys,numpy as np
sys.path.insert(0,'work/schlieffen_v17_upper')
import extract_stock as s
import UnityPy
root=s.GAME
env=UnityPy.load(str(root/'globalgamemanagers'),str(root/'resources.assets'))
r=dict(next(obj.read().m_Container for obj in env.objects if obj.type.name=='ResourceManager'))
for i in [1148,1313,1557,251]:
 f=np.concatenate(list(s.walk(r[f'parts/{i}'].read(),np.eye(3),np.zeros(3),True)));p=np.unique(np.round(f.reshape(-1,3),4),axis=0)
 print(i,len(f),p.min(0),p.max(0),[len(np.unique(p[:,q])) for q in range(3)])
 if i==1148:np.save('work/工作07_5000/funnels/stock1148.npy',f);print('stock1148 points',p[:28].tolist())
