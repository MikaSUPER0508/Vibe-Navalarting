import os,sys
sys.path.insert(0,'')
from pathlib import Path
folder=Path.cwd()
os.chdir('../../schlieffen_v53')
from model import *
from fetch import walk, GAME, UnityPy
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
res=dict(next(obj.read().m_Container for obj in env.objects if obj.type.name=='ResourceManager'))
saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
ships=[read(next(saves.rglob(k))) for k in ['Schlieffen_V54.na','Grozovoi_V52.na','705*修订*.na','USS CGN-42 Alaska.na']]
for k in sorted({u.get('id') for parts in ships for u in parts.values()}-set(stock)-{'0','701','251'}):
 key='parts/'+k
 if key in res:
  arr=list(walk(res[key].read(),np.eye(3),np.zeros(3),True))
  if arr:stock[k]=np.concatenate(arr)
for index,parts in enumerate(ships):
 with (folder/('ship%d.bin'%index)).open('wb') as f:
  missing=0
  for u in parts.values():
   t=mesh(u)
   if t is not None:t.astype('<f4').tofile(f)
   else:missing+=1
  print(index,len(parts),missing,f.tell())
