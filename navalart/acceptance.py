"""验收记录：把离线结果与游戏内实测清单写成可追溯的 acceptance.json / acceptance.md。

流程：Agent 先跑离线验收（verify + 可选 compare），人类在游戏内复核后，再用
``--game-tested NOTE`` 把实测结论写回记录。离线结论与游戏内实测始终分开呈现。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import shutil
from pathlib import Path

GAME_CHECKS = (
    "游戏内加载存档",
    "碰撞与物理表现",
    "浮力与水线",
    "材质与预览观感",
    "模组/插件运行时效果",
)

DEFAULT_CHECKS = {
    "check_seams": True,
    "check_livery": True,
    "check_cables": True,
    "check_anchor_chain": True,
}


def acceptance(candidate, base=None, out_dir=None, max_parts=None,
               game_tested=None, note="", forward=(0.0, 0.0, 1.0),
               checks=None, evidence=(), game_passed_checks=None) -> dict:
    """生成验收记录。返回报告 dict（同时写文件）。"""
    from . import verify
    from . import __version__ as _version

    options = dict(DEFAULT_CHECKS)
    if checks:
        options.update(checks)
    offline = verify.verify_file(candidate, forward=forward, max_parts=max_parts, **options)

    compare_report = None
    if base:
        import navalart

        try:
            compare_report = navalart.compare(base, candidate, max_parts=max_parts)
        except Exception as exc:  # noqa: BLE001 - 记录里保留异常而不中断
            compare_report = {"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]}

    passed = bool(offline.get("passed")) and (compare_report is None or bool(compare_report.get("passed")))
    target_dir = Path(out_dir) if out_dir else Path(candidate).resolve().parent / "acceptance"
    target_dir.mkdir(parents=True, exist_ok=True)
    evidence_records = []
    evidence_dir = target_dir / "evidence"
    for raw in evidence:
        source = Path(raw)
        if not source.is_file():
            evidence_records.append({"source": str(source), "error": "文件不存在"})
            continue
        evidence_dir.mkdir(parents=True, exist_ok=True)
        destination = evidence_dir / source.name
        shutil.copy2(source, destination)
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        evidence_records.append({
            "source": str(source), "copied_to": str(destination),
            "sha256": digest, "size": destination.stat().st_size,
        })
    generated = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
    passed_filters = [str(item).strip() for item in (game_passed_checks or ()) if str(item).strip()]

    def _is_confirmed(check_name: str) -> bool:
        if not game_tested and not passed_filters:
            return False
        if not passed_filters:
            return bool(game_tested)
        return any(f in check_name for f in passed_filters)

    game_check_items = [
        {"name": name,
         "status": "human-confirmed" if _is_confirmed(name) else "pending",
         "confirmed_at": generated if _is_confirmed(name) else None}
        for name in GAME_CHECKS
    ]
    any_game_confirmed = any(item["status"] == "human-confirmed" for item in game_check_items)

    record = {
        "passed": passed,
        "generated_at": generated,
        "tool_version": _version,
        "candidate": str(candidate),
        "sha256": offline.get("sha256"),
        "parts": offline.get("parts"),
        "type_counts": offline.get("type_counts"),
        "offline": offline,
        "compare": compare_report,
        "game_runtime_test": bool(game_tested) or any_game_confirmed,
        "game_test_note": game_tested,
        "game_checks": game_check_items,
        "evidence": evidence_records,
        "note": note,
    }

    json_path = target_dir / "acceptance.json"
    md_path = target_dir / "acceptance.md"
    json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(record), encoding="utf-8")
    return {**record, "files": {"json": str(json_path), "markdown": str(md_path)}}


def render_markdown(record: dict) -> str:
    offline = record.get("offline", {})
    lines = [
        f"# 验收记录 · {Path(record.get('candidate', '')).name}",
        "",
        f"- 生成时间（UTC）：{record.get('generated_at')}",
        f"- 工具版本：{record.get('tool_version')}",
        f"- 候选文件：`{record.get('candidate')}`",
        f"- SHA-256：`{record.get('sha256')}`",
        f"- 件数：{record.get('parts')}；类型分布：{record.get('type_counts')}",
        "",
        "## 离线验收",
        "",
        f"- **passed**: `{str(record.get('passed')).lower()}`",
        "",
        "| 检查项 | 结果摘要 |",
        "|---|---|",
    ]
    for check_name, check_val in (offline.get("checks") or {}).items():
        summary_str = json.dumps(check_val, ensure_ascii=False)
        if len(summary_str) > 200:
            summary_str = summary_str[:197] + "…"
        lines.append(f"| `{check_name}` | `{summary_str}` |")
    lines.append("")
    if offline.get("errors"):
        lines += ["- 错误："] + [f"  - {e}" for e in offline["errors"]]
    if record.get("compare") is not None:
        lines += ["", "## 与基线比较", "",
                  f"- passed: `{str(record['compare'].get('passed')).lower()}`",
                  "- 摘要: " + json.dumps(
                      {k: v for k, v in record["compare"].items()
                       if k in ("added_ids", "removed_ids", "changed_ids", "errors")},
                      ensure_ascii=False)[:500]]
    lines += ["", "## 游戏内实测（人类监督）", "",
              f"- game_runtime_test: `{str(record.get('game_runtime_test')).lower()}`"]
    if record.get("game_test_note"):
        lines.append(f"- 实测记录：{record['game_test_note']}")
    if record.get("evidence"):
        lines.append("")
        lines.append("### 实测证据")
        for item in record["evidence"]:
            if item.get("error"):
                lines.append(f"- `{item['source']}`：{item['error']}")
            else:
                lines.append(f"- `{Path(item['copied_to']).name}` sha256=`{item['sha256'][:16]}…` "
                             f"({item['size']} B) ← `{item['source']}`")
    lines.append("")
    for item in record.get("game_checks", []):
        mark = "x" if item.get("status") == "human-confirmed" else " "
        lines.append(f"- [{mark}] {item.get('name')}（{item.get('status')}）")
    if record.get("note"):
        lines += ["", "## 备注", "", str(record["note"])]
    lines += ["", "> 离线结论不等于游戏内实测。未打勾项一律视为待验证。", ""]
    return "\n".join(lines)
