from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
import json
tree=E.parse('work/v30/input.na');s=tree.find('ship');P={int(e.get('instanceId')):e for e in s.findall('part')}
vs={i:get(e) for i,e in P.items()};print(len(P))
C=collections.Counter()
for i,w in vs.items():
 if w[:,1].min()<9.75:C[(round(w[:,1].min(),2),round(w[:,1].max(),2))]+=1
print(C.most_common(50))
sec=json.load(open('work/seams_v17/lower/source_sections.json'))
for row in sec:
 print(row['y'],[(round(p['area'],1),p['bounds']) for p in row['polygons'] if p['area']>20][:3])
