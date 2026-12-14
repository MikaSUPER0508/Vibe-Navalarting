"""Read the final XML, check whole-ship constraints and publish this variant."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import json
import sys
import numpy as np
from build_horizontal import HERE, OUTPUT, SOURCE, LIVE, BASE, load, native, digest, write_json, signature
from inspect_bow import inspect
from bow_preview import draw
from PIL import Image, ImageDraw, ImageFont


def preview():
    canvas=Image.new('RGB',(1508,650),'#172029')
    pen=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',20)
    for j,(file,label) in enumerate(((SOURCE,'原存档'),(OUTPUT,'横向分层修正版'))):
        views=draw(file)
        pen.text((12+754*j,6),label,font=font,fill='white')
        for k in [1,2]:
            img=views[k].crop((80,85,930,435)).resize((750,305))
            canvas.paste(img,(754*j,34+(k-1)*308))
    canvas.save(HERE/'Bow_Comparison.png')


def ship_audit():
    _,s,p=load(OUTPUT)
    _,old,raw=load(SOURCE)
    v=json.loads((HERE/'Verification.json').read_text('utf-8'))
    b=json.loads((HERE/'Bow.json').read_text('utf-8'))
    assert digest(OUTPUT)==v['sha256']==b['sha256']
    changed=set(b['changed'])
    origins=set(v['trim']['frame_ids']+v['trim']['datum_ids'])
    forward=[];normal_z=[];drift=[]
    for i,e in p.items():
        if e.get('id')!='701':continue
        pts,faces=native.mesh(e)
        t=pts[faces[:2]]
        normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        forward.append(float(pts[:4,2].mean()-pts[4:,2].mean()))
        normal_z.append(float(normals.sum(0)[2]))
        if i in raw and i not in changed:
            vv=native.mesh(raw[i])[0]
            drift.append(float(np.linalg.norm(pts-vv,axis=1).max()))
    assert min(forward)>0 and min(normal_z)>0 and max(drift)<1e-5
    seating=[]
    for side in (-1,1):
        walls=sum(b['sections'][str(side)],[])
        tri=np.concatenate([native.mesh(p[i])[0][native.F] for i in walls])
        for brace in (range(1929,1944) if side==-1 else range(1944,1959)):
            a=native.mesh(p[brace])[0];o=int(side==-1)
            for x,y,z in np.linspace(a[o],a[o+4],17):
                hits=native.ray_hits([x-side,y,z],[side,0,0],tri)-1
                assert len(hits)==2 and hits[0]<0<hits[1],(brace,hits)
                seating.append(float(min(-hits[0],hits[1])))
    groups={g.get('name'):g for g in s.iter('group')}
    before={g.get('name'):g for g in old.iter('group')}
    removed=set(v['removed_auxiliary_ids']+[v['engine']['removed_instance']])
    for name,g in before.items():
        after=groups[name]; old_ids=[int(i) for i in g.get('ids').split(',') if int(i) not in removed];new_ids=list(map(int,after.get('ids').split(',')))
        add=[i for i in b['added'] if (name=='Main deck' and i==b['split_deck'][0]) or (name=='Bow bulwark' and i!=b['split_deck'][0])]
        assert new_ids==old_ids+add and g.get('primary')==after.get('primary')
    assert set(groups)==set(before)|{'Stern name ALASKA'}
    assert list(map(int,groups['Stern name ALASKA'].get('ids').split(',')))==v['stern']['ids']
    # Compare every strake seam and the two faces on either side of the deck split.
    aft,fore=[native.mesh(p[i])[0] for i in b['split_deck']]
    deck_seam=float(np.linalg.norm(aft[:4]-fore[4:],axis=1).max())
    assert deck_seam<.001
    audits=inspect(OUTPUT,SOURCE)
    assert audits['passed'] and audits['sha256']==v['sha256']
    write_json('IndependentBow.json',audits)
    v['geometry']=dict(checked_701=len(forward),min_forward_m=min(forward),min_forward_normal_z=min(normal_z),
        max_world_vertex_shift_outside_bow_repairs_m=max(drift),deck_split_seam_m=deck_seam,
        brace_contacts_checked=30,brace_samples_each=17,min_brace_seating_m=min(seating))
    write_json('Verification.json',v)
    return v


def install_new(path,content):
    if path.exists():
        assert path.read_bytes()==content, path
        return
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(content)
    try:
        tmp.rename(path)
    finally:
        tmp.unlink(missing_ok=True)
    assert path.read_bytes()==content


def deliver():
    v=ship_audit();preview()
    work=HERE.parent.parent
    out=work.parent/'OUTPUT'
    target=LIVE.parent/OUTPUT.name
    archive=out/(OUTPUT.stem+' - Delivery.zip')
    assert digest(SOURCE)==digest(LIVE)==v['source_sha256']
    assets=[OUTPUT,SOURCE,BASE,HERE/'Bow.json',HERE/'IndependentBow.json',HERE/'Verification.json',HERE/'Structure.json',
            HERE/'Bow_Comparison.png',HERE/'Stern.png',HERE/'build_horizontal.py',HERE/'inspect_bow.py',Path(__file__),
            HERE.parent/'stern_stock_glyphs.npz',HERE.parent/'SpeedPrefabs.json',HERE.parent/'SpeedReplacement.json',
            HERE.parent/'MassPrefabs.json',HERE.parent/'NavalArt_Agent_Kit.zip',HERE.parent/'零件数据集.zip',
            work/'alaska_cgn42_armor_lower/Build.json',work/'alaska_cgn42_armor_20000/MassPrefabs.json',
            work/'alaska_cgn42_rails/stock.npz']
    for module in list(sys.modules.values()):
        filename=getattr(module,'__file__',None)
        if not filename:continue
        path=Path(filename).resolve()
        if path.is_relative_to(work) and path.suffix=='.py' and not {'deps','pylibs'}.intersection(path.parts):
            assets.append(path)
    members={str(p.relative_to(work)).replace('\\','/'):p for p in assets}
    # Put play-ready files, previews, and reference archives at the top level.
    for f in [OUTPUT,HERE/'Bow_Comparison.png',HERE/'Stern.png',HERE.parent/'NavalArt_Agent_Kit.zip',HERE.parent/'零件数据集.zip']:
        members[f.name]=f
    for f in (HERE/'Bow_Comparison.png',HERE/'Stern.png',HERE.parent/'NavalArt_Agent_Kit.zip',HERE.parent/'零件数据集.zip'):
        members.pop(f.relative_to(work).as_posix())
    assert digest(HERE.parent/'零件数据集.zip')==digest(Path.home()/'Desktop/零件数据集.zip')
    assert digest(HERE.parent/'NavalArt_Agent_Kit.zip')==digest(work.parent/'NavalArt_Agent_Kit.zip')
    readme=('USS CGN-42 Alaska 横向分层修正版\n\n'
            '顶层 .na 可直接在 NavalArt 加载。原始存档快照位于 alaska_cgn42_trim_045/input.na。\n'
            '两舷挡浪板保留原上缘和后端弧线，由下至上分为横带。整舰 3692 件。\n'
            '静水线 Y=0.449993 m，排水量 20610.02 t，两心间距 0.892 mm，静水直航满速估算 34.14 节。\n'
            '新舰名沿用原版字形，船壳统一增加 12 mm。游戏内加载及海试待验证。\n'
            '两份原始资料 ZIP 均位于顶层。几何回读、参数与离线计算脚本在 horizontal 子目录和同级工程目录中。\n'
            '复算使用本工程原有 NavalArt skill、本地数值依赖及游戏资源。SHA256.json 给出各成员校验值。\n')
    manifest={name:digest(p) for name,p in members.items()}
    manifest['说明.txt']=sha256(readme.encode('utf-8')).hexdigest()
    with NamedTemporaryFile(dir=out,suffix='.zip',delete=False) as tf:
        temp=Path(tf.name)
    try:
        with ZipFile(temp,'w',ZIP_DEFLATED,compresslevel=6) as z:
            for key,p in members.items():z.write(p,key)
            z.writestr('说明.txt',readme.encode('utf-8'))
            z.writestr('SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2).encode('utf-8'))
        with ZipFile(temp) as z:
            assert z.testzip() is None
            assert all(sha256(z.read(k)).hexdigest()==h for k,h in manifest.items())
        if archive.exists():
            with ZipFile(archive) as prior:
                assert prior.testzip() is None and json.loads(prior.read('SHA256.json'))==manifest
        else:
            temp.rename(archive)
    finally:
        temp.unlink(missing_ok=True)
    assert digest(LIVE)==v['source_sha256']
    install_new(target,OUTPUT.read_bytes())
    assert digest(target)==digest(OUTPUT) and digest(LIVE)==v['source_sha256']
    write_json('Installation.json',dict(destination=str(target),sha256=digest(target),original_sha256=digest(LIVE),
               archive=str(archive),archive_sha256=digest(archive),members=len(manifest)+1,game_runtime_test=False))
    print(target,archive,v['geometry'])


if __name__=='__main__':
    deliver()

