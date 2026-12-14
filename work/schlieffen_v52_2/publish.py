from pathlib import Path
import json,hashlib
d=Path.cwd()
s=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
a=json.loads((d/'dock_result.json').read_text(encoding='utf-8-sig'))
assert (s/'Schlieffen_V52.1.na').read_bytes()==(d/'input.na').read_bytes()
file=d/'Schlieffen_V52.2.na'
assert hashlib.sha256(file.read_bytes()).hexdigest()==a['target']
dest=s/file.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(file.read_bytes())
assert file.read_bytes()==dest.read_bytes()
notes=d.parents[1]/'Navalart_Project_Notes.md'
entry="""

## 施里芬 V52.2 · 船坞差量校准

2026-12-13。V52.1 的原版件默认装甲与存档值不一致，旧离线估算 50,000 吨，船坞实测 62,162 吨。常规密度路径优先核对存档装甲、密度覆盖和固定重量。同一设备配置下，用同版截图的质量、总浮力、生命值分别加上改件贡献变化。两个中心另用质量矩与体积矩估计，水线单独反查排水曲线。设备变化时重新标定。V52.2 的结果为校准预测，尚无船坞实测。详见[研究记录与命令](work/schlieffen_v52_2/V52.2_工作记录.md)及[复算脚本](work/schlieffen_v52_2/dock_delta.py)。
"""
if entry.strip() not in notes.read_text(encoding='utf-8-sig'):
 with notes.open('a',encoding='utf8') as fp:fp.write(entry)
print(dest,a['target'])
