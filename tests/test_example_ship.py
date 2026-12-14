"""最小造船示例的回归测试：示例必须能生成并通过审计。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "build_demo_ship.py"


def test_demo_ship_builds_and_audits(tmp_path):
    out = tmp_path / "demo.na"
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE), str(out)],
        capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=ROOT,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    report = json.loads(completed.stdout)
    assert report["passed"] is True
    assert report["parts"] == 3
    assert report["type_counts"] == {"701": 2, "0": 1}
    assert out.is_file()


def test_demo_ship_refuses_to_overwrite(tmp_path):
    out = tmp_path / "demo.na"
    out.write_text("existing", encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE), str(out)],
        capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=ROOT,
    )
    assert completed.returncode != 0
    assert out.read_text(encoding="utf-8") == "existing"
