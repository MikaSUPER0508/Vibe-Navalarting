
from build_v12 import *
from railings import *
_,p,g=read(MODEL)
rows=aft_sections()
for i in (5569,5652,5454,7506,7522,7534):
    if i not in p:continue
    v,f=R.actual(p[i]);print(i,v.round(5).tolist())
for z in [-59.6655,-59.2,-58.8,-58.55,-58.48,-58.45,-58.4,-58.1,-57.7,-57.28]:
    s,_=B.cut(T,z)
    f=s.reshape(-1,3);f=f[f[:,1]>3.25]
    a=f[np.argmax(f[:,0])]
    xx=np.interp(z,rows[:,0],rows[:,1])
    print(z,a.round(6).tolist(),round((a[0]-xx)*1000,5))

