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


def render_html(graph: Dict[str, Any]) -> str:
    payload = json.dumps(graph, ensure_ascii=False)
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
  <div class="panel" id="meta-axioms-bar" style="margin-bottom:16px;"></div>
  <div class="layout">
    <div class="panel">
      <div class="filters" id="filters"></div>
      <svg id="canvas" viewBox="0 0 920 680"></svg>
    </div>
    <div class="panel detail" id="detail">
      <h3>Hacé clic en un nodo</h3>
      <p style="color:var(--muted);font-size:0.9rem;">Seleccioná cualquier experimento (izquierda) o mecanismo ECIT (derecha) para ver evidencia de ablación, tensiones y reflexión profunda.</p>
    </div>
  </div>
<script>
const DATA = {payload};
const COLORS = {{ VALIDATED:'#22c55e', REFINED:'#f59e0b', NEW_MECHANISM:'#38bdf8', DISMISSED:'#ef4444' }};
let activeFilter = 'ALL';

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

const metaBar = document.getElementById('meta-axioms-bar');
if (DATA.meta_axioms && DATA.meta_axioms.length) {{
  metaBar.innerHTML = `<div style="font-size:0.85rem;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin-bottom:6px;">Meta-Axiomas Arquitectónicos (Cobertura Inductiva Global ICE)</div>` +
    DATA.meta_axioms.map(ma => `<div style="font-size:0.9rem;line-height:1.5;"><span class="badge" style="background:#581c87;color:#e9d5ff;">META-AXIOM</span><b>${{ma.id}}</b> — ${{ma.name}} · Cobertura inductiva: <b>${{ma.inductive_coverage_experiments}} experimentos</b> en <b>${{ma.inductive_coverage_chains.length}} cadenas</b> (${{ma.inductive_coverage_chains.join(', ')}}).</div>`).join('');
}} else {{
  metaBar.style.display = 'none';
}}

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
    <h3>${{exp.idea_id}} — ${{exp.title}}</h3>
    <div style="color:var(--muted);font-size:0.82rem;margin-bottom:10px;">Cadena: <b>${{exp.chain_id}}</b> · Nivel: ${{exp.epistemic_level}}</div>
    <ul>${{edges.map(e => `<li><span class="badge ${{e.status}}">${{e.status}}</span><b>${{e.mechanism_id}}</b>: ${{e.evidence}}</li>`).join('')}}</ul>
    <hr style="border:none;border-top:1px solid #334155;margin:12px 0;" />
    <div style="font-size:0.85rem;line-height:1.5;">
      <p><b>Mecanismo no previsto:</b> ${{r.unpredicted_mechanism || '—'}}</p>
      <p><b>Término dominante R(t):</b> ${{r.dominant_R_collapse || '—'}}</p>
      <p><b>Frontera falsadora:</b> ${{r.falsifying_boundary || '—'}}</p>
    </div>`;
}}

function showMech(ms) {{
  const edges = DATA.edges.filter(e => e.mechanism_id === ms.id);
  const emptyMsg = ms.layer === 'meta_axiom'
    ? `<p style="color:#e9d5ff;">Meta-axioma arquitectónico global (excluido de huérfanos): cobertura inductiva acumulada sobre <b>${{ms.inductive_coverage_experiments}} experimentos</b> en <b>${{(ms.inductive_coverage_chains || []).length}} cadenas</b> (${{(ms.inductive_coverage_chains || []).join(', ')}}).</p>`
    : '<p style="color:#94a3b8;">Mecanismo huérfano: ningún experimento auditado lo ha ejercitado todavía.</p>';
  document.getElementById('detail').innerHTML = `
    <h3>${{ms.id}}</h3>
    <div style="color:var(--muted);font-size:0.85rem;margin-bottom:10px;">${{ms.name}} (${{ms.layer}})</div>
    ${{edges.length ? `<ul>${{edges.map(e => `<li><span class="badge ${{e.status}}">${{e.status}}</span><b>${{e.idea_id}} (${{e.chain_id}})</b>: ${{e.evidence}}</li>`).join('')}}</ul>` : emptyMsg}}`;
}}

function draw() {{
  const svg = document.getElementById('canvas');
  const exps = DATA.experiments;
  const mechs = DATA.mechanisms;
  const H = Math.max(660, mechs.length * 32 + 60);
  svg.setAttribute('viewBox', `0 0 920 ${{H}}`);
  const expPos = {{}}, mechPos = {{}};
  exps.forEach((e, i) => {{ expPos[e.experiment_id] = {{ x: 185, y: 55 + i * ((H - 90) / Math.max(exps.length - 1, 1)) }}; }});
  mechs.forEach((m, i) => {{ mechPos[m.id] = {{ x: 640, y: 35 + i * ((H - 60) / Math.max(mechs.length - 1, 1)) }}; }});

  let out = '';
  DATA.edges.forEach(e => {{
    if (activeFilter !== 'ALL' && e.status !== activeFilter) return;
    const a = expPos[e.experiment_id], b = mechPos[e.mechanism_id];
    if (!a || !b) return;
    const c = COLORS[e.status] || '#94a3b8';
    const dash = e.status === 'VALIDATED' ? '' : 'stroke-dasharray="5,4"';
    out += `<path d="M ${{a.x+95}} ${{a.y}} C ${{a.x+240}} ${{a.y}}, ${{b.x-150}} ${{b.y}}, ${{b.x-10}} ${{b.y}}" fill="none" stroke="${{c}}" stroke-width="2" stroke-opacity="0.75" ${{dash}} />`;
  }});

  exps.forEach((e, i) => {{
    const p = expPos[e.experiment_id];
    out += `<g style="cursor:pointer" onclick="window._exp(${{i}})">
      <rect x="20" y="${{p.y-16}}" width="260" height="32" rx="8" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
      <text x="32" y="${{p.y+4}}" fill="#f8fafc" font-size="12" font-weight="600">${{e.idea_id}} [${{e.chain_id}}] ${{e.experiment_id.slice(0,18)}}</text>
    </g>`;
  }});

  mechs.forEach((m, i) => {{
    const p = mechPos[m.id];
    const stroke = m.layer === 'meta_axiom' ? '#a855f7' : (m.total_edges === 0 ? '#64748b' : (m.REFINED + m.DISMISSED > 0 ? '#f59e0b' : (m.layer === 'candidate_mechanism' ? '#38bdf8' : '#22c55e')));
    const labelSuffix = m.layer === 'meta_axiom' ? `ICE:${{m.inductive_coverage_experiments}}` : `${{m.total_edges}}`;
    out += `<g style="cursor:pointer" onclick="window._mech(${{i}})">
      <rect x="${{p.x-10}}" y="${{p.y-12}}" width="275" height="24" rx="6" fill="#0f172a" stroke="${{stroke}}" stroke-width="1.5" />
      <text x="${{p.x}}" y="${{p.y+4}}" fill="#e2e8f0" font-size="11" font-weight="600">${{m.id}} (${{labelSuffix}})</text>
    </g>`;
  }});

  svg.innerHTML = out;
  window._exp = (i) => showExp(exps[i]);
  window._mech = (i) => showMech(mechs[i]);
}}
renderFilters();
draw();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate ECIT theory audits and build the bipartite mechanism graph.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--audits-dir", type=Path, default=DEFAULT_AUDITS_DIR)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--markdown-out", type=Path, default=None)
    parser.add_argument("--html-out", type=Path, default=None)
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any validation error is found.")
    args = parser.parse_args()

    catalog, audits, errors = load_and_validate(args.catalog, args.audits_dir)
    for err in errors:
        print(f"[build_mechanism_graph] ERROR: {err}", file=sys.stderr)
    if args.strict and errors:
        sys.exit(1)
    if not catalog:
        sys.exit(1)

    graph = build_graph(catalog, audits)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.markdown_out:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(render_markdown(graph), encoding="utf-8")
    if args.html_out:
        args.html_out.parent.mkdir(parents=True, exist_ok=True)
        args.html_out.write_text(render_html(graph), encoding="utf-8")

    m = graph["meta"]
    print(
        f"[build_mechanism_graph] status={'PASS' if not errors else 'FAIL'} "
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
