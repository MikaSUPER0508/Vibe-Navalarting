"""Build a portable runtime from committed files only."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
PREFIXES=("navalart/", "NavalArt_Agent_Kit/navalart-native-shipwright/",
          "docs/", "samples/", "examples/", "tests/")
FILES={"pyproject.toml","LICENSE","README.md","AGENTS.md",
       "Navalart_Building_Handbook.md","Navalart_Livery_Study.md",
       "Navalart_Stock_Construction_Parts.csv","Navalart_Project_Notes.md",
       "tools/sync_kit_docs.py","tools/build_skill_release.py","tools/export_parts_geometry.py"}
def build(out, ref="HEAD", dataset_zip=None, geometry_dir=None):
    commit=subprocess.check_output(["git","rev-parse",ref],cwd=ROOT,text=True).strip()
    names=subprocess.check_output(["git","ls-tree","-r","--name-only",commit],cwd=ROOT,text=True,encoding="utf8").splitlines()
    selected=[n for n in names if n in FILES or n.startswith(PREFIXES)]
    payload={}
    for n in selected:
        payload[n]=subprocess.check_output(["git","show",commit+":"+n],cwd=ROOT)
    if dataset_zip:
        with zipfile.ZipFile(dataset_zip) as dataset:
            for info in dataset.infolist():
                path=Path(info.filename)
                if path.is_absolute() or ".." in path.parts or not info.filename.startswith("NavalArt_Vanilla_Parts/"):
                    raise ValueError("unexpected dataset path")
                if not info.is_dir():
                    payload["datasets/"+info.filename]=dataset.read(info)
    if geometry_dir:
        for path in Path(geometry_dir).rglob("*"):
            if path.is_file():
                payload["datasets/NavalArt_Vanilla_Parts/geometry/"+path.relative_to(geometry_dir).as_posix()]=path.read_bytes()
    payload["START_HERE.md"]=payload["docs/独立技能包启动.md"]
    payload["RELEASE_INFO.json"]=json.dumps(dict(source_commit=commit,
        built_utc=datetime.now(timezone.utc).isoformat(),
        dataset_rows=len(payload["Navalart_Stock_Construction_Parts.csv"].decode("utf-8-sig").splitlines())-1),
        ensure_ascii=False,indent=2).encode()
    manifest={n:hashlib.sha256(b).hexdigest() for n,b in sorted(payload.items())}
    payload["MANIFEST.sha256.json"]=json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(payload.items()):
            z.writestr("navalart-local/"+n,b)
    return dict(file=str(out),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),commit=commit,files=len(payload))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--ref",default="HEAD")
    p.add_argument("--dataset-zip",type=Path)
    p.add_argument("--geometry-dir",type=Path)
    a=p.parse_args()
    print(json.dumps(build(a.out,a.ref,a.dataset_zip,a.geometry_dir),ensure_ascii=False))
