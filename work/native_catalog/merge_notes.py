from pathlib import Path
import csv
base=Path('Navalart_Project_Notes.md')
folder=Path('work/native_catalog')
cloud=(folder/base.name).read_text('utf-8-sig').splitlines()
local=base.read_text('utf-8-sig').splitlines()
assert cloud[0]==local[0] and cloud[1:]==local[7:]
section=(folder/'section.md').read_text('utf8').strip()
assert '## 原版构造零件索引' not in '\n'.join(local)
out=folder/'publish'
out.mkdir(exist_ok=True)
merged='\n'.join(local).rstrip()+'\n\n'+section+'\n'
(out/base.name).write_text(merged,'utf8')
with Path('Navalart_Stock_Construction_Parts.csv').open(encoding='utf-8-sig',newline='') as f:
    parts=list(csv.DictReader(f))
assert len(parts)==667 and len({p['原版ID'] for p in parts})==667
assert sum(p['索引范围']=='原版建造件' for p in parts)==664
assert sum(p['网格来源']=='存档参数生成' for p in parts)==4
print((out/base.name).resolve(),(out/base.name).stat().st_size)
