
from build_v34 import D, OUT, LIVE, BASE, S, json
from pathlib import Path
import os,tempfile,zipfile
def deliver():
    audit=json.loads((D/"Verification.json").read_text("utf-8"))
    preview=json.loads((D/"Preview.json").read_text("utf-8"))
    image=D/preview["preview"]
    source_hash=audit["input_sha256"]
    model_sha=S.digest(OUT)
    assert model_sha==audit["sha256"]==preview["model_sha256"]
    assert S.digest(BASE)==S.digest(LIVE)==preview["input_sha256"]==source_hash
    assert S.digest(image)==preview["image_sha256"]
    target=LIVE.with_name(OUT.name)
    if target.exists():
        assert S.digest(target)==model_sha,target
    else:
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix=".Grozovoi_V34_",suffix=".tmp",delete=False) as f:
            temp=Path(f.name)
            f.write(OUT.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert S.digest(LIVE)==source_hash and S.digest(temp)==model_sha
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert S.digest(target)==model_sha
    install=D/"Installation.json"
    info={"target":str(target),"sha256":model_sha,"input":str(LIVE),"input_sha256":source_hash,"game_load_checked":False}
    install.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    names=("Build.json","Verification.json","Preview.json","README.md","build_v34.py","check_v34.py","render_v34.py","deliver_v34.py")
    files=[OUT,BASE,image,install,*[D/n for n in names]]
    manifest=D/"Manifest.json"
    manifest.write_text(json.dumps({"parts":audit["parts"],"model":OUT.name,"preview":image.name,
        "files_sha256":{p.name:S.digest(p) for p in files}},indent=2),encoding="utf-8")
    archive=D/"Grozovoi_V34_Delivery.zip"
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=8) as z:
        for p in [*files,manifest]:
            z.write(p,p.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and set(z.namelist())=={p.name for p in [*files,manifest]}
        assert all(z.read(p.name)==p.read_bytes() for p in [*files,manifest])
    print(target,model_sha,S.digest(archive),flush=True)

if __name__=="__main__":deliver()


