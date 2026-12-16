from check import *
from objinfo import D,db
for k,(n,m,c,*a) in D.items():
 l=np.array(a[:3]);h=np.array(a[3:]);d=h-l
 if n.startswith('gsb') and (l[0]<4 and h[0]>-.2 and 6<abs((l[2]+h[2])/2)<15.5 and l[1]<14 and h[1]>10.2) and (max(d[0],d[2])>2 or d[1]>3):print(k,n.split('_')[-1],c,l.round(2),h.round(2))
print('existing')
for i,(l,h) in B.items():
 if (l[0]<4 and h[0]>-.2 and 6<abs((l[2]+h[2])/2)<15.5 and l[1]<12.5 and h[1]>10.2) and (max(h[0]-l[0],h[2]-l[2])>2.3 or h[1]-l[1]>3):print(i,q[i].get('id'),q[i].find('color').get('hex'),l.round(2),h.round(2))
