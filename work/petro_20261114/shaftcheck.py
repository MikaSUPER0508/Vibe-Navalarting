from pathlib import Path
import json,numpy as np
D=Path('work/petro_20261114');r=json.loads((D/'build_report.json').read_text());
for s in r['shaft_reference']:
 if s['source_component'] in [93775,97874,92438]:
  print(s['source_component'])
  for x in s['rings']:print(np.round(x['center'],5),round(x['radius'],5))
