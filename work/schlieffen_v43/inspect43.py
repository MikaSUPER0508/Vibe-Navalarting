from info import *
print('deleted',Counter((old[i].get('id'),color(old[i])) for i in old.keys()-p.keys()))
for i in [10203,11910,1269,11951,11952]:
 print(ET.tostring(p[i]) if i>0 and p[i].get('id')!='701' else verts(p[i]))
print(db.keys())
for i,u in p.items():
 x,y,z=xyz(u)
 if u.get('id') in ['1299','1300','1301'] and 19<y<22 and z>19 and x>0:print(i,posts(u)[[0,-1]])
 if u.get('id')=='701' and x>=0 and ((40<z<51 and 5.45<y<5.6) or (35<z<55 and 10.35<y<10.5) or (21<z<24 and 20.5<y<20.85)):show(i)
