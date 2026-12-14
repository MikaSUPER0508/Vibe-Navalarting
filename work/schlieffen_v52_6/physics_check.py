import sys
from pathlib import Path
folder=Path.cwd()
sys.path.insert(0,str(folder.parent/'schlieffen_v52_5'))
from hydro import *
for file in ['input.na','Schlieffen_V52.6.na']:
 items=Revision(folder/file).parts
 info=calibrated(items)
 print(file,line(arr(items),info['mass']),info['mass'],info['hp'],info['cm'],info['cb'])
