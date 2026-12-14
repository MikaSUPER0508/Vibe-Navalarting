import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256

from build import D, MODEL, NAME, sha


def deliver():
    b=json.loads((D/'Build.json').read_text(encoding='utf-8'))
    v=json.loads((D/'Verification.json').read_text(encoding='utf-8'))
    audit=json.loads((D/'Native_Audit.json').read_text(encoding='utf-8'))
    assert audit['passed'] and sha(MODEL)==b['candidate_sha256']==v['candidate_sha256']==audit['sha256']
    saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    prior=saves/'GW96_Hull_V7_Deck_Stack.na'
    steel=saves/'GW96_Hull_V6_Smooth_Bow_Join.na'
    assert sha(prior)==b['input_sha256'] and sha(steel)==b['reference_sha256']
    target=saves/MODEL.name
    archive=D.parents[1]/'outputs'/(NAME+'_Delivery.zip')
    assert not target.exists() and not archive.exists()
    record = dict(input=str(prior), input_sha256=sha(prior), reference=str(steel), reference_sha256=sha(steel),
                  target=str(target), target_sha256=sha(MODEL), parts=v['output_parts'], freeform_count=0,
                  in_game_editor_verified=False)
    with NamedTemporaryFile(dir=saves,prefix='.gw96_v8_',suffix='.tmp',delete=False) as out:
        new_file=Path(out.name)
        out.write(MODEL.read_bytes())
        out.flush()
        os.fsync(out.fileno())
    assert sha(new_file)==record['target_sha256'] and sha(prior)==record['input_sha256']
    new_file.rename(target)
    assert sha(target)==record['target_sha256']
    (D/'Installation.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')

    names=['input.na','stock_reference.na',MODEL.name,'Reference_Rim.png','Reference_Deck.png','V7_original.mesh',
           'build.py','fair_bow.py','check.py','render.py','Build.json','Verification.json','Native_Audit.json',
           'Comparison.png','Recovery.txt','Installation.json']
    members={name:D/name for name in names}
    for name in ['survey.py','bow.py','deck.py']:
        members[name]=D.parent/'gw96_v7_deck_stack'/name
    members['native_geometry.py']=Path.home()/'.codex/skills/navalart-native-shipwright/scripts/native_geometry.py'
    hashes={n:sha(p) for n,p in members.items()}
    with ZipFile(archive,'x',ZIP_DEFLATED) as z:
        for n,p in members.items():
            z.write(p,n)
        z.writestr('SHA256.json',json.dumps(hashes,indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(sha256(z.read(n)).hexdigest()==h for n,h in hashes.items())
    print(target)
    print(archive)


if __name__=='__main__':
    deliver()
