from pathlib import Path
import sys, struct
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_v25_detail/cached_deps'))
import UnityPy
game=Path(r'D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
print('objects',len(env.objects),flush=True)
for p in env.objects:
 if p.type.name!='ResourceManager':continue
 c=p.read().m_Container
 print('resource count',len(c),[(n,v.path_id) for n,v in c if 'shipconfig' in n.lower()],flush=True)
 for name,ptr in c:
  if 'shipconfig' not in name.lower():continue
  rec=ptr.deref()
  try:
   print(rec.read_typetree())
  except Exception as e:
   print('tree failure',str(e)[:400])
  data=rec.get_raw_data()
  print('raw',len(data),data.hex(),[struct.unpack_from('<f',data,i)[0] for i in range(len(data)-16,len(data),4)])
