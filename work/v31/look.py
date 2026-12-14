import sys
sys.path.insert(0,'work/v30')
from geometry import *
def load(f):
 s=E.parse(f).find('ship');return s,{int(e.get('instanceId')):e for e in s.findall('part')}
s,p=load('work/v31/input.na');old,op=load('outputs/St_Vincent_V30_Solid_Base.na')
for a,b in [(s,p),(old,op)]:
 print(len(b),[(g.get('name'),len(g.get('ids').split(','))) for g in a.find('partGroups')])
print('added',len(p.keys()-op.keys()),'removed',len(op.keys()-p.keys()))
if p.keys()&op.keys():
 delta={i:get(p[i]).mean(0)-get(op[i]).mean(0) for i in p.keys()&op.keys()};print(collections.Counter(tuple(np.round(v,2)) for v in delta.values()).most_common(20))
