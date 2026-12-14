exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for i in range(750,763):
 v=get(A.find(f"part[@instanceId='{i}']"));print(i,v[:2,[0,2]].round(3).tolist(),v[2:4,[0,2]].round(3).tolist())
for k in ['v17_open_uppermost_deflector','v17_source_deflector_facet','bridge_sill_inner_core']:
 x=next(q for q in M.values() if q['category']==k);print(k,x['instanceId'],np.round(x['v'],3))
