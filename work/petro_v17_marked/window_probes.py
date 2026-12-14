from geom17 import *
from study import split_components
t=ranked[0]
q=t[(t[:,:,1].min(1)>14.625)&(t[:,:,1].max(1)<14.926)&(t[:,:,2].min(1)>16.1)&(np.ptp(t[:,:,1],axis=1)>.27)]
for a in split_components(q):
 print(len(a),q[a].mean((0,1)).round(4).tolist(), np.unique(q[a].reshape(-1,3).round(4),axis=0).tolist()[:15])

