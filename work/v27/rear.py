exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for i in [54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,517,1413]:
 e=A.find(f"part[@instanceId='{i}']")
 if e is not None: print(i,get(e)[[0,1,4,5],:][:,[0,2]].round(3).tolist())
