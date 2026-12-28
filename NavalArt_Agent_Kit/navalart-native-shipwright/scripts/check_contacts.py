"""Measure declared 701 vertex pairs from the serialized candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from native_geometry import mesh

def check(save, manifest):
    raw = Path(save).read_bytes()
    root = ET.fromstring(raw)
    nodes = root.findall("ship/part")
    parts = {n.get("instanceId"): n for n in nodes}
    if len(parts) != len(nodes):
        raise ValueError("duplicate instanceId")
    spec = json.loads(Path(manifest).read_text(encoding="utf-8-sig"))
    pairs = spec["pairs"]
    if not pairs:
        raise ValueError("empty contact manifest")
    results = []
    for pair in pairs:
        endpoints = []
        for endpoint in (pair["a"], pair["b"]):
            part = parts[str(endpoint["instance"])]
            index = endpoint["vertex"]
            if part.get("id") != "701" or type(index) is not int or not 0 <= index < 8:
                raise ValueError("requires 701 and vertex index 0..7")
            vertices, _ = mesh(part)
            endpoints.append(vertices[index])
        distance = float(np.linalg.norm(endpoints[0] - endpoints[1]))
        if not np.isfinite(distance):
            raise ValueError("nonfinite distance")
        results.append(dict(a=pair["a"], b=pair["b"], distance_m=distance,
                            passed=distance <= 0.001))
    return dict(passed=all(r["passed"] for r in results),
                sha256=hashlib.sha256(raw).hexdigest(),
                manifest_sha256=hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),
                tolerance_m=0.001, checked=len(results), contacts=results,
                coverage="declared pairs only; direct ship parts",
                game_runtime_test=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("save", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = check(args.save, args.manifest)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
