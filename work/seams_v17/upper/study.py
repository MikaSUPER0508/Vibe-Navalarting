from pathlib import Path
import json,collections
import numpy as np
D=Path(__file__).parent;rows=json.loads((D/'inventory.json').read_text('utf8'))
for cat in ['bridge_v8_sill_solid','bridge_sill_inner_core','bridge_sill_outer_panel','bridge_wing_floor','v15_copied_metal_floor','v14_copied_metal_floor']:
 print('\n',cat)
 groups=collections.defaultdict(list)
 for r in rows:
  if r['cat']==cat:groups[(round(r['lo'][1],4),round(r['hi'][1],4))].append(r)
 for key,rs in groups.items():print(key,'n',len(rs),'risks',sum(r['error']>.0001 for r in rs),'ids',[r['id'] for r in rs])
for i in [45,210,616,618,664,666,564,566,590,592,280,281,282]:
 r=next((r for r in rows if r['id']==i),None)
 if r:print('\nDETAIL',i,r['label'],np.array(r['v']).round(5).tolist())
