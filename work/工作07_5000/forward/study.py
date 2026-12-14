from probe import *
from collections import Counter
sh=tree(); pp=parts(sh); tot=Counter();
for i,p in pp.items():
 pos=xyz(p,'position');
 if p.get('id')!='701' or pos[2]<18 or pos[2]>54 or pos[1]<8:continue
 a=v(p); low,high=a[:,1].min(),a[:,1].max();
 if high-low<=.31:tot[(round(low,2),round(high,2),p.find('color').get('hex'))]+=1
print(tot)
print([(x.get('name'),x.get('ids','')[:80]) for x in sh.find('partGroups')][-1]);
for f in STUDY:
 p=parts(tree(f)); print(f.name);print([(i,q.get('id'),xyz(q,'position').tolist()) for i,q in p.items() if q.get('id') in ('420','1107','1109','1110','832','833')]);

