"""Back up and atomically update an explicitly authorized existing .na target."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

from audit_na import AuditError, digest, load_bytes, write_report


def publish(candidate, target, expected_sha256, backup_dir, companions=()) -> dict:
    candidate, target, backup_dir = Path(candidate).resolve(), Path(target).resolve(), Path(backup_dir).resolve()
    if not target.is_file():
        raise AuditError("Target must be an existing file; no implicit live-save path is selected.")
    if candidate == target:
        raise AuditError("Candidate and current target must be separate files.")
    expected = expected_sha256.lower()
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise AuditError("--expected-sha256 must be the 64-digit hash captured at the start of modeling.")
    candidate_bytes = candidate.read_bytes()
    model = load_bytes(candidate_bytes, str(candidate))
    if not model.report["passed"]:
        raise AuditError("Candidate failed structural inspection: " + "; ".join(model.report["errors"]))
    original_bytes = target.read_bytes()
    if digest(original_bytes) != expected:
        raise AuditError("Target changed since the starting snapshot; stop and merge user edits. Do not refresh the expected hash to bypass this guard.")
    if backup_dir.exists():
        raise AuditError("Backup directory already exists; choose a new directory, never overwrite rollback evidence.")
    files = [target] + [Path(p).resolve() for p in companions]
    names = [p.name.casefold() for p in files]
    if len(names) != len(set(names)):
        raise AuditError("Target/companion filenames collide in the backup directory.")
    for path in files:
        if not path.is_file():
            raise AuditError(f"Missing companion file: {path}")
    snapshots = [(target.name, original_bytes)] + [(p.name, p.read_bytes()) for p in files[1:]]
    backup_dir.mkdir(parents=True, exist_ok=False)
    backups = []
    for name, data in snapshots:
        dest = backup_dir / name
        with dest.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if digest(dest.read_bytes()) != digest(data):
            raise AuditError(f"Backup verification failed: {dest}")
        backups.append({"file": str(dest), "sha256": digest(data)})
    pending = None
    try:
        # .pending is deliberately not a .na file, so the game will not list it.
        with tempfile.NamedTemporaryFile(prefix=".codex-na-", suffix=".pending", dir=target.parent, delete=False) as stream:
            pending = Path(stream.name)
            stream.write(candidate_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        if digest(pending.read_bytes()) != digest(candidate_bytes):
            raise AuditError("Pending candidate verification failed.")
        if digest(target.read_bytes()) != expected:
            raise AuditError("Target changed during backup/preparation; current user file was left untouched.")
        os.replace(pending, target)
        pending = None
        if digest(target.read_bytes()) != digest(candidate_bytes):
            raise AuditError("Target differs after atomic replacement; inspect the target and backup before any retry.")
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
    return {"passed": True, "installed_file": str(target), "input_sha256": expected,
            "sha256": digest(candidate_bytes), "parts": model.report["parts"],
            "backup_dir": str(backup_dir), "backups": backups, "byte_verified": True,
            "game_runtime_test": False}


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True); parser.add_argument("--target", required=True)
    parser.add_argument("--expected-sha256", required=True); parser.add_argument("--backup-dir", required=True)
    parser.add_argument("--companion", action="append", default=[]); parser.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        protected = [args.candidate, args.target, *args.companion]
        protected += [Path(args.backup_dir) / Path(p).name for p in [args.target, *args.companion]]
        if args.out and str(Path(args.out).resolve()).casefold() in {str(Path(p).resolve()).casefold() for p in protected}:
            raise AuditError("Report path must not overwrite a model or rollback file.")
        report = publish(args.candidate, args.target, args.expected_sha256, args.backup_dir, args.companion)
        write_report(report, args.out, protected)
        return 0
    except (AuditError, OSError, ValueError) as exc:
        print(json.dumps({"passed": False, "errors": [str(exc)], "game_runtime_test": False}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(cli())
