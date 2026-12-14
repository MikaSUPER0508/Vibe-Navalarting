from hashlib import sha256
import json
from pathlib import Path
import shutil
import zipfile

from build import D, MODEL, SKILL


def deliver():
    out = D.parents[1] / "OUTPUT"
    model = out / MODEL.name
    preview = out / f"{MODEL.stem}_Preview.png"
    bundle = out / f"{MODEL.stem}_Delivery.zip"
    for target in (model, preview, bundle):
        if target.exists():
            raise FileExistsError(target)
    verification = json.loads((D / "Verification.json").read_text(encoding="utf-8"))
    structure = json.loads((D / "Structure.json").read_text(encoding="utf-8"))
    model_digest = sha256(MODEL.read_bytes()).hexdigest()
    assert structure["passed"] and model_digest == verification["model_sha256"] == structure["sha256"]
    files = [D / name for name in ("README.md", "Build.json", "Verification.json", "Structure.json",
                                   "Preview.png", "source.py", "layout.py", "study.py", "build.py",
                                   "verify.py", "construction.npz")]
    files += [MODEL, SKILL / "native_geometry.py", D.parent / "gw96_hull/preview.py"]
    contents = {p.name: p.read_bytes() for p in files}
    manifest = {name: sha256(data).hexdigest() for name, data in contents.items()}
    with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in contents.items():
            z.writestr(name, data)
        z.writestr("SHA256.json", json.dumps(manifest, indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(sha256(z.read(name)).hexdigest() == digest for name, digest in manifest.items())
    shutil.copyfile(MODEL, model)
    shutil.copyfile(D / "Preview.png", preview)
    assert sha256(model.read_bytes()).hexdigest() == model_digest
    assert sha256(preview.read_bytes()).hexdigest() == manifest["Preview.png"]
    print(json.dumps(dict(model=str(model), preview=str(preview), delivery=str(bundle), sha256=model_digest,
                          parts=structure["parts"], bundle_members=len(manifest)+1), ensure_ascii=False))


if __name__ == "__main__":
    deliver()
