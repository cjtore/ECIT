#!/usr/bin/env python3
"""
ECIT Knowledge Base & Wiki ICE Graph Auditor (Zero Third-Party Dependencies).

Validates:
  1. Referential integrity of every c_min_refs[] target (either PRIM:* or existing node ID).
  2. Pruning & stop-recursion policy: all Tier-0 primitives declare stop_recursion=true.
  3. Conditional ECIT lenses (FEC & Relational Time tau):
     - relational_time.active == True  <=>  stiffness_ratio >= threshold (default 100.0)
     - fec.active == True              <=>  non-empty potential_or_field
  4. Hub detection (in_degree >= hub_promotion_min_in_degree) across distinct chains.
  5. Scale span (orders of magnitude) and feedback loop inventory.

Outputs:
  - outlet/kb_audit.json
  - outlet/kb_audit.md
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def audit_kb(graph_path: Path, primitives_path: Path) -> Dict[str, Any]:
    graph = load_json(graph_path)
    prims_doc = load_json(primitives_path)

    policy = graph["pruning_policy"]
    stiffness_thr = float(policy["relational_time_stiffness_threshold"])
    hub_min_deg = int(policy["hub_promotion_min_in_degree"])

    prim_map = {p["id"]: p for p in prims_doc["primitives"]}
    node_map = {n["id"]: n for n in graph["nodes"]}
    chain_ids = {c["chain_id"] for c in graph["chains"]}

    errors: List[str] = []
    warnings: List[str] = []

    # 1. Check primitives stop_recursion
    for pid, p in prim_map.items():
        if not pid.startswith("PRIM:"):
            errors.append(f"Primitive ID '{pid}' must start with 'PRIM:'.")
        if not p.get("stop_recursion", False):
            errors.append(f"Primitive '{pid}' must declare stop_recursion=true.")

    # 2. Validate nodes, refs, lenses, in-degrees, feedback edges
    in_degree_total: Dict[str, int] = defaultdict(int)
    in_chains: Dict[str, set] = defaultdict(set)
    prim_usage: Dict[str, int] = defaultdict(int)
    feedback_edges: List[str] = []
    cross_chain_edges: List[str] = []

    fec_active_nodes: List[str] = []
    rt_active_nodes: List[str] = []

    scales: List[float] = []

    for node in graph["nodes"]:
        nid = node["id"]
        cid = node["chain_id"]
        if cid not in chain_ids:
            errors.append(f"Node '{nid}' references unknown chain_id '{cid}'.")

        scale_m = float(node["scale_m"])
        if scale_m <= 0:
            errors.append(f"Node '{nid}' has non-positive scale_m={scale_m}.")
        else:
            scales.append(scale_m)

        # Refs
        refs = node.get("c_min_refs", [])
        if not refs:
            errors.append(f"Node '{nid}' has empty c_min_refs[].")
        for ref in refs:
            tgt = ref["target"]
            role = ref["role"]
            if tgt.startswith("PRIM:"):
                if tgt not in prim_map:
                    errors.append(f"Node '{nid}' references missing primitive '{tgt}'.")
                else:
                    prim_usage[tgt] += 1
            else:
                if tgt not in node_map:
                    errors.append(f"Node '{nid}' references missing Wiki node '{tgt}'.")
                else:
                    in_degree_total[tgt] += 1
                    tgt_chain = node_map[tgt]["chain_id"]
                    if tgt_chain != cid:
                        in_chains[tgt].add(cid)
                        edge_str = f"{tgt} --({role})--> {nid}"
                        cross_chain_edges.append(edge_str)
                        if role == "feedback":
                            feedback_edges.append(edge_str)

        # Conditional Lenses Audit
        lenses = node["lenses"]
        fec = lenses["fec"]
        rt = lenses["relational_time"]

        fec_active = bool(fec["active"])
        pot_field = str(fec.get("potential_or_field", "")).strip()
        if fec_active and not pot_field:
            errors.append(f"Node '{nid}' activates FEC lens without declaring 'potential_or_field'.")
        if (not fec_active) and pot_field:
            warnings.append(f"Node '{nid}' has fec.active=false but non-empty potential_or_field.")
        if fec_active:
            fec_active_nodes.append(nid)

        rt_active = bool(rt["active"])
        stiff = rt.get("stiffness_ratio")
        if stiff is None:
            if rt_active:
                errors.append(f"Node '{nid}' activates relational_time with null stiffness_ratio.")
        else:
            stiff_f = float(stiff)
            if rt_active and stiff_f < stiffness_thr:
                errors.append(
                    f"Node '{nid}' activates relational_time with stiffness_ratio={stiff_f} < threshold {stiffness_thr}."
                )
            if (not rt_active) and stiff_f >= stiffness_thr:
                errors.append(
                    f"Node '{nid}' has stiffness_ratio={stiff_f} >= {stiffness_thr} but relational_time.active=false."
                )
        if rt_active:
            rt_active_nodes.append(nid)

    # 3. Hub Ranking (nodes referenced by >= hub_min_deg edges or >= 2 distinct external chains)
    hubs = []
    for nid in sorted(node_map.keys()):
        deg = in_degree_total[nid]
        ext_chains = sorted(in_chains[nid])
        if deg >= hub_min_deg or len(ext_chains) >= 2:
            hubs.append({
                "node_id": nid,
                "name": node_map[nid]["name"],
                "in_degree": deg,
                "external_consumer_chains": ext_chains,
            })
    hubs.sort(key=lambda x: (-len(x["external_consumer_chains"]), -x["in_degree"], x["node_id"]))

    scale_orders = math.log10(max(scales) / min(scales)) if scales else 0.0
    status = "PASS" if not errors else "FAIL"

    return {
        "status": status,
        "summary": {
            "chains_count": len(graph["chains"]),
            "nodes_count": len(graph["nodes"]),
            "primitives_count": len(prim_map),
            "cross_chain_edges_count": len(cross_chain_edges),
            "feedback_edges_count": len(feedback_edges),
            "scale_min_m": min(scales) if scales else None,
            "scale_max_m": max(scales) if scales else None,
            "scale_orders_of_magnitude": round(scale_orders, 2),
            "fec_active_count": len(fec_active_nodes),
            "relational_time_active_count": len(rt_active_nodes),
            "errors_count": len(errors),
            "warnings_count": len(warnings),
        },
        "pruning_policy": policy,
        "hubs": hubs,
        "fec_active_nodes": fec_active_nodes,
        "relational_time_active_nodes": rt_active_nodes,
        "cross_chain_edges": cross_chain_edges,
        "feedback_edges": feedback_edges,
        "primitive_usage": dict(sorted(prim_usage.items(), key=lambda kv: (-kv[1], kv[0]))),
        "errors": errors,
        "warnings": warnings,
    }


def render_markdown(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        "# Auditoría Automática de la Base de Conocimiento ECIT (Wiki ICE)",
        "",
        f"**Estatus:** `{report['status']}` · **Cadenas:** {s['chains_count']} · **Nodos:** {s['nodes_count']} · **Primitivas Tier-0:** {s['primitives_count']} · **Rango espacial:** {s['scale_orders_of_magnitude']} órdenes de magnitud (`{s['scale_min_m']:.1e} m` a `{s['scale_max_m']:.2e} m`)",
        "",
        "## 1. Activación Condicional de Lentes ECIT",
        "",
        f"- **Lente FEC (Fuerza–Energía–Campo):** activo en **{s['fec_active_count']}/{s['nodes_count']}** nodos ({', '.join(report['fec_active_nodes'])}).",
        f"- **Lente Tiempo Relacional (τ, umbral stiffness ≥ {report['pruning_policy']['relational_time_stiffness_threshold']}):** activo en **{s['relational_time_active_count']}/{s['nodes_count']}** nodos ({', '.join(report['relational_time_active_nodes'])}).",
        "",
        "## 2. Hubs Estructurales Detectados (Grado ≥ 2)",
        "",
        "| Nodo Hub | Nombre | Grado entrante | Cadenas consumidoras externas |",
        "| :--- | :--- | ---: | :--- |",
    ]
    for h in report["hubs"]:
        ext = ", ".join(h["external_consumer_chains"]) if h["external_consumer_chains"] else "—"
        lines.append(f"| `{h['node_id']}` | {h['name']} | {h['in_degree']} | {ext} |")

    lines.extend([
        "",
        "## 3. Cruces Inter-Cadena y Retroalimentaciones",
        "",
        f"- **Total de aristas inter-cadena:** {s['cross_chain_edges_count']} (incluyendo **{s['feedback_edges_count']}** retroalimentaciones explícitas).",
    ])
    for e in report["cross_chain_edges"]:
        lines.append(f"  - `{e}`")

    lines.extend([
        "",
        "## 4. Integridad y Reglas de Poda",
        "",
        f"- **Errores detectados:** {s['errors_count']}",
        f"- **Advertencias:** {s['warnings_count']}",
    ])
    for err in report["errors"]:
        lines.append(f"- [ERROR] {err}")
    for warn in report["warnings"]:
        lines.append(f"- [WARN] {warn}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit ECIT Knowledge Base JSON graph and pruning/lens rules.")
    parser.add_argument("--graph", type=Path, default=Path("knowledge/wiki_ice_graph.json"))
    parser.add_argument("--primitives", type=Path, default=Path("knowledge/primitives.json"))
    parser.add_argument("--out-json", type=Path, default=Path("outlet/kb_audit.json"))
    parser.add_argument("--out-md", type=Path, default=Path("outlet/kb_audit.md"))
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any error is found.")
    args = parser.parse_args()

    report = audit_kb(args.graph, args.primitives)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.out_md.write_text(render_markdown(report), encoding="utf-8")

    s = report["summary"]
    print(
        f"[audit_ecit_kb] status={report['status']} chains={s['chains_count']} nodes={s['nodes_count']} "
        f"prims={s['primitives_count']} cross_edges={s['cross_chain_edges_count']} "
        f"fec={s['fec_active_count']} tau={s['relational_time_active_count']} "
        f"errors={s['errors_count']} -> {args.out_md}"
    )
    if args.strict and report["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
