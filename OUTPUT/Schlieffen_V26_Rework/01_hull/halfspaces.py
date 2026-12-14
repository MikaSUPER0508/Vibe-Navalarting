from pathlib import Path
import numpy as np
from itertools import combinations
import subprocess,sys
p=Path(__file__).with_name('optimize.py')
exec(p.read_text('utf-8-sig').split("if __name__")[0].replace('from scipy.optimize import minimize',''))
def features(Z,w,warp=False):
 fw,aw=model(Z,w)
 q=(fw+aw)*.5
 rows=[fw[:-1]-aw[1:],q[:-1]-q[1:],
       nfwd-aw[0],fw[-1]-naft,q[0]-nall_a,q[-1]-nall_f]
 if warp: rows.append(fw-aw)
 return np.concatenate([r.reshape(-1,3)[:,1:] for r in rows])

LOWER_INNER=9.85892
def fit_halfspaces(Z,tol=.30,angle=1.90,warp=False):
    Z=np.array(Z)
    w=np.zeros((len(Z),3))
    w[0]=aft_width
    w[-1]=fwd_width
    w[:,0]=np.interp(Z,[Z[0],82.46,87.06,Z[-1]], [aft_width[0],LOWER_INNER,9.32989,fwd_width[0]])
    src=np.array([old.contour(obj,z,[3.0775,4.28,5.47949]) for z in Z])
    w[1:-1,1:]=src[1:-1,1:]
    x0=w[1:-1,1:].reshape(-1).copy()
    xwhite=np.interp(Z,[87.06,102.],[9.7695,8.15041])
    directions=np.radians(np.arange(0,360,15))
    dirs=np.c_[np.cos(directions),np.sin(directions)]
    A0=features(Z,w,warp) @ dirs.T
    b=(np.tan(np.radians(angle))*np.cos(np.radians(7.5)) - A0).reshape(-1)
    A=[]
    for i in range(len(x0)):
       trial=w.copy()
       trial[1:-1,1:].flat[i]+=1
       A.append(((features(Z,trial,warp)@dirs.T)-A0).reshape(-1))
    A=np.array(A).T
    extra=[]; erhs=[]
    for i,z in enumerate(Z[1:-1]):
       a=np.zeros(len(x0))
       a[i*2+1]=1
       if z>=87.06:
          for sign,val in [(1,xwhite[i+1]+tol),(-1,-xwhite[i+1])]:
             extra.append(sign*a)
             erhs.append(val-sign*x0[i*2+1])
       a[i*2]=-1
       extra.append(-a)
       erhs.append(x0[i*2+1]-x0[i*2]-.03)
    A=np.r_[A,extra]; b=np.r_[b,erhs]
    norm=np.linalg.norm(A,axis=1)
    assert np.min(b[norm<1e-10],initial=10)>-1e-6
    A=A[norm>1e-10]/norm[norm>1e-10,None]
    b=b[norm>1e-10]/norm[norm>1e-10]
    return w,A,b
def solve(Z,tol,angle,warp=False):
    w,A,b=fit_halfspaces(Z,tol,angle,warp)
    q=np.zeros(len(A))
    x=np.zeros(A.shape[1])
    for _ in range(2500):
        g=A@x-b
        j=np.argmax(g)
        if g[j]<=2e-8:break
        x-=g[j]*A[j]
    w[1:-1,1:]+=x.reshape((-1,2))
    r=seams(np.array(Z),w,warp)
    return (r.max(),w,g.max())
if __name__=='__main__':
 for z in [
     (77.113335,79.75,82.46,87.06,91.66,97.8,102),
     (77.113335,82.46,87.06,90.55,94.4,98.2,102),
     (77.113335,82.46,87.06,91,95,98.55,102),
     (77.113335,79.8,82.46,87.06,91.5,96.4,102),
     (77.113335,82.46,87.06,91.65,96.8,102),
     (77.113335,82.46,87.06,92.04,97.02,102)]:
     for tol in (0,.05,.12,.28):
       maxa,w,gap=solve(z,tol,1.94)
       print(z,tol,maxa,gap,w.round(4).tolist(),flush=True)


