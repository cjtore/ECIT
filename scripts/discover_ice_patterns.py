#!/usr/bin/env python3
"""
ECIT Cross-Domain Pattern & Frontier Discovery Engine.

Zero third-party dependencies (Python 3 standard library only).
Reads knowledge/wiki_ice_graph.json and knowledge/primitives.json to surface:
  1. Cross-domain structural isomorphisms (nodes in distinct chains with no direct
     edge that share lens regimes, Lean axiom families, and mechanistic motifs
     across wide spatial/temporal scale separation).
  2. Scale-ladder gaps (largest empty spatial/temporal intervals) and unbridged
     pairs of chains sharing a Tier-0 primitive.
  3. Twin frontier-break motifs across primitives.json (distinct physical domains
     violating the same formal assumption, e.g. temporal locality / Markovianity).
  4. Hub centrality & cross-chain bottlenecks.

Usage:
  python3 scripts/discover_ice_patterns.py
  python3 scripts/discover_ice_patterns.py --top 8
  python3 scripts/discover_ice_patterns.py --json-out artifacts/ice_patterns.json
  python3 scripts/discover_ice_patterns.py --markdown-out docs/ICE_PATTERN_DISCOVERY_REPORT.md
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple


DEFAULT_GRAPH = Path("knowledge/wiki_ice_graph.json")
DEFAULT_PRIMITIVES = Path("knowledge/primitives.json")

# Domain-agnostic mechanistic motifs detected from node descriptions & rationales
MOTIF_PATTERNS: Dict[str, re.Pattern[str]] = {
    "bistability_threshold": re.compile(
        r"biestab|umbral|conmutador|tipping|aas|compuerta|threshold|switch|histeres",
        re.IGNORECASE,
    ),
    "noise_or_decoherence_gating": re.compile(
        r"decoheren|lindblad|enaqt|ruido|zeno|einselecci|ventana contextual|dephasing",
        re.IGNORECASE,
    ),
    "irreversible_sink_or_capture": re.compile(
        r"irreversib|captura|esporulaci|retenci[oó]n|sumidero|sink|colapso|trampa|oscuro",
        re.IGNORECASE,
    ),
    "gradient_diffusion_field": re.compile(
        r"gradiente|difusi[oó]n|fick|quimiot[aá]ctic|keller|flujo|campo|potencial|xilem|tensi[oó]n superficial",
        re.IGNORECASE,
    ),
    "oscillatory_or_periodic_forcing": re.compile(
        r"oscilaci|rotaci[oó]n|traslaci[oó]n|marea|arm[oó]nic|ciclo|oblicuidad|diurn|estacional",
        re.IGNORECASE,
    ),
    "redundancy_or_collective_consensus": re.compile(
        r"darwinismo|redundancia|meseta|colectiv|quorum|agregaci[oó]n|poblaci[oó]n|dosel",
        re.IGNORECASE,
    ),
    "feedback_or_recycling": re.compile(
        r"reciclaje|retroalimentaci|acoplamiento|autoinductor|estabiliz|persistencia",
        re.IGNORECASE,
    ),
}

# Formal-assumption families violated by frontier_break_conditions
FRONTIER_FAMILIES: Dict[str, re.Pattern[str]] = {
    "temporal_locality_and_memory": re.compile(
        r"no-markov|backflow|subdifusi[oó]n|viscoel[aá]stic|hacinad|memoria",
        re.IGNORECASE,
    ),
    "quantum_coherence_at_macro_or_warm_scale": re.compile(
        r"t[uú]nel|cu[aá]ntic|vibr[oó]nic|temperatura ambiente|gravedad cu[aá]ntica",
        re.IGNORECASE,
    ),
    "extreme_energy_or_phase_regime": re.compile(
        r"superi[oó]nic|gpa|fulguraci|desbocado|runaway|marea|relativist",
        re.IGNORECASE,
    ),
    "abiogenesis_and_symmetry_origin": re.compile(
        r"protoc[eé]lula|quiralidad|origen qu[ií]mico",
        re.IGNORECASE,
    ),
}


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def _node_text(node: Dict[str, Any]) -> str:
    lenses = node.get("lenses", {})
    parts = [
        node.get("name", ""),
        node.get("invariance", ""),
        node.get("emergence", ""),
        lenses.get("fec", {}).get("potential_or_field", ""),
        lenses.get("fec", {}).get("rationale", ""),
        lenses.get("relational_time", {}).get("rationale", ""),
    ]
    return " ".join(str(p) for p in parts if p)


def _extract_motifs(node: Dict[str, Any]) -> Set[str]:
    text = _node_text(node)
    return {name for name, pat in MOTIF_PATTERNS.items() if pat.search(text)}


def _extract_lean_modules(node: Dict[str, Any]) -> Set[str]:
    mods: Set[str] = set()
    for ref in node.get("lean_refs", []):
        mod = str(ref).split("#")[0].replace(".lean", "").strip()
        if mod:
            mods.add(mod)
    return mods


def _log10_safe(val: float, floor: float = 1e-30) -> float:
    return math.log10(max(float(val), floor))


def _direct_undirected_edges(nodes: List[Dict[str, Any]]) -> Set[Tuple[str, str]]:
    edges: Set[Tuple[str, str]] = set()
    node_ids = {n["id"] for n in nodes}
    for n in nodes:
        u = n["id"]
        for ref in n.get("c_min_refs", []):
            v = ref.get("target", "")
            if v in node_ids:
                edges.add((u, v))
                edges.add((v, u))
    return edges


def discover_isomorphisms(
    nodes: List[Dict[str, Any]], top_k: int = 8
) -> List[Dict[str, Any]]:
    """Find cross-chain node pairs with high structural similarity and no direct edge."""
    direct = _direct_undirected_edges(nodes)
    motifs = {n["id"]: _extract_motifs(n) for n in nodes}
    lean_mods = {n["id"]: _extract_lean_modules(n) for n in nodes}

    candidates: List[Dict[str, Any]] = []
    for i in range(len(nodes)):
        u = nodes[i]
        for j in range(i + 1, len(nodes)):
            v = nodes[j]
            if u["chain_id"] == v["chain_id"]:
                continue
            if (u["id"], v["id"]) in direct:
                continue

            u_fec = bool(u["lenses"]["fec"]["active"])
            v_fec = bool(v["lenses"]["fec"]["active"])
            u_rt = bool(u["lenses"]["relational_time"]["active"])
            v_rt = bool(v["lenses"]["relational_time"]["active"])

            lens_match = (0.5 if u_fec == v_fec else 0.0) + (0.5 if u_rt == v_rt else 0.0)

            u_stiff = _log10_safe(max(u["lenses"]["relational_time"]["stiffness_ratio"], 1.0), 1.0)
            v_stiff = _log10_safe(max(v["lenses"]["relational_time"]["stiffness_ratio"], 1.0), 1.0)
            stiff_sim = max(0.0, 1.0 - abs(u_stiff - v_stiff) / 6.0)

            lean_sim = _jaccard(lean_mods[u["id"]], lean_mods[v["id"]])
            motif_sim = _jaccard(motifs[u["id"]], motifs[v["id"]])

            # Structural similarity weighted toward lenses, stiffness regime, Lean axioms, and motifs
            struct_score = (
                0.30 * lens_match
                + 0.25 * stiff_sim
                + 0.25 * lean_sim
                + 0.20 * motif_sim
            )

            scale_decades = abs(_log10_safe(u["scale_m"]) - _log10_safe(v["scale_m"]))
            time_decades = abs(_log10_safe(u["timescale_s"]) - _log10_safe(v["timescale_s"]))
            # Non-obviousness bonus: same structural signature separated by wide scale jump
            novelty_factor = 1.0 + 0.15 * min(scale_decades / 10.0, 1.5)
            total_score = round(struct_score * novelty_factor, 4)

            shared_motifs = sorted(motifs[u["id"]] & motifs[v["id"]])
            shared_lean = sorted(lean_mods[u["id"]] & lean_mods[v["id"]])

            # Require meaningful shared structure (at least matching lenses and some Lean or motif overlap)
            if lens_match >= 0.5 and (shared_lean or shared_motifs) and struct_score >= 0.55:
                candidates.append({
                    "node_a": u["id"],
                    "name_a": u["name"],
                    "chain_a": u["chain_id"],
                    "node_b": v["id"],
                    "name_b": v["name"],
                    "chain_b": v["chain_id"],
                    "score": total_score,
                    "structural_similarity": round(struct_score, 4),
                    "scale_separation_decades": round(scale_decades, 1),
                    "time_separation_decades": round(time_decades, 1),
                    "shared_lenses": {
                        "fec": u_fec and v_fec,
                        "relational_time": u_rt and v_rt,
                    },
                    "shared_lean_modules": shared_lean,
                    "shared_motifs": shared_motifs,
                })

    candidates.sort(key=lambda x: (-x["score"], -x["scale_separation_decades"], x["node_a"]))
    return candidates[:top_k]


def discover_scale_gaps(nodes: List[Dict[str, Any]], top_k: int = 5) -> Dict[str, List[Dict[str, Any]]]:
    """Identify the largest empty intervals in spatial (m) and temporal (s) coverage."""
    def _gaps(key: str) -> List[Dict[str, Any]]:
        ordered = sorted(nodes, key=lambda n: float(n[key]))
        out: List[Dict[str, Any]] = []
        for a, b in zip(ordered, ordered[1:]):
            va, vb = float(a[key]), float(b[key])
            delta = _log10_safe(vb) - _log10_safe(va)
            if delta >= 1.5:
                out.append({
                    "from_node": a["id"],
                    "from_val": va,
                    "to_node": b["id"],
                    "to_val": vb,
                    "gap_decades": round(delta, 2),
                })
        out.sort(key=lambda x: -x["gap_decades"])
        return out[:top_k]

    return {"spatial_m": _gaps("scale_m"), "temporal_s": _gaps("timescale_s")}


def discover_unbridged_primitive_pairs(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Find pairs of chains that share a Tier-0 primitive but have no direct cross-chain edge."""
    chain_prims: Dict[str, Set[str]] = defaultdict(set)
    chain_links: Set[Tuple[str, str]] = set()
    node_chain = {n["id"]: n["chain_id"] for n in nodes}

    for n in nodes:
        c = n["chain_id"]
        for ref in n.get("c_min_refs", []):
            t = ref.get("target", "")
            if t.startswith("PRIM:"):
                chain_prims[c].add(t)
            elif t in node_chain and node_chain[t] != c:
                chain_links.add((c, node_chain[t]))
                chain_links.add((node_chain[t], c))

    chains = sorted(chain_prims.keys())
    unbridged: List[Dict[str, Any]] = []
    for i in range(len(chains)):
        for j in range(i + 1, len(chains)):
            ca, cb = chains[i], chains[j]
            shared = sorted(chain_prims[ca] & chain_prims[cb])
            if shared and (ca, cb) not in chain_links:
                unbridged.append({
                    "chain_a": ca,
                    "chain_b": cb,
                    "shared_primitives": shared,
                })
    return unbridged


def discover_frontier_twins(
    primitives_data: Dict[str, Any], nodes: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Group frontier_break_conditions by shared formal-assumption violation and track coverage."""
    prim_usage: Dict[str, Set[str]] = defaultdict(set)
    for n in nodes:
        for ref in n.get("c_min_refs", []):
            t = ref.get("target", "")
            if t.startswith("PRIM:"):
                prim_usage[t].add(n["chain_id"])

    family_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    uncovered_breaks: List[Dict[str, Any]] = []

    for prim in primitives_data.get("primitives", []):
        pid = prim.get("id", "")
        chains = sorted(prim_usage.get(pid, set()))
        for cond in prim.get("frontier_break_conditions", []):
            matched_any = False
            for fam, pat in FRONTIER_FAMILIES.items():
                if pat.search(cond):
                    matched_any = True
                    family_groups[fam].append({
                        "primitive": pid,
                        "chains": chains,
                        "condition": cond,
                    })
            if not matched_any:
                family_groups["unclassified"].append({
                    "primitive": pid,
                    "chains": chains,
                    "condition": cond,
                })
            # Check if any existing frontier chain explicitly addresses this break (currently QBP -> CO2_O2)
            if not (pid == "PRIM:CO2_O2_PHOTOSYNTHESIS" and "QBP" in chains):
                uncovered_breaks.append({
                    "primitive": pid,
                    "connected_chains": chains,
                    "open_break_condition": cond,
                })

    twins = {
        fam: entries
        for fam, entries in sorted(family_groups.items())
        if len({e["primitive"] for e in entries}) >= 2
    }
    return {
        "shared_violation_families": twins,
        "open_frontier_breaks": uncovered_breaks,
    }


def compute_hub_audit(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Rank nodes by total in-degree and cross-chain in-degree (hub bottlenecks)."""
    node_chain = {n["id"]: n["chain_id"] for n in nodes}
    node_name = {n["id"]: n["name"] for n in nodes}
    in_total: Dict[str, int] = defaultdict(int)
    in_cross: Dict[str, int] = defaultdict(int)
    out_cross: Dict[str, int] = defaultdict(int)

    for n in nodes:
        src = n["id"]
        sc = n["chain_id"]
        for ref in n.get("c_min_refs", []):
            tgt = ref.get("target", "")
            if tgt in node_chain:
                in_total[tgt] += 1
                if node_chain[tgt] != sc:
                    in_cross[tgt] += 1
                    out_cross[src] += 1

    ranked = []
    for n in nodes:
        nid = n["id"]
        if in_total[nid] >= 2 or in_cross[nid] >= 1:
            ranked.append({
                "node_id": nid,
                "chain_id": n["chain_id"],
                "name": node_name[nid],
                "in_degree": in_total[nid],
                "cross_chain_in": in_cross[nid],
                "cross_chain_out": out_cross[nid],
                "is_promoted_hub": in_total[nid] >= 2,
            })
    ranked.sort(key=lambda x: (-x["cross_chain_in"], -x["in_degree"], x["node_id"]))
    return ranked


def render_markdown(report: Dict[str, Any]) -> str:
    lines: List[str] = [
        "# ECIT Cross-Domain Pattern & Frontier Discovery Report",
        "",
        f"Generated deterministically from `{report['meta']['graph_path']}` "
        f"({report['meta']['num_chains']} chains, {report['meta']['num_nodes']} nodes).",
        "",
        "## 1. Top Cross-Domain Structural Isomorphisms (No Direct Edge)",
        "",
        "| Score | Node A | Node B | Scale Gap | Shared Lenses | Shared Lean / Motifs |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for iso in report["isomorphisms"]:
        lenses = []
        if iso["shared_lenses"]["fec"]:
            lenses.append("FEC")
        if iso["shared_lenses"]["relational_time"]:
            lenses.append("tau")
        tags = ", ".join(iso["shared_lean_modules"] + iso["shared_motifs"]) or "—"
        lines.append(
            f"| {iso['score']:.3f} | `{iso['node_a']}` ({iso['name_a']}) | "
            f"`{iso['node_b']}` ({iso['name_b']}) | {iso['scale_separation_decades']} dec | "
            f"{'+'.join(lenses) or 'none'} | {tags} |"
        )

    lines.extend([
        "",
        "## 2. Largest Scale-Ladder Gaps",
        "",
        "### Spatial Gaps (meters)",
    ])
    for g in report["scale_gaps"]["spatial_m"]:
        lines.append(
            f"- `{g['from_node']}` ({g['from_val']:.1e} m) -> `{g['to_node']}` "
            f"({g['to_val']:.1e} m): **{g['gap_decades']} decades**"
        )
    lines.append("")
    lines.append("### Temporal Gaps (seconds)")
    for g in report["scale_gaps"]["temporal_s"]:
        lines.append(
            f"- `{g['from_node']}` ({g['from_val']:.1e} s) -> `{g['to_node']}` "
            f"({g['to_val']:.1e} s): **{g['gap_decades']} decades**"
        )

    lines.extend(["", "## 3. Unbridged Chain Pairs Sharing Tier-0 Primitives", ""])
    if report["unbridged_primitive_pairs"]:
        for pair in report["unbridged_primitive_pairs"]:
            prims = ", ".join(f"`{p}`" for p in pair["shared_primitives"])
            lines.append(f"- `{pair['chain_a']}` <-> `{pair['chain_b']}` share {prims} without a direct cross-chain bridge.")
    else:
        lines.append("- All chain pairs sharing a Tier-0 primitive are already bridged.")

    lines.extend(["", "## 4. Twin Frontier-Break Motifs Across Primitives", ""])
    for fam, entries in report["frontier_analysis"]["shared_violation_families"].items():
        lines.append(f"- **{fam}**:")
        for e in entries:
            lines.append(f"  - `{e['primitive']}` ({', '.join(e['chains']) or 'unused'}): {e['condition']}")

    lines.extend(["", "## 5. Structural Hubs & Cross-Chain Bottlenecks", ""])
    for h in report["hub_audit"][:8]:
        lines.append(
            f"- `{h['node_id']}` ({h['name']}): in_degree={h['in_degree']}, "
            f"cross_chain_in={h['cross_chain_in']}, cross_chain_out={h['cross_chain_out']}"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Discover non-obvious cross-domain ICE patterns, scale gaps, and twin frontier breaks."
    )
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH, help="Path to wiki_ice_graph.json")
    parser.add_argument("--primitives", type=Path, default=DEFAULT_PRIMITIVES, help="Path to primitives.json")
    parser.add_argument("--top", type=int, default=8, help="Number of top cross-domain isomorphisms to show")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write JSON report")
    parser.add_argument("--markdown-out", type=Path, default=None, help="Optional path to write Markdown report")
    args = parser.parse_args()

    if not args.graph.exists():
        print(f"[discover_ice_patterns] ERROR: graph not found at {args.graph}", file=sys.stderr)
        sys.exit(1)
    if not args.primitives.exists():
        print(f"[discover_ice_patterns] ERROR: primitives not found at {args.primitives}", file=sys.stderr)
        sys.exit(1)

    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    primitives = json.loads(args.primitives.read_text(encoding="utf-8"))
    nodes = graph.get("nodes", [])
    chains = graph.get("chains", [])

    report: Dict[str, Any] = {
        "meta": {
            "graph_path": str(args.graph),
            "primitives_path": str(args.primitives),
            "num_chains": len(chains),
            "num_nodes": len(nodes),
        },
        "isomorphisms": discover_isomorphisms(nodes, top_k=args.top),
        "scale_gaps": discover_scale_gaps(nodes, top_k=5),
        "unbridged_primitive_pairs": discover_unbridged_primitive_pairs(nodes),
        "frontier_analysis": discover_frontier_twins(primitives, nodes),
        "hub_audit": compute_hub_audit(nodes),
    }

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.markdown_out:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(render_markdown(report), encoding="utf-8")

    print(
        f"[discover_ice_patterns] chains={len(chains)} nodes={len(nodes)} "
        f"isomorphisms={len(report['isomorphisms'])} "
        f"unbridged_prim_pairs={len(report['unbridged_primitive_pairs'])} "
        f"open_frontier_breaks={len(report['frontier_analysis']['open_frontier_breaks'])}"
    )
    print("\nTop Cross-Domain Isomorphisms (No Direct Edge):")
    for idx, iso in enumerate(report["isomorphisms"], 1):
        lenses = "+".join(k for k, v in iso["shared_lenses"].items() if v) or "none"
        motifs = ", ".join(iso["shared_motifs"]) or "none"
        lean = ", ".join(iso["shared_lean_modules"]) or "none"
        print(
            f"  {idx}. [{iso['score']:.3f}] {iso['node_a']} <-> {iso['node_b']} "
            f"(dL={iso['scale_separation_decades']} dec, lenses={lenses}, lean=[{lean}], motifs=[{motifs}])"
        )

    print("\nLargest Spatial Gaps (m):")
    for g in report["scale_gaps"]["spatial_m"][:3]:
        print(f"  - {g['from_node']} ({g['from_val']:.1e} m) -> {g['to_node']} ({g['to_val']:.1e} m): {g['gap_decades']} dec")

    print("\nUnbridged Chain Pairs Sharing Tier-0 Primitives:")
    for pair in report["unbridged_primitive_pairs"]:
        print(f"  - {pair['chain_a']} <-> {pair['chain_b']} via {', '.join(pair['shared_primitives'])}")

    print("\nTwin Frontier-Break Families:")
    for fam, entries in report["frontier_analysis"]["shared_violation_families"].items():
        prims = sorted({e["primitive"] for e in entries})
        print(f"  - {fam}: {', '.join(prims)}")


if __name__ == "__main__":
    main()