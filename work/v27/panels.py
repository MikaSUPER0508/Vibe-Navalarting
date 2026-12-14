exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for e in A.findall('part'):
 i=int(e.get('instanceId'));p=M.get(i,{})
 if p.get('category')=='bridge_sill_outer_panel':print(i,p.get('label'),np.round(get(e),2).tolist())
