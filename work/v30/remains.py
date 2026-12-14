from build import *
for i,w in W.items():
 if i in core or w[:,1].min()>=9.75:continue
 j=labels.get(key(w));k=component.get(j);lo=w.min(0);hi=w.max(0)
 if k==31 or (j and j>=30000):print(i,j,k,lo.round(2),hi.round(2))
