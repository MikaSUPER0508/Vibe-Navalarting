from pathlib import Path
from struct import unpack_from
import mmap
p=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data')
with (p/'resources.assets').open('rb') as f:
 a=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
 print(a[:90].hex())
 for k in (b'weaponconfig',b'WeaponConfig',b'weaponConfig',b'ArmorImmunityM1',b'Torpedo',b'TORPEDO'):
  i=0
  for n in range(8):
   i=a.find(k,i)
   if i<0: break
   print(k,i,a[i-20:i+40].hex(' '),a[i:i+80])
   i+=len(k)

