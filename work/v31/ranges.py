from look import *
for g in old.find('partGroups'):
 L=list(map(int,g.get('ids').split(',')));print(g.get('name'),[(label,[(round(float(k)),v) for k,v in sorted(collections.Counter(np.floor(get(op[i])[:,1].mean()/2)*2 for i in L if (i in p)==state).items())]) for label,state in [('kept',True),('del',False)]])
print('id ranges',min(op),max(op))
