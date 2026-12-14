from pathlib import Path
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

from orth_probe import load
from orthogonal import BASE, D, F, MODEL, OUT, PAINT, SKEG_SUB_BANDS, SKILL_SCRIPTS, SOURCE, YS, np, sha
from preview import raster
from PIL import ImageDraw, ImageFont


def layout(path):
    parts,v,rows=load()
    c=np.array([[int(PAINT[r['group']][i:i+2],16) for i in (0,2,4)] for r in rows])
    image,_=raster(v[:,F].reshape(-1,3,3),np.repeat(c,12,axis=0),[1,0,0],[0,2,2],[108,14],8)
    draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    draw.text((24,13),'GW96  |  Station cuts and horizontal layers',font=font,fill='#DDEBF3')
    for w,row in zip(v,rows):
        i=row['band']
        if i>=len(YS)+2 and i!=len(YS)+3 and i not in SKEG_SUB_BANDS:
            continue
        q=w[[0,4,6,2,0]]
        screen=[((110.-z)*8,(16.-y)*8) for _,y,z in q]
        draw.line(screen,fill='#B4C6CE',width=1)
    image.save(path)


def main():
    proof=OUT/'GW96_Hull_Stationed_Verification.json'
    audit=OUT/'station_audit.json'
    report=json.loads(proof.read_text(encoding='utf-8'))
    assert sha(MODEL)==report['model_sha256']==json.loads(audit.read_text(encoding='utf-8'))['sha256']
    assert report['baseline_sha256']==sha(BASE) and report['source_sha256']==sha(SOURCE)
    outline=OUT/'GW96_Hull_Stationed_Layout.png'
    layout(outline)
    water=report['waterline']['waterline_horizontal_profile_max_2d_difference_m']*100
    seam=max(report['seams']['max_axial_corner_gap_m'],report['seams']['max_horizontal_shoulder_gap_m'])*1000
    distance=report['outer_profile_sample_to_obj']
    readme=f'''# GW96 横剖面分段实心船体

依据 `gw96hull.obj` 的原尺寸、主要横剖面、龙骨和水线重建。横剖面取垂直于舰长轴的 Z 平面，跨中轴的主体 701 按固定 Y 标高分层，甲板拱度与艏艉曲面由外轮廓表达。曲率大处加密，公用边由同一条截面曲线生成。艉部上层阶梯单独按原 OBJ 的高度和纵向起止位置构造。保留斜艏，记录的末端微量修整确保每件 701 都有非零前端面。

共 {report['part_count']:,} 件。黑色水线带从 `Y=0` 到 `Y=+0.75 m`，单独编组。设计水线相对 OBJ 的水平轮廓最大抽样差 {water:.2f} cm。全部 701 的 ABCD 面朝 +Z，检查到的共边接口偏差不超过 {seam:.3f} mm。{len(report['solid_sections'])} 处实心截面抽检未发现封闭空腔。

实心外板相对 OBJ 的三维抽样距离 P95 {distance['p95_m']*100:.1f} cm，局部最大 {distance['max_m']*100:.1f} cm，位于艉部阶梯甲板的过渡区。未进行游戏内加载、碰撞或浮航测试。

布局图以存档 701 的实际顶点绘制。源 OBJ、上一版存档、构建脚本及映射均在 `rebuild`。重建需要 Python、NumPy、SciPy、Pillow、Shapely、Trimesh 和 Rtree，运行 `python orthogonal.py` 后用 `python orth_verify.py` 回读检查。
'''
    m={MODEL.name:MODEL,proof.name:proof,outline.name:outline,'rebuild/station_audit.json':audit,
       'GW96_Hull_Stationed_Comparison.png':OUT/'GW96_Hull_Stationed_Comparison.png',
       'GW96_Hull_Stationed_Sections.png':OUT/'GW96_Hull_Stationed_Sections.png',
       'rebuild/source/gw96hull.obj':SOURCE,'rebuild/baseline.na':BASE,
       'rebuild/station_build.json':OUT/'station_build.json',
       'rebuild/native_geometry.py':SKILL_SCRIPTS/'native_geometry.py'}
    for name in ('build.py','preview.py','survey.py','verify.py','orthogonal.py','orth_probe.py','orth_verify.py'):
        m[f'rebuild/{name}']=D/name
    checksums={name:sha(path) for name,path in m.items()}
    readme=readme.encode('utf-8')
    checksums['README.md']=hashlib.sha256(readme).hexdigest()
    dest=OUT.parent/'GW96_Hull_Stationed_Delivery.zip'
    with ZipFile(dest,'w',ZIP_DEFLATED) as z:
        for name,path in m.items():
            z.write(path,name)
        z.writestr('README.md',readme)
        z.writestr('SHA256.json',json.dumps(checksums,indent=2))
    with ZipFile(dest) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in checksums.items())
    print(dest,dest.stat().st_size,sha(dest))


if __name__=='__main__':
    main()
