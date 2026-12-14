from pathlib import Path
import sys
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'petro_wind_study'))
from fit_cap import *

LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V18_AA_Bulwarks_and_Bridge.2.na'
print('SHA',LIVE.name,sha256(LIVE.read_bytes()).hexdigest(),BASE.name,sha256(BASE.read_bytes()).hexdigest())
l=LIVE.read_bytes()
for alias in ('V18_AA_Bulwarks_and_Bridge.1.na','V18_AA_Bulwarks_and_Bridge.na'):
    print(alias,sha256(LIVE.with_name(alias).read_bytes()).hexdigest())
_,ship,by,groups=read_parts(BASE)
_,ship_v18,by_v18,groups_v18=read_parts(LIVE)
sig=lambda p:[(t.tag,sorted(t.attrib.items()),(t.text or '').strip()) for t in p.iter()]
print('V20',len(by),'v18',len(by_v18),'changed sum',sum(sig(by_v18[i])!=sig(by[i]) for i in by_v18 if i in by),'missing',set(by_v18)-set(by),'extra',len(set(by)-set(by_v18)))
for g in ship.findall('./partGroups/group'):
    print('group',g.get('hotkey'),g.get('name'),g.get('primary'),[i for i in IDS if i in groups[g.get('hotkey')]])
pnames=['v20','aft and platform']
for i,p in by.items():
    if p.get('id') not in ('0','701'):continue
    c=np.array([float(p.find('position').get(a)) for a in 'xyz'])
    if c[1]<11 or c[1]>19 or abs(c[0])>6 or not 6<c[2]<20:continue
    v,f=ng.mesh(p)
    lo,hi=v.min(0),v.max(0)
    zone=hi[1]>=15.19 and lo[1]<16.73 and hi[2]>=7.45 and lo[2]<19 and (hi[0]>2.84 or lo[0]<-2.84 or hi[2]>16.16)
    if not zone or (i>=17591 and p.get('id')=='0' and p.find('color').get('hex') in ('151D23','6A7B86','000000','52636D')):continue
    print(i,p.get('id'),p.find('color').get('hex'),lo.round(5).tolist(),hi.round(5).tolist())
    if 15614<=i<=15637 or i in (16,640,641,643):
        print('  ',v[:8].round(5).tolist())
print('source aft end')
t=M[(M[:,:,2].min(1)>7.50)&(M[:,:,2].max(1)<8.01)&(np.abs(M[:,:,0]).min(1)>2.875)&(np.abs(M[:,:,0]).max(1)<3.99)&(M[:,:,1].min(1)>15.18)&(M[:,:,1].max(1)<16.69)&(M[:,:,0].min(1)>0)]
for g in connected(t):
    print('end',len(g),g.min((0,1)),g.max((0,1)))
    if len(g)>=4:
        print(np.unique(g.reshape(-1,3),axis=0).round(5).tolist())

