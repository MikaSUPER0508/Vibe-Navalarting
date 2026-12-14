from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701
t=E.parse(D/'input.na');meta={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))};groups={g.get('hotkey'):list(map(int,g.get('ids').split(','))) for g in t.findall('./ship/partGroups/group')}
for e in t.findall('./ship/part'):
 i=int(e.get('instanceId'))
 if i not in groups['6']+groups['7'] or e.get('id')!='701':continue
 v=read701(e);lo,hi=v.min(0),v.max(0)
 if lo[1]>12:continue
 print(i,meta[i].get('category'),lo.round(4).tolist(),hi.round(4).tolist())
v=json.loads((D/'views.json').read_text('utf-8'));v.update(detached_base=[[52,-25,12],[25,-2,4.5],19,1800,1600],detached_side=[[70,1,6],[25,1,6],19,1800,1600]);(D/'views.json').write_text(json.dumps(v,indent=2),'utf-8')
