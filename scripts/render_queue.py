#!/usr/bin/env python3
"""
Append-Only Research Ideas Queue Renderer for ECIT.

Reads `research/ideas_queue.jsonl` (strictly append-only event log) and renders a
clean human- and agent-readable Markdown dashboard at `research/IDEAS_QUEUE.md`.

Event schema (one JSON object per line):
  - Enqueue new idea:
    {"event": "enqueue", "id": "IDEA-001", "timestamp": "2026-12-14T20:00:00Z",
     "author": "cjtore", "title": "...", "domain": "TEEA", "priority": "P1",
     "hypothesis": "...", "target_md": "theory/teea/teea.md",
     "target_lean": "formalization/ECIT/TEEA.lean"}
  - Update status (never mutate old lines; append a new event line):
    {"event": "status", "id": "IDEA-001", "timestamp": "...", "author": "agent",
     "status": "in_progress|formalized|verified|parked|rejected", "note": "..."}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


VALID_STATUSES = {"queued", "in_progress", "draft_md", "formalized", "verified", "parked", "rejected"}
STATUS_ORDER = {"in_progress": 0, "queued": 1, "draft_md": 2, "formalized": 3, "verified": 4, "parked": 5, "rejected": 6}


def load_queue(jsonl_path: Path) -> Dict[str, Dict[str, Any]]:
    ideas: Dict[str, Dict[str, Any]] = {}
    if not jsonl_path.exists():
        return ideas

    for line_no, raw in enumerate(jsonl_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON at {jsonl_path}:{line_no}: {exc}") from exc

        ev_type = ev.get("event", "enqueue")
        idea_id = str(ev.get("id", "")).strip()
        if not idea_id:
            raise ValueError(f"Missing 'id' at {jsonl_path}:{line_no}")

        if ev_type == "enqueue":
            if idea_id in ideas:
                raise ValueError(f"Duplicate enqueue for {idea_id} at line {line_no} (append a 'status' event instead)")
            ideas[idea_id] = {
                "id": idea_id,
                "created_at": ev.get("timestamp", ""),
                "updated_at": ev.get("timestamp", ""),
                "author": ev.get("author", "unknown"),
                "title": ev.get("title", ""),
                "domain": ev.get("domain", "general"),
                "priority": ev.get("priority", "P2"),
                "hypothesis": ev.get("hypothesis", ""),
                "target_md": ev.get("target_md", ""),
                "target_lean": ev.get("target_lean", ""),
                "status": ev.get("status", "queued"),
                "history": [{"timestamp": ev.get("timestamp", ""), "event": "enqueue", "note": ev.get("note", "")}],
            }
        elif ev_type == "status":
            if idea_id not in ideas:
                raise ValueError(f"Status event for unknown id {idea_id} at line {line_no}")
            new_st = ev.get("status", "queued")
            if new_st not in VALID_STATUSES:
                raise ValueError(f"Invalid status '{new_st}' at line {line_no}")
            ideas[idea_id]["status"] = new_st
            ideas[idea_id]["updated_at"] = ev.get("timestamp", ideas[idea_id]["updated_at"])
            ideas[idea_id]["history"].append({
                "timestamp": ev.get("timestamp", ""),
                "event": new_st,
                "author": ev.get("author", "unknown"),
                "note": ev.get("note", ""),
            })
        else:
            raise ValueError(f"Unknown event type '{ev_type}' at line {line_no}")

    return ideas


def render_markdown(ideas: Dict[str, Dict[str, Any]]) -> str:
    ordered = sorted(
        ideas.values(),
        key=lambda x: (STATUS_ORDER.get(x["status"], 99), x["priority"], x["id"]),
    )
    counts: Dict[str, int] = {}
    for it in ordered:
        counts[it["status"]] = counts.get(it["status"], 0) + 1

    lines: List[str] = [
        "# Cola de Investigación ECIT (Vista Generada)",
        "",
        "> **Fuente append-only:** `research/ideas_queue.jsonl` (no editar este `.md` a mano; agregar una nueva línea JSON al final del `.jsonl` y el Action regenera esta vista).",
        "",
        f"**Total de ideas:** {len(ordered)} | "
        + " | ".join(f"`{k}`: {v}" for k, v in sorted(counts.items(), key=lambda kv: STATUS_ORDER.get(kv[0], 99))),
        "",
        "## Resumen de Cola",
        "",
        "| ID | Prioridad | Estado | Dominio | Título | Documento `.md` | Módulo Lean 4 |",
        "| :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
    ]
    for it in ordered:
        md_cell = f"[`{Path(it['target_md']).name}`](../{it['target_md']})" if it["target_md"] else "—"
        lean_cell = f"[`{Path(it['target_lean']).name}`](../{it['target_lean']})" if it["target_lean"] else "—"
        lines.append(
            f"| **{it['id']}** | {it['priority']} | `{it['status']}` | {it['domain']} | {it['title']} | {md_cell} | {lean_cell} |"
        )

    lines.extend(["", "## Detalle de Hipótesis", ""])
    for it in ordered:
        lines.append(f"### {it['id']} — {it['title']} (`{it['status']}`)")
        lines.append(f"- **Dominio:** {it['domain']} | **Prioridad:** {it['priority']} | **Autor:** `{it['author']}` | **Actualizado:** `{it['updated_at']}`")
        if it["hypothesis"]:
            lines.append(f"- **Hipótesis / Meta:** {it['hypothesis']}")
        last_ev = it["history"][-1]
        if last_ev.get("note"):
            lines.append(f"- **Última nota:** {last_ev['note']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate append-only ideas_queue.jsonl and render IDEAS_QUEUE.md.")
    parser.add_argument("--jsonl", default="research/ideas_queue.jsonl")
    parser.add_argument("--md-out", default="research/IDEAS_QUEUE.md")
    args = parser.parse_args()

    try:
        ideas = load_queue(Path(args.jsonl))
    except Exception as exc:
        print(f"[render_queue] ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    md_text = render_markdown(ideas)
    out_p = Path(args.md_out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(md_text, encoding="utf-8")
    print(f"[render_queue] OK | ideas={len(ideas)} | rendered={out_p}")


if __name__ == "__main__":
    main()
