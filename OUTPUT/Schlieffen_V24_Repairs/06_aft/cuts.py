from aft_survey import *
from sections import cut
for k,t in SRC.items():print(k,len(t))
cs=cmp(MID,'5a5d')
for i in range(12):print(i,len(cs[i]),bounds(cs[i]))
for j in [4,5]:
 for y in ([11.71,12.58,12.77,13.2,13.98,14.17] if j==4 else [5.64,6.1,7.4,8.5,8.60,8.7,8.78]):
  c=cut(cs[j],1,y)
  if j==4:
   c=c[(c[:,:,1]*0+abs(c[:,:,0])).max(1)>1];c=c[(c[:,:,2].min(1)>-36)&(c[:,:,2].max(1)<-19)]
  print('cut',j,y,len(c)); print(f(c[:,:,[0,2]]))
for i in range(42013,42041):
 p=M.parts[i];v,faces=mesh(p)
 print(i,f(v))


