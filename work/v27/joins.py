exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
def window(v):
 return (v[:,1].min(),v[:,1].max())
for s in [A,B]:
 cs=collections.Counter()
 for e in s.findall('part'):
  if e.get('id')!='701':continue
  i=int(e.get('instanceId'));v=get(e);lo,hi=window(v)
  if lo<10.14153 and hi>10.14153:cs[M.get(i,{}).get('category','x') if s is A else comp.get(i,'x')]+=1
 print(cs)
for k in [2438,3490,1821,58,84]:
 ids=next(q[0] for q in d if q[4]==k);vs=[get(e) for e in B.findall('part') if int(e.get('instanceId')) in ids];print(k,np.vstack(vs).min(0),np.vstack(vs).max(0))
