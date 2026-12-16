#!/usr/bin/env python3
"""
Generate structured machine- and human-readable reports in `outlet/` after a
GitHub Actions run (unpack-zip or lean verification).

Produces:
  - outlet/latest.json
  - outlet/latest.md
  - outlet/history/<YYYYMMDD-HHMMSS>_<tag>.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any, Dict, List


AXIOM_LINE_RE = re.compile(r"info:\s+.*Audit\.lean:\d+:\d+:\s+'([^']+)'\s+(depends on axioms:\s+\[[^\]]+\]|does not depend on any axioms)")
ERROR_LINE_RE = re.compile(r"^error:\s+(.*)$")


def parse_lean_log(log_text: str) -> Dict[str, Any]:
    audited: List[Dict[str, str]] = []
    errors: List[str] = []
    has_sorry = "sorryAx" in log_text

    lines = log_text.splitlines()
    for idx, line in enumerate(lines):
        m_ax = AXIOM_LINE_RE.search(line)
        if m_ax:
            audited.append({"theorem": m_ax.group(1), "axioms": m_ax.group(2)})
        if ERROR_LINE_RE.match(line.strip()):
            # Capture error line plus up to 6 lines of local context for recursive agent debugging
            snippet = "\n".join(lines[idx : min(len(lines), idx + 7)])
            errors.append(snippet)

    return {
        "audited_count": len(audited),
        "audited_theorems": audited,
        "has_sorry_ax": has_sorry,
        "error_count": len(errors),
        "errors": errors[:15],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate outlet/latest.json and outlet/latest.md.")
    parser.add_argument("--outlet-dir", default="outlet")
    parser.add_argument("--source-zip", default="direct_commit")
    parser.add_argument("--commit-sha", default="")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--lean-exit-code", type=int, default=0)
    parser.add_argument("--lean-log", default="")
    parser.add_argument("--links-json", default="")
    parser.add_argument("--queue-ok", action="store_true")
    args = parser.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    iso_ts = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    file_ts = now.strftime("%Y%m%d-%H%M%S")

    lean_text = Path(args.lean_log).read_text(encoding="utf-8", errors="replace") if args.lean_log and Path(args.lean_log).exists() else ""
    lean_info = parse_lean_log(lean_text)
    lean_ok = (args.lean_exit_code == 0) and (not lean_info["has_sorry_ax"])

    links_info: Dict[str, Any] = {"ok": True, "total_lean_links_valid": 0, "broken_links_count": 0, "broken_links": [], "warnings": []}
    if args.links_json and Path(args.links_json).exists():
        links_info = json.loads(Path(args.links_json).read_text(encoding="utf-8"))
    links_ok = bool(links_info.get("ok", False))

    overall_ok = lean_ok and links_ok and args.queue_ok
    if overall_ok:
        next_hint = "All checks passed. Ready for next queued idea in research/ideas_queue.jsonl."
    elif not lean_ok:
        next_hint = "Fix the Lean 4 compilation/sorryAx errors listed in lean.errors and re-submit zip to incoming/."
    elif not links_ok:
        next_hint = "Fix broken Markdown->Lean hyperlinks listed in theorem_links.broken_links and re-submit."
    else:
        next_hint = "Fix append-only formatting error in research/ideas_queue.jsonl."

    payload: Dict[str, Any] = {
        "schema_version": "1.0",
        "timestamp_utc": iso_ts,
        "status": "PASS" if overall_ok else "FAIL",
        "source_zip": args.source_zip,
        "commit_sha": args.commit_sha,
        "github_run_id": args.run_id,
        "github_run_url": args.run_url,
        "checks": {
            "lean_build_ok": lean_ok,
            "lean_exit_code": args.lean_exit_code,
            "theorem_links_ok": links_ok,
            "ideas_queue_ok": bool(args.queue_ok),
        },
        "lean": lean_info,
        "theorem_links": links_info,
        "next_action_hint": next_hint,
    }

    outlet_dir = Path(args.outlet_dir)
    history_dir = outlet_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)

    (outlet_dir / "latest.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    safe_tag = re.sub(r"[^A-Za-z0-9_.-]+", "_", Path(args.source_zip).stem)[:48]
    (history_dir / f"{file_ts}_{safe_tag}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # Human- and agent-readable Markdown summary
    md_lines = [
        f"# Outlet Report — `{payload['status']}`",
        "",
        f"- **Timestamp (UTC):** `{iso_ts}`",
        f"- **Origen:** `{args.source_zip}`",
        f"- **Commit:** `{args.commit_sha or 'local'}`",
        f"- **Workflow Run:** {args.run_url or args.run_id or 'local'}",
        f"- **Lean 4 Build:** `{'PASS' if lean_ok else 'FAIL'}` (exit={args.lean_exit_code}, auditados={lean_info['audited_count']}, sorryAx={lean_info['has_sorry_ax']})",
        f"- **Hipervínculos `.md` → `.lean`:** `{'PASS' if links_ok else 'FAIL'}` (válidos={links_info.get('total_lean_links_valid', 0)}, rotos={links_info.get('broken_links_count', 0)}, avisos={links_info.get('warnings_count', 0)})",
        f"- **Cola `ideas_queue.jsonl`:** `{'PASS' if args.queue_ok else 'FAIL'}`",
        f"- **Siguiente acción sugerida:** {next_hint}",
        "",
    ]

    if lean_info["errors"]:
        md_lines.extend(["## Errores de Lean 4", ""])
        for err in lean_info["errors"]:
            md_lines.extend(["```text", err, "```", ""])

    if links_info.get("broken_links"):
        md_lines.extend(["## Enlaces Rotos (`.md` → `.lean`)", ""])
        for b in links_info["broken_links"]:
            md_lines.append(f"- `{b['source_md']}:{b['source_line']}` → `{b['target']}`: {b['error']}")
        md_lines.append("")

    if lean_info["audited_theorems"]:
        md_lines.extend(["## Teoremas Auditados (`ECIT/Audit.lean`)", ""])
        for t in lean_info["audited_theorems"]:
            md_lines.append(f"- `{t['theorem']}` — {t['axioms']}")
        md_lines.append("")

    (outlet_dir / "latest.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"[generate_outlet_report] Wrote {outlet_dir / 'latest.json'} and {outlet_dir / 'latest.md'} (status={payload['status']})")


if __name__ == "__main__":
    main()
