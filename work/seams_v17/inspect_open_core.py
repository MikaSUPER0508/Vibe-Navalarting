from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701
m={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))}
for e in E.parse(D/'input.na').findall('./ship/part'):
 if e.get('id')!='701':continue
 i=int(e.get('instanceId'));v=read701(e);lo,hi=v.min(0),v.max(0)
 if lo[0]>6.5 or hi[0]<4.108 or lo[1]>22.34 or hi[1]<21.299 or lo[2]>1.6 or hi[2]<-2.5:continue
 print(i,m[i].get('category'),lo.round(4).tolist(),hi.round(4).tolist(),m[i].get('label'))
