import json
import os
from shutil import copy2
from tempfile import NamedTemporaryFile

from stage import CANDIDATE, GAME, HERE, INPUT, NAME, NAME13, OUT, read_full, sha

PREVIEWS=("V14_锚洞与艏尖.png","V14_锚窝横竖分板.png","V14_黄标共边.png")


def install(target,digest):
    if target.exists():
        if sha(target)!=digest:
            raise FileExistsError(target)
        return
    pending=None
    try:
        with NamedTemporaryFile(dir=target.parent,suffix=".pending",delete=False) as tmp:
            pending=target.parent.joinpath(tmp.name)
            tmp.write(CANDIDATE.read_bytes())
            tmp.flush()
            os.fsync(tmp.fileno())
        assert sha(pending)==digest
        os.rename(pending,target)
        pending=None
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def deliver():
    result=json.loads((HERE/"verification.json").read_bytes())
    digest=sha(CANDIDATE)
    assert result["candidate_sha256"]==digest
    current=GAME/NAME13
    assert result["input_sha"]==sha(INPUT)==sha(current),current
    assert all((HERE/p).is_file() and (HERE/p).stat().st_mtime>CANDIDATE.stat().st_mtime for p in PREVIEWS)
    OUT.mkdir(parents=True,exist_ok=True)
    archive=OUT/NAME
    target=GAME/NAME
    install(archive,digest)
    for item in (*PREVIEWS,"verification.json"):
        copy2(HERE/item,OUT/item)
    install(target,digest)
    assert sha(archive)==sha(target)==digest
    _,parts,g,_=read_full(target)
    assert len(parts)==2600 and len(g["艏尖导缆器"])==32
    val=dict(game=str(target),archive=str(archive),sha256=digest,parts=len(parts),
             source_sha=sha(INPUT),fixture_parts=len(g["艏尖导缆器"]))
    (OUT/"Installation.json").write_text(json.dumps(val,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(val,ensure_ascii=False,indent=2))

if __name__=="__main__":
    deliver()

