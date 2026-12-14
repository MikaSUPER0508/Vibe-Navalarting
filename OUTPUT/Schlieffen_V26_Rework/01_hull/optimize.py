from pathlib import Path
import importlib.util
import sys
from itertools import combinations
import numpy as np
HERE=Path(__file__).resolve().parent
W=HERE.parents[2]
sys.path.insert(0,str(HERE/'optimizer'))
from scipy.optimize import minimize
oldpath=W/'OUTPUT/Schlieffen_V24_Repairs/01_hull/build.py'
spec=importlib.util.spec_from_file_location('old',oldpath)
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
old.OBJ=oldpath.parent.parent/'reference.obj'
Y=np.array([3.0775,4.28,5.5])
NEI=(1339,41004,41005)
OUTER=old.F[4:6]
def angles(vec, other):
    cos=np.sum(vec*other,axis=-1)/(np.linalg.norm(vec,axis=-1)*np.linalg.norm(other,axis=-1))
    return np.degrees(np.arccos(np.clip(cos,-1,1)))

def model(stations, xs):
    sideslope=np.diff(xs,axis=1)/np.diff(Y)
    slope=np.diff(xs,axis=0)/np.diff(stations)[:,None]
    # Right side triangle meeting the forward station and the aft station.
    shape=sideslope[:-1].shape
    fwd=np.stack(np.broadcast_arrays(np.ones(shape),-sideslope[1:],-slope[:,1:]),axis=-1)
    aft=np.stack(np.broadcast_arrays(np.ones(shape),-sideslope[:-1],-slope[:,:-1]),axis=-1)
    return fwd,aft

def mesh_normals(v):
    a,b,c=v[OUTER].transpose(1,0,2)
    n=np.cross(b-a,c-a)
    n=n/n[:,0,None]
    return n[0],n[1]

m=old.load(HERE.parent/'input.na')[2]
obj=old.source_skin()
aftedge=old.xyz(m,1339)[[1,3]]
aft_width=np.interp(Y,aftedge[:,1],aftedge[:,0])
fwd_width=np.array([old.xyz(m,41004)[5,0],old.xyz(m,41004)[7,0],old.xyz(m,41005)[7,0]])
ends=[mesh_normals(old.xyz(m,i)) for i in NEI]
nfwd=np.array([ends[0][0],ends[0][0]])
naft=np.array([ends[1][1],ends[2][1]])
nall_a=np.mean(ends[0],axis=0)
nall_f=np.mean(ends[1:],axis=1)
def seams(Z,w,include_warp=False):
    fw,aw=model(Z,w)
    q=(fw+aw)*.5
    rows=[angles(fw[:-1],aw[1:]), angles(q[:-1],q[1:]),
          angles(nfwd,aw[0]),angles(fw[-1],naft),
          angles(q[0],nall_a),angles(q[-1],nall_f)]
    if include_warp: rows.append(angles(fw,aw))
    return np.concatenate([v.reshape(-1) for v in rows])

def find(Z,white_tolerance,mode='fit',angle_limit=1.92,include_warp=False):
    widths=np.zeros((len(Z),3))
    widths[0]=aft_width
    widths[-1]=fwd_width
    widths[:,0]=np.interp(Z,[Z[0],82.46,87.06,Z[-1]], [aft_width[0],9.85892,9.32989,fwd_width[0]])
    src=np.array([old.contour(obj,z,[3.0775,4.28,5.47949]) for z in Z])
    src[:,0]=widths[:,0]
    above=Z>=87.06
    xwhite=np.interp(Z,[87.06,102.],[9.7695,8.15041])
    bbox=[]
    initial=src[1:-1,1:].copy()
    for i,z in enumerate(Z[1:-1],1):
      bbox.append((widths[i,0]+.07,xwhite[i]+.4))
      if above[i]:
        bbox.append((xwhite[i],min(xwhite[i]+white_tolerance,12)))
        initial[i-1,1]=np.clip(initial[i-1,1],*bbox[-1])
      else:
        bbox.append((widths[i,0]+.16,11.5))
    def w(x):
       widths[1:-1,1:]=x[:2*(len(Z)-2)].reshape((-1,2))
       return widths
    x0=initial.flatten()
    def constraints(x):
       W=w(x)
       edge=W[:,2]-W[:,1]-.03
       gap=(x[-1] if mode=='min' else angle_limit) - seams(Z,W,include_warp)
       return np.r_[edge,gap]
    if mode=='min':
      bbox.append((.1,12))
      x0=np.r_[x0,6.5]
    def objective(x):
       if mode=='min':return x[-1]
       return np.mean(np.square(x-initial.flatten()))
    r=minimize(objective,x0,bounds=bbox,constraints=[dict(type='ineq',fun=constraints)],method='SLSQP',options={'maxiter':110,'ftol':1e-11})
    if np.min(constraints(r.x))< -2e-5:
       return (float('inf'), r, w(r.x).copy())
    return (objective(r.x),r,w(r.x).copy())

if __name__=='__main__':
    for Z in [np.array(a) for a in [
        (77.113335,79.75,82.46,87.06,91.66,97.8,102),
        (77.113335,82.46,87.06,90.55,94.4,98.2,102),
        (77.113335,82.46,87.06,91,95,98.55,102),
        (77.113335,79.8,82.46,87.06,91.5,96.4,102),
        (77.113335,82.46,87.06,91.65,96.8,102),
        (77.113335,82.46,87.06,92.04,97.02,102)]]:
        for tolerance in (0,.05,.12,.28):
           v,r,x=find(Z,tolerance,mode='min')
           print(tolerance,Z,'min',v,'actual',seams(Z,x).max(), 'rms',np.sqrt(np.mean((x[:,2]-np.interp(Z,[87.06,102],[9.7695,8.15041]))[Z>=87.06]**2)))
           if v<=2:print('profile',x.round(6).tolist(),'angles',seams(Z,x).round(4).tolist())

