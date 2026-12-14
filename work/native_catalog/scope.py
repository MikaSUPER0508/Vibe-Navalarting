import json,collections
from pathlib import Path
p=Path('work/native_catalog')
r=json.loads((p/'raw.json').read_text('utf8'))
types=collections.defaultdict(set)
for line in (p/'hierarchy.tsv').read_text('utf-8-sig').splitlines():
 if '\t' in line:
  k,v=line.split('\t',1)
  types[k].add(v)
def lineage(n,seen=frozenset()):
 if n in seen:return set()
 return {n}|set().union(*(lineage(k,seen|{n}) for k in types.get(n,())))
for cl in (0,2,3,6):
 rr=[x for x in r if x.get('cl')==cl]
 blocked=[(x['prefab'],x['name'][0],sorted(k for k in x.get('components',{}) if 'Module' in lineage(k))) for x in rr]
 print(cl,sum(bool(a[2]) for a in blocked),[a for a in blocked if a[2]][:14])
 print('unknown scripts', sorted({k for x in rr for k in x.get('components',{}) if k not in types}))
for x in r:
 if x.get('prefab') in {'5','6','9','345','533','785','786','800','807','832','833','1148','1516','1549','1662','1663','251'}:
  print(x['prefab'],x['name'][0],x['lo'],x['hi'],x['boxes'][:4])
print('weapon words in decoration',[(x['prefab'],x['name']) for x in r if x.get('cl')==3 and any(k in x['name'][0] for k in ('发射器','炮塔','机枪','鱼雷','深弹','火炮','舰炮','炸弹','水雷','导弹','弩'))])


