import argparse
import json
import os
from pathlib import Path
import tempfile

from core import HERE, digest
from geometry import read


def install(target, candidate, report_path, *, source_name='955A_V1.na',
            verification_path=HERE/'Verification.json'):
    verification = json.loads(verification_path.read_text(encoding='utf-8'))
    model_sha = verification['candidate_sha256']
    source = target.parent/source_name
    assert digest(source) == verification['baseline_sha256'], 'ShipSaves baseline changed'
    assert digest(candidate) == model_sha, 'Candidate differs from verified model'
    assert not target.exists(), f'The save already exists: {target}'
    with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.955A-',suffix='.pending',
                                     delete=False) as stream:
        stage = Path(stream.name)
        stream.write(candidate.read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    try:
        assert digest(stage)==model_sha
        stage.rename(target)
    finally:
        stage.unlink(missing_ok=True)
    parts,_ = read(target)
    assert digest(target)==model_sha and len(parts)==verification['parts']
    installed = {'path':str(target),'sha256':model_sha,'parts':len(parts),
                 'source_sha256':verification['baseline_sha256'],'byte_verified':True,
                 'game_runtime_test':False}
    report_path.write_text(json.dumps(installed,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(installed,indent=2,ensure_ascii=False))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('target',type=Path)
    parser.add_argument('--candidate',default=HERE/'955A_V2.na',type=Path)
    parser.add_argument('--report',default=HERE/'Installation.json',type=Path)
    args = parser.parse_args()
    install(args.target.resolve(),args.candidate.resolve(),args.report.resolve())
