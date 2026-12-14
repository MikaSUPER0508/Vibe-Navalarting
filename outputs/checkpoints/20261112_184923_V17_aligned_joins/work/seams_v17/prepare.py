from pathlib import Path
import json,xml.etree.ElementTree as E,collections,hashlib
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
views=json.loads((R/'work/local_v16/views.json').read_text('utf-8'))
views.update(upper_side=[[23,-16,23],[0,0,19],15,1800,1500],lower_join=[[20,-25,10],[0,-3,5.5],18,1800,1500],lower_side=[[30,0,6],[0,0,6],18,1600,1800],overall=[[28,-32,22],[0,0,14],34,1600,1900],opposite=[[30,18,14],[0,3,10],28,1700,1700])
(D/'views.json').write_text(json.dumps(views,indent=2),'utf-8')
parts=E.parse(D/'input.na').findall('./ship/part')
summary=dict(parts=len(parts),sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),native_types=dict(collections.Counter(e.get('id') for e in parts)))
(D/'input_summary.json').write_text(json.dumps(summary,indent=2),'utf-8');print(json.dumps(summary,indent=2))
