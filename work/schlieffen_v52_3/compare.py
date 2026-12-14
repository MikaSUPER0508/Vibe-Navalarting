from physics import *
a=Revision(D/'live.na');q=a.parts
print(len(q),len(p),len(q.keys()-p.keys()),len(p.keys()-q.keys()))
print(Counter((u.get('id'),u.get('ignorePhysics'))for i,u in q.items() if i not in p).most_common(10))
sel=[i for i in p.keys()&q.keys() if np.max(abs(xyz(q[i])-xyz(p[i])))>.0001 or q[i].find('armor').attrib!=p[i].find('armor').attrib or color(q[i])!=color(p[i])]
print(len(sel),[(i,xyz(q[i]),xyz(p[i]),color(q[i]))for i in sel[:4]])
for i in q.keys()-p.keys():
 print(i,q[i].get('id'),xyz(q[i]),xyz(q[i],'scale'))
 if q[i].get('id')=='701':print(verts(q[i]))
print('lost',[(i,p[i].get('id'),xyz(p[i]))for i in p.keys()-q.keys()])
print('moving',[(i,xyz(q[i])) for i in sel if np.max(abs(xyz(q[i])-xyz(p[i])))>.0001][:6])
print('armor',Counter((p[i].find('armor').get('value'),q[i].find('armor').get('value'))for i in sel))
print([(i,xyz(q[i]))for i in [277914,277929,277924] if i in q])
print([(i,xyz(u).round(2)) for i,u in q.items()if u.get('id')=='701' and stats(u,spec)[1]>4000][:4])

