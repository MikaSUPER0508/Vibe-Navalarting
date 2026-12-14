import hashlib
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from repair_stages import FINAL, HERE, PHASE1, PHASE2, PHASE3, SAVES, SOURCE, hash_bytes, read_path, verts

scripts = Path.home() / ".codex/skills/navalart-native-shipwright/scripts"
sys.path.insert(0, str(scripts))
from audit_na import load_bytes


def report(path, detail):
    path.write_text(json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8")


def install():
    raw = FINAL.read_bytes()
    candidate = load_bytes(raw, str(FINAL))
    assert candidate.report["passed"], candidate.report
    initial = SAVES / "Schlieffen_V36.na"
    destination = SAVES / FINAL.name
    start = hash_bytes(SOURCE.read_bytes())
    digest = hash_bytes(raw)
    assert hash_bytes(initial.read_bytes()) == start, "The user saved changes during work"
    if destination.exists():
        assert hash_bytes(destination.read_bytes()) == digest, "V37 is already used by another save"
    else:
        with tempfile.NamedTemporaryFile(dir=SAVES, prefix=".Schlieffen_V37.", suffix=".pending",
                                         delete=False) as tmp:
            pending = Path(tmp.name)
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            assert hash_bytes(initial.read_bytes()) == start
            assert hash_bytes(pending.read_bytes()) == digest
            # In Windows rename fails if the destination already exists.
            os.rename(pending, destination)
        finally:
            pending.unlink(missing_ok=True)
    assert destination.read_bytes() == raw and hash_bytes(initial.read_bytes()) == start
    _, parts = read_path(destination)
    rings = []
    for first, z in [(270317,78.68025), (270425,57.68025),
                     (270389,-45.32025), (270353,-86.31975)]:
        points = np.concatenate([verts(parts[i]) for i in range(first, first+36)])
        radius = np.linalg.norm(points[:,[0,2]] - [0,z], axis=1)
        rings.append({"first_id": first, "radial_thickness_m": float(radius.max()-radius.min())})
    assert all(abs(r["radial_thickness_m"]-2.2) < .001 for r in rings)
    data = {"installed": str(destination), "sha256": digest, "parts": len(parts),
            "byte_verified": True, "source": str(initial), "source_sha256": start,
            "barbette_check": rings, "game_load_verified": False}
    render = json.loads((HERE/"V37_render.json").read_text("utf-8"))
    assert render["sha256"] == digest and len(render["views"]) == 5
    report(HERE/"installation.json", data)
    return data, render


def package(installation, render):
    docs = [(FINAL,"Schlieffen_V37.na"), (SOURCE,"input/Schlieffen_V36.na")]
    docs += [(p,"stages/"+p.name) for p in [PHASE1,PHASE2,PHASE3]]
    docs += [(HERE/(p.stem+"_check.json"),"checks/"+p.stem+"_check.json")
             for p in [PHASE1,PHASE2,PHASE3,FINAL]]
    docs += [(HERE/p,"checks/"+p) for p in
             ["installation.json","V37_render.json","Platform_Survey.json","Input_Floor_Seats.json"]]
    docs += [(HERE/p,"scripts/"+p) for p in
             ["repair_stages.py","deliver.py","survey.py","interfaces.py",
              "render_final.py","final_views.json","Platform_Survey_WKT.json"]]
    docs += [(SAVES/f"Schlieffen_V{i}.na",f"reference/Schlieffen_V{i}.na") for i in (24,26,27)]
    docs += [(Path(v["file"]),"preview/"+Path(v["file"]).name) for v in render["views"]]
    docs += [(HERE/"V37_preview_sheet.jpg","preview/V37_preview_sheet.jpg")]
    hashes = {label: hash_bytes(path.read_bytes()) for path,label in docs}
    manifest = {"version": "Schlieffen V37", **installation, "members_sha256": hashes,
                "offline_render_omitted": len(render["omitted_parts"]),
                "stages": [p.stem for p in [PHASE1,PHASE2,PHASE3,FINAL]]}
    bundle = HERE/"Schlieffen_V37_Recovery.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path,label in docs:
            z.write(path, label)
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(label)).hexdigest() == h for label,h in hashes.items())
    print(json.dumps({**installation, "recovery": str(bundle), "members": len(hashes)+1},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    package(*install())
