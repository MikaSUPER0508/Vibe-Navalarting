from pathlib import Path
from struct import unpack_from,calcsize
import mmap
p=Path(r'D:\STEAM\steamapps\common\NavalArt\NavalArt_Data\resources.assets')
with p.open('rb') as f:
 a=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
 start=a.find(b'\x0c\x00\x00\x00WeaponConfig')+16
 data=a[start:start+7000]
o=0
def read(fmt):
 global o
 v=unpack_from('<'+fmt,data,o)
 o+=calcsize('<'+fmt)
 return v[0] if len(v)==1 else v
def curve():
 n=read('i')
 assert 0<=n<=100,(o,n)
 keys=[read('4fi2f') for _ in range(n)]
 ends=read('3i')
 return [(round(k[0],4),round(k[1],6),round(k[2],6),round(k[3],6),k[4]) for k in keys],ends
for j in range(read('i')):
 typ,n=read('2i')
 print('projectile',typ,n)
 for k in range(n):
  print('ammo',o,read('iff'))
  for name in ('damage','explosion_damage','explosion_range'):
   print(name,curve())
  print('21 floats preview',unpack_from('<15f',data,o))
  print('tail',read('10f'))
  ln=read('i')
  assert 0<=ln<=250,(o,ln)
  print(data[o:o+ln])
  o=(o+ln+3)&~3
  print('valid',read('i'),'modifiers',read('2f'))



