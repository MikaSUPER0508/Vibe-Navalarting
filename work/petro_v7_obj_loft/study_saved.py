from pathlib import Path
import json,sys,collections,numpy as np,xml.etree.ElementTree as E
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
M=json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'));C={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
for p in M:p['v']=N.read701(C[p['instanceId']])
for frozen in [True,False]:
 print('frozen',frozen)
 for group in sorted({p['group'] for p in M if bool(p.get('stern_frozen'))==frozen}):
  pp=[p for p in M if bool(p.get('stern_frozen'))==frozen and p['group']==group];v=np.vstack([p['v'] for p in pp]);print(group,len(pp),'bounds',v.min(0),v.max(0),'zones',collections.Counter(p.get('zone') for p in pp))
print('Frozen rightmost boundaries')
for p in M:
 if not p.get('stern_frozen') or p['group'] in ['Deck perimeter','Single main deck']:continue
 if p['v'][:,2].max()>-85.001:print(p['instanceId'],p.get('zone'),p['group'],p['v'].min(0).round(4),p['v'].max(0).round(4))
(D/'saved_hull_summary.json').write_text(json.dumps([dict(id=p['instanceId'],frozen=bool(p.get('stern_frozen')),group=p['group'],zone=p.get('zone'),bounds=[p['v'].min(0).tolist(),p['v'].max(0).tolist()]) for p in M],indent=2),'utf8')
