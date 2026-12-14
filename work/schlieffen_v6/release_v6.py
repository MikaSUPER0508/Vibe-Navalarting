import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

import numpy as np

from build_v6 import FINAL
from mesh_patch import source
from show_v6 import DEST
from study_v6 import FORMER, HERE, INPUT, LIVE, V5
from survey import PROJECT, WORK, sha


PREVIEWS = ('Bow_Hawse_V5_V6.png', 'Stern_Hawse_V5_V6.png')
SOURCE_NAMES = ('BowHull', 'Foredeck', 'SternHull', 'Afterdeck', 'SternHawseLiner')
SOURCE_FILE = WORK / 'Source.obj'
ZIP_NAME = 'Schlieffen_V6_Gemini.zip'


def obj_reference(path):
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write('# Source OBJ faces at 15x scale in NavalArt world axes. Meters. X starboard, Y up, Z forward.\n')
        index = 1
        for name, patch in zip(SOURCE_NAMES, source()):
            if name.startswith(('Bow', 'Fore')):
                patch = patch[patch[:, :, 2].max(axis=1) >= 125.]
            else:
                patch = patch[patch[:, :, 2].min(axis=1) <= -127.]
            vertices, faces = np.unique(patch.reshape(-1, 3), axis=0, return_inverse=True)
            stream.write(f'o {name}\n')
            np.savetxt(stream, vertices, fmt='v %.8f %.8f %.8f')
            np.savetxt(stream, faces.reshape(-1, 3) + index, fmt='f %d %d %d')
            index += len(vertices)


def checked(path):
    return json.loads(path.read_text(encoding='utf-8'))


def install(q):
    target = LIVE.with_name(FINAL.name)
    if target.exists():
        if sha(target) == q['final_sha256'] and sha(LIVE) == q['input_sha256']:
            return target
        raise FileExistsError(f'New-version save already exists and needs comparison: {target}')
    with tempfile.NamedTemporaryFile(dir=LIVE.parent, prefix='.schlieffen-v6-', suffix='.pending', delete=False) as stream:
        pending = Path(stream.name)
        with FINAL.open('rb') as candidate:
            shutil.copyfileobj(candidate, stream)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        if sha(pending) != q['final_sha256'] or sha(LIVE) != q['input_sha256']:
            raise ValueError('The candidate or the live V5 file has changed since verification')
        pending.rename(target)
    finally:
        pending.unlink(missing_ok=True)
    if sha(target) != q['final_sha256'] or sha(LIVE) != q['input_sha256']:
        raise ValueError('The saved V6 or live V5 failed the post-write hash check')
    return target


def bundle(members, record):
    manifest = dict(record, members={name: sha(path) for name, path in members.items()})
    filename = DEST / ZIP_NAME
    pending = filename.with_suffix('.pending')
    with zipfile.ZipFile(pending, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, path in members.items():
            z.write(path, name)
        z.writestr('Manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    with zipfile.ZipFile(pending) as z:
        if z.testzip() is not None or checked_zip_members(z) != manifest['members']:
            raise ValueError('Review archive does not match the build manifest')
    pending.replace(filename)
    return filename


def checked_zip_members(archive):
    return {name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist() if name != 'Manifest.json'}


def release():
    verification = HERE / 'Verification.json'
    q = checked(verification)
    assert sha(FINAL) == q['final_sha256'] and sha(INPUT) == sha(LIVE) == q['input_sha256']
    assert q['parts'] <= 2500
    assert all(not q[k] for k in ('nonpositive','front_failed','twisted_new_faces','duplicate_meshes',
                                 'red_remaining','changed_existing','user_deleted_reappeared','chains'))
    assert all(not i['blocked_rays'] for j in q['channels'] for i in j['probes'])
    assert all(not s['over_1mm'] for levels in q['belt']['joints'].values() for s in levels.values())
    assert all(not s['over_1mm'] for levels in q['rebuilt_seams'].values() for s in levels.values())

    target = install(q)
    record = dict(parts=q['parts'], candidate_sha256=q['final_sha256'], user_v5_sha256=q['input_sha256'],
                  raw_obj_sha256=sha(SOURCE_FILE), original_obj_scale=15, coordinates='X starboard, Y up, Z forward',
                  game_path=target.name, game_runtime_verified=False)
    (HERE/'Installation.json').write_text(json.dumps(dict(record, installed=str(target),
        original=str(LIVE), byte_verified=True), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    output = DEST / FINAL.name
    shutil.copyfile(FINAL, output)
    assert sha(output) == q['final_sha256']
    reference = HERE / 'Schlieffen_Source_15x_End_Regions.obj'
    obj_reference(reference)
    shutil.copyfile(verification, DEST / verification.name)
    members = {
        FINAL.name: output,
        'Gemini_复核说明.md': DEST / 'Gemini_复核说明.md',
        'baseline/施里芬_船体阶段1_V5_用户红标.na': INPUT,
        'reference/Schlieffen_Source_15x_End_Regions.obj': reference,
        'evidence/Verification.json': verification,
        'evidence/Build.json': HERE / 'Build.json',
        'evidence/Study.json': HERE / 'Study.json',
        **{f'views/{name}':DEST/name for name in PREVIEWS},
    }
    dependencies = [*(HERE / n for n in ('study_v6.py','mesh_patch.py','build_v6.py','check_v6.py','show_v6.py')),
                    *(V5 / n for n in ('study.py','Build.json','Stations.npz')), FORMER,
                    *(WORK / n for n in ('survey.py','sections.py','anchor_probe.py','probe.py','rebuild.py',
                                        'validate.py','delivery.py','Input_V3.na')),
                    *(PROJECT/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'/n
                      for n in ('native_geometry.py','inspect_custom_part.py','audit_na.py')),
                    PROJECT / 'work/grozovoi_v12/native.npz',
                    PROJECT / 'work/petro_v14_full_audit_20261121/local_prefabs.npz']
    members.update({f'reproduction/{p.relative_to(PROJECT).as_posix()}':p for p in dependencies})
    print(bundle(members, record))
    print(target, q['parts'], q['final_sha256'])


if __name__ == '__main__':
    release()
