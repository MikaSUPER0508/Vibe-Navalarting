from pathlib import Path
import xml.etree.ElementTree as ET
base=Path('work/schlieffen_v24')
def sig(e): return ET.tostring(e,encoding='utf-8')
def load(p):
 t=ET.parse(p); s=t.find('ship'); return {int(x.get('instanceId')):x for x in s.findall('part')}, {g.get('hotkey'):g for g in s.findall('partGroups/group')}
A,Ag=load(base/'input_V23.na'); B,Bg=load(base/'live_V23_e57be156349b.na')
chg=[i for i in A.keys()&B.keys() if sig(A[i])!=sig(B[i])]
print('input/live changed',len(chg),chg)
print('input/live added',sorted(B.keys()-A.keys()),'removed',sorted(A.keys()-B.keys()))
for i in chg:
 print('CHG',i,'A',A[i].attrib,'B',B[i].attrib)
 for tag in ('position','rotation','scale','color','vertexData'):
  xa=A[i].find(tag); xb=B[i].find(tag)
  if (xa is None)!=(xb is None) or (xa is not None and ET.tostring(xa)!=ET.tostring(xb)):
   print(' ',tag, ET.tostring(xa,encoding='unicode')[:240] if xa is not None else None, '=>', ET.tostring(xb,encoding='unicode')[:240] if xb is not None else None)
print('groups changed')
for k in set(Ag)|set(Bg):
 if k not in Ag or k not in Bg or Ag[k].attrib!=Bg[k].attrib: print(k,'A',Ag.get(k).attrib if Ag.get(k) is not None else None,'B',Bg.get(k).attrib if Bg.get(k) is not None else None)
