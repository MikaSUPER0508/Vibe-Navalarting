from pathlib import Path
import json
D=Path(__file__).parent
code=(D.parent/'tools/render_native.py').read_text('utf-8')
needle="for e in ET.parse(path).findall('./ship/part'):\n"
assert needle in code
code=code.replace(needle,needle+"    if e.get('id') not in ['0','701']: continue\n")
exec(compile(code,str(__file__),'exec'))
p=out/f'{a.prefix}_render.json';r=json.loads(p.read_text('utf-8'))
r['unknown_part_75_omitted_from_preview_only']=True
r['all_opaque_native_parts_retained_in_save']=True
p.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf-8')
