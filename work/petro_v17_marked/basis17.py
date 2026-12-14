from pathlib import Path
import sys
D = Path(__file__).resolve().parent
V16 = D.parent / 'petro_v16_platforms'
sys.path.insert(0, str(V16))
from basis import *
D = Path(__file__).resolve().parent
source = SAVES / 'V16_Forward_Platforms_and_Stairwells.na'
root, current = load(D/'input.na')
_, original = load(V16/'candidate.na')
b16=json.loads((V16/'build.json').read_text('utf8'))
marks={c:[i for i,e in current.items() if color(e)==c] for c in ('FF0000','FFFF00','0000FF','00FF00')}
def report_json(filename,data):
    (D/filename).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=lambda v:v.tolist()),'utf8')

