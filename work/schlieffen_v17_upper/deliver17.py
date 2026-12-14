import json
import os
from shutil import copy2
from tempfile import NamedTemporaryFile

from model17 import FILE,LIVE,GAME,HERE,OUT,NAME,INPUT,read_full,sha

ARTIFACTS=("V17_全舰与上层建筑.png","V17_艏部装配与红标.png","V17_导缆器贴合勾边.png","Acceptance.json")


def install(target,digest):
    if target.exists():
        if sha(target)!=digest:
            raise FileExistsError(target)
        return
    pending=None
    try:
        with NamedTemporaryFile(dir=target.parent,suffix=".pending",delete=False) as tmp:
            pending=target.parent.joinpath(tmp.name)
            tmp.write(FILE.read_bytes())
            tmp.flush()
            os.fsync(tmp.fileno())
        assert sha(pending)==digest
        os.rename(pending,target)
        pending=None
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def main():
    results=json.loads((HERE/"Acceptance.json").read_bytes())
    digest=sha(FILE)
    assert results["candidate"]==digest and results["source"]==sha(INPUT)==sha(LIVE)
    assert all((HERE/item).is_file() and (HERE/item).stat().st_mtime>FILE.stat().st_mtime for item in ARTIFACTS)
    OUT.mkdir(parents=True,exist_ok=True)
    archive=OUT/NAME
    target=GAME/NAME
    install(archive,digest)
    install(target,digest)
    for item in ARTIFACTS:
        copy2(HERE/item,OUT/item)
    assert sha(archive)==sha(target)==digest
    _,p,g,_=read_full(target)
    assert len(p)==3200
    record=dict(game=str(target),archive=str(archive),sha256=digest,count=len(p),
                armed=len(g["舰炮与原版武备"]),rails=len(g["平台与舷侧栏杆"]))
    (OUT/"Installation.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(record,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()

