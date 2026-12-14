exec(open('work/v26/info.py').read().split('for s in [A,B]')[0])
B=E.parse('work/v27/input.na').find('ship');d=json.load(open('work/v24/components.json'));comp={i:k for ids,dim,area,c,k in d for i in ids}
for lo,hi in [(0,10.14),(10.14,15),(15,17.5),(17.5,20.14),(20.14,22.335),(22.335,23.89),(23.89,31),(31,99)]:
 print(lo,hi)
 for s in (A,B):
  vs=[(int(e.get('instanceId')),get(e)) for e in s.findall('part') if e.get('id')=='701'];print(collections.Counter(('core' if comp.get(i)==31 else 'other') if s is B else 'all' for i,v in vs if lo<=v[:,1].mean()<hi))
print('bottom projections')
for ids,dim,area,c,k in d:
 sub=[get(e) for i in ids if (e:=B.find(f"part[@instanceId='{i}']")) is not None] if max(dim)>3 and c[1]<10 else []
 if sub: print(k,len(sub),np.vstack(sub).min(0).round(1),np.vstack(sub).max(0).round(1))
