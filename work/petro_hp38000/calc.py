from pathlib import Path
import sys,json
from collections import defaultdict
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_armor_box'))
from survey import *
_,parts=parse(d/'input.na')
stock=json.loads((d/'prefabs.json').read_text())
bases=json.loads((d/'bases.json').read_text(encoding='utf-8-sig'))
def derived(k,base):
    seen=set()
    while k and k not in seen:
        if k==base:return True
        seen.add(k);k=bases.get(k)
    return False
def getvolume(q,pf):
    code=q.get('id')
    if code=='0':
        v=q.find('data')
        volume=float(v.get('height'))*float(v.get('length'))*max(float(v.get(k)) for k in ('frontWidth','backWidth'))
        volume=max(.01,volume)
    elif code=='701':
        v=q.find('vertexData')
        volume=max(.01,np.prod(np.ptp([[float(v.get(k+c)) for c in 'xyz'] for k in ng.PRE],axis=0)))
    else:
        volume=pf['volume']
    return abs(float(np.prod(vec(q,'scale'))))*volume
by=defaultdict(lambda:[0,0.])
details={}
for i,q in parts.items():
    k=q.get('id')
    if q.get('ignorePhysics') or k not in stock:continue
    pf=stock[k]
    if not pf['physical']:continue
    if any(derived(c,'Aircraft_Rts') for c in pf['components']):continue
    ismodule=any(derived(c,'Module') for c in pf['components'])
    a=int(q.find('armor').get('value')) if pf['cls']==0 else pf['armor']
    v=getvolume(q,pf)
    hp=v*a**.3*(.6*.5 if ismodule else .2)
    if any(derived(c,'Weapon_Turrent') for c in pf['components']):
        # The separately compiled method applies this to guns without a feeder.
        hp/=2
    by[k][0]+=1;by[k][1]+=hp
    details[i]=hp
print('estimated known hp',sum(x[1] for x in by.values()),flush=True)
for k,(n,hp) in sorted(by.items(),key=lambda z:-z[1][1])[:28]:
    print(k,n,hp,stock[k]['components'])
print('top id',sorted(details.items(),key=lambda p:-p[1])[:25])
