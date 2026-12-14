"""Install the completed revision as a new named ship and create a recovery ZIP."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from assemble import BRANCHES, HERE, INPUT_HASH
from audit_na import load_model


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def install_and_package():
    model = HERE/"Schlieffen_V25.na"
    app = Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    previous = app/"Schlieffen_V24.na"
    destination = app/model.name
    baseline_hash = digest(previous)
    if baseline_hash != INPUT_HASH:
        raise ValueError(("V24 changed during editing", baseline_hash))
    verification = model.with_suffix(".verification.json")
    readback = load_model(model)
    model_hash = readback.report["sha256"]
    report = json.loads(verification.read_text("utf-8"))
    previews = json.loads((HERE/"comparison.json").read_text("utf-8"))
    assert readback.report["passed"] and len(readback.parts) <= 5000
    assert report["result"]["sha256"] == previews["candidate_sha256"] == model_hash
    if destination.exists():
        if digest(destination) != model_hash:
            raise FileExistsError(destination)
    else:
        with tempfile.NamedTemporaryFile(dir=app, prefix="Schlieffen_V25_", suffix=".tmp",
                                         delete=False) as stream:
            scratch = Path(stream.name)
        try:
            shutil.copyfile(model, scratch)
            assert digest(scratch) == model_hash
            os.rename(scratch,destination)
        finally:
            scratch.unlink(missing_ok=True)
    assert digest(destination) == model_hash and digest(previous) == INPUT_HASH
    installation = {"installed":str(destination), "sha256":model_hash, "parts":len(readback.parts),
                    "previous":str(previous), "previous_sha256":INPUT_HASH, "game_test":False}
    install_report = HERE/"installation.json"
    install_report.write_text(json.dumps(installation,ensure_ascii=False,indent=2), "utf-8")
    entries = [model, HERE/"input.na", HERE/"input_inventory.json", HERE/"source_inventory.json",
               verification, install_report, HERE/"comparison.png", HERE/"comparison.json",
               HERE/"assemble.py", HERE/"source.py", HERE/"preview.py", HERE/"deliver.py",
               HERE/"README.md"]
    for name in BRANCHES:
        branch = HERE/name
        entries.extend(p for p in sorted(branch.iterdir())
                       if p.suffix.lower() in {".py",".json",".md"} and p.is_file())
    archive = HERE/"Schlieffen_V25_Recovery.zip"
    names = {p.relative_to(HERE).as_posix():p for p in entries}
    manifest = {n:digest(p) for n,p in names.items()}
    with ZipFile(archive,"w",ZIP_DEFLATED,compresslevel=6) as z:
        for name,p in names.items():
            z.write(p,name)
        z.writestr("manifest.json",json.dumps(manifest, indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None and set(z.namelist()) == {*names, "manifest.json"}
        assert all(sha256(z.read(n)).hexdigest()==h for n,h in manifest.items())
    print(installation)
    print(archive, digest(archive))


if __name__ == "__main__":
    install_and_package()

