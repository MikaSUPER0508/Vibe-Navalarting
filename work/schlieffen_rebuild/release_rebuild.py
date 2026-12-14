import json
import os
from pathlib import Path
import shutil
import tempfile

from build_rebuild import HERE, OUTPUT, FINAL, ANCHOR_BODY, SHANK, ANCHOR
from survey_rebuild import INPUT, USER, sha


def publish(expected):
    live=USER.with_name(FINAL.name)
    if live.exists():
        if sha(live)!=expected:
            raise FileExistsError(live)
        return live
    with tempfile.NamedTemporaryFile(dir=USER.parent,prefix='.schlieffen-v8-',suffix='.pending',delete=False) as stream:
        pending=Path(stream.name)
        with FINAL.open('rb') as src:
            shutil.copyfileobj(src,stream)
        stream.flush();os.fsync(stream.fileno())
    try:
        assert sha(pending)==expected and sha(USER)==sha(INPUT)
        pending.rename(live)
    finally:
        pending.unlink(missing_ok=True)
    assert sha(live)==expected and sha(USER)==sha(INPUT)
    return live


def main():
    p=json.loads((HERE/'Build.json').read_bytes())
    q=json.loads((OUTPUT/'Verification.json').read_bytes())
    assert sha(FINAL)==p['final']==q['sha'] and sha(INPUT)==sha(USER)==q['input_sha']
    assert q['valid'] and not q['geometry']['front_failed'] and not q['geometry']['serious_fold']
    assert max(s['max_m'] for sides in q['joins'].values() for s in sides.values())<=.001
    assert all(not trial['blocked_rays'] for bore in q['apertures'].values() for trial in bore['probes'])
    assert q['counts'][ANCHOR_BODY][1]==q['counts'][SHANK][1]==3
    assert all(bore['shank_crown_nearest_m']<.001 for bore in q['apertures'].values())
    assert q['sha'] in (OUTPUT/'V8_锚区3D.html').read_text(encoding='utf8')
    for name in ('V8_形体对照.png','V8_锚区环绕采样.png'):
        assert (OUTPUT/name).stat().st_size>0
    live=publish(q['sha'])
    reopened=dict(file=str(live),sha256=sha(live),source=str(USER),source_unchanged=sha(USER)==sha(INPUT),
                  parts=p['parts'],groups=q['counts'],game_started=False)
    (HERE/'Installation.json').write_text(json.dumps(reopened,ensure_ascii=False,indent=2),encoding='utf8')
    print('Saved',live,'parts',p['parts'],'replaced',len(p['replaced']),'built',sum(map(len,p['added'].values())))
    print('Anchors',q['counts'][ANCHOR],q['counts'][ANCHOR_BODY],q['counts'][SHANK],'701',q['geometry']['count_701'],
          'merged',q['geometry']['merged_same_course'])


if __name__=='__main__':
    main()
