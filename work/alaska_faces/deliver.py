from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import zipfile

from build_stage import D, INPUT, MODEL, V3
from survey import BASE
from build import SKILL


def digest(raw):
    return sha256(raw).hexdigest()


def write_fresh(path,data):
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
    tmp=Path(f.name)
    try:
        tmp.rename(path)
    finally:
        tmp.unlink(missing_ok=True)
    assert digest(path.read_bytes())==digest(data)


def deliver():
    outputs=D.parents[1]/"OUTPUT"
    saves=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    src=saves/"Alaska_Hull_V3.1.na"
    target=saves/MODEL.name
    output=outputs/MODEL.name
    image=outputs/f"{MODEL.stem}_Preview.png"
    bundle=outputs/f"{MODEL.stem}_Delivery.zip"
    for p in (target,output,image,bundle):
        if p.exists():
            raise FileExistsError(p)
    b=json.loads((D/"Build.json").read_text("utf-8"))
    v=json.loads((D/"Verification.json").read_text("utf-8"))
    st=json.loads((D/"Structure.json").read_text("utf-8"))
    assert st["passed"] and digest(MODEL.read_bytes())==b["model_sha256"]==v["sha256"]==st["sha256"]
    assert digest(src.read_bytes())==b["input_sha256"]==digest(INPUT.read_bytes())
    files={f"alaska_faces/{n}":(D/n).read_bytes() for n in
           (MODEL.name,"input.na","radar_samples.na","launcher_source.napart","Build.json",
            "Verification.json","Structure.json","Preview.png","build_stage.py","detail.py","fit_radar.py",
            "check_stage.py","prefabs.py","stock_summary.json")}
    files["README.md"]=(D/"README.md").read_bytes()
    files["alaska_v3/survey.py"]=(V3/"survey.py").read_text("utf-8").split("\ndef survey():",1)[0].encode("utf-8")
    for n in ("sculpt.py","prefab.py"):
        files[f"alaska_v3/{n}"]=(V3/n).read_bytes()
    for n in ("build.py","layout.py","source.py","study.py","verify.py"):
        files[f"alaska_hull/{n}"]=(BASE/n).read_bytes()
    files["alaska_hull/native_geometry.py"]=(SKILL/"native_geometry.py").read_bytes()
    files["alaska_hull/preview.py"]=(D.parent/"gw96_hull/preview.py").read_bytes()
    receipt=dict(source=str(src),source_sha256=b["input_sha256"],installed=str(target),
                 sha256=b["model_sha256"],part_count=b["parts"])
    files["Installation.json"]=json.dumps(receipt,ensure_ascii=False,indent=2).encode("utf-8")
    manifest={k:digest(data) for k,data in files.items()}
    with zipfile.ZipFile(bundle,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,raw in files.items():
            z.writestr(name,raw)
        z.writestr("SHA256.json",json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(digest(z.read(name))==s for name,s in manifest.items())
    write_fresh(output,MODEL.read_bytes())
    write_fresh(image,(D/"Preview.png").read_bytes())
    assert digest(src.read_bytes())==b["input_sha256"]
    write_fresh(target,MODEL.read_bytes())
    print(json.dumps({**receipt,"preview":str(image),"bundle":str(bundle)},ensure_ascii=False))


if __name__=="__main__":
    deliver()
