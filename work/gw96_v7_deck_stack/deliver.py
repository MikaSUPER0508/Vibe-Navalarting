import json
import zipfile
from hashlib import sha256
from pathlib import Path

from build import D, MODEL, NAME, sha


def deliver():
    report = json.loads((D/'Verification.json').read_text(encoding='utf-8'))
    audit = json.loads((D/'Native_Audit.json').read_text(encoding='utf-8'))
    assert report['candidate_sha256']==sha(MODEL)==audit['sha256'] and audit['passed']
    saves = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    original = saves/'GW96_Hull_V6_Smooth_Bow_Join.na'
    reference = Path.home()/'Downloads/deck stack demo.na'
    assert sha(original)==report['input_sha256'] and sha(reference)==report['sample_sha256']
    target = saves/MODEL.name
    data = MODEL.read_bytes()
    with target.open('xb') as output:
        output.write(data)
    assert sha(target)==report['candidate_sha256'] and sha(original)==report['input_sha256']
    installation = dict(target=str(target), target_sha256=sha(target),
                        baseline=str(original), baseline_sha256=sha(original),
                        reference=str(reference), reference_sha256=sha(reference),
                        geometry_basis='V6 and demo in original world coordinates, +Z forward, metres, no scaling',
                        engine_editor_loaded=False)
    (D/'Installation.json').write_text(json.dumps(installation,ensure_ascii=False,indent=2),encoding='utf-8')
    archive = D.parents[1]/'outputs'/(NAME+'_Delivery.zip')
    sources = {name:D/name for name in ['input.na','demo.na',MODEL.name,'Comparison.png',
                'survey.py','bow.py','deck.py','build.py','verify.py','Build.json','Verification.json',
                'Native_Audit.json','Installation.json','bow.na','bow.mesh','final.mesh','Recovery.txt']}
    sources.update({
        'native_geometry.py':Path.home()/'.codex/skills/navalart-native-shipwright/scripts/native_geometry.py',
        'preview.py':D.parent/'gw96_hull/preview.py',
        'evaluate_freeform.ps1':D.parent/'petro_v11_refine_20261121/evaluate_freeform.ps1',
    })
    inventory = {name:sha(path) for name,path in sources.items()}
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for name,path in sources.items():
            z.write(path,name)
        z.writestr('SHA256.json',json.dumps(inventory,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(sha256(z.read(name)).hexdigest()==expected for name,expected in inventory.items())
    print(target)
    print(archive)


if __name__=='__main__':
    deliver()
