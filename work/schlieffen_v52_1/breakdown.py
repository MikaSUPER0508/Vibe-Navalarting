from phys import *
from collections import defaultdict
by=defaultdict(lambda:np.zeros(4))
for i,u in shell.items():
 if u.get('id')!='701':continue
 m,v=stats(u,spec);y=xyz(u)[1]
 k=(u.find('armor').get('value'),round(y//5)*5,u.get('ignorePhysics'))
 by[k]+=[m,v,hp(u,v),m*y]
for k,v in sorted(by.items(),key=lambda t:-t[1][0])[:30]:print(k,v.round(1))
print([(i,stats(u,spec)[0].round(1),xyz(u).round(1)) for i,u in sorted(shell.items(),key=lambda t:-stats(t[1],spec)[0])[:8]])
