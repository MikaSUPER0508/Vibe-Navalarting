from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
import json
A=E.parse('outputs/St_Vincent_V22_OBJ.na').find('ship');B=E.parse('work/v26/input.na').find('ship')
M={x['instanceId']:x for x in json.load(open('work/seams_v17/parts.json',encoding='utf8'))}
for s in [A,B]:
 d=collections.Counter();cs=collections.Counter()
 for e in s.findall('part'):
  if e.get('id')!='701':continue
  i=int(e.get('instanceId'));v=get(e);y=v[:,1].mean();k=M.get(i,{}).get('category','other'+str(i//1000))
  d[int(y//2)*2]+=1
  if s is A:cs[k]+=1
 print(sorted(d.items()));print(cs)

