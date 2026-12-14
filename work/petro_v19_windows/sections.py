from study import *

def records(ymin,ymax):
    mm = M[clip(M,[-3.5,ymin,12.5],[3.5,ymax,19.2])]
    for group in connected(mm[(mm[:,:,1].min(1)>ymin)&(mm[:,:,1].max(1)<ymax)]):
        if len(group) not in (44,72,100):
            continue
        v = np.unique(group.reshape(-1,3),axis=0)
        print('shape',len(group),v.min(0),v.max(0))
        for y,n in sorted(Counter(v[:,1]).items()):
            if n<=2 or y<14.59 or y>14.98:
                continue
            p = v[v[:,1]==y]
            print(' y',round(y,5),p[:,[0,2]].round(5).tolist())

if __name__=='__main__':
    records(14.35,15.12)
    for axis,val in [(0,.431),(2,15.511),(2,14.95),(2,17.402)]:
        cut=section(M,axis,val)
        a=2 if axis==0 else 0
        u = cut[:,:,a] > (18.3 if axis==0 else 3.2 if val<16 else 2.5)
        y = cut[:,:,1]
        print('OUTER CUT',axis,val)
        p = cut[(y.max(1)>16.36)&(y.min(1)<16.72)&u.any(1)]
        for q in p:
            print(q[:,[a,1]].round(5).tolist())
