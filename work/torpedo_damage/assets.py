import sys
sys.path.insert(0, 'work/petro_v11_refine_20261121/_read_assets')
import UnityPy
from pathlib import Path
root=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
env=UnityPy.load(str(root/'resources.assets'))
for file in env.files.values():
 if hasattr(file,'objects'):
  for o in file.objects.values():
   if o.type.name=="ResourceManager":
    d=o.read_typetree()
    print([x for x in d['m_Container'] if 'weaponconfig' in x[0].lower() or 'torpedo' in x[0].lower()][:100])
   if o.type.name=="MonoScript":
    d=o.read()
    if d.m_ClassName in ['WeaponConfig','Weapon_TorpedoBehavior','TorpedoDataItem','ShipConfig']:
     print(o.path_id,d.m_ClassName)
   if o.type.name=="MonoBehaviour":
    d=o.parse_as_object(check_read=False)
    if 'weapon' in d.m_Name.lower() or 'torpedo' in d.m_Name.lower():
     print(o.path_id,d.m_Name,d.m_Script.m_FileID,d.m_Script.m_PathID)

