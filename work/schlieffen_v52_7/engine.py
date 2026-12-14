import UnityPy,struct
from pathlib import Path
game=Path("D:/Steam/steamapps/common/NavalArt/NavalArt_Data")
env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
for o in env.objects:
 if o.type.name=='TimeManager':print(o.get_raw_data()[:32].hex(),struct.unpack_from('<f',o.get_raw_data()))
 if o.type.name!='ResourceManager':continue
 for k,ref in o.read().m_Container:
  if k!='parts/44':continue
  for c in ref.read().m_Component:
   q=c.component
   if q and q.type.name=='MonoBehaviour' and q.deref().read(check_read=False).m_Script.read().m_ClassName=='Part_Engine':
    raw=q.deref().get_raw_data()
    print([(i,round(x,4)) for i,x in enumerate(struct.unpack_from('<%df'%(len(raw)//4),raw)) if 0.01<abs(x)<1e6][:35])
