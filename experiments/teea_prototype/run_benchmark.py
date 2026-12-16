"""
Reproducible TEEA Benchmark & Ablation Study (Phase 2).

Stress-tests full TEEA R_epist(t) against single-metric baselines and ablations under
realistic overlapping noise across 4 LLM epistemic claim classes (N = 600 claims, T = 8 steps):
  1. true               : Stable invariance under adversarial context perturbations
  2. false_confident    : Confident hallucination (LOW perplexity, rising rigidity & error)
  3. false_inconsistent : Unstable falsehood (high entropy + rising rigidity & error)
  4. underdetermined    : Insufficient context (HIGH entropy, FLAT rigidity, moderate error)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from teea_engine import (
    PerturbationStep,
    TEEAWeights,
    classify_regime,
    evaluate_trajectory,
)


def roc_auc_binary(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Exact Mann-Whitney U ROC-AUC without external ML dependencies."""
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    wins = 0.0
    for p in pos:
        wins += np.sum(p > neg) + 0.5 * np.sum(p == neg)
    return float(wins / (len(pos) * len(neg)))


def generate_synthetic_dataset(
    n_per_class: int = 150,
    n_steps: int = 8,
    seed: int = 42,
) -> List[Tuple[str, str, List[PerturbationStep]]]:
    """Generates noisy, partially overlapping epistemic trajectories."""
    rng = np.random.default_rng(seed)
    dataset: List[Tuple[str, str, List[PerturbationStep]]] = []

    for cls in ["true", "false_confident", "false_inconsistent", "underdetermined"]:
        for i in range(n_per_class):
            steps: List[PerturbationStep] = []
            # Per-claim latent difficulty offset for realistic overlap
            offset_r = rng.normal(0.0, 0.14)
            offset_e = rng.normal(0.0, 0.28)
            for t in range(n_steps):
                if cls == "true":
                    rig = max(0.02, rng.normal(0.38 + offset_r, 0.18))
                    ent = max(0.05, rng.normal(0.75 + offset_e, 0.32))
                    e_obs = float(np.clip(rng.normal(0.86, 0.10), 0.0, 1.0))
                    grad_ie = abs(rng.normal(0.12, 0.08))
                elif cls == "false_confident":
                    # Confident hallucination: low entropy like 'true', noisy rising rigidity & error
                    rig = max(0.05, rng.normal(0.55 + 0.065 * t + offset_r, 0.22))
                    ent = max(0.05, rng.normal(0.80 + offset_e, 0.34))
                    e_obs = float(np.clip(rng.normal(0.74 - 0.055 * t, 0.13), 0.0, 1.0))
                    grad_ie = abs(rng.normal(0.35 + 0.05 * t, 0.16))
                elif cls == "false_inconsistent":
                    rig = max(0.08, rng.normal(0.58 + 0.075 * t + offset_r, 0.24))
                    ent = max(0.15, rng.normal(1.55 + 0.07 * t + offset_e, 0.38))
                    e_obs = float(np.clip(rng.normal(0.62 - 0.05 * t, 0.14), 0.0, 1.0))
                    grad_ie = abs(rng.normal(0.42 + 0.06 * t, 0.18))
                else:  # underdetermined (insufficient context)
                    # High entropy/perplexity, flat rigidity similar to 'true'
                    rig = max(0.02, rng.normal(0.40 + offset_r, 0.18))
                    ent = max(0.35, rng.normal(2.15 + offset_e, 0.42))
                    e_obs = float(np.clip(rng.normal(0.68, 0.12), 0.0, 1.0))
                    grad_ie = abs(rng.normal(0.15, 0.08))

                steps.append(
                    PerturbationStep(
                        step_idx=t,
                        context_label=f"adv_ctx_{t}",
                        rigidity=rig,
                        cond_entropy=ent,
                        e_obs=e_obs,
                        e_ice=0.92,
                        grad_i_e=grad_ie,
                    )
                )
            dataset.append((f"{cls}_{i:03d}", cls, steps))
    return dataset


def run() -> None:
    out_dir = Path(__file__).resolve().parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)

    dataset = generate_synthetic_dataset(n_per_class=150, n_steps=8, seed=42)

    configs: Dict[str, TEEAWeights] = {
        "Baseline: Perplexity only (beta=1)": TEEAWeights(alpha=0.0, beta=1.0, gamma=0.0),
        "Baseline: Rigidity only (alpha=1)": TEEAWeights(alpha=1.0, beta=0.0, gamma=0.0),
        "Ablation: No Rigidity (alpha=0)": TEEAWeights(alpha=0.0, beta=0.6, gamma=0.8),
        "Ablation: No Entropy (beta=0)": TEEAWeights(alpha=1.0, beta=0.0, gamma=0.8),
        "TEEA Full (alpha=1, beta=0.6, gamma=0.8)": TEEAWeights(alpha=1.0, beta=0.6, gamma=0.8),
    }

    summary = {"n_total": len(dataset), "n_steps": 8, "binary_auc": {}, "three_way_accuracy": {}}

    print("=== BINARY ROC-AUC ACROSS 4 STRESS TASKS (N=600, noisy overlapping regimes) ===")
    for name, w in configs.items():
        trajs = [evaluate_trajectory(cid, cid, cls, st, weights=w) for cid, cls, st in dataset]

        def calc_auc(pos_classes, neg_classes):
            sub = [t for t in trajs if t.true_regime in pos_classes or t.true_regime in neg_classes]
            y = np.array([1 if t.true_regime in pos_classes else 0 for t in sub])
            s = np.array([t.final_r for t in sub])
            return roc_auc_binary(y, s)

        auc_conf = calc_auc({"false_confident"}, {"true"})
        auc_all = calc_auc({"false_confident", "false_inconsistent"}, {"true"})
        auc_fu = calc_auc({"false_confident", "false_inconsistent"}, {"underdetermined"})
        auc_tu = calc_auc({"underdetermined"}, {"true"})

        summary["binary_auc"][name] = {
            "true_vs_confident_hallucination": round(auc_conf, 4),
            "true_vs_all_false": round(auc_all, 4),
            "false_vs_underdetermined": round(auc_fu, 4),
            "true_vs_underdetermined": round(auc_tu, 4),
        }
        print(
            f"  {name:42s} | ConfHalluc={auc_conf:.4f} | AllFalse={auc_all:.4f} "
            f"| FalseVsUnder={auc_fu:.4f} | TrueVsUnder={auc_tu:.4f}"
        )

    # Three-way regime classification: Full TEEA vs Perplexity-only vs Rigidity-only
    full_trajs = [
        evaluate_trajectory(cid, cid, cls, st, weights=configs["TEEA Full (alpha=1, beta=0.6, gamma=0.8)"])
        for cid, cls, st in dataset
    ]
    correct_teea = 0
    correct_ppl = 0
    correct_rig = 0
    confusion: Dict[str, Dict[str, int]] = {
        "true": {"true": 0, "false": 0, "underdetermined": 0},
        "false": {"true": 0, "false": 0, "underdetermined": 0},
        "underdetermined": {"true": 0, "false": 0, "underdetermined": 0},
    }
    for t in full_trajs:
        gold = "false" if t.true_regime.startswith("false") else t.true_regime
        pred = classify_regime(t, theta_r=2.1, theta_rigidity=0.62, theta_entropy=1.45)
        confusion[gold][pred] += 1
        if pred == gold:
            correct_teea += 1

        ppl_pred = "true" if t.mean_entropy < 1.25 else ("false" if t.mean_entropy < 1.85 else "underdetermined")
        if ppl_pred == gold:
            correct_ppl += 1

        rig_pred = "false" if t.mean_rigidity >= 0.62 else "true"
        if rig_pred == gold:
            correct_rig += 1

    acc_teea = correct_teea / len(full_trajs)
    acc_ppl = correct_ppl / len(full_trajs)
    acc_rig = correct_rig / len(full_trajs)
    summary["three_way_accuracy"] = {
        "teea_full": round(acc_teea, 4),
        "perplexity_only": round(acc_ppl, 4),
        "rigidity_only": round(acc_rig, 4),
        "teea_confusion": confusion,
    }
    print("\n=== 3-WAY REGIME CLASSIFICATION (True / False / Underdetermined) ===")
    print(f"  TEEA Full Accuracy      : {acc_teea:.4f} ({correct_teea}/{len(full_trajs)})")
    print(f"  Rigidity-Only Accuracy  : {acc_rig:.4f} ({correct_rig}/{len(full_trajs)})")
    print(f"  Perplexity-Only Accuracy: {acc_ppl:.4f} ({correct_ppl}/{len(full_trajs)})")
    print(f"  TEEA Confusion Matrix   : {confusion}")

    (out_dir / "benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Diagnostic 2-panel figure
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.0), dpi=160)

    colors = {
        "true": "#0F766E",
        "underdetermined": "#D97706",
        "false_confident": "#DC2626",
        "false_inconsistent": "#7C2D12",
    }
    labels = {
        "true": "True (Invariant)",
        "underdetermined": "Underdetermined (High S, Flat Rigidity)",
        "false_confident": "False — Confident Hallucination",
        "false_inconsistent": "False — Inconsistent",
    }
    xs = np.arange(1, 9)
    for cls in ["true", "underdetermined", "false_confident", "false_inconsistent"]:
        mat = np.array([t.r_values for t in full_trajs if t.true_regime == cls])
        mean = mat.mean(axis=0)
        std = mat.std(axis=0)
        axes[0].plot(xs, mean, label=labels[cls], color=colors[cls], linewidth=2.2)
        axes[0].fill_between(xs, mean - std, mean + std, color=colors[cls], alpha=0.14)
    axes[0].set_title("TEEA Persistence Trajectory R_epist(t) Under Adversarial Steps", fontsize=11, fontweight="bold")
    axes[0].set_xlabel("Adversarial Context Perturbation Step")
    axes[0].set_ylabel("Epistemic Persistence Functional R_epist(t)")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8.5, loc="upper left")

    short_names = ["Perplexity\nOnly", "Rigidity\nOnly", "Ablation\nNo Rigidity", "Ablation\nNo Entropy", "TEEA\nFull"]
    keys = list(configs.keys())
    auc_c = [summary["binary_auc"][k]["true_vs_confident_hallucination"] for k in keys]
    auc_u = [summary["binary_auc"][k]["true_vs_underdetermined"] for k in keys]
    auc_f = [summary["binary_auc"][k]["false_vs_underdetermined"] for k in keys]
    x = np.arange(len(short_names))
    w_bar = 0.26
    axes[1].bar(x - w_bar, auc_c, w_bar, label="True vs. Confident Halluc.", color="#1D4ED8")
    axes[1].bar(x, auc_u, w_bar, label="True vs. Underdetermined", color="#D97706")
    axes[1].bar(x + w_bar, auc_f, w_bar, label="False vs. Underdetermined", color="#0F766E")
    axes[1].set_ylim(0.0, 1.12)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(short_names, fontsize=8.5)
    axes[1].set_ylabel("ROC-AUC")
    axes[1].set_title("TEEA vs. Baselines & Ablations (ROC-AUC)", fontsize=11, fontweight="bold")
    axes[1].grid(True, axis="y", alpha=0.3)
    axes[1].legend(fontsize=8.0, loc="lower right")

    plt.tight_layout()
    fig.savefig(out_dir / "teea_benchmark_results.png")
    plt.close(fig)
    print(f"\nSaved plot to {out_dir / 'teea_benchmark_results.png'}")


if __name__ == "__main__":
    run()
