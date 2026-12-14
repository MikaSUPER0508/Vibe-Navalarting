from live48 import *
for i,u in p.items():
 x,y,z=xyz(u)
 if u.get('id')=='701':
  v=verts(u);l=v.min(0);h=v.max(0)
  if h[0]>2.8 and l[0]<5.3 and h[1]>=22.1 and l[1]<24.8 and h[2]>=27.59 and l[2]<31.72:show(i)
for i in diff:
 if 18<xyz(p[i])[1]<22 and xyz(p[i])[2]>18:show(i)
for i in [240006,next(i for i in diff if color(p[i])=='4B4B4B')]:print(ET.tostring(p[i]));print(ET.tostring(o[i].find('color')))
print(Counter((color(u),u.find('color').get('deckType'),round(float(xyz(u)[1]),3)) for u in p.values() if u.get('id')=='701' and xyz(u)[1]>18 and color(u) in ['4B4B4B','786A5D']))
for i,u in p.items():
 if u.get('id')=='701':
  try:base.check_forward(i,*ng.mesh(u))
  except:print('bad',i)

