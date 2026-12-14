from pathlib import Path
import json,numpy as np
p=json.loads(Path('work/petro_20261114/Save1_reference_parts.json').read_text())
for i in [1635,1636,1633,1634,1629,1630,1641,1640,1639]:
 r=next(q for q in p if q['instanceId']==str(i));print(i,np.round(r['v'],5).tolist())
