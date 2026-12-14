from pathlib import Path
from collections import defaultdict
import sys, json
import xml.etree.ElementTree as E
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_v25_detail/cached_deps'))
import UnityPy
game=Path(r'D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
plans={'weapon collection.namod':('35419','35616','35731'),
       'soviet radar set.namod':('1940015','1940017','1940065','1940066','1940067'),
       'soviet director set.namod':('1950213',)}
paths=list(game.glob('mods/*/*.namod'))
paths+=list((game.parents[2]/'workshop/content/842780').glob('*/*.namod'))
result={}
for name,ids in plans.items():
 path,=[p for p in paths if p.name.lower()==name]
 configs=list(path.parent.glob('*config.xml'))
 config=next((p for p in configs if p.stem.lower().removesuffix('config')==path.stem.lower()),configs[0])
 rules={p.get('Path'):p.attrib for p in E.parse(config).getroot().iter('Part')}
 env=UnityPy.load(str(path))
 for uri, ptr in env.container.items():
  k=Path(uri).stem
  if not uri.endswith('.prefab') or k not in ids:continue
  go=ptr.read()
  cols,mb=[],[]
  for e in go.m_Component:
   if not e.component:continue
   ty=e.component.type.name
   if ty=='BoxCollider':
    c=e.component.read()
    cols.append([c.m_Size.x,c.m_Size.y,c.m_Size.z])
   if ty=='MonoBehaviour':
    q=e.component.deref().read(check_read=False)
    mb.append(q.m_Script.read().m_ClassName)
  row=dict(rule=rules.get(k),colliders=cols,components=mb)
  result[k]=row
  print(k,row,flush=True)
(d/'mods.json').write_text(json.dumps(result),encoding='utf8')
