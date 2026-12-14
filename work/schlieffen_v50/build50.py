from live import *
import json
cut=-2.52
restored=[]
for i,j in pairs.items():
 if V[i][:,1].max()<=cut+.00001:
  a.edits[i]=clone(p[i]);a.removed.add(j);restored.append(i)
for i in red:
 assert i not in a.removed
 a.edits[i]=clone(q[i])
 c=a.edits[i].find('color');c.attrib.clear();c.attrib.update(old[i].find('color').attrib)
for i in box:
 v=verts(q[i])
 if v[:,1].max()<=cut+.021:a.removed.add(i)
 elif v[:,1].min()<cut+.021:
  for k in [0,1,4,5]:
   v[k]+=(v[k+2]-v[k])*((cut-v[k,1])/(v[k+2,1]-v[k,1]))
  a.mesh(i,v)
inv={j:i for i,j in pairs.items()}
zones={}
def choose(i,u):
 g=memberships(a,i)
 x,y,z=xyz(u)
 if i in box:return None
 if i in range(270317,270461):return 'ring',380
 if u.get('id') not in ('0','701') or u.get('ignorePhysics')=='true':return None
 if g in [('3',),('5',)]:
  if y>10:return 'upper',19
  return ('deck',50) if -106<z<85 else ('end deck',27)
 if g==('6',):return 'ends',27
 if g in [('1',),('2',)] or inv.get(i,i) in pairs or i in [270039,270040]:
  if z>90.13:
   if -2.52<=y<5.39:return 'forward band',100 if z<103 else 60
   return 'ends',27
  if z< -93.61:
   if -1.04<=y<5.39 and z>-128:return 'aft band',150
   return 'ends',27
  if y< -2.52:return 'lower',32
  if y< -1.04:return 'lower band',315
  if y<0:return 'waterline',380
  if y<3.0775:return 'middle',350
  if y<5.39 or (y<7.75 and z>43):return 'upper band',150
  return 'upper',19
 if g==('0',) and y>5.5 and u.find('armor').get('value') in ['50','15','16']:return 'upper',19
for i,u in q.items():
 if i in a.removed:continue
 t=choose(i,a.edits.get(i,u))
 if not t:continue
 zone,mm=t
 zones[i]=[zone,mm]
 if int(a.edits.get(i,u).find('armor').get('value'))!=mm:
  a.edits.setdefault(i,clone(u)).find('armor').set('value',str(mm))
print(len(restored),len(a.removed),Counter(t[0] for t in zones.values()))
a.details.update(restored=restored,zones=zones,cut=cut)
out=D/'Schlieffen_V50.na'
f=a.commit(out)
print(len(f),len(a.edits))
