from pathlib import Path
import sys, shutil, json, copy, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
WD=Path(__file__).resolve().parent
P=WD.parent/'petro_v11_refine_20261121'
AUD=WD.parent/'petro_v14_full_audit_20261121'
sys.path.extend([str(P),str(AUD)])
from model import *
from survey import SAVES, bounds
live=SAVES/'V14_Anchor_Bottom_Aligned.na'
snap=WD/'input.na'
if not snap.exists():
    with snap.open('xb') as out:out.write(live.read_bytes())
root,by=load(snap)
pre=load(P/'input.na')[1]
report=json.loads((P/'build_report.json').read_text('utf8'))
tags=DECK_TAGS
guide=json.loads((WD.parent/'petro_v9_rails_center/railings.json').read_text('utf8'))
def color(e):return e.find('color').get('hex','').upper()[:6]
def record(e):return [e.get('id'),color(e),np.round(bounds(e),3).tolist()]
def js(n,obj): (WD/n).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=lambda a:a.item() if isinstance(a,np.generic) else list(a)),'utf8')
def marker(e):return color(e) in ('FF00FF','00FF00')
if __name__=='__main__':
    print('base',len(by),sha(snap),sha(live),Counter(color(e) for e in by.values()).most_common(50))
    for i,e in by.items():
        if marker(e):print('MARK',i,tags.get(str(i)),report['added'].get(str(i)),record(e))
    print('wave originals/new/current')
    for r in report['waves']:
        i=r['brace'];print(r['wing'],i,record(pre[i]),record(by[i]) if i in by else None)
    print('rail bars remaining',Counter(q['kind'] for q in guide if q['instanceId'] in by and by[q['instanceId']].get('id')=='0'))
    print('floor bounds')
    for f in report['floors']:
        ids=[i for group in f['pieces'] for i in group['new']]
        print(f['y'],len(ids),sum(i in by for i in ids),Counter(color(by[i]) for i in ids if i in by))
    prior=load(AUD/'input.na')[1];print('adds since last',[(i,record(by[i])) for i in by.keys()-prior.keys()][:90]);print('removed',len(prior.keys()-by.keys()))

