from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701
meta={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf-8'))};nodes={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
for i in [1266,1267,1268,1269,1270,1271,1272,1273,1274,1275]:
 e=nodes[i];v=read701(e);print(i,meta[i]['category'],meta[i].get('source_v9_id'),v.min(0).round(5).tolist(),v.max(0).round(5).tolist());print(v.round(5).tolist())
