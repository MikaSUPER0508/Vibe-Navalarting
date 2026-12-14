exec(open('work/v26/info.py').read().split('for s in [A,B]')[0])
D=json.load(open('work/v24/components.json'));P={int(e.get('instanceId')):get(e) for e in B.findall('part')}
for ids,dim,area,c,k in D:
 l=[P[i] for i in ids if i in P]; 
 if not l:continue
 v=np.concatenate(l);lo=v.min(0);hi=v.max(0)
 if hi[1]>24.0 and len(l)>=3:print(k,len(l),round(area,1),lo.round(1),hi.round(1))
