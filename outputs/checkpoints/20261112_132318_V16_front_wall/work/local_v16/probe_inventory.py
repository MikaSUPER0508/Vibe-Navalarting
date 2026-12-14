from pathlib import Path
import json,collections,xml.etree.ElementTree as E
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
m={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf-8'))}
nodes={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
rs=json.loads((D/'probe/ray_probe.json').read_text('utf-8'))
counts=collections.Counter(int(r['part']) for r in rs)
for i,n in counts.most_common():
 p=m[i];e=nodes[i];points=[r['position'] for r in rs if int(r['part'])==i]
 print(i,n,p.get('category'),p.get('label'),e.find('position').attrib,e.find('rotation').attrib)
(D/'region_hit_ids.json').write_text(json.dumps(list(counts),indent=2),'utf-8')
