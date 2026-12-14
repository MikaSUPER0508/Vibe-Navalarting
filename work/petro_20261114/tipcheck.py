import numpy as np,json
from pathlib import Path
D=Path('work/petro_20261114');r=json.loads((D/'build_report.json').read_text());p=json.loads((D/'parts.json').read_text())
for q in p:
 if q['group']=='Single main deck' and q['station']>88:
  v=np.array(q['v']);print(q['station'],v.min(0).round(4),v.max(0).round(4))
