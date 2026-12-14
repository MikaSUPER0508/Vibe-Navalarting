from pathlib import Path
import sys,os,json
import xml.etree.ElementTree as E, collections
import numpy as np
from shapely.geometry import MultiPoint
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
LAST=ROOT/'work/工作07_5000'
BASE=Path(os.environ['LOCALAPPDATA']).parent/'LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlieffen_V23.na'
sys.path[:0]=[str(ROOT/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'),str(LAST)]
import native_geometry as ng
from orientation import orient,forward_score
def pmap(s):return {int(p.get('instanceId')):p for p in s.findall('part')}
def pos(p):return np.array([float(p.find('position').get(k)) for k in 'xyz'])
def vert(p):return ng.mesh(p)[0]
def desc(p):
 i=int(p.get('instanceId')); c=p.find('color'); m=ng.mesh(p); val=' '.join(str(round(x,3)) for x in pos(p))
 if m: val+=' B '+str(m[0].min(0).round(3).tolist())+' '+str(m[0].max(0).round(3).tolist())
 return f"{i} {p.get('id')} {c.attrib} {val}"
def inventory():
 s=E.parse(BASE).find('ship');p=pmap(s);print([(g.get('name'),g.get('hotkey'),len(g.get('ids').split(','))) for g in s.findall('partGroups/group')])
 color=lambda i:p[i].find('color').get('hex')
 cnt=collections.Counter(map(color,p));print(cnt); orig=pmap(E.parse(LAST/'delivery.na').find('ship'));cids=[i for i in p if i not in orig or color(i)!=orig[i].find('color').get('hex')];print('changes',len(cids))
 for i in cids:
  if pos(p[i])[1]>8 and abs(pos(p[i])[2])<70: print('mark',desc(p[i]))
 roles=json.loads((LAST/'forward/roles.json').read_text('utf8'));print('roles',collections.Counter(roles.values()))
 for g in s.findall('partGroups/group'):
  ids=set(map(int,g.get('ids').strip(',').split(','))); rows=[desc(p[i])+' '+roles.get(str(i),'') for i in sorted(ids) if i in p and pos(p[i])[1]>6 and abs(pos(p[i])[2])<80]
  (D/('inventory_'+g.get('name').replace('/','')+'.txt')).write_text('\n'.join(rows),'utf8')
if __name__=='__main__':inventory()
