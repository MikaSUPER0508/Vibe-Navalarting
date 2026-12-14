from pathlib import Path
import json, hashlib, xml.etree.ElementTree as ET
R=Path(__file__).resolve().parents[2]; D=Path(__file__).parent
tree=ET.parse(D/'input.na'); ship=tree.find('ship'); nodes=ship.findall('part')
groups=[dict(g.attrib,count=len(g.get('ids').split(','))) for g in ship.findall('./partGroups/group')]
target=next(g for g in groups if g['hotkey']=='8'); selected=set(map(int,target['ids'].split(',')))
summary=dict(source='current ShipSaves V14B',sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),parts=len(nodes),target_name=target['name'],target_members=len(selected),translation_from_ship_m=[0,-5.808,-25.9937078],groups=[{k:v for k,v in g.items() if k!='ids'} for g in groups],game_runtime_test=False)
(D/'input_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf-8')
old=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/v14_v9_rework_run/views.json')
(D/'views.json').write_text(old.read_text('utf-8'),'utf-8')
for p in nodes:
 if int(p.get('instanceId')) not in selected:ship.remove(p)
ship.remove(ship.find('partGroups'))
tree.write(D/'selected_group8.na',encoding='utf-8',xml_declaration=True)
print(json.dumps({k:v for k,v in summary.items() if k!='groups'},ensure_ascii=False,indent=2))
