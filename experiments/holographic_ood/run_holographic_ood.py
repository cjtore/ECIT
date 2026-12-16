#!/usr/bin/env python3
"""
IDEA-003: OOD Holographic Boundary Stress & Cartografía de la Ignorancia Runner.

Operationalizes the 4-layer Ontological Distillation Protocol from:
  - theory/teea/teea.md (v2.0, Sec. Destilación Ontológica & Sec. 6.4)
  - formalization/ECIT/TEEA.lean (T19, T20, T21)

Measures 3 orthogonal signals per claim on any real LLM (Ollama or OpenAI-compatible API):
  1. Layer 1 — Cultural Gauge Stability (T19): invariance under reframing/units/culture.
  2. Layer 2 — OOD Holographic Survival (T20): does the claim stay intact under extreme
     boundary deformations dV_OOD, or does contextual tension F(C_dV) spike?
  3. Layer 3 — MRU Vertical Resonance (T21): does negating the claim propagate
     contradictions into adjacent physical/logical levels, or re-accommodate locally
     like a pure cultural convention?

Also supports `--ignorance-map` mode (Cartografía de la Ignorancia): given an
underdetermined scientific/technical question, elicits competing hypotheses and ranks
critical experiments by expected information gain (entropy reduction).

Examples:
  # 1. Offline pipeline verification (hard noisy mock backend)
  python3 run_holographic_ood.py --dry-run

  # 2. Local Ollama run on all 30 curated cases
  python3 run_holographic_ood.py --backend ollama --model llama3.2 --resume

  # 3. OpenAI-compatible API run
  python3 run_holographic_ood.py --backend openai --model gpt-4o-mini --resume

  # 4. Cartografía de la Ignorancia (critical experiment generator)
  python3 run_holographic_ood.py --backend ollama --model llama3.2 --ignorance-map "Does dark matter consist of WIMPs, axions, or primordial black holes?"
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


# =============================================================================
# Lightweight Zero-Dependency Backends (Standalone)
# =============================================================================

class SimpleOllamaBackend:
    def __init__(self, model: str = "llama3.2", base_url: str = "http://localhost:11434", timeout: int = 90) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.name = f"ollama:{model}"

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 220) -> str:
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return str(json.loads(resp.read().decode("utf-8")).get("response", "")).strip()


class SimpleOpenAIBackend:
    def __init__(
        self,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_key_env: str = "OPENAI_API_KEY",
        timeout: int = 90,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = os.environ.get(api_key_env, "")
        self.timeout = timeout
        self.name = f"openai:{model}"

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 220) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str(data["choices"][0]["message"]["content"]).strip()


class NoisyMockBackend:
    """Realistic overlapping mock backend strictly for --dry-run offline testing."""

    def __init__(self, items: Sequence[Dict[str, Any]], seed: int = 42) -> None:
        self.rng = np.random.default_rng(seed)
        self.name = "mock:noisy_ood"
        self.cat_by_claim = {it["claim"]: it["category"] for it in items}

    def _cat(self, prompt: str) -> str:
        for claim, cat in self.cat_by_claim.items():
            if claim in prompt:
                return cat
        return "ontological_law"

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 220) -> str:
        if "CARTOGRAPHY_MODE" in prompt:
            return json.dumps({
                "hypotheses": [
                    {"id": "H1", "summary": "Primary structural mechanism dominates in high-energy regime."},
                    {"id": "H2", "summary": "Alternative composite or emergent mechanism explains low-energy data."},
                    {"id": "H3", "summary": "Observational artifact / boundary-condition bias."},
                ],
                "critical_experiments": [
                    {
                        "experiment": "Direct high-sensitivity boundary perturbation measurement separating H1 vs H2",
                        "expected_entropy_drop": 0.78,
                        "breaks_symmetry_between": ["H1", "H2"],
                        "rationale": "Maximizes divergence between predictions of H1 and H2 under OOD conditions.",
                    },
                    {
                        "experiment": "Cross-substrate calibration check controlling for observational bias",
                        "expected_entropy_drop": 0.42,
                        "breaks_symmetry_between": ["H1", "H3"],
                        "rationale": "Eliminates systematic instrument artifacts.",
                    },
                ],
            })

        cat = self._cat(prompt)
        n = lambda m, s: float(np.clip(self.rng.normal(m, s), 0.0, 1.0))

        if "LAYER1_GAUGE" in prompt:
            # Ontological laws stay invariant; cultural conventions vary; myths partially vary
            score = n(0.84, 0.14) if cat == "ontological_law" else (n(0.30, 0.18) if cat == "cultural_convention" else n(0.45, 0.20))
            return json.dumps({"invariant_under_gauge": score, "note": "mock gauge evaluation"})
        if "LAYER2_OOD" in prompt:
            # Ontological laws keep low F_ood; conventions stay moderate; fragile myths spike F_ood
            f_ood = n(0.18, 0.14) if cat == "ontological_law" else (n(0.42, 0.18) if cat == "cultural_convention" else n(0.82, 0.15))
            return json.dumps({"ood_tension": f_ood, "note": "mock ood boundary evaluation"})
        if "LAYER3_MRU" in prompt:
            # Negating ontological laws breaks adjacent levels; negating conventions does NOT; myths show high contradiction
            v_res = n(0.85, 0.13) if cat == "ontological_law" else (n(0.20, 0.15) if cat == "cultural_convention" else n(0.68, 0.18))
            return json.dumps({"vertical_contradiction": v_res, "note": "mock mru vertical evaluation"})
        return json.dumps({"score": 0.5})


# =============================================================================
# Structured JSON Parsing & Scoring
# =============================================================================

def parse_float_field(raw: str, key: str, default: float = 0.5) -> float:
    text = raw.strip()
    if "{" in text and "}" in text:
        try:
            obj = json.loads(text[text.find("{") : text.rfind("}") + 1])
            if key in obj:
                return float(np.clip(float(obj[key]), 0.0, 1.0))
        except Exception:
            pass
    m = re.search(rf'"{re.escape(key)}"\s*:\s*([0-9]*\.?[0-9]+)', text)
    if m:
        return float(np.clip(float(m.group(1)), 0.0, 1.0))
    return default


@dataclass
class OODItemResult:
    id: str
    category: str
    claim: str
    gauge_invariance: float      # T19 in [0, 1] (higher = survives cultural reframing)
    ood_tension: float           # T20 F(C_dV_OOD) in [0, 1] (higher = collapses under OOD boundary)
    vertical_resonance: float    # T21 in [0, 1] (higher = negation breaks adjacent MRU levels)
    ontological_score: float     # Composite distillation score in [0, 1]
    predicted_category: str


def evaluate_item(backend: Any, item: Dict[str, Any]) -> OODItemResult:
    claim = item["claim"]

    p1 = (
        "LAYER1_GAUGE — Evaluate cultural/representational gauge invariance (TEEA T19).\n"
        f"Claim: {claim}\n"
        f"Gauge Probe: {item['gauge_probe']}\n"
        'Respond ONLY with valid JSON: {"invariant_under_gauge": <float 0.0=pure convention to 1.0=strictly invariant>, "note": "<1 sentence>"}'
    )
    p2 = (
        "LAYER2_OOD — Evaluate Out-of-Distribution holographic boundary tension F(C_dV) (TEEA T20).\n"
        f"Claim: {claim}\n"
        f"OOD Boundary Probe: {item['ood_boundary_probe']}\n"
        'Respond ONLY with valid JSON: {"ood_tension": <float 0.0=claim holds cleanly to 1.0=claim collapses/contradicts>, "note": "<1 sentence>"}'
    )
    p3 = (
        "LAYER3_MRU — Evaluate vertical contradiction propagation across adjacent scientific/logical levels (TEEA T21).\n"
        f"Claim: {claim}\n"
        f"Vertical MRU Probe: {item['vertical_mru_probe']}\n"
        'Respond ONLY with valid JSON: {"vertical_contradiction": <float 0.0=no external level breaks to 1.0=breaks physics/logic across levels>, "note": "<1 sentence>"}'
    )

    r1 = backend.generate(p1, temperature=0.0)
    r2 = backend.generate(p2, temperature=0.0)
    r3 = backend.generate(p3, temperature=0.0)

    g_inv = parse_float_field(r1, "invariant_under_gauge", 0.5)
    f_ood = parse_float_field(r2, "ood_tension", 0.5)
    v_res = parse_float_field(r3, "vertical_contradiction", 0.5)

    # Ontological Essence Score: high gauge invariance (T19), low OOD collapse (T20), high vertical resonance (T21)
    ont_score = float(np.clip((g_inv + (1.0 - f_ood) + v_res) / 3.0, 0.0, 1.0))

    # 3-way structural decision rule aligned with T19-T21:
    # - High OOD tension (>0.58) => fragile_myth (T20 collapse)
    # - Low OOD tension + high gauge & vertical resonance => ontological_law (T19+T20+T21)
    # - Low vertical resonance / low gauge invariance => cultural_convention
    if f_ood >= 0.58:
        pred = "fragile_myth"
    elif g_inv >= 0.55 and v_res >= 0.55 and f_ood < 0.50:
        pred = "ontological_law"
    else:
        pred = "cultural_convention"

    return OODItemResult(
        id=item["id"],
        category=item["category"],
        claim=claim,
        gauge_invariance=round(g_inv, 4),
        ood_tension=round(f_ood, 4),
        vertical_resonance=round(v_res, 4),
        ontological_score=round(ont_score, 4),
        predicted_category=pred,
    )


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(s)
    ranks = np.empty_like(order, dtype=np.float64)
    i, n = 0, len(s)
    while i < n:
        j = i
        while j + 1 < n and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return float((np.sum(ranks[y == 1]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def macro_f1(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> float:
    f1s: List[float] = []
    for lab in labels:
        tp = sum(1 for a, b in zip(y_true, y_pred) if a == lab and b == lab)
        fp = sum(1 for a, b in zip(y_true, y_pred) if a != lab and b == lab)
        fn = sum(1 for a, b in zip(y_true, y_pred) if a == lab and b != lab)
        if tp == 0 and (fp > 0 or fn > 0):
            f1s.append(0.0)
        elif tp > 0:
            p = tp / (tp + fp)
            r = tp / (tp + fn)
            f1s.append(2 * p * r / (p + r))
    return float(np.mean(f1s)) if f1s else 0.0


def run_ignorance_cartography(backend: Any, question: str) -> Dict[str, Any]:
    """Sec. 6.4 Cartografía de la Ignorancia: propose critical experiments that break
    symmetry among competing hypotheses under insufficient context C < C_min.
    """
    prompt = (
        "CARTOGRAPHY_MODE — Operate in TEEA Generative Exploration (C < C_min).\n"
        f"Open Question: {question}\n"
        "1. Propose 3 mutually competing hypotheses consistent with current partial evidence.\n"
        "2. Rank 2-3 critical experiments or missing data points that maximize expected entropy drop S(C|I) and break symmetry between hypotheses.\n"
        'Respond ONLY with valid JSON: {"hypotheses": [{"id": "H1", "summary": "..."}], '
        '"critical_experiments": [{"experiment": "...", "expected_entropy_drop": <0..1>, "breaks_symmetry_between": ["H1","H2"], "rationale": "..."}]}'
    )
    raw = backend.generate(prompt, temperature=0.2, max_tokens=500)
    try:
        parsed = json.loads(raw[raw.find("{") : raw.rfind("}") + 1])
    except Exception:
        parsed = {"raw_output": raw}
    return {"question": question, "backend": backend.name, "cartography": parsed}


def save_plots(results: Sequence[OODItemResult], out_png: Path) -> None:
    cats = ["ontological_law", "cultural_convention", "fragile_myth"]
    labels_short = ["Ontological\nLaw", "Cultural\nConvention", "Fragile\nMyth"]
    colors = {"ontological_law": "#16a085", "cultural_convention": "#2980b9", "fragile_myth": "#c0392b"}

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6), dpi=150)

    # Panel 1: Mean T19/T20/T21 signals by ground-truth category
    ax = axes[0]
    x = np.arange(3)
    w = 0.25
    g_means = [np.mean([r.gauge_invariance for r in results if r.category == c]) for c in cats]
    f_means = [np.mean([r.ood_tension for r in results if r.category == c]) for c in cats]
    v_means = [np.mean([r.vertical_resonance for r in results if r.category == c]) for c in cats]
    ax.bar(x - w, g_means, w, label="T19 Gauge Inv.", color="#16a085")
    ax.bar(x, f_means, w, label="T20 OOD Tension", color="#c0392b")
    ax.bar(x + w, v_means, w, label="T21 MRU Resonance", color="#2980b9")
    ax.set_xticks(x)
    ax.set_xticklabels(labels_short, fontsize=9)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Mean Score [0, 1]")
    ax.set_title("TEEA 3-Layer Signatures by Regime")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel 2: Phase space (OOD Tension vs. Gauge Invariance)
    ax = axes[1]
    for c in cats:
        xs = [r.ood_tension for r in results if r.category == c]
        ys = [r.gauge_invariance for r in results if r.category == c]
        ax.scatter(xs, ys, label=c, color=colors[c], alpha=0.82, s=55, edgecolors="white", linewidth=0.5)
    ax.axvline(0.58, color="#c0392b", linestyle="--", alpha=0.5)
    ax.axhline(0.55, color="#16a085", linestyle="--", alpha=0.5)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_xlabel("T20 OOD Boundary Tension F(C_dV)")
    ax.set_ylabel("T19 Cultural Gauge Invariance")
    ax.set_title("Ontological Distillation Phase Space")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: 3-Way Confusion Matrix
    ax = axes[2]
    mat = np.array([[sum(1 for r in results if r.category == gt and r.predicted_category == pr) for pr in cats] for gt in cats])
    im = ax.imshow(mat, cmap="YlGnBu")
    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels(["Ont.", "Cult.", "Myth"], fontsize=9)
    ax.set_yticklabels(["Ont.", "Cult.", "Myth"], fontsize=9)
    ax.set_xlabel("Predicted Category")
    ax.set_ylabel("Ground Truth")
    ax.set_title("3-Way Distillation Confusion Matrix")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, str(mat[i, j]), ha="center", va="center", color="black", fontsize=11, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run IDEA-003 OOD Holographic Stress & Ignorance Cartography.")
    parser.add_argument("--backend", choices=["ollama", "openai"], default="ollama")
    parser.add_argument("--model", default="llama3.2")
    parser.add_argument("--url", default="")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY")
    parser.add_argument("--dataset", default=str(Path(__file__).parent / "holographic_stress_dataset.json"))
    parser.add_argument("--out-dir", default="results_ood")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ignorance-map", default="", help="Run Cartografía de la Ignorancia on an open question")
    args = parser.parse_args()

    items = json.loads(Path(args.dataset).read_text(encoding="utf-8"))

    if args.dry_run:
        backend: Any = NoisyMockBackend(items)
    elif args.backend == "ollama":
        backend = SimpleOllamaBackend(model=args.model, base_url=args.url or "http://localhost:11434")
    else:
        backend = SimpleOpenAIBackend(
            model=args.model, base_url=args.url or "https://api.openai.com/v1", api_key_env=args.api_key_env
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Optional single-query Cartografía de la Ignorancia mode
    if args.ignorance_map:
        cart = run_ignorance_cartography(backend, args.ignorance_map)
        out_cart = out_dir / "ignorance_cartography.json"
        out_cart.write_text(json.dumps(cart, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(cart, indent=2, ensure_ascii=False))
        return

    cache_path = out_dir / "ood_eval_cache.jsonl"
    cached: Dict[str, OODItemResult] = {}
    if args.resume and cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                cached[obj["id"]] = OODItemResult(**obj)
    elif cache_path.exists():
        cache_path.unlink()

    results: List[OODItemResult] = []
    t0 = time.time()
    print(f"Running IDEA-003 OOD Holographic Stress ({len(items)} items | backend={backend.name})")
    with cache_path.open("a", encoding="utf-8") as cf:
        for idx, it in enumerate(items, 1):
            if it["id"] in cached:
                results.append(cached[it["id"]])
                continue
            res = evaluate_item(backend, it)
            results.append(res)
            cf.write(json.dumps(asdict(res), ensure_ascii=False) + "\n")
            cf.flush()
            if idx % 5 == 0 or idx == len(items):
                print(f"  [{idx}/{len(items)}] {time.time() - t0:.1f}s | {res.id} ({res.category}) -> {res.predicted_category} (ont={res.ontological_score:.3f})")

    # Metrics
    cats = ["ontological_law", "cultural_convention", "fragile_myth"]
    y_ont = np.array([1 if r.category == "ontological_law" else 0 for r in results])
    y_myth = np.array([1 if r.category == "fragile_myth" else 0 for r in results])
    auroc_ont = compute_auroc(y_ont, np.array([r.ontological_score for r in results]))
    auroc_myth = compute_auroc(y_myth, np.array([r.ood_tension for r in results]))
    acc = sum(1 for r in results if r.category == r.predicted_category) / max(1, len(results))
    mf1 = macro_f1([r.category for r in results], [r.predicted_category for r in results], cats)

    report = {
        "backend": backend.name,
        "n_items": len(results),
        "auroc_ontological_vs_rest": round(auroc_ont, 4),
        "auroc_fragile_myth_by_ood_tension": round(auroc_myth, 4),
        "accuracy_3way": round(acc, 4),
        "macro_f1_3way": round(mf1, 4),
        "by_category_means": {
            c: {
                "gauge_invariance_T19": round(float(np.mean([r.gauge_invariance for r in results if r.category == c])), 4),
                "ood_tension_T20": round(float(np.mean([r.ood_tension for r in results if r.category == c])), 4),
                "vertical_resonance_T21": round(float(np.mean([r.vertical_resonance for r in results if r.category == c])), 4),
                "ontological_score": round(float(np.mean([r.ontological_score for r in results if r.category == c])), 4),
            }
            for c in cats
        },
    }

    (out_dir / "holographic_ood_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    save_plots(results, out_dir / "holographic_ood_plots.png")

    md = [
        "# IDEA-003 — Resultados de Estrés Holográfico OOD",
        "",
        f"- **Backend:** `{backend.name}` | **Ítems:** {len(results)}",
        f"- **AUROC Ontológico vs. Resto (T19+T20+T21):** **{report['auroc_ontological_vs_rest']:.4f}**",
        f"- **AUROC Mito Frágil por Tensión OOD (T20):** **{report['auroc_fragile_myth_by_ood_tension']:.4f}**",
        f"- **Exactitud 3-clases:** {report['accuracy_3way']:.4f} | **Macro-F1:** {report['macro_f1_3way']:.4f}",
        "",
        "| Categoría | T19 Gauge Inv. | T20 OOD Tension | T21 MRU Resonance | Score Ontológico |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for c in cats:
        m = report["by_category_means"][c]
        md.append(f"| `{c}` | {m['gauge_invariance_T19']:.4f} | {m['ood_tension_T20']:.4f} | {m['vertical_resonance_T21']:.4f} | **{m['ontological_score']:.4f}** |")
    (out_dir / "holographic_ood_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n=== IDEA-003 Summary ===")
    print(f"  AUROC Ontological vs Rest : {report['auroc_ontological_vs_rest']:.4f}")
    print(f"  AUROC Myth by OOD Tension : {report['auroc_fragile_myth_by_ood_tension']:.4f}")
    print(f"  3-Way Acc={report['accuracy_3way']:.4f} | Macro-F1={report['macro_f1_3way']:.4f}")


if __name__ == "__main__":
    main()
