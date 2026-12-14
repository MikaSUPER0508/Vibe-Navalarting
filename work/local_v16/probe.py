from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tools/render_native.py'
s=p.read_text('utf-8').replace('range(650,1401,50)','range(0,1600,20)').replace('range(1235,1246)','range(250,850,20)')
exec(compile(s,str(p),'exec'))
