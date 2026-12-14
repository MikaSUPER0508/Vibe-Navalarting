from verify16 import *
fr=floors()
pre=rail_support(by,ng0);post=rail_support(nb,ng1)
worse=[]
for i,rec in post.items():
 if i not in pre:continue
 before=pre[i]['foot_gap_mm'];after=rec['foot_gap_mm']
 n=sum(b is not None and b<=1 and (a is None or a>1) for a,b in zip(after,before))
 if n:worse.append((i,round(rec['level'],2),n,len(after),vec(nb[i],'position').round(2).tolist()))
print('rail lost contact',len(worse),worse[:52])
print('small',[(s['y'],sum(footprint(nb[i]).area<.005 for i in s['slab']),sum(footprint(nb[i]).area<.005 for i in s['finish'])) for s in B['floors']])
for s in B['floors']:
 errs=[(i,round(bounds(nb[i])[1,1]-s['y'],4)) for i in s['supports'] if i in nb and abs(bounds(nb[i])[1,1]-s['y'])>.001]
 if errs:print('support height exceptions',s['y'],errs)

