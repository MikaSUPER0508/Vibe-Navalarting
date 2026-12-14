from pathlib import Path
from collections import Counter
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
GAME=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt'
STAGE=D.parent.parent/'outputs/Petropavlovsk_V14_Anchor_Bottom_Aligned/V14_Anchor_Bottom_Aligned.na'
TOLERANCE=.001


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def canon(e):
    return e.tag,sorted(e.attrib.items()),(e.text or '').strip(),[canon(c) for c in e]


def parse(p):
    r=ET.parse(p).getroot();ship=r.find('ship')
    by={int(p.get('instanceId')):p for p in ship.findall('part')}
    assert len(by)==len(ship.findall('part'))
    return r,by


def save(name, data):
    (D/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')


def main():
    marker=json.loads((GAME/'LastShip.json').read_text('utf-8-sig'))
    live=Path(marker['Folder'])/(marker['Name']+'.na')
    assert live.name==STAGE.name and live.is_file()
    h=digest(live)
    snapshot=D/'input.na'
    if not snapshot.exists():
        with snapshot.open('xb') as f:
            f.write(live.read_bytes())
    assert h==digest(snapshot)==digest(live)
    r,cur=parse(snapshot);q,old=parse(STAGE)
    types=Counter(p.get('id') for p in cur.values())
    groups=[dict(name=g.get('name'),hotkey=g.get('hotkey'),members=len(g.get('ids','').split(','))) for g in r.findall('./ship/partGroups/group')]
    modified=[i for i in cur.keys() & old.keys() if canon(cur[i])!=canon(old[i])]
    touched=Counter(cur[i].get('id') for i in modified)
    result=dict(source=str(live),source_sha256=h,source_parts=len(cur),part_types=dict(types),selection_groups=groups,
                baseline_sha256=digest(STAGE),added=sorted(cur.keys()-old.keys()),removed=sorted(old.keys()-cur.keys()),
                reserialized_or_modified=len(modified),modified_by_type=dict(touched),
                tolerance_m=TOLERANCE,latest_save_selected=marker['Name'])
    save('snapshot.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
