from pathlib import Path
import sys,shutil,json,copy,math,os,hashlib,xml.etree.ElementTree as ET
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
V15=D.parent/'petro_v15_marked'
sys.path.insert(0,str(V15))
import base as parent
from model import *
from survey import SAVES,bounds,same_geometry
from check_and_snap import write_world
from shapely.geometry import GeometryCollection,MultiPoint
D=Path(__file__).resolve().parent
P15=json.loads((V15/'build.json').read_text('utf8'))
M=parent.report;tags=parent.tags
files=[SAVES/'V15_Superstructure_Decks_and_Rails.na',SAVES/'Example.na',SAVES/'Project.24 Vasily Mikhailovich Altfater.na']
for f,n in zip(files,['input.na','example.na','altfater.na']):
    if not (D/n).exists():
        with (D/n).open('xb') as dst: dst.write(f.read_bytes())
root,by=load(D/'input.na')
orig=load(V15/'candidate.na')[1]
def color(e):return e.find('color').get('hex','')[:6].upper()
def bbox(e):return np.round(bounds(e),3).tolist()
def dump(file,d): (D/file).write_text(json.dumps(d,ensure_ascii=False,indent=2,default=lambda a:a.tolist() if hasattr(a,'tolist') else list(a)),'utf8')
def closed(ps,t=.0002):
    g=union_all([a for a in ps if not a.is_empty and a.area>1e-8],grid_size=.00001)
    return with_closed_seams(g,t) if not g.is_empty else g
def portions(p,minimum=1e-7):
    if p.is_empty:return []
    if p.geom_type=='Polygon':return [p] if p.area>minimum else []
    return [r for q in getattr(p,'geoms',[]) for r in portions(q,minimum)]
def note(i):return tags.get(str(i)) or M['added'].get(str(i)) or P15['added'].get(str(i)) or ''
def bounds_parts(g):return [(round(p.area,2),np.round(p.bounds,2).tolist(),len(p.interiors)) for p in portions(g,.02)]
class Editor(Edit):
    def __init__(self):
        self.root,self.by=load(D/'input.na');self.ship=self.root.find('ship');self.next_id=max(self.by)+1
        self.original_groups=groups(self.root);self.group_add=defaultdict(list);self.removed={};self.changed={};self.added={}

