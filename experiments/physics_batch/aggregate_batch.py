#!/usr/bin/env python3
"""
Agregador de Lote Físico ECIT (`outlet/physics_batch/*.json` -> `SUMMARY.md` + `summary.json`).
Compatible con resultados generados por GitHub Actions, Antigravity, DeepSeek Harness u otros agentes.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def aggregate(batch_dir: Path) -> Dict[str, Any]:
    files = sorted(p for p in batch_dir.glob("*.json") if p.name != "summary.json")
    records: List[Dict[str, Any]] = []
    for p in files:
        records.append(json.loads(p.read_text(encoding="utf-8")))

    counts = {"PASS": 0, "FALSIFIED": 0, "ERROR": 0}
    for r in records:
        st = r.get("status", "ERROR")
        counts[st] = counts.get(st, 0) + 1

    overall = "ERROR" if counts["ERROR"] > 0 else ("FALSIFIED_DETECTED" if counts["FALSIFIED"] > 0 else "PASS")
    summary_obj = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "overall_status": overall,
        "total_experiments": len(records),
        "counts": counts,
        "experiments": [
            {
                "experiment_id": r.get("experiment_id"),
                "ecit_mechanism": r.get("ecit_mechanism"),
                "status": r.get("status"),
                "elapsed_seconds": r.get("elapsed_seconds"),
                "agent_source": r.get("agent_source"),
                "summary": r.get("summary"),
                "failure_mode": r.get("failure_mode"),
            }
            for r in records
        ],
    }

    (batch_dir / "summary.json").write_text(json.dumps(summary_obj, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# ECIT Physics Stress Batch — `{overall}`",
        "",
        f"- **Timestamp (UTC):** `{summary_obj['timestamp_utc']}`",
        f"- **Total experimentos:** {len(records)} (`PASS={counts['PASS']}`, `FALSIFIED={counts['FALSIFIED']}`, `ERROR={counts['ERROR']}`)",
        "",
        "| ID | Mecanismo ECIT | Estado | Tiempo | Agente | Resumen |",
        "| :--- | :--- | :---: | :---: | :--- | :--- |",
    ]
    for e in summary_obj["experiments"]:
        lines.append(
            f"| `{e['experiment_id']}` | {e['ecit_mechanism']} | **`{e['status']}`** | {e['elapsed_seconds']}s | `{e['agent_source']}` | {e['summary']} |"
        )

    if counts["FALSIFIED"] > 0 or counts["ERROR"] > 0:
        lines.extend(["", "## Diagnóstico de Falsaciones y Errores", ""])
        for r in records:
            if r.get("status") != "PASS":
                lines.append(f"### `{r['experiment_id']}` (`{r['status']}`)")
                lines.append(f"- **Modo de fallo:** {r.get('failure_mode')}")
                if r.get("traceback"):
                    lines.extend(["```text", r["traceback"].strip(), "```"])
                lines.append("")

    (batch_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[aggregate_batch] overall={overall} | counts={counts} -> {batch_dir / 'SUMMARY.md'}")
    return summary_obj


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()
    aggregate(args.batch_dir)


if __name__ == "__main__":
    main()
