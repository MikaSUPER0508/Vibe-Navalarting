exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for p in M.values():
 if p['category'] in ('v15_obj_full_return_wall','bridge_lower_profile_baffle','bridge_lower_rear_backing','v14_solid_side_return','v15_monolithic_side_return'):
  if p['instanceId']!=min(i for i,v in M.items() if v['category']==p['category']):continue
  print(p['category'],p['instanceId'],np.round(p['v'],3))
