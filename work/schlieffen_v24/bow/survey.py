from pathlib import Path
import numpy as np,collections,xml.etree.ElementTree as ET,sys,os
R=Path.cwd();W=R/'work/工作07_5000'; D=R/'work/schlieffen_v24/bow';sys.path.insert(0,str(R/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'));import native_geometry as ng
live=Path(os.environ['USERPROFILE'])/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V23.na';tree=ET.parse(live);s=tree.find('ship');ps={int(p.get('instanceId')):p for p in s.findall('part')}
groups={int(k):g.get('name') for g in s.findall('partGroups/group') for k in g.get('ids').split(',') if k}
def inventory():
 for i,p in ps.items():
  if p.get('id') not in ('701','0'):continue
  v=ng.mesh(p)[0];lo=v.min(0);hi=v.max(0)
  if hi[2]<79 or lo[2]>114.2 or hi[1]<3.0774 or lo[1]>8.5:continue
  print(i,groups.get(i),p.find('color').get('hex'),np.round(lo,3).tolist(),np.round(hi,3).tolist())
if __name__=='__main__':inventory()