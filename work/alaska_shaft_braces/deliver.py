from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import zipfile

from revise import D, INPUT, MODEL, V3
from build import SKILL
from survey import BASE


def digest(data):
    return sha256(data).hexdigest()


def write_fresh(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data)
    temporary = Path(stream.name)
    try:
        temporary.rename(path)
    finally:
        temporary.unlink(missing_ok=True)
    assert digest(path.read_bytes()) == digest(data)


def deliver():
    output = D.parents[1] / "OUTPUT"
    saves = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    source = saves / "Alaska_Hull_V3.2.na"
    target = saves / MODEL.name
    previews = {"Preview.png": output / f"{MODEL.stem}_Preview.png",
                "Paint_Preview.png": output / f"{MODEL.stem}_Deck_Markings.png"}
    bundle = output / f"{MODEL.stem}_Delivery.zip"
    for path in (target, output / MODEL.name, bundle, *previews.values()):
        if path.exists():
            raise FileExistsError(path)

    build = json.loads((D / "Build.json").read_text("utf-8"))
    verification = json.loads((D / "Verification.json").read_text("utf-8"))
    structure = json.loads((D / "Structure.json").read_text("utf-8"))
    model = MODEL.read_bytes()
    assert structure["passed"]
    assert digest(model) == build["model_sha256"] == verification["sha256"] == structure["sha256"]
    assert digest(source.read_bytes()) == digest(INPUT.read_bytes()) == build["input_sha256"]

    files = {f"{D.name}/{name}": (D / name).read_bytes() for name in (
        MODEL.name, "input.na", "Build.json", "Verification.json", "Structure.json", *previews,
        "revise.py", "check.py", "deck_detail.py", "paint_study.py",
    )}
    files[f"{D.name}/probe.py"] = (D / "probe.py").read_bytes().split(b"\nif __name__", 1)[0]
    files["README.md"] = (D / "README.md").read_bytes()
    files["alaska_v3/survey.py"] = (V3 / "survey.py").read_bytes().split(b"\ndef survey():", 1)[0]
    for name in ("sculpt.py", "prefab.py"):
        files[f"alaska_v3/{name}"] = (V3 / name).read_bytes()
    for name in ("build.py", "layout.py", "source.py", "study.py", "verify.py"):
        files[f"alaska_hull/{name}"] = (BASE / name).read_bytes()
    files["alaska_hull/native_geometry.py"] = (SKILL / "native_geometry.py").read_bytes()
    files["gw96_hull/preview.py"] = (D.parent / "gw96_hull/preview.py").read_bytes()
    files["alaska_faces/prefabs.py"] = (D.parent / "alaska_faces/prefabs.py").read_bytes()

    receipt = dict(source=str(source), source_sha256=build["input_sha256"], installed=str(target),
                   sha256=digest(model), part_count=build["parts"], game_load=verification["game_load"])
    files["Installation.json"] = json.dumps(receipt, ensure_ascii=False, indent=2).encode("utf-8")
    manifest = {name: digest(data) for name, data in files.items()}
    with zipfile.ZipFile(bundle, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        archive.writestr("SHA256.json", json.dumps(manifest, indent=2))
    with zipfile.ZipFile(bundle) as archive:
        assert archive.testzip() is None
        assert all(digest(archive.read(name)) == expected for name, expected in manifest.items())

    write_fresh(output / MODEL.name, model)
    for name, path in previews.items():
        write_fresh(path, files[f"{D.name}/{name}"])
    assert digest(source.read_bytes()) == build["input_sha256"]
    write_fresh(target, model)
    (D / "Installation.json").write_bytes(files["Installation.json"])
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    deliver()
