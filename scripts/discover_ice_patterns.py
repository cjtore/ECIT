#!/usr/bin/env python3
"""
ECIT Cross-Domain Pattern & Frontier Discovery Engine (v2).

Zero third-party dependencies (Python 3 standard library only).
Reads:
  - knowledge/wiki_ice_graph.json
  - knowledge/primitives.json
  - knowledge/mechanisms_catalog.json
  - knowledge/audits/*_theory_audit.json
  - outlet/exp*.json & outlet/physics_batch/exp*.json

Surfaces deterministically:
  1. Cross-domain structural isomorphisms weighted by IDF (Tier-0 primitives,
     feedback roles, Lean modules, active lenses, mechanistic motifs), reporting
     both IDF similarity and raw overlap for transparency.
  2. Cross-Domain Empirical Twins combining IDF-weighted mechanism verdicts and
     quantitative traits extracted defensively from outlet/*.json (with post-hoc
     internal positive control verification: exp16 <-> exp22).
  3. Research Opportunity Leads (IDEA-029+): single-domain candidate mechanisms
     needing a 2nd independent domain for Lean 4, high-tension mechanisms, and
     unbridged Tier-0 primitive pairs lacking an audited cross-chain experiment.
  4. Scale-ladder gaps (largest empty spatial/temporal intervals) and unbridged
     chain pairs sharing a Tier-0 primitive.
  5. Twin frontier-break motifs across primitives.json and open break tracking.
  6. Hub centrality & cross-chain bottlenecks.

Usage:
  python3 scripts/discover_ice_patterns.py --top 10
  python3 scripts/discover_ice_patterns.py --top 10 --strict
  python3 scripts/discover_ice_patterns.py --top 10 --json
  python3 scripts/discover_ice_patterns.py --top 10 --json --out artifacts/ice_patterns.json
  python3 scripts/discover_ice_patterns.py --top 8 --json-out artifacts/ice_patterns_ci.json --markdown-out artifacts/ice_patterns_ci.md
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


SCHEMA_VERSION = "2.0.0"

DEFAULT_GRAPH = Path("knowledge/wiki_ice_graph.json")
DEFAULT_PRIMITIVES = Path("knowledge/primitives.json")
DEFAULT_CATALOG = Path("knowledge/mechanisms_catalog.json")
DEFAULT_AUDITS_DIR = Path("knowledge/audits")
DEFAULT_OUTLET_DIR = Path("outlet")

VERDICT_WEIGHTS: Dict[str, float] = {
    "VALIDATED": 1.0,
    "NEW_MECHANISM": 1.0,
    "REFINED": 0.5,
    "DISMISSED": -1.0,
}

# Checked ONLY post-hoc for diagnostics and --strict validation; never used in scoring.
POSITIVE_CONTROL_PAIR: Tuple[str, str] = (
    "exp16_enaqt_photosynthesis_pilot",
    "exp22_stochastic_resonance_neural",
)
POSITIVE_CONTROL_MAX_RANK = 5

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

MEMORY_HYSTERESIS_KEY_RE = re.compile(
    r"hysteresis|bistab|backflow|nonmarkov|subdiffus|caputo",
    re.IGNORECASE,
)
MEMORY_HYSTERESIS_TEXT_RE = re.compile(
    r"hist[eé]res|backflow|no-markov|non-markov|memory_kernel|heavy_tail_memory|subdifus|caputo",
    re.IGNORECASE,
)
OPTIMUM_TEXT_RE = re.compile(
    r"optimal_noise_window|ventana [oó]ptima",
    re.IGNORECASE,
)
EXP_PREFIX_RE = re.compile(r"^(exp\d+)")

SKIP_AIC_SUBKEYS = (
    "ablation",
    "static",
    "_c0",
    "_d0",
    "_a0",
    "sub_hopf",
    "equilibrium",
    "single_model",
    "periodic_monochromatic",
)


def _configure_stdio_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass


def _write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def _load_json_safe(path: Path, errors: List[str]) -> Optional[Dict[str, Any]]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"failed to read {path.as_posix()}: {exc}")
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        errors.append(f"invalid JSON in {path.as_posix()}: {exc}")
        return None
    if not isinstance(data, dict):
        errors.append(f"expected JSON object in {path.as_posix()}")
        return None
    return data


def _idf(num_docs: int, df: int) -> float:
    return math.log((num_docs + 1) / (df + 1)) + 1.0


def _log10_safe(val: float, floor: float = 1e-30) -> float:
    return math.log10(max(float(val), floor))


def _l2_normalize(vec: Dict[str, float]) -> Dict[str, float]:
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm <= 0.0:
        return {}
    return {k: v / norm for k, v in vec.items()}


def _dot(a: Dict[str, float], b: Dict[str, float]) -> float:
    return sum(a[k] * b[k] for k in a.keys() & b.keys())


def _is_real_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _walk_items(obj: Any, prefix: str = "") -> Iterable[Tuple[str, str, Any]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            yield path, k, v
            yield from _walk_items(v, path)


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


def _extract_structural_tags(node: Dict[str, Any]) -> Set[str]:
    """Extract Tier-0 primitives, feedback role, Lean modules, lenses, and motifs."""
    tags: Set[str] = set()
    for ref in node.get("c_min_refs", []):
        target = str(ref.get("target", ""))
        if target.startswith("PRIM:"):
            tags.add(target)
        if ref.get("role") == "feedback":
            tags.add("ROLE:feedback")
    for mod in _extract_lean_modules(node):
        tags.add(f"LEAN:{mod}")
    lenses = node.get("lenses", {})
    if bool(lenses.get("fec", {}).get("active")):
        tags.add("LENS:FEC")
    if bool(lenses.get("relational_time", {}).get("active")):
        tags.add("LENS:TAU")
    for motif in _extract_motifs(node):
        tags.add(f"MOTIF:{motif}")
    return tags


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


# ---------------------------------------------------------------------------
# A. IDF-weighted Wiki ICE structural graph discovery
# ---------------------------------------------------------------------------

def discover_isomorphisms(
    nodes: List[Dict[str, Any]], top_k: int = 8
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Find cross-chain node pairs with high IDF-weighted structural similarity."""
    direct = _direct_undirected_edges(nodes)
    node_tags: Dict[str, Set[str]] = {n["id"]: _extract_structural_tags(n) for n in nodes}
    motifs: Dict[str, Set[str]] = {n["id"]: _extract_motifs(n) for n in nodes}
    lean_mods: Dict[str, Set[str]] = {n["id"]: _extract_lean_modules(n) for n in nodes}

    num_nodes = len(nodes)
    df_counts: Counter[str] = Counter()
    for tags in node_tags.values():
        for tag in tags:
            df_counts[tag] += 1

    idf_map: Dict[str, float] = {tag: _idf(num_nodes, count) for tag, count in df_counts.items()}
    tag_idf_weights: Dict[str, Dict[str, Any]] = {
        tag: {"df": df_counts[tag], "idf": round(idf_map[tag], 4)}
        for tag in sorted(df_counts.keys(), key=lambda t: (-idf_map[t], t))
    }

    candidates: List[Dict[str, Any]] = []
    for i in range(num_nodes):
        u = nodes[i]
        for j in range(i + 1, num_nodes):
            v = nodes[j]
            if u["chain_id"] == v["chain_id"]:
                continue
            if (u["id"], v["id"]) in direct:
                continue

            tags_a = node_tags[u["id"]]
            tags_b = node_tags[v["id"]]
            inter = tags_a & tags_b
            union = tags_a | tags_b
            if not inter or not union:
                continue

            non_ubiquitous = [t for t in inter if t not in ("LENS:FEC", "LEAN:Triad")]
            if len(inter) < 2 or not non_ubiquitous:
                continue

            raw_jaccard = len(inter) / len(union)
            idf_union = sum(idf_map[t] for t in union)
            idf_jaccard = sum(idf_map[t] for t in inter) / idf_union if idf_union > 0 else 0.0

            norm_a = math.sqrt(sum(idf_map[t] ** 2 for t in tags_a))
            norm_b = math.sqrt(sum(idf_map[t] ** 2 for t in tags_b))
            idf_cosine = (
                sum(idf_map[t] ** 2 for t in inter) / (norm_a * norm_b)
                if norm_a > 0 and norm_b > 0
                else 0.0
            )

            u_stiff = _log10_safe(max(float(u["lenses"]["relational_time"]["stiffness_ratio"]), 1.0), 1.0)
            v_stiff = _log10_safe(max(float(v["lenses"]["relational_time"]["stiffness_ratio"]), 1.0), 1.0)
            stiff_sim = max(0.0, 1.0 - abs(u_stiff - v_stiff) / 6.0)

            scale_decades = abs(_log10_safe(u["scale_m"]) - _log10_safe(v["scale_m"]))
            time_decades = abs(_log10_safe(u["timescale_s"]) - _log10_safe(v["timescale_s"]))
            novelty_factor = 1.0 + 0.10 * min(scale_decades / 10.0, 1.5)

            idf_struct_sim = 0.55 * idf_jaccard + 0.30 * idf_cosine + 0.15 * stiff_sim
            total_score = round(idf_struct_sim * novelty_factor, 4)

            u_fec = bool(u["lenses"]["fec"]["active"])
            v_fec = bool(v["lenses"]["fec"]["active"])
            u_rt = bool(u["lenses"]["relational_time"]["active"])
            v_rt = bool(v["lenses"]["relational_time"]["active"])

            shared_primitives = sorted(t for t in inter if t.startswith("PRIM:"))
            shared_motifs = sorted(motifs[u["id"]] & motifs[v["id"]])
            shared_lean = sorted(lean_mods[u["id"]] & lean_mods[v["id"]])
            shared_tags = [
                {"tag": t, "idf": round(idf_map[t], 4)}
                for t in sorted(inter, key=lambda x: (-idf_map[x], x))
            ]

            candidates.append({
                "node_a": u["id"],
                "name_a": u["name"],
                "chain_a": u["chain_id"],
                "node_b": v["id"],
                "name_b": v["name"],
                "chain_b": v["chain_id"],
                "score": total_score,
                "structural_similarity": round(idf_struct_sim, 4),
                "idf_structural_similarity": round(idf_struct_sim, 4),
                "idf_jaccard": round(idf_jaccard, 4),
                "idf_cosine": round(idf_cosine, 4),
                "raw_overlap_count": len(inter),
                "raw_union_count": len(union),
                "raw_jaccard": round(raw_jaccard, 4),
                "scale_separation_decades": round(scale_decades, 1),
                "time_separation_decades": round(time_decades, 1),
                "shared_lenses": {
                    "fec": u_fec and v_fec,
                    "relational_time": u_rt and v_rt,
                },
                "shared_primitives": shared_primitives,
                "shared_lean_modules": shared_lean,
                "shared_motifs": shared_motifs,
                "shared_tags": shared_tags,
            })

    candidates.sort(
        key=lambda x: (
            -x["score"],
            -x["idf_jaccard"],
            -x["scale_separation_decades"],
            x["node_a"],
            x["node_b"],
        )
    )
    return candidates[:top_k], tag_idf_weights


def discover_scale_gaps(nodes: List[Dict[str, Any]], top_k: int = 5) -> Dict[str, List[Dict[str, Any]]]:
    """Identify the largest empty intervals in spatial (m) and temporal (s) coverage."""
    def _gaps(key: str) -> List[Dict[str, Any]]:
        ordered = sorted(nodes, key=lambda n: (float(n[key]), n["id"]))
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
        out.sort(key=lambda x: (-x["gap_decades"], x["from_node"], x["to_node"]))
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


# ---------------------------------------------------------------------------
# B. Empirical signatures, Cross-Domain Empirical Twins & Opportunity Leads
# ---------------------------------------------------------------------------

def load_audits(audits_dir: Path, errors: List[str]) -> List[Dict[str, Any]]:
    """Load and lightly validate all theory audit JSON files deterministically."""
    if not audits_dir.exists():
        errors.append(f"audits directory not found: {audits_dir.as_posix()}")
        return []

    audits: List[Dict[str, Any]] = []
    for path in sorted(audits_dir.glob("*_theory_audit.json")):
        if path.name.startswith("_"):
            continue
        data = _load_json_safe(path, errors)
        if data is None:
            continue

        exp_id = str(data.get("experiment_id", "")).strip()
        chain_id = str(data.get("chain_id", "")).strip()
        verdicts = data.get("mechanism_verdicts")
        if not exp_id:
            errors.append(f"{path.as_posix()}: missing 'experiment_id'")
            continue
        if not chain_id:
            errors.append(f"{path.as_posix()}: missing 'chain_id'")
            continue
        if not isinstance(verdicts, list) or not verdicts:
            errors.append(f"{path.as_posix()}: 'mechanism_verdicts' must be a non-empty list")
            continue

        data["_audit_path"] = path.as_posix()
        audits.append(data)

    audits.sort(key=lambda a: str(a.get("experiment_id", "")))
    return audits


def load_outlet_index(
    outlet_dir: Path, errors: List[str]
) -> Tuple[Dict[str, Tuple[str, Dict[str, Any]]], int]:
    """Index outlet exp*.json files defensively; top-level files override physics_batch."""
    index: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    if not outlet_dir.exists():
        return index, 0

    files: List[Path] = []
    pb_dir = outlet_dir / "physics_batch"
    if pb_dir.exists():
        files.extend(sorted(pb_dir.glob("exp*.json")))
    files.extend(sorted(outlet_dir.glob("exp*.json")))

    loaded_count = 0
    for path in files:
        data = _load_json_safe(path, errors)
        if data is None:
            continue
        loaded_count += 1
        entry = (path.as_posix(), data)
        exp_id = str(data.get("experiment_id") or data.get("experiment") or path.stem).strip()
        if exp_id:
            index[exp_id] = entry
        index[path.stem] = entry
        match = EXP_PREFIX_RE.match(path.stem)
        if match:
            index[match.group(1)] = entry
        idea_id = str(data.get("idea_id", "")).strip()
        if idea_id:
            index[idea_id] = entry

    return index, loaded_count


def match_outlet_for_audit(
    audit: Dict[str, Any],
    outlet_index: Dict[str, Tuple[str, Dict[str, Any]]],
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """Match an audit JSON to its corresponding outlet JSON using tolerant key priority."""
    exp_id = str(audit.get("experiment_id", "")).strip()
    if exp_id in outlet_index:
        return outlet_index[exp_id]
    match = EXP_PREFIX_RE.match(exp_id)
    if match and match.group(1) in outlet_index:
        return outlet_index[match.group(1)]
    idea_id = str(audit.get("idea_id", "")).strip()
    if idea_id in outlet_index:
        return outlet_index[idea_id]
    return None, None


def extract_quantitative_features(
    audit: Dict[str, Any],
    outlet_data: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Defensively extract quantitative signature traits from heterogeneous outlet schemas."""
    q: Dict[str, Any] = {
        "aic_bits": None,
        "aic_triadic_coupled": None,
        "nonmonotonic_optimum": 0.0,
        "memory_hysteresis": 0.0,
        "ablation_collapse": None,
        "epistemic_auroc": None,
        "epistemic_ece": None,
    }

    if outlet_data:
        metrics = outlet_data.get("metrics") if isinstance(outlet_data.get("metrics"), dict) else {}

        # 1. Triadic AX:AIC
        if _is_real_number(metrics.get("aic_bits")):
            q["aic_bits"] = float(metrics["aic_bits"])
            if isinstance(metrics.get("aic_triadic_coupled"), bool):
                q["aic_triadic_coupled"] = metrics["aic_triadic_coupled"]
            elif _is_real_number(metrics.get("aic_lower_bound_log2_3")):
                q["aic_triadic_coupled"] = q["aic_bits"] >= float(metrics["aic_lower_bound_log2_3"])
        else:
            for block_key in ("ax_aic_triadic", "triadic_aic_metrics"):
                blk = outlet_data.get(block_key)
                if not isinstance(blk, dict):
                    continue
                best: Optional[Tuple[int, int, float, str, float, bool]] = None
                for subk, subv in sorted(blk.items()):
                    if not isinstance(subv, dict) or not _is_real_number(subv.get("aic_bits")):
                        continue
                    sk_low = subk.lower()
                    if any(bad in sk_low for bad in SKIP_AIC_SUBKEYS):
                        continue
                    r_ce_raw = subv.get("r_ce")
                    r_ce = abs(float(r_ce_raw)) if _is_real_number(r_ce_raw) else 0.0
                    if r_ce > 0.995:
                        continue
                    non_taut = 1 if ("non_tautological" in sk_low or r_ce < 0.90) else 0
                    coupled = bool(subv.get("triadic_coupled", False))
                    excess = float(subv["excess_bits"]) if _is_real_number(subv.get("excess_bits")) else 0.0
                    cand = (non_taut, 1 if coupled else 0, excess, subk, float(subv["aic_bits"]), coupled)
                    if best is None or (cand[0], cand[1], cand[2]) > (best[0], best[1], best[2]):
                        best = cand
                if best is not None:
                    q["aic_bits"] = best[4]
                    q["aic_triadic_coupled"] = best[5]
                    break

        # 2. Non-monotonic / interior optimum regime
        has_opt_peak = False
        has_high_decay = False
        for _, key, val in _walk_items(outlet_data):
            kl = key.lower()
            if isinstance(val, bool) and val:
                if any(
                    tok in kl
                    for tok in (
                        "nonmonotonic",
                        "enaqt_beats_unitary",
                        "zeno_upper_cutoff",
                        "monotonic_degradation_with_noise",
                    )
                ):
                    has_opt_peak = True
                if "zeno" in kl or "degradation_with_noise" in kl or "nonmonotonic" in kl:
                    has_high_decay = True
            elif _is_real_number(val) and float(val) > 0:
                if kl in ("enaqt_gain_abs", "opt_to_high_snr_ratio"):
                    has_opt_peak = True
                if kl in ("eta_zeno_high", "snr_high_lin", "facilitation_window_d_max"):
                    has_high_decay = True
        if has_opt_peak and has_high_decay:
            q["nonmonotonic_optimum"] = 1.0
        elif has_opt_peak:
            q["nonmonotonic_optimum"] = 0.5

        # 3. Memory / hysteresis / non-Markovianity
        for _, key, val in _walk_items(outlet_data):
            if not MEMORY_HYSTERESIS_KEY_RE.search(key):
                continue
            if (
                (isinstance(val, bool) and val)
                or (_is_real_number(val) and float(val) > 0)
                or (isinstance(val, list) and len(val) == 2)
            ):
                q["memory_hysteresis"] = 1.0
                break

        # 4. Negative ablation collapse magnitude (fractional drop clamped to [0, 1])
        drops: List[float] = []
        if _is_real_number(metrics.get("ablation_delta_B")) and _is_real_number(metrics.get("b_coupled_end")):
            denom = float(metrics["b_coupled_end"])
            if denom > 0:
                drops.append(float(metrics["ablation_delta_B"]) / denom)
        if _is_real_number(metrics.get("ablation_delta_spores")) and _is_real_number(metrics.get("spores_coupled")):
            denom = float(metrics["spores_coupled"])
            if denom > 0:
                drops.append(float(metrics["ablation_delta_spores"]) / denom)
        if _is_real_number(metrics.get("ablation_delta_F")) and _is_real_number(metrics.get("f_coupled_end")):
            denom = float(metrics["f_coupled_end"])
            if denom > 0:
                drops.append(float(metrics["ablation_delta_F"]) / denom)
        if _is_real_number(metrics.get("n2_peak_tension_reduction_pct")):
            drops.append(float(metrics["n2_peak_tension_reduction_pct"]) / 100.0)
        if _is_real_number(metrics.get("lunar_ablation_tidal_drop_pct")):
            drops.append(float(metrics["lunar_ablation_tidal_drop_pct"]) / 100.0)
        if (
            _is_real_number(metrics.get("darwinism_redundancy_strong"))
            and _is_real_number(metrics.get("darwinism_redundancy_isolated"))
        ):
            strong = float(metrics["darwinism_redundancy_strong"])
            if strong > 0:
                drops.append((strong - float(metrics["darwinism_redundancy_isolated"])) / strong)
        if (
            _is_real_number(metrics.get("eta_enaqt_optimal"))
            and _is_real_number(metrics.get("eta_nosink_ablation"))
        ):
            opt = float(metrics["eta_enaqt_optimal"])
            if opt > 0:
                drops.append((opt - float(metrics["eta_nosink_ablation"])) / opt)
        if (
            _is_real_number(metrics.get("delta_auroc_single_vs_static_conf"))
            and _is_real_number(metrics.get("auroc_single_sub_teea"))
            and float(metrics["auroc_single_sub_teea"]) > 0.5
        ):
            drops.append(
                float(metrics["delta_auroc_single_vs_static_conf"])
                / max(float(metrics["auroc_single_sub_teea"]) - 0.5, 1e-6)
            )

        europa = outlet_data.get("europa")
        if isinstance(europa, dict) and _is_real_number(europa.get("h_ocean_final_km")):
            h0 = float(europa["h_ocean_final_km"])
            hab = float(europa["ablation_e0_h_ocean_km"]) if _is_real_number(europa.get("ablation_e0_h_ocean_km")) else h0
            if h0 > 0:
                drops.append((h0 - hab) / h0)

        sr_metrics = outlet_data.get("stochastic_resonance_metrics")
        ablations = outlet_data.get("ablations")
        if isinstance(sr_metrics, dict) and isinstance(ablations, dict):
            sopt = float(sr_metrics["snr_opt_lin"]) if _is_real_number(sr_metrics.get("snr_opt_lin")) else 0.0
            ab1 = ablations.get("ablation1_d0_subthreshold")
            sd0 = float(ab1["snr_lin"]) if isinstance(ab1, dict) and _is_real_number(ab1.get("snr_lin")) else 0.0
            if sopt > 0:
                drops.append((sopt - sd0) / sopt)

        regimes = outlet_data.get("regimes")
        if isinstance(regimes, dict):
            osc = regimes.get("oscillatory_noneq")
            eq = regimes.get("equilibrium_ablation")
            if isinstance(osc, dict) and _is_real_number(osc.get("e_osc")) and float(osc["e_osc"]) > 0:
                e_osc = float(osc["e_osc"])
                e_eq = float(eq["e_osc"]) if isinstance(eq, dict) and _is_real_number(eq.get("e_osc")) else 0.0
                drops.append((e_osc - e_eq) / e_osc)

        primary_a = outlet_data.get("task_primary_error_a")
        neg_abl = outlet_data.get("negative_ablations")
        if isinstance(primary_a, dict):
            m_t10 = primary_a.get("methods", {}).get("t10_d_js_norm", {})
            s_self = neg_abl.get("t10_self_comparison", {}) if isinstance(neg_abl, dict) else {}
            if (
                isinstance(m_t10, dict)
                and _is_real_number(m_t10.get("auroc"))
                and isinstance(s_self, dict)
                and _is_real_number(s_self.get("auroc_d_js_self"))
                and float(m_t10["auroc"]) > 0.5
            ):
                a_opt = float(m_t10["auroc"])
                a_ab = float(s_self["auroc_d_js_self"])
                drops.append((a_opt - a_ab) / (a_opt - 0.5))
        elif isinstance(outlet_data.get("task_primary_error_detection"), dict):
            d_auc = outlet_data["task_primary_error_detection"].get("delta_auroc_teea_vs_static")
            if _is_real_number(d_auc):
                drops.append(max(0.0, float(d_auc)) / 0.5)
        elif isinstance(outlet_data.get("deltas"), dict):
            d_auc = outlet_data["deltas"].get("stance_coupled_vs_static_uncert_s1")
            if _is_real_number(d_auc):
                drops.append(max(0.0, float(d_auc)) / 0.5)
        elif isinstance(outlet_data.get("task_a_claim_classification"), dict):
            d_auc = outlet_data["task_a_claim_classification"].get("delta_auroc_teea_vs_static")
            if _is_real_number(d_auc):
                drops.append(max(0.0, float(d_auc)) / 0.5)

        if drops:
            q["ablation_collapse"] = round(max(0.0, min(1.0, max(drops))), 4)

        # 5. Epistemic calibration & discrimination (AUROC / ECE)
        if _is_real_number(metrics.get("auroc_single_sub_teea")):
            q["epistemic_auroc"] = float(metrics["auroc_single_sub_teea"])
        elif isinstance(primary_a, dict):
            m_t10 = primary_a.get("methods", {}).get("t10_d_js_norm", {})
            if isinstance(m_t10, dict):
                if _is_real_number(m_t10.get("auroc")):
                    q["epistemic_auroc"] = float(m_t10["auroc"])
                if _is_real_number(m_t10.get("ece")):
                    q["epistemic_ece"] = float(m_t10["ece"])
        elif isinstance(outlet_data.get("task_primary_error_detection"), dict):
            tc = outlet_data["task_primary_error_detection"].get("teea_combined", {})
            if isinstance(tc, dict):
                if _is_real_number(tc.get("auroc")):
                    q["epistemic_auroc"] = float(tc["auroc"])
                if _is_real_number(tc.get("ece")):
                    q["epistemic_ece"] = float(tc["ece"])
        elif isinstance(outlet_data.get("teea_stance_coupled_full"), dict):
            if _is_real_number(outlet_data["teea_stance_coupled_full"].get("auroc")):
                q["epistemic_auroc"] = float(outlet_data["teea_stance_coupled_full"]["auroc"])
        elif isinstance(outlet_data.get("task_a_claim_classification"), dict):
            re_m = outlet_data["task_a_claim_classification"].get("r_epist_only", {})
            if isinstance(re_m, dict) and _is_real_number(re_m.get("auroc")):
                q["epistemic_auroc"] = float(re_m["auroc"])

    # Audit-text fallback when outlet file is absent or lacks explicit keys
    audit_text = " ".join([
        str(audit.get("dominant_R_term", "")),
        str(audit.get("ablation_summary", "")),
    ])
    if q["memory_hysteresis"] == 0.0 and MEMORY_HYSTERESIS_TEXT_RE.search(audit_text):
        q["memory_hysteresis"] = 1.0
    if q["nonmonotonic_optimum"] == 0.0 and OPTIMUM_TEXT_RE.search(audit_text):
        q["nonmonotonic_optimum"] = 1.0

    return q


def build_empirical_signatures(
    audits: List[Dict[str, Any]],
    outlet_index: Dict[str, Tuple[str, Dict[str, Any]]],
) -> Tuple[List[Dict[str, Any]], Dict[str, float], Dict[str, float]]:
    """Build L2-normalized empirical signatures combining IDF verdicts and quant traits."""
    num_audits = len(audits)
    mech_df: Counter[str] = Counter()
    raw_records: List[Tuple[Dict[str, Any], Optional[str], Dict[str, Any], Dict[str, float]]] = []

    for audit in audits:
        seen_mechs: Set[str] = set()
        for v in audit.get("mechanism_verdicts", []):
            mid = str(v.get("mechanism_id", "")).strip()
            if mid:
                seen_mechs.add(mid)
        for mid in seen_mechs:
            mech_df[mid] += 1

        outlet_path, outlet_data = match_outlet_for_audit(audit, outlet_index)
        quant = extract_quantitative_features(audit, outlet_data)

        raw_q: Dict[str, float] = {}
        if quant["aic_triadic_coupled"] is not None:
            raw_q["Q:aic_coupled"] = 1.0 if quant["aic_triadic_coupled"] else -0.5
        if quant["aic_bits"] is not None:
            raw_q["Q:aic_strength"] = min(1.0, math.log1p(max(0.0, quant["aic_bits"])) / math.log1p(4.0))
        if quant["nonmonotonic_optimum"] > 0:
            raw_q["Q:nonmonotonic_optimum"] = float(quant["nonmonotonic_optimum"])
        if quant["memory_hysteresis"] > 0:
            raw_q["Q:memory_hysteresis"] = float(quant["memory_hysteresis"])
        if quant["ablation_collapse"] is not None:
            raw_q["Q:ablation_collapse"] = float(quant["ablation_collapse"])
        if quant["epistemic_auroc"] is not None:
            raw_q["Q:epistemic_discrim"] = max(-1.0, min(1.0, 2.0 * (quant["epistemic_auroc"] - 0.5)))
        if quant["epistemic_ece"] is not None:
            raw_q["Q:epistemic_cal"] = max(0.0, 1.0 - min(1.0, quant["epistemic_ece"]))

        raw_records.append((audit, outlet_path, quant, raw_q))

    q_df: Counter[str] = Counter()
    for _, _, _, raw_q in raw_records:
        for k in raw_q:
            q_df[k] += 1

    mech_idf: Dict[str, float] = {k: _idf(num_audits, c) for k, c in sorted(mech_df.items())}
    q_idf: Dict[str, float] = {k: _idf(num_audits, c) for k, c in sorted(q_df.items())}

    signatures: List[Dict[str, Any]] = []
    for audit, outlet_path, quant, raw_q in raw_records:
        mvec: Dict[str, float] = {}
        verdicts_summary: List[Dict[str, str]] = []
        for v in audit.get("mechanism_verdicts", []):
            mid = str(v.get("mechanism_id", "")).strip()
            status = str(v.get("status", "")).strip()
            if not mid:
                continue
            w = VERDICT_WEIGHTS.get(status, 0.0)
            mvec[f"MECH:{mid}"] = w * mech_idf[mid]
            verdicts_summary.append({"mechanism_id": mid, "status": status})

        qvec_weighted: Dict[str, float] = {k: val * q_idf[k] for k, val in raw_q.items()}
        m_unit = _l2_normalize(mvec)
        q_unit = _l2_normalize(qvec_weighted)

        if q_unit:
            wm, wq = math.sqrt(0.65), math.sqrt(0.35)
        else:
            wm, wq = 1.0, 0.0

        combined: Dict[str, float] = {}
        for k, v in m_unit.items():
            combined[k] = wm * v
        for k, v in q_unit.items():
            combined[k] = wq * v

        signatures.append({
            "experiment_id": audit["experiment_id"],
            "idea_id": audit.get("idea_id", ""),
            "chain_id": audit["chain_id"],
            "audit_path": audit.get("_audit_path", ""),
            "outlet_path": outlet_path,
            "verdicts": verdicts_summary,
            "quantitative_features": quant,
            "mechanism_unit": m_unit,
            "quantitative_unit": q_unit,
            "combined_unit": combined,
        })

    return signatures, mech_idf, q_idf


def discover_empirical_twins(
    signatures: List[Dict[str, Any]],
    top_k: int = 10,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Rank cross-domain experiment pairs by normalized empirical signature similarity."""
    all_pairs: List[Dict[str, Any]] = []
    n = len(signatures)

    for i in range(n):
        sa = signatures[i]
        for j in range(i + 1, n):
            sb = signatures[j]
            if sa["chain_id"] == sb["chain_id"]:
                continue

            sim = _dot(sa["combined_unit"], sb["combined_unit"])
            msim = _dot(sa["mechanism_unit"], sb["mechanism_unit"])
            qsim = (
                _dot(sa["quantitative_unit"], sb["quantitative_unit"])
                if (sa["quantitative_unit"] and sb["quantitative_unit"])
                else 0.0
            )

            shared_mechs = sorted(
                k[5:]
                for k in (sa["mechanism_unit"].keys() & sb["mechanism_unit"].keys())
                if sa["mechanism_unit"][k] * sb["mechanism_unit"][k] > 0
            )
            shared_quant: List[str] = []
            for k in sorted(sa["quantitative_unit"].keys() & sb["quantitative_unit"].keys()):
                va = sa["quantitative_unit"][k]
                vb = sb["quantitative_unit"][k]
                if va * vb > 0:
                    label = "aic_uncoupled" if (k == "Q:aic_coupled" and va < 0) else k[2:]
                    shared_quant.append(label)

            all_pairs.append({
                "experiment_a": sa["experiment_id"],
                "idea_a": sa["idea_id"],
                "chain_a": sa["chain_id"],
                "experiment_b": sb["experiment_id"],
                "idea_b": sb["idea_id"],
                "chain_b": sb["chain_id"],
                "similarity": round(sim, 4),
                "mechanism_similarity": round(msim, 4),
                "quantitative_similarity": round(qsim, 4),
                "shared_mechanisms": shared_mechs,
                "shared_quantitative_traits": shared_quant,
            })

    all_pairs.sort(
        key=lambda x: (-x["similarity"], -x["mechanism_similarity"], x["experiment_a"], x["experiment_b"])
    )

    # Post-hoc positive control check (never influences scores or ordering)
    target_set = set(POSITIVE_CONTROL_PAIR)
    ctrl_rank: Optional[int] = None
    ctrl_sim: Optional[float] = None
    for idx, pair in enumerate(all_pairs, 1):
        if {pair["experiment_a"], pair["experiment_b"]} == target_set:
            ctrl_rank = idx
            ctrl_sim = pair["similarity"]
            break

    positive_control: Dict[str, Any] = {
        "pair": list(POSITIVE_CONTROL_PAIR),
        "detected": ctrl_rank is not None and ctrl_rank <= POSITIVE_CONTROL_MAX_RANK,
        "rank": ctrl_rank,
        "similarity": ctrl_sim,
        "max_expected_rank": POSITIVE_CONTROL_MAX_RANK,
    }
    return all_pairs[:top_k], positive_control


def discover_opportunity_leads(
    catalog: Dict[str, Any],
    audits: List[Dict[str, Any]],
    signatures: List[Dict[str, Any]],
    nodes: List[Dict[str, Any]],
    top_k: int = 10,
) -> Tuple[List[Dict[str, Any]], int]:
    """Rank deterministic research opportunity leads for IDEA-029+."""
    num_nodes = len(nodes)
    prim_df: Counter[str] = Counter()
    for n in nodes:
        seen = {
            ref["target"]
            for ref in n.get("c_min_refs", [])
            if str(ref.get("target", "")).startswith("PRIM:")
        }
        for p in seen:
            prim_df[p] += 1
    prim_idf: Dict[str, float] = {p: _idf(num_nodes, c) for p, c in prim_df.items()}
    max_prim_idf = max(prim_idf.values()) if prim_idf else 1.0

    sig_by_exp = {s["experiment_id"]: s for s in signatures}
    mech_counts: Dict[str, Counter[str]] = defaultdict(Counter)
    mech_pos_chains: Dict[str, Set[str]] = defaultdict(set)
    mech_all_chains: Dict[str, Set[str]] = defaultdict(set)
    mech_best_ablation: Dict[str, float] = defaultdict(float)

    for audit in audits:
        eid = audit["experiment_id"]
        cid = audit["chain_id"]
        collapse = sig_by_exp.get(eid, {}).get("quantitative_features", {}).get("ablation_collapse")
        for v in audit.get("mechanism_verdicts", []):
            mid = str(v.get("mechanism_id", "")).strip()
            status = str(v.get("status", "")).strip()
            if not mid:
                continue
            mech_counts[mid][status] += 1
            mech_all_chains[mid].add(cid)
            if status in ("VALIDATED", "NEW_MECHANISM"):
                mech_pos_chains[mid].add(cid)
                if _is_real_number(collapse):
                    mech_best_ablation[mid] = max(mech_best_ablation[mid], float(collapse))

    leads: List[Dict[str, Any]] = []

    # (a) Single-domain candidate mechanisms needing a 2nd independent domain for Lean 4
    for mech in catalog.get("mechanisms", []):
        mid = mech.get("id", "")
        if mech.get("layer") != "candidate_mechanism":
            continue
        cnt = mech_counts.get(mid, Counter())
        pos_chains = sorted(mech_pos_chains.get(mid, set()))
        if len(pos_chains) == 1 and cnt.get("DISMISSED", 0) == 0:
            has_lean_ref = 1 if mech.get("lean_refs") else 0
            pos_count = cnt.get("VALIDATED", 0) + cnt.get("NEW_MECHANISM", 0)
            best_abl = mech_best_ablation.get(mid, 0.0)
            score = round(0.84 + 0.05 * has_lean_ref + min(0.06, 0.03 * pos_count) + 0.02 * best_abl, 4)
            leads.append({
                "category": "single_domain_lean_candidate",
                "target": mid,
                "score": score,
                "title": mech.get("name", mid),
                "chains": pos_chains,
                "evidence_counts": dict(sorted(cnt.items())),
                "rationale": (
                    f"Validated/surfaced in 1 domain ({pos_chains[0]}) with 0 dismissals "
                    f"(lean_anchor={bool(has_lean_ref)}, best_ablation={best_abl:.2f}); "
                    f"needs a 2nd independent domain to qualify for Lean 4 promotion."
                ),
            })

    # (b) High-tension mechanisms (VALIDATED + REFINED/DISMISSED)
    for mech in catalog.get("mechanisms", []):
        mid = mech.get("id", "")
        if mech.get("layer") == "meta_axiom":
            continue
        cnt = mech_counts.get(mid, Counter())
        v_n = cnt.get("VALIDATED", 0)
        r_n = cnt.get("REFINED", 0)
        d_n = cnt.get("DISMISSED", 0)
        tension_n = r_n + d_n
        if v_n > 0 and tension_n > 0:
            total = v_n + tension_n
            balance = 4.0 * (v_n / total) * (tension_n / total)
            chains = sorted(mech_all_chains.get(mid, set()))
            n_chains = len(chains)
            score = round(
                0.55
                + 0.15 * balance
                + 0.12 * min(1.0, tension_n / 5.0)
                + 0.10 * min(1.0, n_chains / 5.0)
                + (0.04 if d_n > 0 else 0.0),
                4,
            )
            leads.append({
                "category": "high_tension_mechanism",
                "target": mid,
                "score": score,
                "title": mech.get("name", mid),
                "chains": chains,
                "evidence_counts": dict(sorted(cnt.items())),
                "rationale": (
                    f"High theoretical tension across {n_chains} domain(s): "
                    f"VALIDATED={v_n}, REFINED={r_n}, DISMISSED={d_n}. "
                    f"Needs a boundary-delimiting experiment or Lean formalization refinement."
                ),
            })

    # (c) Unbridged Tier-0 primitive pairs with no audited cross-chain experiment
    unbridged_pairs = discover_unbridged_primitive_pairs(nodes)
    chain_ids = sorted({n["chain_id"] for n in nodes})
    audited_bridges: Set[Tuple[str, str]] = set()
    for audit in audits:
        cid = audit.get("chain_id", "")
        text = " ".join([
            str(audit.get("title", "")),
            str(audit.get("ablation_summary", "")),
            json.dumps(audit.get("deep_thinking_reflection", {}), ensure_ascii=False),
        ])
        for other in chain_ids:
            if other != cid and re.search(rf"\b{re.escape(other)}-N\d+\b", text):
                a, b = sorted((cid, other))
                audited_bridges.add((a, b))

    for pair in unbridged_pairs:
        ca, cb = pair["chain_a"], pair["chain_b"]
        key = (ca, cb) if ca < cb else (cb, ca)
        if key in audited_bridges:
            continue
        shared = pair["shared_primitives"]
        mean_idf = sum(prim_idf.get(p, 1.0) for p in shared) / len(shared)
        score = round(0.65 + 0.12 * min(1.0, len(shared) / 2.0) + 0.12 * (mean_idf / max_prim_idf), 4)
        leads.append({
            "category": "unbridged_primitive_pair",
            "target": f"{ca}<->{cb}",
            "score": score,
            "title": f"Unbridged Tier-0 bridge {ca} <-> {cb} via {', '.join(shared)}",
            "chains": [ca, cb],
            "shared_primitives": shared,
            "rationale": (
                f"Chains {ca} and {cb} share {len(shared)} Tier-0 primitive(s) "
                f"({', '.join(shared)}, mean_idf={mean_idf:.2f}) with zero direct graph edges "
                f"or audited bridge experiments."
            ),
        })

    leads.sort(key=lambda x: (-x["score"], x["category"], x["target"]))
    return leads[:top_k], len(leads)


# ---------------------------------------------------------------------------
# C. Rendering (Markdown & Console)
# ---------------------------------------------------------------------------

def render_markdown(report: Dict[str, Any]) -> str:
    meta = report["meta"]
    ctrl = report["empirical_positive_control"]
    ctrl_status = "PASS" if ctrl["detected"] else "MISS"
    ctrl_rank = f"#{ctrl['rank']}" if ctrl["rank"] is not None else "not found"
    ctrl_sim = f"{ctrl['similarity']:.4f}" if ctrl["similarity"] is not None else "n/a"

    lines: List[str] = [
        "# ECIT Cross-Domain Pattern & Frontier Discovery Report (v2)",
        "",
        f"Generated deterministically (schema `{meta['schema_version']}`) from "
        f"`{meta['graph_path']}` ({meta['num_chains']} chains, {meta['num_nodes']} nodes), "
        f"`{meta['num_audits']}` theory audits, and `{meta['num_outlet_matched']}` matched outlet JSON files.",
        "",
        "## 1. Top Cross-Domain Structural Isomorphisms (IDF-Weighted, No Direct Edge)",
        "",
        "| Score | IDF Jaccard | IDF Cosine | Raw Overlap | Node A | Node B | Scale Gap | Shared Tags |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for iso in report["isomorphisms"]:
        tags = ", ".join(f"`{t['tag']}` ({t['idf']:.2f})" for t in iso["shared_tags"]) or "—"
        raw_str = f"{iso['raw_overlap_count']}/{iso['raw_union_count']} ({iso['raw_jaccard']:.2f})"
        lines.append(
            f"| {iso['score']:.4f} | {iso['idf_jaccard']:.3f} | {iso['idf_cosine']:.3f} | {raw_str} | "
            f"`{iso['node_a']}` ({iso['name_a']}) | `{iso['node_b']}` ({iso['name_b']}) | "
            f"{iso['scale_separation_decades']} dec | {tags} |"
        )

    lines.extend([
        "",
        "## 2. Cross-Domain Empirical Twins (`outlet/*.json` + `knowledge/audits/*`)",
        "",
        f"Internal positive control (`{ctrl['pair'][0]}` ↔ `{ctrl['pair'][1]}`): "
        f"**{ctrl_status}** (rank {ctrl_rank}, similarity {ctrl_sim}, expected top-{ctrl['max_expected_rank']}).",
        "",
        "| Sim | Mech | Quant | Experiment A | Experiment B | Shared Mechanisms | Shared Quant Traits |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for tw in report["cross_domain_empirical_twins"]:
        mechs = ", ".join(f"`{m}`" for m in tw["shared_mechanisms"]) or "—"
        quants = ", ".join(f"`{q}`" for q in tw["shared_quantitative_traits"]) or "—"
        lines.append(
            f"| {tw['similarity']:.4f} | {tw['mechanism_similarity']:.3f} | {tw['quantitative_similarity']:.3f} | "
            f"`{tw['experiment_a']}` ({tw['chain_a']}) | `{tw['experiment_b']}` ({tw['chain_b']}) | "
            f"{mechs} | {quants} |"
        )

    lines.extend([
        "",
        "## 3. Research Opportunity Leads (`IDEA-029+`)",
        "",
        "| Score | Category | Target | Chains | Rationale |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for lead in report["research_opportunity_leads"]:
        chains = ", ".join(lead["chains"])
        lines.append(
            f"| {lead['score']:.4f} | `{lead['category']}` | `{lead['target']}` | {chains} | {lead['rationale']} |"
        )

    lines.extend([
        "",
        "## 4. Largest Scale-Ladder Gaps",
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

    lines.extend(["", "## 5. Unbridged Chain Pairs Sharing Tier-0 Primitives", ""])
    if report["unbridged_primitive_pairs"]:
        for pair in report["unbridged_primitive_pairs"]:
            prims = ", ".join(f"`{p}`" for p in pair["shared_primitives"])
            lines.append(f"- `{pair['chain_a']}` <-> `{pair['chain_b']}` share {prims} without a direct cross-chain bridge.")
    else:
        lines.append("- All chain pairs sharing a Tier-0 primitive are already bridged.")

    lines.extend(["", "## 6. Twin Frontier-Break Motifs Across Primitives", ""])
    for fam, entries in report["frontier_analysis"]["shared_violation_families"].items():
        lines.append(f"- **{fam}**:")
        for e in entries:
            lines.append(f"  - `{e['primitive']}` ({', '.join(e['chains']) or 'unused'}): {e['condition']}")

    lines.extend(["", "## 7. Structural Hubs & Cross-Chain Bottlenecks", ""])
    for h in report["hub_audit"][:8]:
        lines.append(
            f"- `{h['node_id']}` ({h['name']}): in_degree={h['in_degree']}, "
            f"cross_chain_in={h['cross_chain_in']}, cross_chain_out={h['cross_chain_out']}"
        )
    return "\n".join(lines) + "\n"


def print_console_summary(report: Dict[str, Any]) -> None:
    meta = report["meta"]
    ctrl = report["empirical_positive_control"]
    print(
        f"[discover_ice_patterns] v2 chains={meta['num_chains']} nodes={meta['num_nodes']} "
        f"audits={meta['num_audits']} outlet_matched={meta['num_outlet_matched']} "
        f"isomorphisms={len(report['isomorphisms'])} "
        f"twins={len(report['cross_domain_empirical_twins'])} "
        f"leads={len(report['research_opportunity_leads'])}/{meta['total_opportunity_leads']} "
        f"unbridged_prim_pairs={len(report['unbridged_primitive_pairs'])} "
        f"open_frontier_breaks={len(report['frontier_analysis']['open_frontier_breaks'])}"
    )

    print("\nTop Cross-Domain Structural Isomorphisms (IDF-Weighted, No Direct Edge):")
    for idx, iso in enumerate(report["isomorphisms"], 1):
        tags = ", ".join(f"{t['tag']}({t['idf']:.2f})" for t in iso["shared_tags"])
        print(
            f"  {idx}. [{iso['score']:.4f}] {iso['node_a']} <-> {iso['node_b']} "
            f"(idf_j={iso['idf_jaccard']:.3f}, idf_cos={iso['idf_cosine']:.3f}, "
            f"raw={iso['raw_overlap_count']}/{iso['raw_union_count']}={iso['raw_jaccard']:.2f}, "
            f"dL={iso['scale_separation_decades']} dec, tags=[{tags}])"
        )

    ctrl_tag = "PASS" if ctrl["detected"] else "MISS"
    print(
        f"\nCross-Domain Empirical Twins (positive control exp16<->exp22: "
        f"{ctrl_tag}, rank={ctrl['rank']}, sim={ctrl['similarity']}):"
    )
    for idx, tw in enumerate(report["cross_domain_empirical_twins"], 1):
        print(
            f"  {idx}. [{tw['similarity']:.4f}] {tw['experiment_a']} [{tw['chain_a']}] <-> "
            f"{tw['experiment_b']} [{tw['chain_b']}] "
            f"(mech={tw['mechanism_similarity']:.3f}, quant={tw['quantitative_similarity']:.3f}, "
            f"M={tw['shared_mechanisms']}, Q={tw['shared_quantitative_traits']})"
        )

    print("\nResearch Opportunity Leads (IDEA-029+):")
    for idx, lead in enumerate(report["research_opportunity_leads"], 1):
        print(
            f"  {idx}. [{lead['score']:.4f}] ({lead['category']}) {lead['target']} "
            f"chains={lead['chains']} — {lead['title']}"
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


def main() -> None:
    _configure_stdio_utf8()

    parser = argparse.ArgumentParser(
        description="Discover cross-domain ICE structural isomorphisms (IDF), empirical twins, and research leads."
    )
    parser.add_argument("--graph", type=Path, default=DEFAULT_GRAPH, help="Path to wiki_ice_graph.json")
    parser.add_argument("--primitives", type=Path, default=DEFAULT_PRIMITIVES, help="Path to primitives.json")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG, help="Path to mechanisms_catalog.json")
    parser.add_argument("--audits-dir", type=Path, default=DEFAULT_AUDITS_DIR, help="Path to theory audits directory")
    parser.add_argument("--outlet-dir", type=Path, default=DEFAULT_OUTLET_DIR, help="Path to outlet directory")
    parser.add_argument("--top", type=int, default=8, help="Number of top items per discovery ranking")
    parser.add_argument("--json", action="store_true", help="Emit JSON report to stdout (or to --out if provided)")
    parser.add_argument("--out", type=Path, default=None, help="Output path (JSON when --json or non-.md suffix, else Markdown)")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write JSON report (CI Gate 3)")
    parser.add_argument("--markdown-out", type=Path, default=None, help="Optional path to write Markdown report (CI Gate 3)")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail (exit != 0) if any JSON/audit is corrupt or if positive control exp16<->exp22 is not detected.",
    )
    args = parser.parse_args()

    errors: List[str] = []
    if not args.graph.exists():
        print(f"[discover_ice_patterns] ERROR: graph not found at {args.graph.as_posix()}", file=sys.stderr)
        sys.exit(1)
    if not args.primitives.exists():
        print(f"[discover_ice_patterns] ERROR: primitives not found at {args.primitives.as_posix()}", file=sys.stderr)
        sys.exit(1)

    graph = _load_json_safe(args.graph, errors)
    primitives = _load_json_safe(args.primitives, errors)
    catalog = _load_json_safe(args.catalog, errors) if args.catalog.exists() else {"mechanisms": []}
    if not args.catalog.exists():
        errors.append(f"catalog not found: {args.catalog.as_posix()}")

    if graph is None or primitives is None:
        for err in errors:
            print(f"[discover_ice_patterns] ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    if catalog is None:
        catalog = {"mechanisms": []}

    audits = load_audits(args.audits_dir, errors)
    outlet_index, num_outlet_files = load_outlet_index(args.outlet_dir, errors)

    nodes = graph.get("nodes", [])
    chains = graph.get("chains", [])

    isomorphisms, tag_idf_weights = discover_isomorphisms(nodes, top_k=args.top)
    signatures, mech_idf, quant_idf = build_empirical_signatures(audits, outlet_index)
    empirical_twins, positive_control = discover_empirical_twins(signatures, top_k=args.top)
    opportunity_leads, total_leads = discover_opportunity_leads(
        catalog, audits, signatures, nodes, top_k=args.top
    )
    num_outlet_matched = sum(1 for s in signatures if s["outlet_path"] is not None)

    report: Dict[str, Any] = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "graph_path": args.graph.as_posix(),
            "primitives_path": args.primitives.as_posix(),
            "catalog_path": args.catalog.as_posix(),
            "audits_dir": args.audits_dir.as_posix(),
            "outlet_dir": args.outlet_dir.as_posix(),
            "num_chains": len(chains),
            "num_nodes": len(nodes),
            "num_audits": len(audits),
            "num_outlet_files": num_outlet_files,
            "num_outlet_matched": num_outlet_matched,
            "total_opportunity_leads": total_leads,
            "validation_errors": list(errors),
        },
        "tag_idf_weights": tag_idf_weights,
        "mechanism_idf_weights": {k: round(v, 4) for k, v in sorted(mech_idf.items())},
        "quantitative_idf_weights": {k: round(v, 4) for k, v in sorted(quant_idf.items())},
        "isomorphisms": isomorphisms,
        "empirical_positive_control": positive_control,
        "empirical_signatures": [
            {
                "experiment_id": s["experiment_id"],
                "idea_id": s["idea_id"],
                "chain_id": s["chain_id"],
                "outlet_matched": s["outlet_path"] is not None,
                "outlet_path": s["outlet_path"],
                "verdicts": s["verdicts"],
                "quantitative_features": s["quantitative_features"],
            }
            for s in signatures
        ],
        "cross_domain_empirical_twins": empirical_twins,
        "research_opportunity_leads": opportunity_leads,
        "scale_gaps": discover_scale_gaps(nodes, top_k=5),
        "unbridged_primitive_pairs": discover_unbridged_primitive_pairs(nodes),
        "frontier_analysis": discover_frontier_twins(primitives, nodes),
        "hub_audit": compute_hub_audit(nodes),
    }

    json_text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    md_text = render_markdown(report)

    if args.json_out:
        _write_lf(args.json_out, json_text)
    if args.markdown_out:
        _write_lf(args.markdown_out, md_text)

    if args.out:
        if args.json or args.out.suffix.lower() != ".md":
            _write_lf(args.out, json_text)
        else:
            _write_lf(args.out, md_text)

    if errors:
        for err in errors:
            print(f"[discover_ice_patterns] ERROR: {err}", file=sys.stderr)

    strict_failed = False
    if args.strict:
        if errors:
            strict_failed = True
        if not positive_control["detected"]:
            print(
                f"[discover_ice_patterns] STRICT FAIL: positive control "
                f"{positive_control['pair'][0]} <-> {positive_control['pair'][1]} "
                f"not detected in top {positive_control['max_expected_rank']} "
                f"(rank={positive_control['rank']}, sim={positive_control['similarity']})",
                file=sys.stderr,
            )
            strict_failed = True

    if args.json and not args.out:
        sys.stdout.write(json_text)
    elif not args.json:
        print_console_summary(report)

    if strict_failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
