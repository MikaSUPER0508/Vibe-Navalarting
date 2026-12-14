from probe import *
s=E.parse('work/v29/input.na').find('ship')
for e in s.findall('part'):
 v=get(e);a=v.min(0);b=v.max(0)
 if a[0]<-2.6 and b[0]>2.6 and a[2]<-.5 and b[2]>-.5 and any(abs(a[1]-y)<.2 for y in [15.027,17.5365,20.286]):
  print(e.get('instanceId'),a.round(4),b.round(4))
