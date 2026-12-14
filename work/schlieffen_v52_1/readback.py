from dat import *
import json
out=D/'Schlieffen_V52.1.na'
d=json.loads((D/'Schlieffen_V52.1_check.json').read_text(encoding='utf8'))
print(d.keys())
print([(i,xyz(u),verts(u).min(0),verts(u).max(0)) for i,u in Revision(out).parts.items() if i in d['trim'][::10]])
