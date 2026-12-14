import json,collections
from pathlib import Path
r=json.loads(Path('work/native_catalog/raw.json').read_text('utf8'))
print('no attr', [x for x in r if 'id' not in x])
print('module pointers',collections.Counter((x['cl'],x['module'][1]!=0) for x in r if 'id' in x))
print('with dimensions',collections.Counter(x['cl'] for x in r if x.get('lo')))
for cl in (0,2,6,3):
 a=sorted([x for x in r if x.get('cl')==cl],key=lambda x:x['id'])
 print('\nCLASS',cl,len(a), 'scripts',collections.Counter(k for x in a for k in x.get('components',{}) if k!='PartAttribute'))
 print('no dims',[(x['id'],x['name'],x['components']) for x in a if not x.get('lo')][:20])
 print('items')
 for x in a:
  print(x['id'],x['path'].split('/')[-1],x['name'][0],x['name'][1],x['lo'] if x.get('lo') else '',x['hi'] if x.get('hi') else '')

