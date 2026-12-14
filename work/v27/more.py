exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for sid in [A,B]:
 for e in sid.findall('part'):
  if e.get('id')!='701':continue
  i=int(e.get('instanceId'));v=get(e)
  if sid is A and v[:,1].min()<10.16 and v[:,1].max()>10.16 and M.get(i,{}).get('category')=='primary_building':print('base old',i,v.min(0).round(2),v.max(0).round(2))
 if sid is B:
  print('roof min/max overlaps')
  cs=collections.Counter()
  for e in sid.findall('part'):
   i=int(e.get('instanceId'));v=get(e);lo,hi=v[:,1].min(),v[:,1].max()
   if lo<23.89<hi:cs[comp.get(i,'x')]+=1
  print(cs)
