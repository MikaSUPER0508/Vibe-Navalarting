import sys
sys.path.insert(0,'../schlieffen_v41')
from job import *
D=Path.cwd();base.HERE=D
r=Revision(D/'input.na');p=r.parts
o=Revision(D.parent/'schlieffen_v52/Schlieffen_V52.na').parts
V={i:verts(u) for i,u in p.items() if u.get('id')=='701' and u.get('ignorePhysics')!='true'}
