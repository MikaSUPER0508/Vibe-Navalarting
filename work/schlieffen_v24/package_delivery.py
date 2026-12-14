"""Archive the editable result, input save, accepted work and their verification records."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[1]
INPUT = WORK / 'live_V23_e57be156349b.na'
STARTING_SHA = 'e57be156349bdb7a55cfdd479dbfe84a586a7cef24877fd96e961d23dfaf5315'


def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def record(path):
    return json.loads(path.read_text(encoding='utf-8'))


def install(candidate, game_save, checks):
    v23 = game_save.with_name('Schlieffen_V23.na')
    expected = digest(candidate)
    if digest(INPUT) != STARTING_SHA or digest(v23) != STARTING_SHA:
        raise ValueError('The live V23 changed. Reconcile its edits before publishing.')
    if checks['sha256'] != expected or checks['latest_input_sha256'] != STARTING_SHA:
        raise ValueError('The saved model does not match the verification record.')
    if game_save.exists():
        if digest(game_save) != expected:
            raise FileExistsError(game_save)
    else:
        with NamedTemporaryFile(dir=game_save.parent, prefix='.Schlieffen_V24_', suffix='.tmp', delete=False) as output:
            staged = Path(output.name)
            try:
                output.write(candidate.read_bytes())
                output.flush()
                os.fsync(output.fileno())
            except BaseException:
                output.close()
                staged.unlink(missing_ok=True)
                raise
        try:
            if digest(staged) != expected or digest(v23) != STARTING_SHA:
                raise ValueError('The input or the staged file changed during publication.')
            # Windows rename fails if a new V24 appeared in the meantime.
            staged.rename(game_save)
        finally:
            staged.unlink(missing_ok=True)
    assert digest(game_save) == expected
    return dict(input_save=str(v23), input_sha256=STARTING_SHA, installed_path=str(game_save),
                installed_sha256=expected, count=checks['count'], game_load_verified=False)


def source_records(stern):
    info = {}
    picture_dir = Path('D:/QQ/Tencent Files/1159629766/nt_qq/nt_data/Pic/2026-12/Ori')
    sources = [Path(stern['source']), Path.home()/'Desktop/零件数据集.zip',
               ROOT/'NavalArt_Agent_Kit.zip', picture_dir/'38a22dba6d1dc74f2e7d653af0113012.png',
               picture_dir/'50675baa70cf3c13f93484572ca43332.png']
    for path in sources:
        info[str(path)] = dict(sha256=digest(path), bytes=path.stat().st_size)
    info[str(sources[0])].update(obj_sha256=stern['obj_sha256'], obj_to_save_scale=stern['OBJ_scale'],
                                 transform='(x, y, z) * 15, +Y up, +Z bow')
    return info


def pack(output, archive_path):
    final = output/'Schlieffen_V24.na'
    game = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'/final.name
    checks = record(output/'verification'/'ship.json')
    stern = record(output/'verification'/'stern.json')
    manifest = dict(final='Schlieffen_V24.na', sha256=digest(final),
                    original='work/schlieffen_v24/live_V23_e57be156349b.na',
                    original_sha256=STARTING_SHA, original_parts=checks['input_count'],
                    final_parts=checks['count'], source_files=source_records(stern),
                    preview='inspection_views.png', members={})
    publication = install(final, game, checks)
    (output/'verification'/'installation.json').write_text(
        json.dumps(publication, ensure_ascii=False, indent=2), encoding='utf-8')
    inputs = {}

    def include(path, name=None):
        if not path.is_file():
            raise FileNotFoundError(path)
        archive_name = name or path.relative_to(ROOT).as_posix()
        if archive_name in inputs and path != inputs[archive_name]:
            raise ValueError(archive_name)
        inputs[archive_name] = path

    for path in output.rglob('*'):
        if path.is_file() and path.suffix not in ('.zip', '.tmp') and path.name != 'zip_check.json':
            include(path, path.relative_to(output).as_posix())
    for pattern in ('*.py', '*.npz'):
        for path in WORK.rglob(pattern):
            include(path)
    # Accepted branch snapshots used by the final geometry audits and their stage reports.
    for relative in (
        'live_V23_e57be156349b.na', 'input_V23.na', 'bow/bow.na', 'bow/bow_manifest.json',
        'bow/validation.json', 'upper/upper.na', 'upper/upper_live.na', 'upper/report.json',
        'upper/upper_live_report.json', 'upper/floors_finish.na', 'upper/floors_finish.json',
        'stern/branch.na', 'stern/report.json', 'bulwark/branch.na', 'bulwark/report.json',
        'rails/branch.na', 'rails/report.json', 'funnels/funnels.na', 'funnels/validation.json',
        'stage_core_audit.na', 'stage_core_gun.na', 'gun_deck/integration_build.json',
        'gun_deck/integration_verify.json', 'stage_gun_cranes.na', 'crane/report.json',
        'crane/stage_gun_cranes.json', 'stage_all_floors.na', 'floors_integration.json',
        'assembly_base.json', 'assembly_preview.na', 'finish_precheck.json',
    ):
        include(WORK/relative)
    for path in sorted((ROOT/'work/schlieffen_v4').glob('*.py')):
        include(path)
    for path in sorted((ROOT/'work/工作07_5000/funnels').glob('stock*.npy')):
        include(path)
    for path in (ROOT/'work/工作07_5000/input').glob('Sch*.na'):
        include(path)
    for relative in (
        'work/schlieffen_v17_upper/reference.npz', 'work/schlieffen_v17_upper/stock.npz',
        'work/alaska_cgn42_rails/stock.npz', 'work/alaska_v38/stock.npz',
        'work/工作07_5000/orientation.py', 'work/工作07_5000/funnels/stock.npz',
        'work/工作07_5000/dataset/NavalArt_Vanilla_Parts/data/navalart_parts.csv',
        'NavalArt_Agent_Kit/navalart-native-shipwright/scripts/native_geometry.py',
        'NavalArt_Agent_Kit/navalart-native-shipwright/scripts/audit_na.py',
        'NavalArt_Agent_Kit/navalart-native-shipwright/scripts/inspect_custom_part.py',
    ):
        include(ROOT/relative)

    temporary = archive_path.with_suffix('.tmp')
    with ZipFile(temporary, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        for name, path in sorted(inputs.items()):
            manifest['members'][name] = digest(path)
            archive.write(path, name)
        archive.writestr('manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with ZipFile(temporary) as archive:
        assert archive.testzip() is None
        archived_manifest = json.loads(archive.read('manifest.json'))
        assert archived_manifest == manifest
        assert set(archive.namelist()) == set(manifest['members']) | {'manifest.json'}
        for name, expected in manifest['members'].items():
            with archive.open(name) as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest() == expected, name
    temporary.replace(archive_path)
    result = dict(archive_sha256=digest(archive_path), verified_payloads=len(inputs),
                  crc_ok=True, all_member_hashes_match=True, **publication)
    (output/'verification'/'zip_check.json').write_text(
        json.dumps(result,ensure_ascii=False,indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    folder = args.destination.resolve()
    pack(folder, folder/'Schlieffen_V24_恢复包.zip')
