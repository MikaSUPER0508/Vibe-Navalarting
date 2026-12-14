exec(open('work/v27/survey.py').read().split('for lo,hi')[0])
for i in (2165,2141,696):
 print(i,get(A.find(f"part[@instanceId='{i}']")).round(4))
