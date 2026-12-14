from tune import *
from bow_fair import fair_bow
from stern_name import add_name
_,s,p=load(SOURCE);spec=read_spec()['parts'];remove_auxiliary(s,p);fair_bow(s,p);add_name(s,p);apply_tune(s,p,spec)
i,x,m,v=hyd.rows(p,spec,[])
h,w=hyd.displacement_curve(x[:,1],v)
print(np.c_[h,w][(h>.34)&(h<.62)])
for j in np.argsort(x[:,1]):
    if .35 < x[j,1] < .65:
        print(i[j],p[i[j]].get('id'),x[j],v[j],p[i[j]].find('rotation').attrib)
