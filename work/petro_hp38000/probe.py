from pathlib import Path
import sys, struct
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_v25_detail/cached_deps'))
import UnityPy
game=Path(r'D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
seen=set()
for o in env.objects:
 if o.type.name!='ResourceManager':continue
 for n,p in o.read().m_Container:
  if n not in ['parts/0','parts/701','parts/726','parts/800','parts/175','parts/8','parts/1669','parts/108','parts/1277','parts/346'] or n in seen:continue
  seen.add(n)
  go=p.read()
  print('PREFAB',n,[pp.component.type.name for pp in go.m_Component],flush=True)
  for s in go.m_Component:
   q=s.component
   if not q or q.type.name!='MonoBehaviour':continue
   raw=q.deref().get_raw_data()
   header=q.deref().read(check_read=False)
   script=header.m_Script.read()
   if script.m_ClassName not in ['PartAttribute','Module','Part_Counterweight','AdjustableHull','VertexEditHull']:continue
   print('SCRIPT',script.m_ClassName,len(raw),raw.hex(),flush=True)
   try:
    print('TREE',q.deref().read_typetree(),flush=True)
   except Exception as e:
    print('TREE ERR',str(e)[:180],flush=True)

