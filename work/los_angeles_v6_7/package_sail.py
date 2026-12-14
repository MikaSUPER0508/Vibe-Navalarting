from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os
import shutil
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

from merge import BASE, HERE, LIVE, NAME, OUT, ROOT, SAVES, digest, mesh


def preview(old, new, path):
    img = Image.new('RGB', (1060, 738), '#e9eef1')
    draw = ImageDraw.Draw(img)
    font = 'C:/Windows/Fonts/msyh.ttc'
    title, body = [ImageFont.truetype(font, size) for size in (30, 20)]
    draw.text((34, 22), '洛杉矶 I · 围壳分段合并', fill='#1e303a', font=title)
    draw.text((34, 65), '同尺度侧视，灰线为原生零件边界', fill='#425965', font=body)
    for j, (file, name) in enumerate(((old, 'V6.6 · 110 件'), (new, 'V6.7 · 70 件'))):
        ship = ET.parse(file).find('ship')
        group = next(g for g in ship.findall('partGroups/group') if g.get('name')=='Sail')
        ids = set(group.get('ids').split(','))
        y_shift = 130 + j * 295
        draw.text((34, y_shift-24), name, fill='#253942', font=body)
        draw.rounded_rectangle((33,y_shift+11,1028,y_shift+278),radius=8,fill='#dbe4e9')
        for part in ship.findall('part'):
            if part.get('instanceId') not in ids:
                continue
            vertices = mesh(part)[0][[1,3,7,5]]
            polygon = [(354 + (z-15.3)*38., y_shift+258 - (y-5.08)*38.) for x,y,z in vertices]
            draw.polygon(polygon,fill='#3c4448',outline='#8b989d')
    img.save(path)


def main():
    proof = json.loads((HERE / 'verification.json').read_text(encoding='utf-8'))
    assert proof['input_sha256'] == digest(BASE) == digest(LIVE)
    assert proof['sha256'] == digest(OUT)
    folder = ROOT / 'outputs/Los_Angeles_I_V6_7'
    folder.mkdir(parents=True,exist_ok=True)
    chart=folder/'Sail_Comparison.png'
    preview(BASE,OUT,chart)
    ship = SAVES / NAME
    if not ship.exists():
        with NamedTemporaryFile(dir=SAVES, prefix='ssn688_', suffix='.tmp', delete=False) as handle:
            staged = Path(handle.name)
            handle.write(OUT.read_bytes())
        try:
            assert digest(staged) == proof['sha256'] and digest(LIVE) == proof['input_sha256']
            os.rename(staged, ship)
        finally:
            staged.unlink(missing_ok=True)
    assert digest(ship) == proof['sha256']
    shutil.copyfile(HERE/'verification.json', folder/'verification.json')
    payload = {NAME:ship, 'Original/' + LIVE.name:BASE, chart.name:chart,
               'verification.json':folder/'verification.json', 'Build/merge.py':HERE/'merge.py',
               'Build/sail_mesh.py':HERE/'sail_mesh.py', 'Build/package_sail.py':HERE/'package_sail.py'}
    hashes = {name:digest(source) for name,source in payload.items()}
    archive = folder/'Los_Angeles_I_V6_7_Delivery.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as pack:
        for name,source in payload.items():
            pack.write(source,name)
        manifest = dict(installed=str(ship), source=str(LIVE), vessel_parts=proof['parts_after'],
                        sail_parts=proof['sail_after'], game_runtime_test=False, hashes=hashes)
        pack.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with ZipFile(archive) as pack:
        from hashlib import sha256
        assert pack.testzip() is None
        assert all(sha256(pack.read(k)).hexdigest()==v for k,v in hashes.items())
    print(ship, digest(ship), archive, sep='\n')


if __name__ == '__main__':
    main()
