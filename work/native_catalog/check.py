from pathlib import Path
import difflib,json,re,collections
d=Path('work/native_catalog')
a=(d/'Navalart_Project_Notes.md').read_text('utf-8-sig').splitlines()
b=Path('Navalart_Project_Notes.md').read_text('utf-8-sig').splitlines()
for k,i,j,m,n in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
 if k!='equal': print(k,i,j,m,n,[x[:105] for x in a[i:j]],[x[:105] for x in b[m:n]])
rows=json.loads((d/'raw.json').read_text('utf-8'))
for x in rows:
 if x.get('cl')==6 and x.get('lo') or x.get('id') in (89,1505,1538,1539) or x['path'] in ('parts/84','parts/1662','parts/1663','parts/1364','parts/1365'):
  print(x.get('id'),x.get('path'),x.get('prefab'),x.get('name'),x.get('meshes'),x.get('components'))
print(collections.Counter(x['deck'] for x in rows if x.get('cl') in (0,2,3)))

