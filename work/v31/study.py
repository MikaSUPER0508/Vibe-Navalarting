from look import *
A,ap=load('outputs/St_Vincent_V22_OBJ.na')
for e in ap.values():
 i=int(e.get('instanceId'));v=get(e) if e.get('id')=='701' else None
 if v is not None and v[:,1].max()>24 and ((i<25) or i in [331,349,350,330]):print(i,v.min(0).round(2),v.max(0).round(2))
for y in (4.051,8.511,9.3194,10.03):
 a=np.array(section(y).simplify(.006).exterior.coords);print(y,a[(a[:,0]>=-.001)].round(2).tolist())
