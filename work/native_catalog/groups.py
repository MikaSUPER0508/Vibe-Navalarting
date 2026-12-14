import json,collections
from pathlib import Path
a=json.loads(Path('work/native_catalog/raw.json').read_text('utf8'))
print('deco with pointer',[(r['id'],r['name'][0],r['module']) for r in a if r.get('cl')==3 and r['module'][1]][:35])
from re import search
terms=['格栅|桁架|横梁|支柱|底座|基座|炮座|平台|挡浪|防浪|墙|围板|护板','烟囱|风口|通风','管|轴|铰','栏杆|扶手','窗|舱门|舷梯|阶梯','锚|链|缆|吊|起重','桅|雷达|天线']
for t in terms:
 items=[r for r in sorted(a,key=lambda r:r.get('id',0)) if r.get('cl') in (0,2,3) and search(t,r['name'][0])]
 print('\n',t,len(items),' '.join(f'{r["id"]}:{r["name"][0]}' for r in items))
print('mismatches',[(r['id'],r['path'],r['name']) for r in a if r.get('cl') in (0,2,3) and r['path']!=f'parts/{r["id"]}'])
print('show known',[(r['id'],r['name'],r['meshes'],r['colliders']) for r in a if 'meshes' in r and r['id'] in [5,6,9,533,546,701,707,708,726,785,786,894,1129,1194,1669]])
