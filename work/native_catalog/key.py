import json,re,collections
from pathlib import Path
r=json.loads(Path('work/native_catalog/raw.json').read_text('utf8'))
rng=((345,354),(533,549),(707,729),(800,815),(832,843),(1102,1110),(1147,1156),(1513,1539),(1549,1565),(1660,1669))
ids={5,9,11,15,16,22,84,85,87,111,190,201,228,251,309,310,311,666,701,785,786,787,788,789,892,893,894,895,954,955,956,975,976,1129,1193,1194,1195,1202,1313,1340}
for x in sorted(r,key=lambda x:int(x['path'].split('/')[-1]) if x['path'].split('/')[-1].isdigit() else 0):
 p=x['path'].split('/')[-1]
 if not p.isdigit(): continue
 id=int(p)
 if id not in ids and not any(lo<=id<=hi for lo,hi in rng):continue
 lo=x.get('lo'); hi=x.get('hi')
 s=[round(b-a,3) for a,b in zip(lo,hi)] if lo else []
 print(id,x['id'],x['cl'],x['base'],x['name'][0],s,([round(y,3) for y in lo] if lo else ''),' '.join(x.get('colliders',[])),x.get('seasonal'))
print('names missing',[(x['path'],x['name']) for x in r if x.get('cl') in (0,2,3) and x['name'][0] in ('','null')])
print('seasonal',[(x['path'],x['name']) for x in r if x.get('cl') in (0,2,3) and x['seasonal']])
print('nonnum',[(x['path'],x.get('id'),x.get('cl')) for x in r if not x['path'].split('/')[-1].isdigit()])

