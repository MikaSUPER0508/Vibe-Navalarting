exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for i in range(174,184):
 e=A.find(f"part[@instanceId='{i}']");print(i,get(e)[:,1].round(3))
for k in ['bridge_lower_profile_baffle','bridge_window_shoulder','v16_OBJ_whole_shoulder']:
 ps=[q for q in M.values() if q['category']==k];print(k,[(q['instanceId'],np.round(np.array(q['v'])[:,1].min(),2),np.round(np.array(q['v'])[:,1].max(),2)) for q in ps[:5]])
