from dock_delta import *
old=p
source=D/'live.na'
r=Revision(source);p=r.parts
V={i:verts(u) for i,u in p.items() if u.get('id')=='701' and u.get('ignorePhysics')!='true'}
for k,t in json.load(open('live_stock.json')).items():
 t['part_class']=t['cls'];spec[k]=t
for k,t in json.load(open('mods.json')).items():
 c=t['colliders'][0]
 spec[k]=dict(part_class=4,cls=4,volume=float(np.dot(c,c)),density=.25,armor=5,weight=-1,physical=True,components=t['components'])
oldraw,op,om,ov=measure(old)
def calibrated(q):
 now,loc,m,v=measure(q)
 mass,vol,hp=now-oldraw+[50000,158897,78001]
 cm=(np.array([.01558738,2.17596723,6.16576495])*50000+(m@loc-om@op))/mass
 cb=(np.array([.01558738,2.40024054,6.16576495])*158897+(v@loc-ov@op))/vol
 h,x=displacement_curve(loc[:,1],v.astype(F))
 return dict(mass=mass,volume=vol,hp=hp,cm=cm.tolist(),cb=cb.tolist(),offset=(cm-cb).tolist(),wl=float(np.interp(mass,x,h)))
if __name__=='__main__':
 print(calibrated(p))
 print(len(V),len(p))
