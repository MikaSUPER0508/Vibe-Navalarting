"""Read-only structural checks for native NavalArt saves; Python stdlib only."""
from __future__ import annotations

import argparse
import collections
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


class AuditError(ValueError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signature(node: ET.Element):
    """Ignore indentation, preserve attributes, child order and meaningful text."""
    return (node.tag, tuple(sorted(node.attrib.items())), (node.text or "").strip(),
            tuple(signature(child) for child in node), (node.tail or "").strip())


def member_ids(value: str) -> list[int]:
    try:
        return [int(x.strip()) for x in value.split(",") if x.strip()]
    except ValueError as exc:
        raise AuditError(f"Non-integer group member: {value!r}") from exc


NUMERIC_TAGS = {"position", "rotation", "scale", "data", "vertexData", "armor", "customPart"}


def numeric_fields(part: ET.Element):
    for node in part.iter():
        for key, value in node.attrib.items():
            if node.tag not in NUMERIC_TAGS and not (node.tag == "color" and key == "gloss"):
                continue
            try:
                number = Decimal(value)
            except InvalidOperation:
                continue  # sym=None, Boolean flags and other non-numeric metadata.
            yield node.tag, key, value, number


def geometry_values(part: ET.Element):
    occurrences = collections.Counter()
    for node in part.iter():
        if node.tag not in {"position", "rotation", "scale", "data", "vertexData"}:
            continue
        if node.tag == "data" and part.get("id") != "0":
            continue  # Unknown mod data is not known to be a geometric float schema.
        if node.tag == "vertexData" and part.get("id") != "701":
            continue
        index = occurrences[node.tag]
        occurrences[node.tag] += 1
        for key, value in node.attrib.items():
            try:
                number = Decimal(value)
            except InvalidOperation:
                continue
            yield (node.tag, index, key), value, number


@dataclass
class Model:
    file: str
    data: bytes
    tree: ET.Element
    ship: ET.Element
    parts: dict[int, ET.Element]
    groups: list[ET.Element]
    report: dict


def load_bytes(data: bytes, label: str = "<bytes>") -> Model:
    errors, warnings = [], []
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise AuditError(f"Invalid XML: {exc}") from exc
    ship = root.find("ship") if root.tag == "root" else None
    if ship is None:
        raise AuditError("Expected native XML root/ship.")
    elements = ship.findall("part")
    parts, duplicate_ids = {}, []
    for part in elements:
        try:
            pid = int(part.attrib["instanceId"])
        except (KeyError, ValueError) as exc:
            raise AuditError("Every ship/part requires an integer instanceId.") from exc
        if pid in parts:
            duplicate_ids.append(pid)
        parts[pid] = part
        if not part.get("id"):
            errors.append(f"part {pid}: missing native part type id")
        for tag, key, value, number in numeric_fields(part):
            if not number.is_finite():
                errors.append(f"part {pid}: non-finite {tag}.{key}={value}")
    if duplicate_ids:
        errors.append(f"Duplicate instanceIds: {sorted(set(duplicate_ids))}")
    groups = ship.findall("./partGroups/group")
    memberships = collections.Counter()
    group_rows = []
    for index, group in enumerate(groups):
        ids = member_ids(group.get("ids", ""))
        orphaned = sorted(set(ids) - parts.keys())
        if orphaned:
            errors.append(f"group {index}: absent member IDs {orphaned}")
        primary = group.get("primary")
        if primary is not None:
            try:
                primary_id = int(primary)
            except ValueError as exc:
                raise AuditError(f"group {index}: invalid primary {primary!r}") from exc
            if primary_id not in parts:
                errors.append(f"group {index}: absent primary ID {primary_id}")
            elif primary_id not in ids:
                warnings.append(f"group {index}: primary is outside its member list")
        memberships.update(set(ids))
        group_rows.append({"index": index, "name": group.get("name"), "hotkey": group.get("hotkey"),
                           "primary": primary, "members": len(ids), "unique_members": len(set(ids))})
    reference_warnings = []
    for pid, part in parts.items():
        for key in ("mirroredPartId", "customPartId"):
            if key not in part.attrib:
                continue
            try:
                reference = int(part.get(key))
            except ValueError:
                reference_warnings.append({"part": pid, "attribute": key, "value": part.get(key)})
                continue
            if reference not in parts:
                reference_warnings.append({"part": pid, "attribute": key, "value": reference})
    # Preserve existing broken references for review; never repair/delete them on inspection.
    report = {"passed": not errors, "file": label, "sha256": digest(data), "parts": len(elements),
              "unique_instance_ids": len(parts), "type_counts": dict(collections.Counter(p.get("id", "<missing>") for p in elements)),
              "groups": group_rows, "cross_group_shared_parts": sum(n > 1 for n in memberships.values()),
              "ungrouped_parts": sorted(parts.keys() - memberships.keys()),
              "part_reference_warnings": reference_warnings, "warnings": warnings, "errors": errors,
              "game_runtime_test": False}
    return Model(label, data, root, ship, parts, groups, report)


def load_model(path) -> Model:
    path = Path(path)
    return load_bytes(path.read_bytes(), str(path.resolve()))


def inspect_na(path) -> dict:
    return load_model(path).report


def resolve_id(pid: int, mapping: dict[int, int]) -> int:
    seen = set()
    while pid in mapping and mapping[pid] != pid:
        if pid in seen:
            raise AuditError(f"Cyclic ID map at {pid}")
        seen.add(pid)
        pid = mapping[pid]
    return pid


def compare_na(base, candidate, *, allow_changed=(), allow_removed=(), max_parts=None,
               max_added=None, new_decimals=5, id_map=None, preserve_groups=False) -> dict:
    old, new = load_model(base), load_model(candidate)
    errors = list(new.report["errors"])
    if old.report["unique_instance_ids"] != old.report["parts"]:
        errors.append("Baseline has duplicate instanceIds; identity comparison is ambiguous")
    oldids, newids = set(old.parts), set(new.parts)
    added, removed = sorted(newids - oldids), sorted(oldids - newids)
    changed = sorted(i for i in oldids & newids if signature(old.parts[i]) != signature(new.parts[i]))
    disallowed_changed = sorted(set(changed) - set(allow_changed))
    disallowed_removed = sorted(set(removed) - set(allow_removed))
    if disallowed_changed:
        errors.append(f"Unapproved changed IDs: {disallowed_changed}")
    if disallowed_removed:
        errors.append(f"Unapproved removed IDs: {disallowed_removed}")
    if max_parts is not None and new.report["parts"] > max_parts:
        errors.append(f"Part count {new.report['parts']} exceeds {max_parts}")
    if max_added is not None and len(added) > max_added:
        errors.append(f"Added count {len(added)} exceeds {max_added}")
    if new_decimals is not None:
        quantum = Decimal(1).scaleb(-new_decimals)
        for pid in added + changed:
            before = {field: value for field, value, _ in geometry_values(old.parts[pid])} if pid in old.parts else {}
            for field, value, number in geometry_values(new.parts[pid]):
                tag, _, key = field
                # A material-only edit does not authorize rounding pre-existing
                # high-precision transforms. Check newly written geometry only.
                if before.get(field) == value or not number.is_finite():
                    continue
                try:
                    exact = number % quantum == 0
                except InvalidOperation:
                    exact = False
                if not exact:
                    errors.append(f"part {pid}: {tag}.{key}={value} exceeds {new_decimals} decimal places")
    mapping = {int(k): int(v) for k, v in (id_map or {}).items()}
    if preserve_groups:
        if len(new.groups) < len(old.groups):
            errors.append("Original groups were removed")
        for index, (before, after) in enumerate(zip(old.groups, new.groups)):
            attrs = lambda g: {k: v for k, v in g.attrib.items() if k not in {"ids", "primary"}}
            if attrs(before) != attrs(after):
                errors.append(f"group {index}: original name/hotkey/metadata changed")
            expected = list(dict.fromkeys(resolve_id(i, mapping) for i in member_ids(before.get("ids", ""))
                                          if resolve_id(i, mapping) in new.parts))
            if member_ids(after.get("ids", "")) != expected:
                errors.append(f"group {index}: membership differs from declared removal/ID mapping")
            if before.get("primary") is not None:
                primary = resolve_id(int(before.get("primary")), mapping)
                if primary not in new.parts:
                    primary = expected[0] if expected else None
                if after.get("primary") != (str(primary) if primary is not None else None):
                    errors.append(f"group {index}: primary differs from declared mapping")
    old_meta, new_meta = old.ship.attrib, new.ship.attrib
    metadata_changed = sorted(k for k in old_meta.keys() | new_meta.keys() if old_meta.get(k) != new_meta.get(k))
    warning_key = lambda item: (item["part"], item["attribute"], str(item["value"]))
    original_refs = {warning_key(item) for item in old.report["part_reference_warnings"]}
    introduced_refs = [item for item in new.report["part_reference_warnings"] if warning_key(item) not in original_refs]
    if introduced_refs:
        errors.append(f"New unresolved part references: {introduced_refs}")
    return {"passed": not errors, "base_file": old.file, "candidate_file": new.file,
            "input_sha256": digest(old.data), "sha256": digest(new.data),
            "before_parts": old.report["parts"], "after_parts": new.report["parts"],
            "added_ids": added, "removed_ids": removed, "changed_ids": changed,
            "unchanged_original_parts": len(oldids & newids) - len(changed),
            "ship_metadata_changed": metadata_changed,
            "baseline_errors": old.report["errors"],
            "candidate_part_reference_warnings": new.report["part_reference_warnings"],
            "errors": errors, "game_runtime_test": False}


def write_report(report: dict, out=None, protected=()):
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if out:
        target = Path(out).resolve()
        if str(target).casefold() in {str(Path(p).resolve()).casefold() for p in protected}:
            raise AuditError("Report path must not overwrite an input/model/backup file.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload + "\n", encoding="utf-8")
    print(payload)


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    inspect = sub.add_parser("inspect"); inspect.add_argument("file"); inspect.add_argument("--out")
    compare = sub.add_parser("compare"); compare.add_argument("base"); compare.add_argument("candidate")
    compare.add_argument("--allow-changed", default=""); compare.add_argument("--allow-removed", default="")
    compare.add_argument("--max-parts", type=int); compare.add_argument("--max-added", type=int)
    precision = compare.add_mutually_exclusive_group()
    precision.add_argument("--new-decimals", type=int, default=5)
    precision.add_argument("--no-precision-check", action="store_true", help="Use only when the task has no fixed decimal limit; still checks numeric finiteness")
    compare.add_argument("--id-map", help="JSON object mapping original instanceId to retained/new instanceId")
    compare.add_argument("--preserve-groups", action="store_true"); compare.add_argument("--out")
    args = parser.parse_args(argv)
    protected = [args.file] if args.command == "inspect" else [args.base, args.candidate]
    try:
        if args.command == "inspect":
            report = inspect_na(args.file)
        else:
            if args.new_decimals < 0:
                raise AuditError("--new-decimals must be nonnegative")
            mapping = json.loads(Path(args.id_map).read_text(encoding="utf-8")) if args.id_map else {}
            report = compare_na(args.base, args.candidate, allow_changed=member_ids(args.allow_changed),
                                allow_removed=member_ids(args.allow_removed), max_parts=args.max_parts,
                                max_added=args.max_added, new_decimals=None if args.no_precision_check else args.new_decimals,
                                id_map=mapping, preserve_groups=args.preserve_groups)
        write_report(report, args.out, protected)
        return 0 if report["passed"] else 1
    except (AuditError, OSError, ValueError) as exc:
        report = {"passed": False, "errors": [str(exc)], "game_runtime_test": False}
        # Do not retry writing an invalid/protected output path.
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(cli())
