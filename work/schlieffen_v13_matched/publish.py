import json
import os
from shutil import copy2
from tempfile import NamedTemporaryFile

from base import CANDIDATE, GAME, HERE, INPUT, NAME, OUT, read_full, sha

PREVIEWS=("V13_锚洞位置对照.png","V13_艏段共斜截面.png","V13_艏艉与锚窝.png","V13_701导缆器.png")


def install(dest,digest):
    if dest.exists():
        if sha(dest)!=digest:
            raise FileExistsError(dest)
        return
    pending=None
    try:
        with NamedTemporaryFile(dir=dest.parent,suffix=".pending",delete=False) as f:
            pending=dest.parent.joinpath(f.name)
            f.write(CANDIDATE.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        assert sha(pending)==digest
        # The Windows rename operation fails if a save with this name appeared.
        os.rename(pending,dest)
        pending=None
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def publish():
    results=json.loads((HERE/"verification.json").read_bytes())
    digest=sha(CANDIDATE)
    assert results["candidate_sha256"]==digest and results["marked_v12_sha256"]==sha(INPUT)
    assert all((HERE/p).is_file() and (HERE/p).stat().st_mtime>CANDIDATE.stat().st_mtime for p in PREVIEWS)
    OUT.mkdir(parents=True,exist_ok=True)
    delivered=OUT/NAME
    target=GAME/NAME
    install(delivered,digest)
    for path in (*PREVIEWS,"verification.json"):
        copy2(HERE/path,OUT/path)
    install(target,digest)
    assert sha(delivered)==sha(target)==digest
    r,p,g,m=read_full(target)
    assert len(p)==2500 and len(g["导缆器"])==36
    info=dict(path=str(target), archive=str(delivered), parts=len(p), fairlead_cells=len(g["导缆器"]), sha256=digest)
    (OUT/"Installation.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(info,ensure_ascii=False,indent=2))

if __name__=="__main__":
    publish()

