from pathlib import Path
from datetime import datetime
import json,hashlib,shutil
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'independent_validation.json').read_text('utf-8'));review=json.loads((D/'visual_review.json').read_text('utf-8'));f=Path(s['file'])
assert sha(f)==s['sha256']==v['sha256']==review['sha256'] and v['passed'] and review['passed']
assert s['parts']<=1500
ships=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves')
source=ships/'HMS St Vincent V15 - Group8 OBJ Bridge No Mast.na'
assert sha(source)==s['input_sha256'],'Current V15 changed; preserve latest user edits before installing'
dest=ships/f.name;backup=None
if dest.exists() and sha(dest)!=sha(f):
 backup=R/'outputs/checkpoints'/('before_V16_install_'+datetime.now().strftime('%Y%m%d_%H%M%S'));backup.mkdir(parents=True,exist_ok=True)
 shutil.copy2(dest,backup/dest.name);assert sha(backup/dest.name)==sha(dest)
shutil.copy2(f,dest);assert sha(dest)==sha(f)
report=dict(installed_file=str(dest),sha256=sha(dest),parts=s['parts'],byte_verified=True,input_V15_preserved=sha(source)==s['input_sha256'],backup=str(backup) if backup else None,game_runtime_test=False)
(D/'installation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
