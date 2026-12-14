from info import *
exec((K.parent/'schlieffen_v44/shapes.py').read_text().split('from collections')[1].join(['from collections','']).split('cs=[]')[0])
src=list(source_hull().values())
cs=[]
for j,t in enumerate(src):
 for a in components(t):
  l=a.min((0,1));h=a.max((0,1));x,y,z=h-l
  if l[1]<4 or h[1]<5.5:continue
  if h[0]>=-.1 and (1.3<y<6 and min(x,z)<1.5 and max(x,z)<4 and len(a)>=4):
   print(j,len(a),l.round(2),h.round(2))
  cs.append(a)
