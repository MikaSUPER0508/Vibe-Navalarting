from study import *

def wind_selection(tris):
    # Trim to the top of the open pilothouse parapet and its outer plan path.
    p=tris.mean(axis=1)
    x=np.abs(p[:,0])
    front = (p[:,2]>18.65)&(x<1.73)
    diagonal = (x+0.7005*p[:,2]>14.68)&(x>1.61)&(p[:,2]>16.31)&(p[:,2]<18.76)
    sides = (x>3.29)&(p[:,2]>7.75)&(p[:,2]<16.36)
    aft = (p[:,2]<7.95)&(p[:,2]>7.73)&(x>1.8)&(x<3.4)
    return ((tris[:,:,1].min(1)>=16.38449)&(tris[:,:,1].max(1)<=16.68451)
            &(front|diagonal|sides|aft))

if __name__=='__main__':
    t=M[wind_selection(M)]
    print('WIND',len(t),t.min((0,1)),t.max((0,1)))
    for axis,val,threshold in [(0,.431,18.65),(0,.8,18.65),(2,15.511,3.30), (2,17.402,2.55)]:
        u=2 if axis==0 else 0
        seg=section(t,axis,val)
        selected=seg[seg[:,:,u].min(1)>threshold]
        print('CUT',axis,val,'pts',np.unique(selected[:,:,[u,1]].round(4).reshape(-1,2),axis=0).tolist())
    ys=t[:,:,1]
    const=np.ptp(ys,axis=1)<1e-5
    print('horizontal heights',Counter(np.round(ys[const].mean(1),5)))
    top=np.unique(np.round(t.reshape(-1,3),5),axis=0)
    q=top[np.abs(top[:,1]-16.6845)<1e-5]
    print('centre front lip x coords',np.unique(q[(q[:,2]>18.690)&(abs(q[:,0])<1.73),0]))
    tflat=t[const & (abs(ys.mean(1)-16.6845)<1e-5)]
    for v in np.unique(np.round(tflat.reshape(-1,3),4),axis=0):
        if v[2]>18.67 and abs(v[0])<1.75:print('lip/top',v)
