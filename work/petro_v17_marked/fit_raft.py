from basis17 import *
from study import T,OB,split_components
from shapely.geometry import MultiPoint
ii=np.where(OB=='rsc043_petropavlovsk_1957_midback_220')[0]
fits=[]
for jj in split_components(T[ii],5):
    b=ii[jj];t=T[b];lo=t.min((0,1));hi=t.max((0,1))
    if 4.26<=lo[0] and hi[0]<=5.75 and 4.04<=lo[1] and hi[1]<=5.33 and 15.61<=lo[2] and hi[2]<23.2:
       print(int(b.min()),len(b),lo.round(4),hi.round(4))
       fits.append(b)
A=np.concatenate(fits)
pts=T[A].reshape(-1,3)
shift=(pts.min(0)+pts.max(0))/2
np.savez(D/'rafts.npz',**{'0':(pts-shift)[:,[2,1,0]].reshape(-1,3,3)})
report_json('rafts.json',[dict(dim=np.ptp(pts,axis=0).round(3),faces=len(A))])

