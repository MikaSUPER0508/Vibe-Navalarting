from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from build_v9 import D, MODEL, NAME, sha


def deliver():
    b=json.loads((D/'Build.json').read_text(encoding='utf-8'))
    v=json.loads((D/'Verification.json').read_text(encoding='utf-8'))
    audit=json.loads((D/'Native_Audit.json').read_text(encoding='utf-8'))
    digest=sha(MODEL)
    assert audit['passed'] and digest==b['candidate_sha256']==v['candidate_sha256']==audit['sha256']
    saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    original=saves/'GW96_Hull_V8_Flush_Rim_Stock.na'
    target=saves/MODEL.name
    archive=D.parents[1]/'outputs'/(NAME+'_Delivery.zip')
    assert sha(original)==b['input_sha256'] and not target.exists() and not archive.exists()
    status=dict(input=str(original),input_sha256=sha(original),obj_sha256=b['obj_sha256'],
                installed=str(target),installed_sha256=digest,parts=v['output_parts'],in_game_verified=False)
    with NamedTemporaryFile(dir=saves,prefix='.gw96_v9_',suffix='.tmp',delete=False) as out:
        write=Path(out.name)
        out.write(MODEL.read_bytes())
        out.flush(); os.fsync(out.fileno())
    assert sha(write)==digest and sha(original)==b['input_sha256']
    write.rename(target)
    assert sha(target)==digest
    (D/'Installation.json').write_text(json.dumps(status,indent=2,ensure_ascii=False),encoding='utf-8')

    files=['input.na',MODEL.name,'gw96hull.obj','Reference_Side.png','V8_layout.json','Build.json','Verification.json',
           'Comparison.png','Native_Audit.json','Installation.json','Recovery.txt','build_v9.py','check_v9.py','preview_v9.py']
    paths={n:D/n for n in files}
    paths.update({n:D.parent/'gw96_v7_deck_stack'/n for n in ('survey.py','bow.py','deck.py')})
    paths.update({n:D.parent/'gw96_v8_stock'/n for n in ('render.py','build.py','fair_bow.py')})
    paths['native_geometry.py']=Path.home()/'.codex/skills/navalart-native-shipwright/scripts/native_geometry.py'
    hashes={n:sha(p) for n,p in paths.items()}
    with ZipFile(archive,'x',ZIP_DEFLATED) as out:
        for name,path in paths.items():
            out.write(path,name)
        out.writestr('SHA256.json',json.dumps(hashes,indent=2))
    with ZipFile(archive) as out:
        assert out.testzip() is None
        assert all(sha256(out.read(n)).hexdigest()==digest for n,digest in hashes.items())
    print(target)
    print(archive)


if __name__=='__main__':
    deliver()
