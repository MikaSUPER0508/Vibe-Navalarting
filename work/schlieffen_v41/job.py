from pathlib import Path
import sys
J=Path(__file__).resolve().parent
sys.path.insert(0,str(J.parent/'schlieffen_v40'))
from core40 import *
base.HERE=J
inp=J/'input.na';first=J/'01_stairs.na';second=J/'02_crane.na';target=J/'Schlieffen_V41.na'
def save(k,x):(J/(k+'.json')).write_text(json.dumps(x,indent=1,ensure_ascii=False),encoding='utf8')
def staircheck(c):
 conflicts=[]
 for i,x in c.items():
  if x.get('id')!='318':continue
  t=stock(x,db['318']);l,h=t.min((0,1)),t.max((0,1))
  s=1 if i not in [62079,62087] else -1
  lane=box(l[0]+.012,l[2]-(.19 if s<0 else 0),h[0]-.012,h[2]+(.19 if s>0 else 0))
  for j,u in c.items():
   if u.get('id') not in ['1299','1300','1301']:continue
   q=posts(u);y=q[0,1]
   if l[1]-.06<y<h[1]+.6 and LineString(q[:,[0,2]]).intersects(lane):conflicts.append([i,j])
 return conflicts
if __name__=='__main__':
 r=Revision(inp);p=r.parts
 print('before',staircheck(p))
 r.removed.update([274422,274425])
 new=[]
 for s in (-1,1):
  for y,x,z,X,Z in [(10.381,4.56,26.23,5.5,26.23),(12.778,4.56,23.74,5.5,23.74),(15.178,4.48,26.199,4.48,26.56)]:
   new.append(rail(r,(s*x,z),(s*X,Z),y))
 c=r.commit(first)
 print('after',staircheck(c));print(new)
 save('stairs',dict(before=staircheck(p),after=staircheck(c),added=new))
 m=survey_mesh(c)
 for i in new:
  for X,y,Z in posts(c[i]):print(i,X,Z,cover(m,y-.0004).distance(Point(X,Z)))
