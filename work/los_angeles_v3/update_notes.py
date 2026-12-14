from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
section = (HERE/'handedness_notes.md').read_text(encoding='utf-8').strip()
targets = [
    HERE.parents[1]/'Navalart_Project_Notes.md',
    HERE/'library_notes'/'Navalart_Project_Notes.md',
]
marker = b'## ' + '\u5f7c\u5f97\u7f57\u5df4\u752b\u6d1b\u592b\u65af\u514b \u00b7 \u9632\u98ce\u677f'.encode('utf-8')
for path in targets:
    data = path.read_bytes()
    sep = b'\r\n' if b'\r\n' in data else b'\n'
    addition = section.encode('utf-8').replace(b'\n',sep)+sep*2
    if addition in data:
        continue
    assert data.count(marker)==1
    head, tail = data.split(marker)
    revised = head+addition+marker+tail
    assert revised.replace(addition,b'',1)==data
    path.write_bytes(revised)
    print(path.name, len(data), '->', len(revised))
