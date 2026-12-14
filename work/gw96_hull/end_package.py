import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image
from rebuild_ends import BASE,BASE_MAP,MODEL,O,OUT,sha


def montage(path):
    rows=[]
    for n in (2,3,5,6):
        with Image.open(OUT/f'End_{n}.png') as source:
            im=source.convert('RGB')
        im.thumbnail((1280,510),Image.Resampling.LANCZOS)
        rows.append(im)
    canvas=Image.new('RGB',(1280,sum(row.height for row in rows)+24),'#18202B')
    y=0
    for row in rows:
        canvas.paste(row,((canvas.width-row.width)//2,y))
        y+=row.height+6
    canvas.save(path)


def main():
    verify=OUT/'GW96_Hull_Ends_Verification.json'
    audit=OUT/'ends_audit.json'
    proof=json.loads(verify.read_text(encoding='utf-8'))
    assert sha(MODEL)==proof['model_sha256']==json.loads(audit.read_text(encoding='utf-8'))['sha256']
    pair=OUT/'GW96_Hull_Ends_Comparison.png'
    montage(pair)
    p=proof['waterline_checks']
    tx=proof['projected_geometry']['Raked transom']
    readme=f'''# GW96 艏艉重制

按 `gw96hull.obj` 重制艏柱、艏底、艏甲板、艉封板、艉甲板和水下龙骨过渡。主体保留横截面分站和水平分层。艏柱与艉封板的外表面沿 OBJ 倾斜，连接原船体的横剖面仍为竖直面。水线带采用黑色，位于 `Y=0` 至 `Y=+0.75 m`。

存档共 {proof['parts']:,} 件，{proof['unchanged_701_xml']} 件从上一版原样保留。回读确认全部 ABCD 面朝 +Z，{len(proof['section_checks'])} 处艏艉横截面抽检未见封闭空腔或分离片。对应顶点的最大回读偏差为 {proof['shared_corner_checks']['max_corner_gap_m']*1000:.3f} mm。水线带下缘和上缘相对 OBJ 的最大抽样偏差分别为 {p['0.0']['max_m']*100:.2f} cm 和 {p['0.75']['max_m']*100:.2f} cm。

艉封板视角的轮廓交并比由 {tx['previous']['silhouette_iou']*100:.2f}% 提升至 {tx['rebuilt']['silhouette_iou']*100:.2f}%。艏部外飘仍由分段曲面近似，图中保留少量可见折面。验收报告记录同相机对比中的可见表面纵深差。尚未进行游戏内加载、浮航和碰撞验证。

`GW96_Hull_Ends_Comparison.png` 汇总艏艉近景。`views/` 收录六张原始对照。`rebuild/` 含源 OBJ、上一版存档、零件映射及构建脚本。职能脚本入口为 `python rebuild_ends.py` 和 `python end_verify.py`，需要 NumPy、SciPy、Pillow、Shapely 和 Trimesh。
'''.replace('职能脚本入口','脚本入口')
    paths={MODEL.name:MODEL,pair.name:pair,verify.name:verify,audit.name:audit,
           'rebuild/input/GW96_Hull_Stationed.na':BASE,'rebuild/input/station_build.json':BASE_MAP,
           'rebuild/source/gw96hull.obj':O.SOURCE,
           'rebuild/native_geometry.py':O.SKILL_SCRIPTS/'native_geometry.py',
           'rebuild/ends_build.json':OUT/'ends_build.json'}
    for src in ('build.py','orthogonal.py','orth_probe.py','orth_verify.py','rebuild_ends.py','end_verify.py',
                'inspect_ends.py','preview.py','survey.py','verify.py'):
        paths[f'rebuild/{src}']=O.D/src
    for n in range(1,7):
        paths[f'views/End_{n}.png']=OUT/f'End_{n}.png'
    sums={name:sha(path) for name,path in paths.items()}
    info=readme.encode('utf-8')
    sums['README.md']=hashlib.sha256(info).hexdigest()
    target=OUT.parent/'GW96_Hull_Ends_Rebuilt_Delivery.zip'
    with ZipFile(target,'w',ZIP_DEFLATED) as zipf:
        for name,path in paths.items():
            zipf.write(path,name)
        zipf.writestr('README.md',info)
        zipf.writestr('SHA256.json',json.dumps(sums,indent=2))
    with ZipFile(target) as zipf:
        assert zipf.testzip() is None
        assert all(hashlib.sha256(zipf.read(n)).hexdigest()==s for n,s in sums.items())
    print(target,sha(target),target.stat().st_size)


if __name__=='__main__':
    main()
