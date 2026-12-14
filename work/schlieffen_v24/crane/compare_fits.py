import numpy as np, math
from build import *
from localfit import loc
from sections import cut

reg=parts(HERE.parent/'core_live_deck.na')
source_root,source_tip,_=frame()
source_root[1]=8.039
template=deepcopy(reg[9634])
scene={}
for i,p in reg.items():
    if i in (OLD|{1073,1074,1083,1084}) and i not in (9820,9821,9822,9823,9824,9825):continue
    t=world(p)
    if t is not None and overlaps(np.array([-2,7.8,-22]),np.array([13.,23.,8]),t.min((0,1)),t.max((0,1))):
        scene[i]=t
def fit(pid,sy_over=0):
    t=STOCK[pid]
    v=t.reshape(-1,3)
    u=np.unique(v.round(5),axis=0)
    lo,hi=u.min(0),u.max(0)
    bottom=u[u[:,1]<lo[1]+.001]
    foot=(bottom.min(0)+bottom.max(0))/2
    foot[1]=lo[1]
    dz=hi[2]-lo[2]
    direction=1 if hi[2]-foot[2] > foot[2]-lo[2] else -1
    which=v[:,2]*direction>np.max(v[:,2]*direction)-.016*dz
    tip=v[which].mean(0)
    a=tip-foot
    b=source_tip-source_root
    s_x=np.clip(2.439/max(np.ptp(bottom[:,0]),1e-5),.65,1.45)
    s_z=math.copysign(math.sqrt(b[0]**2+b[2]**2-(a[0]*s_x)**2),a[2])/a[2]
    s_y=b[1]/a[1]+sy_over
    angle=math.degrees(math.atan2(b[0],b[2])-math.atan2(a[0]*s_x,a[2]*s_z))
    p=deepcopy(template)
    p.set('id',pid)
    vec_set(p,'scale',(s_x,s_y,s_z));vec_set(p,'rotation',(0,angle,0))
    vec_set(p,'position',source_root-rotation(p.find('rotation'))@(xyz(p,'scale')*foot))
    return p
def distances_at_rest(t):
    p=loc(t)
    ret={}
    for z in (8.89,9.25,9.7):
        section=cut(p,2,z).reshape(-1,3)
        if len(section):ret[z]=list(section[:,1][[section[:,1].argmin(),section[:,1].argmax()]].round(3))
    return ret

if __name__=='__main__':
    for pid in np.load(HERE/'stock.npz').files:
        p=fit(pid)
        t=world(p)
        catches={j:n for j,q in scene.items() if overlaps(t.min((0,1)),t.max((0,1)),q.min((0,1)),q.max((0,1))) and (n:=intersection_count(t,q))}
        print(pid,np.round(xyz(p,'scale'),3),np.round(t.min((0,1)),2),np.round(t.max((0,1)),2),
              distances_at_rest(t),catches)
