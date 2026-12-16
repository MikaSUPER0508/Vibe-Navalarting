from pathlib import Path
import sys
folder=Path.cwd()
sys.path.insert(0,str(folder.parent/'schlieffen_v52_7'))
from hydro import *
for k,t in json.load(open(folder/'attr.json')).items():
 t['part_class']=t['cls'];spec[k]=t
for name,f in [('old','live.na'),('stage','Schlieffen_V53.na'),('new','Schlieffen_V54.na')]:
 items=Revision(folder/f).parts
 data=calibrated(items);a=arr(items)
 data['wl']=line(a,data['mass'])
 print(name,data['mass'],data['hp'],data['volume'],data['wl'])
 (folder/(name+'phys.json')).write_text(json.dumps(data,indent=2))
 np.savetxt(folder/(name+'.txt'),a[a[:,2]>0],fmt='%.12g')
