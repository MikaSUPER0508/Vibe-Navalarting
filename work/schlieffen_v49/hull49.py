from info import *
V={i:verts(u) for i,u in p.items() if u.get('id')=='701' and u.get('ignorePhysics')!='true'}
rows={}
for i,v in V.items():
 if v[:,1].min()<-7.521 or v[:,1].max()>2.811 or v[:,2].min()>100 or v[:,2].max()<-105:continue
 rows.setdefault(tuple(np.round([v[:,1].min(),v[:,1].max()],4)),[]).append(i)
if __name__=='__main__':
 for k,ids in sorted(rows.items()):
  print(*k,len(ids),[(i,round(float(V[i][:,2].min()),2),round(float(V[i][:,2].max()),2))for i in ids if any(V[i][:,2].min()<=z<V[i][:,2].max() for z in [-95,87])])
 for i in [270317,270425,270389,270353]:
  print(i,V[i].min(0),V[i].max(0),p[i].attrib)
 print(V[171],V[3145])
