from hashlib import sha256
from tempfile import NamedTemporaryFile
import json
import zipfile

from refit import ATTACHMENT,D,INPUT,MODEL,Path,V3
from survey import BASE
from build import SKILL


def digest(data):
    return sha256(data).hexdigest()


def write_new(target,data):
    with NamedTemporaryFile(dir=target.parent,delete=False) as f:
        f.write(data)
    tmp=Path(f.name)
    try:
        tmp.rename(target)
    finally:
        tmp.unlink(missing_ok=True)
    assert digest(target.read_bytes())==digest(data)


def deliver():
    out=D.parents[1]/"OUTPUT"
    saves=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    live=saves/"Alaska_Hull_V3.na"
    installed=saves/MODEL.name
    model=out/MODEL.name
    preview=out/f"{MODEL.stem}_Preview.png"
    package=out/f"{MODEL.stem}_Delivery.zip"
    for p in (installed,model,preview,package):
        if p.exists():
            raise FileExistsError(p)
    build=json.loads((D/"Build.json").read_text("utf-8"))
    verify=json.loads((D/"Verification.json").read_text("utf-8"))
    structure=json.loads((D/"Structure.json").read_text("utf-8"))
    assert structure["passed"] and build["model_sha256"]==verify["sha256"]==structure["sha256"]
    assert digest(MODEL.read_bytes())==structure["sha256"]
    assert digest(live.read_bytes())==build["input_sha256"]==digest(INPUT.read_bytes())
    source=ATTACHMENT.read_bytes()
    assert digest(source)==build["image_sha256"]

    files={f"alaska_v3_launchers/{name}":(D/name).read_bytes() for name in
           ("input.na",MODEL.name,"Preview.png","Build.json","Verification.json","Structure.json","refit.py","check.py")}
    files["alaska_v3_launchers/Reference.png"]=source
    files["README.md"]=(D/"README.md").read_bytes()
    for name in ("prefab.py","sculpt.py","Build.json"):
        files[f"alaska_v3/{name}"]=(V3/name).read_bytes()
    files["alaska_v3/survey.py"]=(V3/"survey.py").read_text("utf-8").split("\ndef survey():",1)[0].encode("utf-8")
    for name in ("build.py","source.py","layout.py","study.py"):
        files[f"alaska_hull/{name}"]=(BASE/name).read_bytes()
    files["alaska_hull/native_geometry.py"]=(SKILL/"native_geometry.py").read_bytes()
    files["alaska_hull/preview.py"]=(D.parent/"gw96_hull/preview.py").read_bytes()
    receipt={"source":str(live),"installed":str(installed),"sha256":structure["sha256"],"parts":structure["parts"]}
    files["Installation.json"]=json.dumps(receipt,ensure_ascii=False,indent=2).encode("utf-8")
    manifest={k:digest(v) for k,v in files.items()}
    with zipfile.ZipFile(package,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in files.items():
            z.writestr(name,data)
        z.writestr("SHA256.json",json.dumps(manifest,indent=2))
    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None and all(digest(z.read(k))==v for k,v in manifest.items())
    write_new(model,MODEL.read_bytes())
    write_new(preview,(D/"Preview.png").read_bytes())
    assert digest(live.read_bytes())==build["input_sha256"]
    write_new(installed,MODEL.read_bytes())
    print(json.dumps({**receipt,"preview":str(preview),"package":str(package)},ensure_ascii=False))


if __name__=="__main__":
    deliver()
