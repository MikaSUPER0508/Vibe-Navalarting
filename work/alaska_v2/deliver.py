from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import zipfile

from refit import D, INPUT, MODEL, V1
from build import SKILL


def digest(data):
    return sha256(data).hexdigest()


def replace_checked(target, data, expected):
    with NamedTemporaryFile(dir=target.parent,delete=False) as f:
        f.write(data)
    tmp=Path(f.name)
    try:
        if digest(target.read_bytes())!=expected:
            raise RuntimeError(f"Changed during delivery: {target}")
        tmp.replace(target)
    finally:
        tmp.unlink(missing_ok=True)
    assert digest(target.read_bytes())==digest(data)


def deliver():
    out=D.parents[1]/"OUTPUT"
    ship_saves=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    live_source=ship_saves/"Alaska_Hull_68.81x.na"
    live_target=ship_saves/MODEL.name
    model=out/MODEL.name
    preview=out/f"{MODEL.stem}_Preview.png"
    archive=out/f"{MODEL.stem}_Delivery.zip"
    backup=D/"pre_palette"
    existing={p:digest((backup/p.name).read_bytes()) for p in (model,preview,archive,live_target)}
    for p,expected in existing.items():
        if digest(p.read_bytes())!=expected:
            raise RuntimeError(f"Changed during delivery: {p}")
    data=MODEL.read_bytes()
    current=json.loads((D/"Build.json").read_text(encoding="utf-8"))
    verification=json.loads((D/"Verification.json").read_text(encoding="utf-8"))
    structure=json.loads((D/"Structure.json").read_text(encoding="utf-8"))
    assert structure["passed"] and digest(data)==verification["sha256"]==structure["sha256"]
    assert digest(INPUT.read_bytes())==current["source_input_sha256"]==digest(live_source.read_bytes())
    v2=["refit.py","fair_fit.py","survey.py","check.py","input.na",MODEL.name,
        "Build.json","Verification.json","Structure.json","grids.npz","Preview.png"]
    v1=["Alaska_Hull_68.81x.na","Build.json","build.py","source.py","layout.py","study.py","verify.py"]
    files={f"alaska_v2/{name}":D/name for name in v2}
    files.update({f"alaska_hull/{name}":V1/name for name in v1})
    files.update({"alaska_hull/native_geometry.py":SKILL/"native_geometry.py",
                  "alaska_hull/preview.py":D.parent/"gw96_hull/preview.py","README.md":D/"README.md",
                  f"alaska_v2/pre_palette/{MODEL.name}":backup/MODEL.name})
    contents={name:path.read_bytes() for name,path in files.items()}
    receipt=dict(source=str(live_source),source_sha256=current["source_input_sha256"],
                 installed_copy=str(live_target),model_sha256=digest(data),
                 previous_v2_sha256=existing[live_target],parts=structure["parts"])
    contents["Delivery.json"]=json.dumps(receipt,ensure_ascii=False,indent=2).encode("utf-8")
    manifest={name:digest(raw) for name,raw in contents.items()}
    packed=BytesIO()
    with zipfile.ZipFile(packed,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,raw in contents.items():
            z.writestr(name,raw)
        z.writestr("SHA256.json",json.dumps(manifest,indent=2))
    with zipfile.ZipFile(packed) as z:
        assert z.testzip() is None
        assert all(digest(z.read(name))==value for name,value in manifest.items())
    assert digest(live_source.read_bytes())==current["source_input_sha256"]
    replace_checked(live_target,data,existing[live_target])
    replace_checked(model,data,existing[model])
    replace_checked(preview,contents["alaska_v2/Preview.png"],existing[preview])
    replace_checked(archive,packed.getvalue(),existing[archive])
    print(json.dumps({**receipt,"workspace_copy":str(model),"preview":str(preview),"archive":str(archive)},
                     ensure_ascii=False,indent=2))


if __name__=="__main__":
    deliver()
