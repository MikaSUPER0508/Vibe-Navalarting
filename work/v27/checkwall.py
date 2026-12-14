exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for k in ['bridge_baffle','bridge_wing_floor','bridge_edge_trim','v16_monolithic_front_wall','bridge_side_porthole','bridge_top_platform_bulwark','bridge_window_room']:
 ps=[p for p in M.values() if p['category']==k]; print(k,ps[0]['instanceId'],np.round(ps[0]['v'],3))
for e in A.findall('part'):
 if int(e.get('instanceId')) in range(6000,6011):print(e.get('instanceId'),get(e).min(0).round(3), get(e).max(0).round(3))
