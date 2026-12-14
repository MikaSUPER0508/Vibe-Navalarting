import sys
sys.path.insert(0,'../schlieffen_v49')
from plan import *
import json
D=Path.cwd()
base.HERE=D
old=Revision(K/'Schlieffen_V49.na').parts
a=Revision(D/'input.na');q=a.parts
d=json.load(open(K/'Schlieffen_V49_check.json'))
pairs={int(i):j for i,j in d['pairs'].items()}
box={int(i):j for i,j in d['box'].items()}
red=[i for i in q if color(q[i])=='FF0000' and (i not in old or color(old[i])!='FF0000')]
if __name__=='__main__':
 print(len(q),len(red),len(q.keys()-old.keys()),Counter(color(q[i]) for i in q if i in old and color(q[i])!=color(old[i])).most_common(10))
 print(Counter((round(float(verts(q[i])[:,1].min()),3),round(float(verts(q[i])[:,1].max()),3),box.get(i,['shell'])[0]) for i in red if q[i].get('id')=='701').most_common(35))
 for i in red[:8]:print(i,xyz(q[i]))
