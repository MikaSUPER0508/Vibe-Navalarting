from pathlib import Path
from datetime import datetime
import json,hashlib,shutil
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'validation.json').read_text('utf-8'));q=json.loads((D/'visual_review.json').read_text('utf-8'));f=Path(s['file'])
assert v['passed'] and q['passed'] and sha(f)==s['sha256']==v['sha256']==q['sha256']
ships=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves');source=ships/'HMS St Vincent V16 - Flat Front Bridge No Mast.na';assert sha(source)==s['input_sha256'],'Current V16 changed since source capture'
dest=ships/f.name;backup=None
if dest.exists() and sha(dest)!=sha(f):
 backup=R/'outputs/checkpoints'/('before_V17_install_'+datetime.now().strftime('%Y%m%d_%H%M%S'));backup.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,backup/dest.name);assert sha(dest)==sha(backup/dest.name)
shutil.copy2(f,dest);assert sha(dest)==sha(f)
report=dict(installed_file=str(dest),parts=s['parts'],sha256=sha(dest),byte_verified=True,source_V16_preserved=sha(source)==s['input_sha256'],backup=str(backup) if backup else None,game_runtime_test=False)
(D/'installation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
