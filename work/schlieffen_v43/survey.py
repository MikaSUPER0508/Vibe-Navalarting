from info import *
for i in sorted(old.keys()-p.keys()):
 if old[i].get('id')=='701':print('del',i,xyz(old[i]))
for i in [10203,11910,10233,11888]:
 print(i,posts(p[i])[[0,-1]])
for i,u in p.items():
 x,y,z=xyz(u)
 if u.get('id') in ['1299','1300','1301'] and 20.72<y<20.74:print(i,posts(u)[[0,-1]][:,[0,2]].round(3).flatten())
 if u.get('id')=='701' and x>=0 and ((35<z<53 and 5.25<y<5.65) or (30<z<55 and 10.1<y<10.6)):show(i)
print(Counter((color(u),round(verts(u)[:,1].max(),3)) for i,u in p.items() if u.get('id')=='701' and -12<xyz(u)[2]<17 and 13<xyz(u)[1]<25 and np.ptp(verts(u)[:,1])<.35))
print(ET.tostring(p[1269]))
