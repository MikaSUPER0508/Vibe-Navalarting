"""Read-only NAHD inventory and strict no-edit NA round-trip check."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from audit_na import signature, compare_na


def decode(node):
    if node.get("t") == "a":
        return [decode(x) for x in node]
    if len(node) or node.get("t") == "o":
        return {x.tag: decode(x) for x in node}
    return node.text


def inventory(path):
    data = path.read_bytes()
    if data.decode("utf-8-sig").lstrip().startswith("{"):
        doc = json.loads(data)
        kind = "JSON"
    else:
        root = ET.fromstring(data)
        if root.tag != "naprj":
            raise ValueError("Expected naprj XML")
        doc = decode(root)
        kind = "XML"
    if "format_version" not in doc or "hull_section_group" not in doc:
        raise ValueError("Unsupported project layout")
    fields = ("hull_section_group", "armor_section_group", "spline_planes",
              "bridge", "ladder", "part0", "vertex_hull", "native_part",
              "na_documents", "model", "ref_image")
    groups = []
    for group in doc["hull_section_group"] or []:
        geo = group.get("geometry") or group
        info = {key: len(geo.get(key) or []) for key in
                ("sections", "links", "explicit_spans", "arc_bands")}
        info.update(name=group.get("name"), mode=group.get("mode", "legacy"),
                    regions=len((group.get("generated_parts") or {}).get("regions") or []))
        groups.append(info)
    return dict(file=path.name, sha256=hashlib.sha256(data).hexdigest(),
                encoding=kind, format_version=doc["format_version"],
                records={k: len(doc[k] or []) for k in fields if k in doc},
                groups=groups)


def roundtrip(base, candidate):
    report = compare_na(base, candidate, max_added=0, preserve_groups=True)
    same = signature(ET.parse(base).getroot()) == signature(ET.parse(candidate).getroot())
    return dict(ok=same and not report["errors"], same_xml_tree=same, audit=report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("inspect").add_argument("project", type=Path)
    check = sub.add_parser("roundtrip")
    check.add_argument("base", type=Path)
    check.add_argument("candidate", type=Path)
    args = parser.parse_args()
    result = (inventory(args.project) if args.action == "inspect"
              else roundtrip(args.base, args.candidate))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.get("ok", True) else 1)
