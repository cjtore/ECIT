#!/usr/bin/env python3
"""
ECIT Bipartite Mechanism <-> Experiment Graph Builder & Auditor.

Zero third-party dependencies (Python 3 standard library only).
Reads knowledge/mechanisms_catalog.json and all knowledge/audits/*_theory_audit.json
to validate theoretical feedback closures and surface:
  1. Orphan mechanisms (defined in theory/Lean but untouched by any experiment).
  2. High-tension mechanisms (accumulating REFINED or DISMISSED verdicts).
  3. Candidate new mechanisms (MECH-CAND-*) surfaced across domains for ECIT v4.
  4. A bipartite graph exportable to JSON, Markdown (with Mermaid diagram), and
     a self-contained interactive HTML visualizer.

Usage:
  python3 scripts/build_mechanism_graph.py --strict
  python3 scripts/build_mechanism_graph.py --json-out knowledge/mechanism_graph.json --markdown-out docs/ECIT_MECHANISM_GRAPH.md
  python3 scripts/build_mechanism_graph.py --html-out artifacts/ecit_mechanism_graph.html
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple


DEFAULT_CATALOG = Path("knowledge/mechanisms_catalog.json")
DEFAULT_AUDITS_DIR = Path("knowledge/audits")
VALID_STATUSES = {"VALIDATED", "REFINED", "NEW_MECHANISM", "DISMISSED"}
REQUIRED_REFLECTION_KEYS = ("unpredicted_mechanism", "dominant_R_collapse", "falsifying_boundary")


def load_and_validate(
    catalog_path: Path, audits_dir: Path
) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[str]]:
    errors: List[str] = []
    if not catalog_path.exists():
        return {}, [], [f"Catalog not found: {catalog_path}"]

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    mech_map = {m["id"]: m for m in catalog.get("mechanisms", [])}

    audits: List[Dict[str, Any]] = []
    if audits_dir.exists():
        for p in sorted(audits_dir.glob("*_theory_audit.json")):
            if p.name.startswith("_"):
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"{p}: invalid JSON ({exc})")
                continue

            exp_id = data.get("experiment_id", "").strip()
            if not exp_id:
                errors.append(f"{p}: missing 'experiment_id'")

            verdicts = data.get("mechanism_verdicts", [])
            if not verdicts:
                errors.append(f"{p}: 'mechanism_verdicts' must be non-empty")

            for idx, v in enumerate(verdicts, 1):
                mid = v.get("mechanism_id", "")
                st = v.get("status", "")
                ev = v.get("evidence", "").strip()
                if mid not in mech_map:
                    errors.append(f"{p} verdict #{idx}: unknown mechanism_id '{mid}'")
                if st not in VALID_STATUSES:
                    errors.append(f"{p} verdict #{idx}: invalid status '{st}' (expected one of {sorted(VALID_STATUSES)})")
                if not ev:
                    errors.append(f"{p} verdict #{idx}: missing non-empty 'evidence'")

            refl = data.get("deep_thinking_reflection", {})
            for rk in REQUIRED_REFLECTION_KEYS:
                if not str(refl.get(rk, "")).strip():
                    errors.append(f"{p}: missing 'deep_thinking_reflection.{rk}'")

            data["_source_file"] = str(p)
            audits.append(data)

    return catalog, audits, errors


def build_graph(catalog: Dict[str, Any], audits: List[Dict[str, Any]]) -> Dict[str, Any]:
    mechanisms = catalog.get("mechanisms", [])
    mech_map = {m["id"]: m for m in mechanisms}

    edges: List[Dict[str, Any]] = []
    mech_counts: Dict[str, Counter] = defaultdict(Counter)
    mech_chains: Dict[str, set] = defaultdict(set)
    dominant_r_counts: Counter = Counter()

    for aud in audits:
        exp_id = aud["experiment_id"]
        chain_id = aud.get("chain_id", "UNKNOWN")
        dom_r = aud.get("dominant_R_term", "unspecified")
        dominant_r_counts[dom_r] += 1

        for v in aud.get("mechanism_verdicts", []):
            mid = v["mechanism_id"]
            st = v["status"]
            if mid not in mech_map:
                continue
            edges.append({
                "experiment_id": exp_id,
                "idea_id": aud.get("idea_id", ""),
                "chain_id": chain_id,
                "mechanism_id": mid,
                "mechanism_layer": mech_map[mid]["layer"],
                "status": st,
                "evidence": v["evidence"],
            })
            mech_counts[mid][st] += 1
            mech_chains[mid].add(chain_id)

    orphans = []
    high_tension = []
    candidates = []
    meta_axioms = []
    mechanism_stats = []
    all_audit_chains = sorted({a.get("chain_id", "UNKNOWN") for a in audits})

    for m in mechanisms:
        mid = m["id"]
        cnt = mech_counts.get(mid, Counter())
        total = sum(cnt.values())
        chains = sorted(mech_chains.get(mid, set()))
        stat = {
            "id": mid,
            "layer": m["layer"],
            "name": m["name"],
            "total_edges": total,
            "chains": chains,
            "VALIDATED": cnt.get("VALIDATED", 0),
            "REFINED": cnt.get("REFINED", 0),
            "NEW_MECHANISM": cnt.get("NEW_MECHANISM", 0),
            "DISMISSED": cnt.get("DISMISSED", 0),
        }
        if m["layer"] == "meta_axiom":
            stat["description"] = m.get("description", "")
            stat["inductive_coverage_experiments"] = len(audits)
            stat["inductive_coverage_chains"] = all_audit_chains
            meta_axioms.append(stat)
        mechanism_stats.append(stat)
        if total == 0 and m["layer"] not in ("candidate_mechanism", "meta_axiom"):
            orphans.append(stat)
        if cnt.get("REFINED", 0) + cnt.get("DISMISSED", 0) > 0:
            high_tension.append(stat)
        if m["layer"] == "candidate_mechanism":
            candidates.append(stat)

    mechanism_stats.sort(key=lambda x: (-x["total_edges"], x["layer"], x["id"]))
    high_tension.sort(key=lambda x: (-(x["REFINED"] + x["DISMISSED"]), x["id"]))

    return {
        "meta": {
            "num_mechanisms": len(mechanisms),
            "num_audits": len(audits),
            "num_edges": len(edges),
            "num_meta_axioms": len(meta_axioms),
            "num_orphans": len(orphans),
            "num_high_tension": len(high_tension),
            "num_candidates": len(candidates),
        },
        "experiments": [
            {
                "experiment_id": a["experiment_id"],
                "idea_id": a.get("idea_id", ""),
                "chain_id": a.get("chain_id", ""),
                "title": a.get("title", ""),
                "epistemic_level": a.get("epistemic_level", ""),
                "dominant_R_term": a.get("dominant_R_term", ""),
                "deep_thinking_reflection": a.get("deep_thinking_reflection", {}),
            }
            for a in audits
        ],
        "mechanisms": mechanism_stats,
        "edges": edges,
        "meta_axioms": meta_axioms,
        "orphans": orphans,
        "high_tension": high_tension,
        "candidates": candidates,
        "dominant_R_distribution": dict(dominant_r_counts.most_common()),
    }


def render_markdown(graph: Dict[str, Any]) -> str:
    m = graph["meta"]
    lines: List[str] = [
        "# ECIT Bipartite Mechanism Graph (Experiments <-> Axioms & Chain Mechanisms)",
        "",
        f"Audited **{m['num_audits']} experiments** across **{m['num_mechanisms']} cataloged mechanisms** "
        f"({m['num_edges']} typed edges, {m['num_meta_axioms']} architectural meta-axioms, {m['num_orphans']} orphan mechanisms, "
        f"{m['num_high_tension']} mechanisms under theoretical tension, {m['num_candidates']} new candidates).",
        "",
        "## 1. Bipartite Graph Overview",
        "",
        "```mermaid",
        "graph LR",
    ]
    for exp in graph["experiments"]:
        eid = exp["experiment_id"].replace("-", "_")
        label = f"{exp['idea_id']} ({exp['chain_id']})"
        lines.append(f'    {eid}["{label}"]')
    used_mechs = {e["mechanism_id"] for e in graph["edges"]}
    for ms in graph["mechanisms"]:
        if ms["id"] in used_mechs:
            nid = ms["id"].replace(":", "_").replace("-", "_")
            lines.append(f'    {nid}(("{ms["id"]}"))')
    for e in graph["edges"]:
        eid = e["experiment_id"].replace("-", "_")
        nid = e["mechanism_id"].replace(":", "_").replace("-", "_")
        tag = e["status"]
        arrow = "-->" if tag == "VALIDATED" else "-.->"
        lines.append(f"    {eid} {arrow}|{tag}| {nid}")
    lines.extend([
        "```",
        "",
        "## 2. Theoretical Tension (Refined or Dismissed Mechanisms)",
        "",
        "| Mechanism | Layer | Validated | Refined | Dismissed | Chains |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for h in graph["high_tension"]:
        lines.append(
            f"| `{h['id']}` ({h['name']}) | {h['layer']} | {h['VALIDATED']} | "
            f"{h['REFINED']} | {h['DISMISSED']} | {', '.join(h['chains']) or '—'} |"
        )

    lines.extend([
        "",
        "## 3. Candidate New Mechanisms Surfaced by Experiments (ECIT v4 Watchlist)",
        "",
    ])
    for c in graph["candidates"]:
        lines.append(
            f"- **`{c['id']}` — {c['name']}** (edges={c['total_edges']}, chains: {', '.join(c['chains']) or 'none'})"
        )

    lines.extend([
        "",
        "## 4. Architectural Meta-Axioms (Global ICE Inductive Coverage)",
        "",
    ])
    if graph["meta_axioms"]:
        for ma in graph["meta_axioms"]:
            cov_exp = ma.get("inductive_coverage_experiments", 0)
            cov_chains = ma.get("inductive_coverage_chains", [])
            lines.append(
                f"- **`{ma['id']}` — {ma['name']}** "
                f"(inductive coverage: {cov_exp} audited experiments across {len(cov_chains)} chains: {', '.join(cov_chains) or 'none'})"
            )
    else:
        lines.append("- No architectural meta-axioms defined.")

    lines.extend([
        "",
        "## 5. Orphan Mechanisms (Defined in Theory, 0 Audited Experiments Yet)",
        "",
    ])
    if graph["orphans"]:
        for o in graph["orphans"]:
            lines.append(f"- `{o['id']}` ({o['layer']}): {o['name']}")
    else:
        lines.append("- No orphan mechanisms remaining.")

    lines.extend([
        "",
        "## 6. Deep-Thinking Reflections by Experiment",
        "",
    ])
    for exp in graph["experiments"]:
        r = exp["deep_thinking_reflection"]
        lines.append(f"### `{exp['idea_id']}` — {exp['title']}")
        lines.append(f"- **Unpredicted mechanism:** {r.get('unpredicted_mechanism', '')}")
        lines.append(f"- **Dominant R(t) collapse driver:** {r.get('dominant_R_collapse', '')}")
        lines.append(f"- **Falsifying boundary:** {r.get('falsifying_boundary', '')}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


STATUS_COLORS = {
    "VALIDATED": "#22c55e",
    "REFINED": "#f59e0b",
    "NEW_MECHANISM": "#38bdf8",
    "DISMISSED": "#ef4444",
}
SVG_WIDTH = 920
BANNER_X = 20
BANNER_W = 880
BANNER_Y0 = 16
BANNER_H = 82
BANNER_GAP = 12
EXP_X = 20
EXP_W = 260
EXP_H = 32
MECH_X = 625
MECH_W = 275
MECH_H = 24


def compute_svg_layout(graph: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Compute deterministic SVG geometry and verify zero bounding-box overlaps."""
    exps = graph["experiments"]
    meta_mechs = [m for m in graph["mechanisms"] if m["layer"] == "meta_axiom"]
    bipartite_mechs = [m for m in graph["mechanisms"] if m["layer"] != "meta_axiom"]

    banners = []
    for idx, ma in enumerate(meta_mechs):
        y = BANNER_Y0 + idx * (BANNER_H + BANNER_GAP)
        banners.append({
            "mechanism": ma,
            "x": BANNER_X,
            "y": y,
            "w": BANNER_W,
            "h": BANNER_H,
        })

    banner_bottom = (
        BANNER_Y0 + len(meta_mechs) * (BANNER_H + BANNER_GAP)
        if meta_mechs
        else 12
    )
    divider_y = banner_bottom + 4
    header_y = banner_bottom + 26
    header_bbox = (BANNER_X, header_y - 12, BANNER_X + BANNER_W, header_y + 4)

    col_start_y = header_y + 36
    exp_span = max(len(exps) - 1, 1) * 38
    mech_span = max(len(bipartite_mechs) - 1, 1) * 32
    col_span = max(540, exp_span, mech_span)
    svg_h = col_start_y + col_span + 36

    exp_boxes = []
    exp_pos: Dict[str, Tuple[float, float]] = {}
    exp_step = col_span / max(len(exps) - 1, 1)
    for i, e in enumerate(exps):
        cy = col_start_y + i * exp_step
        exp_pos[e["experiment_id"]] = (EXP_X + EXP_W, cy)
        exp_boxes.append({
            "index": i,
            "exp": e,
            "x": EXP_X,
            "y": cy - EXP_H / 2,
            "cy": cy,
            "w": EXP_W,
            "h": EXP_H,
        })

    mech_boxes = []
    mech_pos: Dict[str, Tuple[float, float]] = {}
    mech_step = col_span / max(len(bipartite_mechs) - 1, 1)
    for i, m in enumerate(bipartite_mechs):
        cy = col_start_y + i * mech_step
        mech_pos[m["id"]] = (MECH_X, cy)
        mech_boxes.append({
            "index": i,
            "mech": m,
            "x": MECH_X,
            "y": cy - MECH_H / 2,
            "cy": cy,
            "w": MECH_W,
            "h": MECH_H,
        })

    # Bounding-box validation
    errors: List[str] = []
    all_named: List[Tuple[str, float, float, float, float]] = []
    for b in banners:
        all_named.append((f"banner:{b['mechanism']['id']}", b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]))
    all_named.append(("column_headers", *header_bbox))
    for eb in exp_boxes:
        all_named.append((f"exp:{eb['exp']['experiment_id']}", eb["x"], eb["y"], eb["x"] + eb["w"], eb["y"] + eb["h"]))
    for mb in mech_boxes:
        all_named.append((f"mech:{mb['mech']['id']}", mb["x"], mb["y"], mb["x"] + mb["w"], mb["y"] + mb["h"]))

    for name, x1, y1, x2, y2 in all_named:
        if x1 < 0 or y1 < 0 or x2 > SVG_WIDTH or y2 > svg_h:
            errors.append(f"SVG box '{name}' out of viewBox bounds: ({x1:.1f},{y1:.1f},{x2:.1f},{y2:.1f}) vs {SVG_WIDTH}x{svg_h}")

    for i in range(len(all_named)):
        n1, ax1, ay1, ax2, ay2 = all_named[i]
        for j in range(i + 1, len(all_named)):
            n2, bx1, by1, bx2, by2 = all_named[j]
            if ax1 < bx2 and bx1 < ax2 and ay1 < by2 and by1 < ay2:
                errors.append(f"SVG overlap between '{n1}' and '{n2}'")

    layout = {
        "width": SVG_WIDTH,
        "height": svg_h,
        "banners": banners,
        "divider_y": divider_y,
        "header_y": header_y,
        "col_start_y": col_start_y,
        "col_span": col_span,
        "exp_boxes": exp_boxes,
        "mech_boxes": mech_boxes,
        "exp_pos": exp_pos,
        "mech_pos": mech_pos,
        "meta_mechs": meta_mechs,
        "bipartite_mechs": bipartite_mechs,
    }
    return layout, errors


def _mech_stroke(m: Dict[str, Any]) -> str:
    if m["layer"] == "meta_axiom":
        return "#a855f7"
    if m["total_edges"] == 0:
        return "#64748b"
    if m["REFINED"] + m["DISMISSED"] > 0:
        return "#f59e0b"
    if m["layer"] == "candidate_mechanism":
        return "#38bdf8"
    return "#22c55e"


def render_svg_inner(graph: Dict[str, Any], active_filter: str = "ALL") -> Tuple[str, int, List[str]]:
    layout, layout_errors = compute_svg_layout(graph)
    parts: List[str] = []

    # Top full-width meta-axiom banner(s) — outside bipartite columns, no fake edges
    for idx, b in enumerate(layout["banners"]):
        ma = b["mechanism"]
        x, y, w, h = b["x"], b["y"], b["w"], b["h"]
        cov_exp = ma.get("inductive_coverage_experiments", 0)
        cov_chains = ma.get("inductive_coverage_chains", [])
        chains_text = ", ".join(cov_chains) if cov_chains else "—"
        title = html.escape(f"{ma['id']} — {ma['name']}")
        pill = html.escape(f"ICE: {cov_exp} exp · {len(cov_chains)} cadenas")
        desc = html.escape(
            "Gobierna transversalmente el marco ECIT (Tríada ICE: I, C_min, E) — cobertura inductiva global, sin aristas aisladas."
        )
        chains_line = html.escape(f"Cadenas cubiertas: {chains_text}")
        parts.append(
            f'<g class="meta-axiom-banner" data-mechanism-id="{html.escape(ma["id"])}" style="cursor:pointer" onclick="window._meta({idx})">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#1e1b4b" stroke="#a855f7" stroke-width="1.8" />'
            f'<rect x="{x + 14}" y="{y + 12}" width="94" height="22" rx="11" fill="#581c87" stroke="#c084fc" stroke-width="1" />'
            f'<text x="{x + 61}" y="{y + 27}" text-anchor="middle" fill="#f3e8ff" font-size="10.5" font-weight="700" letter-spacing="0.05em">META-AXIOM</text>'
            f'<text x="{x + 120}" y="{y + 27}" fill="#f8fafc" font-size="13" font-weight="700">{title}</text>'
            f'<rect x="{x + w - 202}" y="{y + 12}" width="188" height="22" rx="11" fill="#3b0764" stroke="#a855f7" stroke-width="1" />'
            f'<text x="{x + w - 108}" y="{y + 27}" text-anchor="middle" fill="#e9d5ff" font-size="10.5" font-weight="600">{pill}</text>'
            f'<text x="{x + 14}" y="{y + 51}" fill="#ddd6fe" font-size="11">{desc}</text>'
            f'<text x="{x + 14}" y="{y + 68}" fill="#c4b5fd" font-size="10.2">{chains_line}</text>'
            f'</g>'
        )

    # Divider & column headers
    dy = layout["divider_y"]
    hy = layout["header_y"]
    parts.append(f'<line x1="20" y1="{dy}" x2="900" y2="{dy}" stroke="#334155" stroke-width="1" />')
    parts.append(
        f'<text class="col-header" x="24" y="{hy}" fill="#94a3b8" font-size="11" font-weight="700" letter-spacing="0.08em">'
        f'EXPERIMENTOS ({len(layout["exp_boxes"])})</text>'
    )
    parts.append(
        f'<text class="col-header" x="452" y="{hy}" text-anchor="middle" fill="#64748b" font-size="13" font-weight="700">↔</text>'
    )
    parts.append(
        f'<text class="col-header" x="{MECH_X + 4}" y="{hy}" fill="#94a3b8" font-size="11" font-weight="700" letter-spacing="0.08em">'
        f'MECANISMOS ECIT ({len(layout["bipartite_mechs"])})</text>'
    )

    # Edges (only between bipartite experiments & mechanisms)
    exp_pos = layout["exp_pos"]
    mech_pos = layout["mech_pos"]
    for e in graph["edges"]:
        if active_filter != "ALL" and e["status"] != active_filter:
            continue
        a = exp_pos.get(e["experiment_id"])
        b = mech_pos.get(e["mechanism_id"])
        if not a or not b:
            continue
        c = STATUS_COLORS.get(e["status"], "#94a3b8")
        dash = "" if e["status"] == "VALIDATED" else ' stroke-dasharray="5,4"'
        parts.append(
            f'<path d="M {a[0]:.1f} {a[1]:.1f} C {a[0] + 145:.1f} {a[1]:.1f}, {b[0] - 145:.1f} {b[1]:.1f}, {b[0]:.1f} {b[1]:.1f}" '
            f'fill="none" stroke="{c}" stroke-width="2" stroke-opacity="0.75"{dash} />'
        )

    # Left column: Experiments
    for eb in layout["exp_boxes"]:
        e = eb["exp"]
        label = html.escape(f"{e['idea_id']} [{e['chain_id']}] {e['experiment_id'][:18]}")
        parts.append(
            f'<g class="exp-node" data-experiment-id="{html.escape(e["experiment_id"])}" style="cursor:pointer" onclick="window._exp({eb["index"]})">'
            f'<rect x="{eb["x"]}" y="{eb["y"]:.1f}" width="{eb["w"]}" height="{eb["h"]}" rx="8" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />'
            f'<text x="{eb["x"] + 12}" y="{eb["cy"] + 4:.1f}" fill="#f8fafc" font-size="12" font-weight="600">{label}</text>'
            f'</g>'
        )

    # Right column: Bipartite mechanisms (meta_axiom excluded)
    for mb in layout["mech_boxes"]:
        m = mb["mech"]
        stroke = _mech_stroke(m)
        label = html.escape(f"{m['id']} ({m['total_edges']})")
        parts.append(
            f'<g class="mech-node" data-mechanism-id="{html.escape(m["id"])}" style="cursor:pointer" onclick="window._mech({mb["index"]})">'
            f'<rect x="{mb["x"]}" y="{mb["y"]:.1f}" width="{mb["w"]}" height="{mb["h"]}" rx="6" fill="#0f172a" stroke="{stroke}" stroke-width="1.5" />'
            f'<text x="{mb["x"] + 10}" y="{mb["cy"] + 4:.1f}" fill="#e2e8f0" font-size="11" font-weight="600">{label}</text>'
            f'</g>'
        )

    return "\n      ".join(parts), layout["height"], layout_errors


def render_html(graph: Dict[str, Any]) -> str:
    payload = json.dumps(graph, ensure_ascii=False)
    svg_inner, svg_h, _ = render_svg_inner(graph, active_filter="ALL")
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ECIT Bipartite Mechanism Graph</title>
<style>
  :root {{ --bg:#0f172a; --card:#1e293b; --text:#e2e8f0; --muted:#94a3b8; --val:#22c55e; --ref:#f59e0b; --new:#38bdf8; --dis:#ef4444; --orp:#64748b; }}
  body {{ margin:0; font-family:system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); padding:24px; }}
  h1 {{ margin:0 0 6px; font-size:1.5rem; }}
  .sub {{ color:var(--muted); margin-bottom:20px; font-size:0.95rem; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin-bottom:20px; }}
  .kpi {{ background:var(--card); border-radius:10px; padding:14px; border:1px solid #334155; }}
  .kpi .v {{ font-size:1.6rem; font-weight:700; }}
  .kpi .l {{ color:var(--muted); font-size:0.8rem; text-transform:uppercase; letter-spacing:.04em; }}
  .layout {{ display:grid; grid-template-columns:1fr 340px; gap:16px; align-items:start; }}
  .panel {{ background:var(--card); border-radius:12px; padding:16px; border:1px solid #334155; }}
  .filters {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px; }}
  button {{ background:#0f172a; color:var(--text); border:1px solid #475569; padding:6px 12px; border-radius:8px; cursor:pointer; font-size:0.85rem; }}
  button.active {{ border-color:#38bdf8; background:#0c4a6e; }}
  svg {{ width:100%; height:auto; display:block; }}
  .detail h3 {{ margin-top:0; font-size:1.05rem; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:0.75rem; font-weight:600; margin-right:6px; }}
  .VALIDATED {{ background:#14532d; color:#86efac; }}
  .REFINED {{ background:#78350f; color:#fde68a; }}
  .NEW_MECHANISM {{ background:#0c4a6e; color:#7dd3fc; }}
  .DISMISSED {{ background:#7f1d1d; color:#fca5a5; }}
  ul {{ padding-left:18px; line-height:1.5; font-size:0.88rem; }}
  @media (max-width:960px) {{ .layout {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
  <h1>ECIT — Grafo Bipartito de Mecanismos y Experimentos</h1>
  <div class="sub">Validación, refinamiento, candidatos nuevos y mecanismos huérfanos frente a los axiomas y cadenas ICE.</div>
  <div class="grid" id="kpis"></div>
  <div class="layout">
    <div class="panel">
      <div class="filters" id="filters"></div>
      <svg id="canvas" viewBox="0 0 {SVG_WIDTH} {svg_h}" height="{svg_h}">
      {svg_inner}
      </svg>
    </div>
    <div class="panel detail" id="detail">
      <h3>Hacé clic en un nodo</h3>
      <p style="color:var(--muted);font-size:0.9rem;">Seleccioná el banner meta-axiomático superior, cualquier experimento (izquierda) o mecanismo ECIT (derecha) para ver evidencia de ablación, tensiones y reflexión profunda.</p>
    </div>
  </div>
<script>
const DATA = {payload};
const COLORS = {{ VALIDATED:'#22c55e', REFINED:'#f59e0b', NEW_MECHANISM:'#38bdf8', DISMISSED:'#ef4444' }};
let activeFilter = 'ALL';

const esc = (s) => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

const kpis = [
  ['Experimentos', DATA.meta.num_audits],
  ['Mecanismos', DATA.meta.num_mechanisms],
  ['Aristas', DATA.meta.num_edges],
  ['Meta-Axiomas', DATA.meta.num_meta_axioms],
  ['En Tensión', DATA.meta.num_high_tension],
  ['Candidatos v4', DATA.meta.num_candidates],
  ['Huérfanos', DATA.meta.num_orphans]
];
document.getElementById('kpis').innerHTML = kpis.map(([l,v]) => `<div class="kpi"><div class="v">${{v}}</div><div class="l">${{l}}</div></div>`).join('');

const filterNames = ['ALL','VALIDATED','REFINED','NEW_MECHANISM','DISMISSED'];
function renderFilters() {{
  document.getElementById('filters').innerHTML = filterNames.map(f =>
    `<button class="${{f===activeFilter?'active':''}}" onclick="setFilter('${{f}}')">${{f}}</button>`
  ).join('');
}}
window.setFilter = (f) => {{ activeFilter = f; renderFilters(); draw(); }};

function showExp(exp) {{
  const edges = DATA.edges.filter(e => e.experiment_id === exp.experiment_id);
  const r = exp.deep_thinking_reflection || {{}};
  document.getElementById('detail').innerHTML = `
    <h3>${{esc(exp.idea_id)}} — ${{esc(exp.title)}}</h3>
    <div style="color:var(--muted);font-size:0.82rem;margin-bottom:10px;">Cadena: <b>${{esc(exp.chain_id)}}</b> · Nivel: ${{esc(exp.epistemic_level)}}</div>
    <ul>${{edges.map(e => `<li><span class="badge ${{esc(e.status)}}">${{esc(e.status)}}</span><b>${{esc(e.mechanism_id)}}</b>: ${{esc(e.evidence)}}</li>`).join('')}}</ul>
    <hr style="border:none;border-top:1px solid #334155;margin:12px 0;" />
    <div style="font-size:0.85rem;line-height:1.5;">
      <p><b>Mecanismo no previsto:</b> ${{esc(r.unpredicted_mechanism || '—')}}</p>
      <p><b>Término dominante R(t):</b> ${{esc(r.dominant_R_collapse || '—')}}</p>
      <p><b>Frontera falsadora:</b> ${{esc(r.falsifying_boundary || '—')}}</p>
    </div>`;
}}

function showMech(ms) {{
  const edges = DATA.edges.filter(e => e.mechanism_id === ms.id);
  const chains = ms.inductive_coverage_chains || [];
  const emptyMsg = ms.layer === 'meta_axiom'
    ? `<p style="color:#e9d5ff;"><span class="badge" style="background:#581c87;color:#e9d5ff;">META-AXIOM</span>Meta-axioma arquitectónico global (excluido de columnas bipartitas y de huérfanos): cobertura inductiva acumulada sobre <b>${{ms.inductive_coverage_experiments}} experimentos</b> en <b>${{chains.length}} cadenas</b> (${{esc(chains.join(', '))}}).</p>${{ms.description ? `<p style="color:#cbd5e1;font-size:0.88rem;line-height:1.5;">${{esc(ms.description)}}</p>` : ''}}`
    : '<p style="color:#94a3b8;">Mecanismo huérfano: ningún experimento auditado lo ha ejercitado todavía.</p>';
  document.getElementById('detail').innerHTML = `
    <h3>${{esc(ms.id)}}</h3>
    <div style="color:var(--muted);font-size:0.85rem;margin-bottom:10px;">${{esc(ms.name)}} (${{esc(ms.layer)}})</div>
    ${{edges.length ? `<ul>${{edges.map(e => `<li><span class="badge ${{esc(e.status)}}">${{esc(e.status)}}</span><b>${{esc(e.idea_id)}} (${{esc(e.chain_id)}})</b>: ${{esc(e.evidence)}}</li>`).join('')}}</ul>` : emptyMsg}}`;
}}

function draw() {{
  const svg = document.getElementById('canvas');
  const exps = DATA.experiments;
  const metaMechs = DATA.mechanisms.filter(m => m.layer === 'meta_axiom');
  const bipartiteMechs = DATA.mechanisms.filter(m => m.layer !== 'meta_axiom');

  const W = {SVG_WIDTH};
  const bX = {BANNER_X}, bW = {BANNER_W}, bY0 = {BANNER_Y0}, bH = {BANNER_H}, bGap = {BANNER_GAP};
  const expX = {EXP_X}, expW = {EXP_W}, expH = {EXP_H};
  const mechX = {MECH_X}, mechW = {MECH_W}, mechH = {MECH_H};

  const bannerBottom = metaMechs.length ? bY0 + metaMechs.length * (bH + bGap) : 12;
  const dividerY = bannerBottom + 4;
  const headerY = bannerBottom + 26;
  const colStartY = headerY + 36;
  const expSpan = Math.max(exps.length - 1, 1) * 38;
  const mechSpan = Math.max(bipartiteMechs.length - 1, 1) * 32;
  const colSpan = Math.max(540, expSpan, mechSpan);
  const H = colStartY + colSpan + 36;

  svg.setAttribute('viewBox', `0 0 ${{W}} ${{H}}`);
  svg.setAttribute('height', `${{H}}`);

  const expPos = {{}}, mechPos = {{}};
  const expStep = colSpan / Math.max(exps.length - 1, 1);
  const mechStep = colSpan / Math.max(bipartiteMechs.length - 1, 1);
  exps.forEach((e, i) => {{ expPos[e.experiment_id] = {{ x: expX + expW, y: colStartY + i * expStep }}; }});
  bipartiteMechs.forEach((m, i) => {{ mechPos[m.id] = {{ x: mechX, y: colStartY + i * mechStep }}; }});

  let out = '';
  metaMechs.forEach((ma, idx) => {{
    const y = bY0 + idx * (bH + bGap);
    const covExp = ma.inductive_coverage_experiments || 0;
    const covChains = ma.inductive_coverage_chains || [];
    const chainsText = covChains.length ? covChains.join(', ') : '—';
    out += `<g class="meta-axiom-banner" data-mechanism-id="${{esc(ma.id)}}" style="cursor:pointer" onclick="window._meta(${{idx}})">
      <rect x="${{bX}}" y="${{y}}" width="${{bW}}" height="${{bH}}" rx="10" fill="#1e1b4b" stroke="#a855f7" stroke-width="1.8" />
      <rect x="${{bX + 14}}" y="${{y + 12}}" width="94" height="22" rx="11" fill="#581c87" stroke="#c084fc" stroke-width="1" />
      <text x="${{bX + 61}}" y="${{y + 27}}" text-anchor="middle" fill="#f3e8ff" font-size="10.5" font-weight="700" letter-spacing="0.05em">META-AXIOM</text>
      <text x="${{bX + 120}}" y="${{y + 27}}" fill="#f8fafc" font-size="13" font-weight="700">${{esc(ma.id)}} — ${{esc(ma.name)}}</text>
      <rect x="${{bX + bW - 202}}" y="${{y + 12}}" width="188" height="22" rx="11" fill="#3b0764" stroke="#a855f7" stroke-width="1" />
      <text x="${{bX + bW - 108}}" y="${{y + 27}}" text-anchor="middle" fill="#e9d5ff" font-size="10.5" font-weight="600">ICE: ${{covExp}} exp · ${{covChains.length}} cadenas</text>
      <text x="${{bX + 14}}" y="${{y + 51}}" fill="#ddd6fe" font-size="11">Gobierna transversalmente el marco ECIT (Tríada ICE: I, C_min, E) — cobertura inductiva global, sin aristas aisladas.</text>
      <text x="${{bX + 14}}" y="${{y + 68}}" fill="#c4b5fd" font-size="10.2">Cadenas cubiertas: ${{esc(chainsText)}}</text>
    </g>`;
  }});

  out += `<line x1="20" y1="${{dividerY}}" x2="900" y2="${{dividerY}}" stroke="#334155" stroke-width="1" />`;
  out += `<text class="col-header" x="24" y="${{headerY}}" fill="#94a3b8" font-size="11" font-weight="700" letter-spacing="0.08em">EXPERIMENTOS (${{exps.length}})</text>`;
  out += `<text class="col-header" x="452" y="${{headerY}}" text-anchor="middle" fill="#64748b" font-size="13" font-weight="700">↔</text>`;
  out += `<text class="col-header" x="${{mechX + 4}}" y="${{headerY}}" fill="#94a3b8" font-size="11" font-weight="700" letter-spacing="0.08em">MECANISMOS ECIT (${{bipartiteMechs.length}})</text>`;

  DATA.edges.forEach(e => {{
    if (activeFilter !== 'ALL' && e.status !== activeFilter) return;
    const a = expPos[e.experiment_id], b = mechPos[e.mechanism_id];
    if (!a || !b) return;
    const c = COLORS[e.status] || '#94a3b8';
    const dash = e.status === 'VALIDATED' ? '' : ' stroke-dasharray="5,4"';
    out += `<path d="M ${{a.x.toFixed(1)}} ${{a.y.toFixed(1)}} C ${{(a.x + 145).toFixed(1)}} ${{a.y.toFixed(1)}}, ${{(b.x - 145).toFixed(1)}} ${{b.y.toFixed(1)}}, ${{b.x.toFixed(1)}} ${{b.y.toFixed(1)}}" fill="none" stroke="${{c}}" stroke-width="2" stroke-opacity="0.75"${{dash}} />`;
  }});

  exps.forEach((e, i) => {{
    const p = expPos[e.experiment_id];
    out += `<g class="exp-node" data-experiment-id="${{esc(e.experiment_id)}}" style="cursor:pointer" onclick="window._exp(${{i}})">
      <rect x="${{expX}}" y="${{(p.y - expH / 2).toFixed(1)}}" width="${{expW}}" height="${{expH}}" rx="8" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
      <text x="${{expX + 12}}" y="${{(p.y + 4).toFixed(1)}}" fill="#f8fafc" font-size="12" font-weight="600">${{esc(e.idea_id)}} [${{esc(e.chain_id)}}] ${{esc(e.experiment_id.slice(0,18))}}</text>
    </g>`;
  }});

  bipartiteMechs.forEach((m, i) => {{
    const p = mechPos[m.id];
    const stroke = m.total_edges === 0 ? '#64748b' : (m.REFINED + m.DISMISSED > 0 ? '#f59e0b' : (m.layer === 'candidate_mechanism' ? '#38bdf8' : '#22c55e'));
    out += `<g class="mech-node" data-mechanism-id="${{esc(m.id)}}" style="cursor:pointer" onclick="window._mech(${{i}})">
      <rect x="${{mechX}}" y="${{(p.y - mechH / 2).toFixed(1)}}" width="${{mechW}}" height="${{mechH}}" rx="6" fill="#0f172a" stroke="${{stroke}}" stroke-width="1.5" />
      <text x="${{mechX + 10}}" y="${{(p.y + 4).toFixed(1)}}" fill="#e2e8f0" font-size="11" font-weight="600">${{esc(m.id)}} (${{m.total_edges}})</text>
    </g>`;
  }});

  svg.innerHTML = out;
  window._meta = (i) => showMech(metaMechs[i]);
  window._exp = (i) => showExp(exps[i]);
  window._mech = (i) => showMech(bipartiteMechs[i]);
}}
renderFilters();
draw();
</script>
</body>
</html>
"""


DEFAULT_JSON_OUT = Path("knowledge/mechanism_graph.json")
DEFAULT_MARKDOWN_OUT = Path("docs/ECIT_MECHANISM_GRAPH.md")
DEFAULT_HTML_OUT = Path("docs/ecit_mechanism_graph.html")


def _write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def _normalize_lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate ECIT theory audits and build the bipartite mechanism graph.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--audits-dir", type=Path, default=DEFAULT_AUDITS_DIR)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--markdown-out", type=Path, default=None)
    parser.add_argument("--html-out", type=Path, default=None)
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any validation or SVG layout error is found.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify committed JSON, Markdown, and HTML outputs match deterministic build without modifying files.",
    )
    args = parser.parse_args()

    catalog, audits, errors = load_and_validate(args.catalog, args.audits_dir)
    if not catalog:
        for err in errors:
            print(f"[build_mechanism_graph] ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    graph = build_graph(catalog, audits)
    _, layout_errors = compute_svg_layout(graph)
    errors.extend(layout_errors)

    for err in errors:
        print(f"[build_mechanism_graph] ERROR: {err}", file=sys.stderr)
    if args.strict and errors:
        sys.exit(1)

    json_text = json.dumps(graph, indent=2, ensure_ascii=False) + "\n"
    md_text = render_markdown(graph)
    html_text = render_html(graph)

    if args.check:
        targets = [
            (args.json_out or DEFAULT_JSON_OUT, json_text),
            (args.markdown_out or DEFAULT_MARKDOWN_OUT, md_text),
            (args.html_out or DEFAULT_HTML_OUT, html_text),
        ]
        stale: List[str] = []
        for path, expected in targets:
            if not path.exists():
                stale.append(f"{path} (missing)")
                continue
            actual = _normalize_lf(path.read_text(encoding="utf-8"))
            if actual != _normalize_lf(expected):
                stale.append(f"{path} (out of sync)")
        if stale:
            for item in stale:
                print(f"[build_mechanism_graph] CHECK FAIL: {item}", file=sys.stderr)
            print(
                "[build_mechanism_graph] Regenerate with: python3 scripts/build_mechanism_graph.py --strict "
                "--json-out knowledge/mechanism_graph.json --markdown-out docs/ECIT_MECHANISM_GRAPH.md "
                "--html-out docs/ecit_mechanism_graph.html",
                file=sys.stderr,
            )
            sys.exit(1)
    else:
        if args.json_out:
            _write_lf(args.json_out, json_text)
        if args.markdown_out:
            _write_lf(args.markdown_out, md_text)
        if args.html_out:
            _write_lf(args.html_out, html_text)

    m = graph["meta"]
    check_tag = " check=PASS" if args.check else ""
    print(
        f"[build_mechanism_graph] status={'PASS' if not errors else 'FAIL'}{check_tag} "
        f"audits={m['num_audits']} mechanisms={m['num_mechanisms']} edges={m['num_edges']} "
        f"meta_axioms={m['num_meta_axioms']} orphans={m['num_orphans']} "
        f"high_tension={m['num_high_tension']} candidates={m['num_candidates']}"
    )
    print("\nArchitectural Meta-Axioms (Global ICE Inductive Coverage):")
    for ma in graph["meta_axioms"]:
        print(
            f"  - {ma['id']} ({ma['layer']}): {ma['name']} "
            f"(inductive_coverage={ma['inductive_coverage_experiments']} experiments across "
            f"{len(ma['inductive_coverage_chains'])} chains: [{', '.join(ma['inductive_coverage_chains'])}])"
        )
    print("\nHigh-Tension Mechanisms (REFINED / DISMISSED):")
    for h in graph["high_tension"]:
        print(f"  - {h['id']} ({h['layer']}): VALIDATED={h['VALIDATED']}, REFINED={h['REFINED']}, DISMISSED={h['DISMISSED']} [{', '.join(h['chains'])}]")
    print("\nCandidate New Mechanisms (ECIT v4):")
    for c in graph["candidates"]:
        print(f"  - {c['id']}: {c['name']} (edges={c['total_edges']}, chains={c['chains']})")
    print("\nOrphan Mechanisms (0 audited experiments):")
    for o in graph["orphans"]:
        print(f"  - {o['id']} ({o['layer']}): {o['name']}")


if __name__ == "__main__":
    main()
