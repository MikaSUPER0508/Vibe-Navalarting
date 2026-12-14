from measure_input import *
from core import mesh,vector
from collections import Counter
import shutil

live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/VMF Imperator Aleksandr III.na'
snapshot=HERE/'Input_1669_latest.na'
shutil.copy2(live,snapshot)
assert digest(snapshot)==digest(live)
parts,live_groups=read(snapshot)
_,groups=read(V10)
nodes={i:mesh(parts[i])[0] for i in groups['Main hull']+groups['Round hull']}
starts=np.array([v[:,2].min() for v in nodes.values()])
ends=np.array([v[:,2].max() for v in nodes.values()])
print('hash',digest(snapshot),'count',len(parts))
levels=np.unique(np.r_[starts,ends].round(4))
stations=[z for z in levels if -70<z<68 and not np.any((starts<z-.00012)&(ends>z+.00012))]
print('stations',stations)
print('long segments',[(i,parts[i].get('id'),round(v[:,2].min(),3),round(v[:,2].max(),3)) for i,v in nodes.items() if np.ptp(v[:,2])>10][:32])
