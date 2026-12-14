import numpy as np

from survey import ng, bounds
from sections import source_arrays, cut, crossings
from probe import hull_source, parts


def outer_end(e, z, side):
    v, f = ng.mesh(e)
    return v[:4] if side > 0 else v[4:]


if __name__ == '__main__':
    _,__,s = source_arrays()
    by_id, groups = parts()
    for k, direction, join in [('bow_1_0',1,121.5),('stern_25_0',-1,-120)]:
        t=s[k][0]
        print(k)
        for y in np.arange(-9.51,9.61,.5):
            ss=cut(t,1,y).reshape(-1,3)
            if len(ss):
                ext=ss[np.argmax(ss[:,2]*direction)]
                print(round(y,3),np.round(ext,3))
        for z in np.r_[np.arange(join, 144 if direction>0 else -139, direction),143.6 if direction>0 else -138.4]:
            ss=cut(t,2,z+1.e-6).reshape(-1,3)
            if len(ss):
                p=ss[np.argmax(ss[:,1])]; q=ss[np.argmin(ss[:,1])]
                print('z',z,'high',np.round(p[:2],3),'low',np.round(q[:2],3))
        for name in ('实体船壳','四层水线','甲板底板','甲板饰面','齐平勾边'):
            print(name)
            for i in groups[name]:
                v,f=ng.mesh(by_id[i]); out=outer_end(by_id[i],join,direction)
                if abs(out[:,2]-join).max()<.0001:
                    print(i,out[:,:2].round(4).tolist())
