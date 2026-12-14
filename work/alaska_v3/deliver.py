from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import zipfile

from sculpt import D, INPUT, MODEL
from survey import BASE
from build import SKILL


def sha(data):
    return sha256(data).hexdigest()


def write_new(name,data):
    with NamedTemporaryFile(dir=name.parent,delete=False) as f:
        f.write(data)
    temporary=Path(f.name)
    try:
        temporary.rename(name)
    finally:
        temporary.unlink(missing_ok=True)
    assert sha(name.read_bytes())==sha(data)


def deliver():
    out=D.parents[1]/"OUTPUT"
    saves=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    live_source=saves/"Alaska_Hull_V2.na"
    live_target=saves/MODEL.name
    model=out/MODEL.name
    render=out/f"{MODEL.stem}_Preview.png"
    archive=out/f"{MODEL.stem}_Delivery.zip"
    for p in (model,render,archive,live_target):
        if p.exists():
            raise FileExistsError(p)
    b=json.loads((D/"Build.json").read_text("utf-8"))
    v=json.loads((D/"Verification.json").read_text("utf-8"))
    s=json.loads((D/"Structure.json").read_text("utf-8"))
    assert s["passed"] and b["checksum"]==v["model_sha256"]==s["sha256"]==sha(MODEL.read_bytes())
    assert b["input_sha256"]==sha(INPUT.read_bytes())==sha(live_source.read_bytes())
    items={f"alaska_v3/{name}":(D/name).read_bytes() for name in
           ("input.na",MODEL.name,"Preview.png","Build.json","Verification.json","Structure.json",
            "sculpt.py","check.py","prefab.py","weapon_templates.xml","weapon_mesh.json")}
    items["alaska_v3/survey.py"]=(D/"survey.py").read_text("utf-8").split("\ndef survey():",1)[0].encode("utf-8")
    for name in ("build.py","verify.py","source.py","layout.py","study.py"):
        items[f"alaska_hull/{name}"]=(BASE/name).read_bytes()
    items["alaska_hull/native_geometry.py"]=(SKILL/"native_geometry.py").read_bytes()
    items["alaska_hull/preview.py"]=(D.parent/"gw96_hull/preview.py").read_bytes()
    items["README.md"]=(D/"README.md").read_bytes()
    receipt=dict(source=str(live_source),source_sha256=b["input_sha256"],installed=str(live_target),
                 model_sha256=b["checksum"],parts=s["parts"])
    items["Installation.json"]=json.dumps(receipt,ensure_ascii=False,indent=2).encode("utf-8")
    manifest={name:sha(data) for name,data in items.items()}
    with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in items.items():
            z.writestr(name,data)
        z.writestr("SHA256.json",json.dumps(manifest,indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and all(sha(z.read(k))==v for k,v in manifest.items())
    write_new(model,MODEL.read_bytes())
    write_new(render,(D/"Preview.png").read_bytes())
    assert sha(live_source.read_bytes())==b["input_sha256"]
    write_new(live_target,MODEL.read_bytes())
    print(json.dumps({**receipt,"workspace_model":str(model),"preview":str(render),"archive":str(archive)},
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    deliver()
