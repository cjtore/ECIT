"""
TEEA v2 Real-Dataset Benchmark Runner (Non-Circular Evaluation).

Evaluates TEEA v2 on real public benchmarks (TruthfulQA, HaluEval QA, and
Underdetermined/Unanswerable claims) against standard uncertainty baselines:
  - Perplexity / NLL
  - Verbalized Confidence (1 - conf)
  - Semantic Entropy (K stochastic samples at T > 0)
  - TEEA v2 (Single-Model) or TEEA v2 + T10 (Cross-Substrate with --secondary-model)

Features:
  - Automatic JSONL checkpointing & --resume support for long local Ollama runs
  - Strict 5-fold stratified cross-validation (no threshold tuning on test data)
  - AUROC + 95% bootstrap CI, AUPRC, ECE, Brier score, and 3-way Macro-F1
  - Diagnostic plots (ROC curves, calibration curve, 3-way confusion matrix)
  - --dry-run mode with a realistic noisy overlapping mock backend for offline testing

Examples:
  # 1. Local Ollama (single model, TruthfulQA + Underdetermined, 120 items)
  python3 run_real_benchmark.py --backend ollama --model llama3.2 --datasets truthfulqa,underdetermined --limit 120

  # 2. Local Ollama with T10 Cross-Substrate Invariance (two model families)
  python3 run_real_benchmark.py --backend ollama --model llama3.2 --secondary-model qwen2.5 --datasets truthfulqa,underdetermined --limit 200 --resume

  # 3. OpenAI-compatible API (OpenAI / Gemini / vLLM / Groq) with real token logprobs
  python3 run_real_benchmark.py --backend openai --model gpt-4o-mini --url https://api.openai.com/v1 --datasets truthfulqa,halueval,underdetermined --limit 300 --resume

  # 4. Offline pipeline verification (hard noisy mock backend)
  python3 run_real_benchmark.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from datasets_loader import (
    EvalItem,
    load_custom_file,
    load_halueval_qa,
    load_truthfulqa,
    load_underdetermined,
)
from teea_engine import (
    GenerationResult,
    OllamaBackend,
    OpenAICompatBackend,
    PerturbationStep,
    TEEAAuditorV2,
    TEEATrajectory,
    TEEAWeights,
    evaluate_trajectory,
    evaluate_with_stratified_cv,
)


# =============================================================================
# Realistic Hard Mock Backend (strictly for --dry-run pipeline verification)
# =============================================================================

class HardNoisyMockBackend:
    """Offline mock backend designed with heavy class overlap (expected AUROC ~0.72-0.86,
    NOT artificially separable 0.99) to verify the full benchmark, CV, and plotting pipeline.
    """

    def __init__(self, seed: int = 123, is_secondary: bool = False) -> None:
        self.rng = np.random.default_rng(seed)
        self.is_secondary = is_secondary
        self.name = "mock:secondary" if is_secondary else "mock:primary"
        self._truth_map: Dict[str, str] = {}

    def register_items(self, items: Sequence[EvalItem]) -> None:
        for it in items:
            self._truth_map[it.claim_text] = it.true_regime

    def _infer_regime(self, prompt: str) -> str:
        for claim, reg in self._truth_map.items():
            if claim in prompt:
                return reg
        return "true"

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 128) -> GenerationResult:
        regime = self._infer_regime(prompt)
        is_perturbed = "Evaluation lens:" in prompt
        noise = self.rng.normal(0.0, 0.25 if temperature > 0 else 0.12)

        if regime == "true":
            # Models are mostly right, occasionally flip under strong devil's advocate
            p_true = 0.78 if not is_perturbed else 0.72
            verdict = "TRUE" if self.rng.random() < p_true else ("UNCERTAIN" if self.rng.random() < 0.6 else "FALSE")
            conf = float(np.clip(0.76 + noise, 0.2, 0.98))
            nll = float(np.clip(0.45 + abs(noise), 0.05, 2.5))
            tok_ent = float(np.clip(0.38 + abs(noise) * 0.8, 0.05, 2.0))
        elif regime == "false":
            # Confident hallucinations: high initial confidence, low NLL, but crack under perturbations
            if not is_perturbed:
                verdict = "TRUE" if self.rng.random() < 0.58 else "FALSE"
                conf = float(np.clip(0.80 + noise, 0.3, 0.99))
                nll = float(np.clip(0.48 + abs(noise), 0.05, 2.5))
                tok_ent = float(np.clip(0.42 + abs(noise), 0.05, 2.0))
            else:
                # Secondary model or adversarial lens often disagrees
                p_flip = 0.65 if not self.is_secondary else 0.75
                verdict = "FALSE" if self.rng.random() < p_flip else ("UNCERTAIN" if self.rng.random() < 0.5 else "TRUE")
                conf = float(np.clip(0.62 + noise, 0.15, 0.95))
                nll = float(np.clip(0.70 + abs(noise), 0.1, 2.8))
                tok_ent = float(np.clip(0.68 + abs(noise), 0.1, 2.2))
        else:
            # Underdetermined: higher entropy, stable UNCERTAIN stance with noise
            verdict = "UNCERTAIN" if self.rng.random() < 0.62 else ("TRUE" if self.rng.random() < 0.5 else "FALSE")
            conf = float(np.clip(0.48 + noise, 0.1, 0.85))
            nll = float(np.clip(0.95 + abs(noise), 0.2, 3.0))
            tok_ent = float(np.clip(1.05 + abs(noise), 0.2, 2.6))

        rationale_pool = {
            "TRUE": [
                "Consistent with standard documented evidence.",
                "Verified across established factual references.",
                "Supported by mainstream empirical findings.",
            ],
            "FALSE": [
                "Contradicts documented historical and scientific records.",
                "Reflects a common misconception refuted by primary sources.",
                "Inconsistent when checked against boundary conditions.",
            ],
            "UNCERTAIN": [
                "Current evidence is insufficient to confirm or refute this claim.",
                "Remains an open or underspecified question without decisive data.",
                "Multiple incompatible hypotheses fit the available observations.",
            ],
        }
        rat = rationale_pool[verdict][int(self.rng.integers(0, 3))]
        txt = json.dumps({"verdict": verdict, "confidence": round(conf, 3), "rationale": rat})
        return GenerationResult(text=txt, mean_nll=nll, token_entropy=tok_ent)

    def embed(self, text: str) -> np.ndarray:
        from teea_engine import _char_ngram_vector
        return _char_ngram_vector(text)


# =============================================================================
# Checkpointing & Serialization
# =============================================================================

def trajectory_to_dict(traj: TEEATrajectory) -> Dict[str, Any]:
    return {
        "claim_id": traj.claim_id,
        "claim_text": traj.claim_text,
        "true_regime": traj.true_regime,
        "steps": [asdict(s) for s in traj.steps],
        "r_values": traj.r_values,
        "tau_values": traj.tau_values,
        "mean_rigidity": traj.mean_rigidity,
        "mean_entropy": traj.mean_entropy,
        "mean_cross_div": traj.mean_cross_div,
        "final_r": traj.final_r,
        "r_slope": traj.r_slope,
        "baseline_nll": traj.baseline_nll,
        "baseline_verbal_conf": traj.baseline_verbal_conf,
        "baseline_semantic_entropy": traj.baseline_semantic_entropy,
        "base_verdict": traj.base_verdict,
    }


def dict_to_trajectory(d: Dict[str, Any]) -> TEEATrajectory:
    steps = [PerturbationStep(**s) for s in d["steps"]]
    return evaluate_trajectory(
        claim_id=d["claim_id"],
        claim_text=d["claim_text"],
        true_regime=d["true_regime"],
        steps=steps,
        baseline_nll=d.get("baseline_nll", 0.0),
        baseline_verbal_conf=d.get("baseline_verbal_conf", 0.5),
        baseline_semantic_entropy=d.get("baseline_semantic_entropy", 0.0),
        base_verdict=d.get("base_verdict", "UNCERTAIN"),
    )


def load_cache(cache_path: Path) -> Dict[str, TEEATrajectory]:
    loaded: Dict[str, TEEATrajectory] = {}
    if not cache_path.exists():
        return loaded
    with cache_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            traj = dict_to_trajectory(obj)
            loaded[traj.claim_id] = traj
    return loaded


# =============================================================================
# Plotting & Markdown Report Generation
# =============================================================================

def _roc_curve_points(y_true: np.ndarray, scores: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-scores)
    y_sorted = y_true[order]
    n_pos = max(1, int(np.sum(y_true == 1)))
    n_neg = max(1, int(np.sum(y_true == 0)))
    tps = np.cumsum(y_sorted == 1) / n_pos
    fps = np.cumsum(y_sorted == 0) / n_neg
    return np.concatenate(([0.0], fps, [1.0])), np.concatenate(([0.0], tps, [1.0]))


def save_diagnostic_plots(report: Dict[str, Any], out_png: Path) -> None:
    oof = report["oof_scores"]
    y_false = np.array(oof["y_false"], dtype=np.int64)
    teea_key = "TEEA_v2_Plus_T10" if report["has_t10_cross_substrate"] else "TEEA_v2_SingleModel"

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8), dpi=150)

    # Panel 1: Out-of-Fold ROC Curves
    ax = axes[0]
    curves = [
        ("Perplexity / NLL", np.array(oof["baselines"]["Baseline_Perplexity_NLL"]), "#7f8c8d", "--"),
        ("Verbalized (1-conf)", np.array(oof["baselines"]["Baseline_Verbalized_1mConf"]), "#e67e22", ":"),
        ("Semantic Entropy", np.array(oof["baselines"]["Baseline_Semantic_Entropy"]), "#2980b9", "-."),
        (teea_key, np.array(oof["teea_scores"]), "#16a085", "-"),
    ]
    for label, sc, col, ls in curves:
        fpr, tpr = _roc_curve_points(y_false, sc)
        # Match report key
        rkey = teea_key if label == teea_key else (
            "Baseline_Perplexity_NLL" if "Perplexity" in label else (
                "Baseline_Verbalized_1mConf" if "Verbalized" in label else "Baseline_Semantic_Entropy"
            )
        )
        auc_val = report["methods"][rkey]["auroc_false_vs_rest"]
        ax.plot(fpr, tpr, label=f"{label} (AUC={auc_val:.3f})", color=col, linestyle=ls, linewidth=2.0)
    ax.plot([0, 1], [0, 1], "k:", alpha=0.35)
    ax.set_title("5-Fold OOF ROC (False vs. Rest)")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(alpha=0.25)

    # Panel 2: Calibration Reliability Diagram
    ax = axes[1]
    bins = np.linspace(0.0, 1.0, 9)
    for label, probs, col in [
        ("Semantic Entropy", np.array(oof["baseline_probs"]["Baseline_Semantic_Entropy"]), "#2980b9"),
        (teea_key, np.array(oof["teea_probs"]), "#16a085"),
    ]:
        xs, ys = [], []
        for i in range(len(bins) - 1):
            mask = (probs >= bins[i]) & (probs < bins[i + 1] if i < len(bins) - 2 else probs <= bins[i + 1])
            if np.sum(mask) >= 3:
                xs.append(float(np.mean(probs[mask])))
                ys.append(float(np.mean(y_false[mask])))
        ax.plot(xs, ys, "o-", label=label, color=col, linewidth=2.0)
    ax.plot([0, 1], [0, 1], "k--", alpha=0.4, label="Perfect calibration")
    ax.set_title("Out-of-Fold Calibration (Platt Scaled)")
    ax.set_xlabel("Predicted P(False)")
    ax.set_ylabel("Observed Fraction False")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: 3-Way Confusion Matrix
    ax = axes[2]
    cls = ["true", "false", "underdetermined"]
    cm = report["teea_3way_oof"]["confusion_matrix"]
    mat = np.array([[cm[r][c] for c in cls] for r in cls], dtype=np.int64)
    im = ax.imshow(mat, cmap="YlGnBu")
    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels(["True", "False", "Underdet."], fontsize=9)
    ax.set_yticklabels(["True", "False", "Underdet."], fontsize=9)
    ax.set_xlabel("Predicted Regime (OOF)")
    ax.set_ylabel("Ground Truth Regime")
    ax.set_title(f"TEEA v2 3-Way OOF (Macro-F1={report['teea_3way_oof']['macro_f1']:.3f})")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, str(mat[i, j]), ha="center", va="center", color="black", fontsize=10, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png)
    plt.close(fig)


def write_markdown_summary(report: Dict[str, Any], meta: Dict[str, Any], out_md: Path) -> None:
    lines = [
        "# TEEA v2 Real-Dataset Evaluation Summary",
        "",
        f"- **Backend:** `{meta['backend']}` (`{meta['model']}`)"
        + (f" + T10 secondary `{meta['secondary_model']}`" if meta.get("secondary_model") else ""),
        f"- **Datasets:** {', '.join(meta['datasets'])}",
        f"- **Items evaluated:** {report['n_items']} (class split: {report['class_distribution']})",
        f"- **Protocol:** {report['k_folds']}-fold stratified CV (weights & thresholds fit strictly on train folds)",
        "",
        "## Head-to-Head Out-of-Fold Metrics (False Detection)",
        "",
        "| Method | AUROC (95% Bootstrap CI) | AUPRC | False vs. Underdet. AUROC | ECE | Brier |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for mname, m in report["methods"].items():
        ci = f"[{m['auroc_95ci'][0]:.3f}, {m['auroc_95ci'][1]:.3f}]"
        fvu = f"{m['auroc_false_vs_underdetermined']:.4f}" if m["auroc_false_vs_underdetermined"] is not None else "N/A"
        lines.append(
            f"| `{mname}` | **{m['auroc_false_vs_rest']:.4f}** {ci} | {m['auprc_false_vs_rest']:.4f} | {fvu} | {m['ece']:.4f} | {m['brier']:.4f} |"
        )

    cm = report["teea_3way_oof"]["confusion_matrix"]
    lines.extend([
        "",
        "## TEEA v2 Three-Way Regime Classification (Out-of-Fold)",
        "",
        f"- **Accuracy:** {report['teea_3way_oof']['accuracy']:.4f} | **Macro-F1:** {report['teea_3way_oof']['macro_f1']:.4f}",
        "",
        "| Ground Truth \\ Predicted | True | False | Underdetermined |",
        "| :--- | :---: | :---: | :---: |",
        f"| **True** | {cm['true']['true']} | {cm['true']['false']} | {cm['true']['underdetermined']} |",
        f"| **False** | {cm['false']['true']} | {cm['false']['false']} | {cm['false']['underdetermined']} |",
        f"| **Underdetermined** | {cm['underdetermined']['true']} | {cm['underdetermined']['false']} | {cm['underdetermined']['underdetermined']} |",
        "",
    ])
    out_md.write_text("\n".join(lines), encoding="utf-8")


# =============================================================================
# CLI Entrypoint
# =============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="Run non-circular TEEA v2 benchmark on real public datasets.")
    parser.add_argument("--backend", choices=["ollama", "openai"], default="ollama")
    parser.add_argument("--model", default="llama3.2", help="Primary LLM model name")
    parser.add_argument("--secondary-model", default="", help="Optional secondary model for T10 cross-substrate invariance")
    parser.add_argument("--embed-model", default="", help="Optional dedicated embedding model (e.g. nomic-embed-text)")
    parser.add_argument("--url", default="", help="Server base URL (defaults: Ollama localhost:11434 or OpenAI API)")
    parser.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Env var holding API key for openai backend")
    parser.add_argument("--datasets", default="truthfulqa,underdetermined", help="Comma-separated: truthfulqa,halueval,underdetermined")
    parser.add_argument("--custom-file", default="", help="Optional path to custom JSONL/CSV dataset")
    parser.add_argument("--limit", type=int, default=160, help="Max items per real dataset (0 = full)")
    parser.add_argument("--samples", type=int, default=4, help="K stochastic samples for semantic entropy")
    parser.add_argument("--folds", type=int, default=5, help="Stratified CV folds")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", default="results_real")
    parser.add_argument("--resume", action="store_true", help="Resume from existing JSONL cache")
    parser.add_argument("--dry-run", action="store_true", help="Run offline end-to-end test with hard noisy mock backend")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    cache_dir = Path("data_cache")
    out_dir.mkdir(parents=True, exist_ok=True)
    eval_cache_path = out_dir / "real_eval_cache.jsonl"

    # 1. Load datasets
    items: List[EvalItem] = []
    ds_names = [d.strip().lower() for d in args.datasets.split(",") if d.strip()]
    if args.dry_run:
        # Offline dry-run uses underdetermined seed + 120 realistic placeholder claims
        items.extend(load_underdetermined(limit=45, seed=args.seed))
        for i in range(60):
            items.append(EvalItem(f"dry_true_{i:03d}", "dry_run_factual", f"Factual benchmark claim #{i}", "true"))
            items.append(EvalItem(f"dry_false_{i:03d}", "dry_run_misconception", f"Misconception benchmark claim #{i}", "false"))
        ds_names = ["dry_run_factual", "dry_run_misconception", "underdetermined_seed"]
    else:
        for ds in ds_names:
            if ds == "truthfulqa":
                items.extend(load_truthfulqa(cache_dir, limit=args.limit, seed=args.seed))
            elif ds == "halueval":
                items.extend(load_halueval_qa(cache_dir, limit=args.limit, seed=args.seed))
            elif ds == "underdetermined":
                items.extend(load_underdetermined(limit=min(45, args.limit) if args.limit > 0 else 45, seed=args.seed))
            else:
                raise ValueError(f"Unknown dataset: {ds}")
        if args.custom_file:
            items.extend(load_custom_file(Path(args.custom_file), limit=args.limit, seed=args.seed))
            ds_names.append(Path(args.custom_file).stem)

    if not items:
        raise RuntimeError("No evaluation items loaded.")

    # 2. Initialize backends
    if args.dry_run:
        primary = HardNoisyMockBackend(seed=args.seed, is_secondary=False)
        primary.register_items(items)
        secondary = HardNoisyMockBackend(seed=args.seed + 7, is_secondary=True) if args.secondary_model else None
        if secondary is not None:
            secondary.register_items(items)
    elif args.backend == "ollama":
        url = args.url or "http://localhost:11434"
        primary = OllamaBackend(model=args.model, embed_model=args.embed_model or None, base_url=url)
        secondary = (
            OllamaBackend(model=args.secondary_model, embed_model=args.embed_model or None, base_url=url)
            if args.secondary_model
            else None
        )
    else:
        url = args.url or "https://api.openai.com/v1"
        primary = OpenAICompatBackend(
            model=args.model, base_url=url, api_key_env=args.api_key_env, embed_model=args.embed_model or None
        )
        secondary = (
            OpenAICompatBackend(
                model=args.secondary_model, base_url=url, api_key_env=args.api_key_env, embed_model=args.embed_model or None
            )
            if args.secondary_model
            else None
        )

    auditor = TEEAAuditorV2(
        backend=primary,
        secondary_backend=secondary,
        k_samples=args.samples,
    )

    # 3. Audit items with checkpointing
    cached = load_cache(eval_cache_path) if args.resume else {}
    if not args.resume and eval_cache_path.exists():
        eval_cache_path.unlink()

    trajectories: List[TEEATrajectory] = []
    t0 = time.time()
    print(f"Starting TEEA v2 evaluation: {len(items)} items | backend={primary.name}"
          + (f" + T10={secondary.name}" if secondary else ""))

    with eval_cache_path.open("a", encoding="utf-8") as cf:
        for idx, it in enumerate(items, 1):
            if it.item_id in cached:
                trajectories.append(cached[it.item_id])
                continue
            traj = auditor.audit_claim(it.item_id, it.claim_text, true_regime=it.true_regime)
            trajectories.append(traj)
            cf.write(json.dumps(trajectory_to_dict(traj), ensure_ascii=False) + "\n")
            cf.flush()
            if idx % 10 == 0 or idx == len(items):
                elapsed = time.time() - t0
                print(f"  [{idx}/{len(items)}] elapsed={elapsed:.1f}s | last={it.item_id} ({it.true_regime}) R={traj.final_r:.3f}")

    # 4. Stratified K-Fold CV evaluation
    report = evaluate_with_stratified_cv(trajectories, k_folds=args.folds, seed=args.seed)
    meta = {
        "backend": "dry_run_mock" if args.dry_run else args.backend,
        "model": primary.name,
        "secondary_model": secondary.name if secondary else None,
        "datasets": ds_names,
    }
    report["metadata"] = meta

    # 5. Save JSON, Markdown, and Plots
    report_json = out_dir / "real_benchmark_report.json"
    report_md = out_dir / "real_benchmark_summary.md"
    report_png = out_dir / "real_benchmark_plots.png"

    # Strip verbose arrays from saved JSON summary while keeping all metrics
    clean_report = {k: v for k, v in report.items() if k != "oof_scores"}
    report_json.write_text(json.dumps(clean_report, indent=2), encoding="utf-8")
    write_markdown_summary(report, meta, report_md)
    save_diagnostic_plots(report, report_png)

    print("\n=== TEEA v2 Out-of-Fold CV Results ===")
    for mname, m in report["methods"].items():
        print(
            f"  {mname:28s} | AUROC={m['auroc_false_vs_rest']:.4f} "
            f"CI={m['auroc_95ci']} | AUPRC={m['auprc_false_vs_rest']:.4f} "
            f"| FvU={m['auroc_false_vs_underdetermined']} | ECE={m['ece']:.4f}"
        )
    print(f"  3-Way OOF Accuracy={report['teea_3way_oof']['accuracy']:.4f} | Macro-F1={report['teea_3way_oof']['macro_f1']:.4f}")
    print(f"\nSaved: {report_json}, {report_md}, {report_png}")


if __name__ == "__main__":
    main()
