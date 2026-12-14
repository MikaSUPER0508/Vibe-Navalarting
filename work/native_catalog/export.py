import csv, json, collections, re
from pathlib import Path

work=Path('work/native_catalog')
rows=json.loads((work/'raw.json').read_text('utf-8'))
parents=collections.defaultdict(set)
for line in (work/'hierarchy.tsv').read_text('utf-8-sig').splitlines():
    if '\t' in line:
        name,parent=line.split('\t',1)
        parents[name].add(parent)

def derives_from_module(name, visited=frozenset()):
    return name=='Module' or (name not in visited and any(
        derives_from_module(parent,visited|{name}) for parent in parents.get(name,()) if parent
    ))

def scope(row):
    cl=row.get('cl')
    if cl not in {0,2,3,6}:
        return None
    scripts=row['components']
    assert all(k in parents for k in scripts), (row["path"], set(scripts)-parents.keys())
    if any(derives_from_module(k) or k.startswith(('AirWeapon_','Aircraft_','Weapon_'))
           or k in {'Boid_Entity','CustomPart'} for k in scripts):
        return None
    if row['prefab']=='1505' or row['name'][0] in ('','null'):
        return None
    assert cl in {0,3,6}
    return '隐藏兼容件' if cl==6 else '原版建造件'

def use_group(row):
    id=int(row['prefab'])
    name=row['name'][0]
    if id in {0,701,1669}: return '可编辑实体'
    if id in {97,208,209,1629}: return '配重'
    if id==728: return '参考图纸'
    if id in {20,21,*range(533,537),*range(546,550),975,976}: return '舰桥与舱壁'
    if id in {*range(832,844),*range(1102,1107),*range(1129,1132),*range(1554,1566),*range(720,726)}: return '围板与挡浪结构'
    if id in {*range(345,355),*range(717,720),*range(1513,1538)}: return '格栅、环圈与包边'
    if id in {*range(343,345),*range(355,387),*range(1090,1095)}: return '桁架与支撑'
    if id in {22,87}: return '轴系外形'
    if id in {*range(1148,1157),1313,*range(1540,1548)} or re.search('通风|传声管',name): return '管路与风口'
    if id==9 or row['cl']==0 or id in {1,201}: return '定型实体与甲板'
    for pattern, group in (
        ('梯|踏板|踏步','梯道与通行'), ('栏杆|扶手|护栏','栏杆'),
        ('窗|门|舱盖','窗、门与舱口'), ('锚|系缆|导缆|链|缆绳','锚与系泊'),
        ('吊|起重|卷扬|绞盘','吊装与甲板机械'), ('桅|天线','桅杆与天线'),
        ('探照灯|灯','灯具'), ('艇|救生|筏','艇与救生设备')):
        if re.search(pattern,name): return group
    return '其他饰件'

def f(value):
    rounded=round(value,6)
    return f'{rounded:.6f}'.rstrip('0').rstrip('.') if rounded else '0'

out=Path('Navalart_Stock_Construction_Parts.csv')
selected=sorted([(int(x['prefab']),x,scope(x)) for x in rows if scope(x)],key=lambda pair: pair[0])
counts=collections.Counter(s for _,_,s in selected)
assert len({n for n,_,_ in selected})==len(selected)
assert {n for n,r,s in selected if r['lo'] is None}=={0,251,701,1669}
assert all(not x['issues'] and x['path']==f'parts/{n}' for n,x,_ in selected)
assert {84,893,894,1549,1662,1663,546,720,1148,1516,1669}.issubset({n for n,_,_ in selected})
assert not {7,8,12,707,708,1505}.intersection(n for n,_,_ in selected)
with out.open('w', encoding='utf-8-sig',newline='') as target:
    w=csv.writer(target)
    w.writerow(['原版ID','中文名称','英文名称','项目用途','游戏分类','索引范围','资源路径','预制件序列化id','基础件ID','网格来源',
                'X最小_m','X最大_m','X跨度_m','Y最小_m','Y最大_m','Y跨度_m','Z最小_m','Z最大_m','Z跨度_m',
                '碰撞体类型','BoxCollider局部AABB_JSON','脚本组件','网格名称'])
    for n,r,s in selected:
        dims=[f(v) for a,b in zip(r['lo'],r['hi']) for v in (a,b,b-a)] if r['lo'] is not None else ['']*9
        w.writerow([n,*r['name'],use_group(r),{0:'Hull 船体',3:'Decoration 装饰',6:'Hide 隐藏'}[r['cl']],s,
                    r['path'],r['id'],r['base'],'存档参数生成' if not dims[0] else '预制件默认网格',*dims,
                    ' / '.join(r['colliders']),json.dumps(r['boxes'],ensure_ascii=False,separators=(',',':')),
                    ' / '.join(sorted(r['components'])), ' / '.join(r['meshes'])])
print(counts, 'visible classes', collections.Counter(r['cl'] for _,r,s in selected if s=='原版建造件'))
print('hidden',[(n,r['name'][0]) for n,r,s in selected if s=='隐藏兼容件'])
print('groups',collections.Counter(use_group(r) for _,r,s in selected if s=='原版建造件'))
print(out.resolve(),out.stat().st_size)


