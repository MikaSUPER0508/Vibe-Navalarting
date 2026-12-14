exec(open('work/v26/info.py').read().split('for s in [A,B]')[0])
for s in [A,B]:
 vs=[get(e) for e in s.findall('part') if e.get('id')=='701']
 print([(y,sum(v[:,1].mean()<y for v in vs),sum(v[:,1].min()>=y-.0001 for v in vs)) for y in (22.335,23.89,24.,24.8,26.91,30.)]);print(np.array(vs).min((0,1)),np.array(vs).max((0,1)))
for i in [2500,4000,6000,10,8,441,750]:
 e=A.find(f"part[@instanceId='{i}']")
 if e is not None:print(i,get(e).mean(0))
