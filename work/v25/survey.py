import json,collections,numpy as np,xml.etree.ElementTree as E
D=json.load(open('work/v24/components.json'));s=E.parse('work/v25/input.na').find('ship');P={int(e.get('instanceId')):e for e in s.findall('part')}
z=[(len(set(ids)&P.keys()),k,round(area,1),np.round(dim,1),np.round(c,1)) for ids,dim,area,c,k in D if set(ids)&P.keys()]
print(len(P),len(z),sum(q[0] for q in z));print(*sorted(z,reverse=True)[:45],sep='\n')
print('by area',[(a,sum(q[0] for q in z if q[2]<a)) for a in [.5,1,2,3,5,10,20]])
