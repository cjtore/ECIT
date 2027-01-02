#!/usr/bin/env python3
"""
ECIT Experiment 45 (IDEA-048, Wave 9A):
Staged C_min^(k) Gate Cascade — Mechanistic Sneaker/Voter Decision Model.

Verifies Layer 19 compositional theorems in formalization/ECIT/CompositionalICE.lean:
  - T62 (`staged_gate_dormancy`, CompositionalICE.lean#L74)
  - T63 (`staged_gate_late_veto`, CompositionalICE.lean#L102)
  - T64 (`non_flattening_false_alarm`, CompositionalICE.lean#L137)

Design:
  - Deterministic mechanistic simulation (seed=42, N=5000 decision trajectories)
    of a 3-stage sequential decision cascade G_1 -> G_2 -> G_3:
      Stage 1 (G_1): Need / Budget eligibility (c_1 > theta_1)
      Stage 2 (G_2): Brand / Price alignment (c_2 > theta_2)
      Stage 3 (G_3): Quality / Comfort or Final Credibility (c_3 > theta_3),
                     dynamically revealed/evaluated ONLY when Stages 1 and 2 open.
  - Compares predictive performance (AUROC, FPR@80%TPR, Late-Stage Veto Recall,
    Brier Score) on held-out noisy observations (N_train=2500, N_test=2500) across:
      (a) Staged Cascade AX:MCG
      (b) Flat Additive Surrogate G_flat = sum_k w_k g_k
      (c) Flat Unfiltered Logistic Regression (no gates) + marginal c_3 correlation
  - Evaluates scale-invariant triadic AX:AIC (200 circular-shift surrogates, seed=42)
    on active vs closed vs unfiltered trajectories.
  - Executes 3 mandatory negative ablations:
      1. Additive flattening (Cascade -> Flat Linear/OR; verifies T64 FPR explosion)
      2. Independent permutation of late variable c_3 (destroys late-stage veto)
      3. Removal of Stages 1-2 masking (noise leakage & AX:AIC collapse)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import pearsonr, rankdata, spearmanr

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.ecit_metrics import compute_triadic_aic_bits


# Fixed mechanistic parameters (sneaker/voter 3-stage funnel)
SEED = 42
N_TRAJECTORIES = 5000
N_TRAIN = 2500
N_TEST = 2500
THETA_1 = 0.35  # Stage 1: Need / Budget threshold (~65% pass)
THETA_2 = 0.40  # Stage 2: Brand / Price threshold (~60% pass -> ~39% reach Stage 3)
THETA_3 = 0.45  # Stage 3: Comfort / Credibility threshold (~55% pass -> ~21.5% convert)
BETA_1 = 3.2
BETA_2 = 3.2
BETA_3 = 3.5
OBS_NOISE_STD = 0.06
EMERGENCE_NOISE_STD = 0.015
FLAT_WEIGHTS = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=float)
N_SURROGATES = 200
N_BOOTSTRAP = 500


def stage_gate(c: np.ndarray, theta: float, beta: float) -> np.ndarray:
    """Hard-thresholded smooth non-negative gate g_k(c) in [0, 1): 0 iff c <= theta."""
    excess = np.maximum(0.0, c - theta)
    return np.tanh(beta * excess)


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Exact rank-based AUROC (Mann-Whitney U, tie-aware)."""
    y = np.asarray(y_true, dtype=int)
    s = np.asarray(scores, dtype=float)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return 0.5
    ranks = rankdata(s, method="average")
    sum_pos_ranks = float(np.sum(ranks[y == 1]))
    auc = (sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / float(n_pos * n_neg)
    return float(auc)


def bootstrap_auroc_ci(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_boot: int = N_BOOTSTRAP,
    seed: int = SEED,
) -> Tuple[float, float]:
    """Deterministic bootstrap 95% CI for AUROC."""
    rng = np.random.default_rng(seed)
    n = y_true.shape[0]
    vals = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        vals[b] = compute_auroc(y_true[idx], scores[idx])
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


def calibrate_threshold_at_tpr(
    y_train: np.ndarray,
    scores_train: np.ndarray,
    target_tpr: float = 0.80,
) -> float:
    """Calibrate score threshold on train split to achieve at least target_tpr."""
    pos_scores = scores_train[y_train == 1]
    if pos_scores.size == 0:
        return 0.5
    return float(np.quantile(pos_scores, 1.0 - target_tpr))


def fit_logistic_regression(X: np.ndarray, y: np.ndarray, l2: float = 1e-4) -> np.ndarray:
    """Fit L2-regularized logistic regression with intercept via BFGS."""
    n, d = X.shape
    X_aug = np.hstack([np.ones((n, 1), dtype=float), X])
    y_f = y.astype(float)

    def loss_and_grad(w: np.ndarray) -> Tuple[float, np.ndarray]:
        z = np.clip(X_aug @ w, -35.0, 35.0)
        p = expit(z)
        eps = 1e-12
        nll = -np.mean(y_f * np.log(p + eps) + (1.0 - y_f) * np.log(1.0 - p + eps))
        reg = 0.5 * l2 * float(np.sum(w[1:] ** 2))
        grad = (X_aug.T @ (p - y_f)) / float(n)
        grad[1:] += l2 * w[1:]
        return float(nll + reg), grad

    res = minimize(
        loss_and_grad,
        np.zeros(d + 1, dtype=float),
        jac=True,
        method="BFGS",
        options={"gtol": 1e-8, "maxiter": 200},
    )
    return res.x


def predict_logistic(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    X_aug = np.hstack([np.ones((X.shape[0], 1), dtype=float), X])
    return expit(np.clip(X_aug @ w, -35.0, 35.0))


def fit_1d_platt(scores_train: np.ndarray, y_train: np.ndarray) -> np.ndarray:
    """Fit 1D logistic (Platt) probability calibration strictly on train split."""
    return fit_logistic_regression(scores_train.reshape(-1, 1), y_train, l2=1e-4)


def brier_score(y_true: np.ndarray, probs: np.ndarray) -> float:
    return float(np.mean((probs - y_true.astype(float)) ** 2))


def evaluate_model(
    y_train: np.ndarray,
    s_train: np.ndarray,
    y_test: np.ndarray,
    s_test: np.ndarray,
    late_veto_mask_test: np.ndarray,
    probs_test: np.ndarray,
    boot_seed: int,
) -> Dict[str, Any]:
    """Evaluate AUROC (with 95% CI), FPR@80%TPR, Late-Stage Veto Recall, and Brier."""
    auroc = compute_auroc(y_test, s_test)
    ci_lo, ci_hi = bootstrap_auroc_ci(y_test, s_test, n_boot=N_BOOTSTRAP, seed=boot_seed)
    thresh = calibrate_threshold_at_tpr(y_train, s_train, target_tpr=0.80)
    pred_pos = s_test >= thresh

    pos_mask = y_test == 1
    neg_mask = y_test == 0
    tpr = float(np.mean(pred_pos[pos_mask]))
    fpr = float(np.mean(pred_pos[neg_mask]))
    # Late-Stage Veto Recall: fraction of true late-veto trajectories (g1>0, g2>0, g3=0)
    # correctly suppressed (predicted negative).
    late_veto_recall = float(np.mean(~pred_pos[late_veto_mask_test]))
    late_veto_fpr = float(np.mean(pred_pos[late_veto_mask_test]))
    brier = brier_score(y_test, probs_test)

    return {
        "auroc": round(auroc, 6),
        "auroc_ci95": [round(ci_lo, 6), round(ci_hi, 6)],
        "calibrated_threshold_tpr80": round(thresh, 6),
        "test_tpr_at_cal_thresh": round(tpr, 6),
        "fpr_at_80_tpr": round(fpr, 6),
        "late_stage_veto_recall": round(late_veto_recall, 6),
        "late_stage_veto_fpr": round(late_veto_fpr, 6),
        "brier_score": round(brier, 6),
    }


def simulate_cascade(seed: int = SEED) -> Dict[str, np.ndarray]:
    """Generate N=5000 deterministic 3-stage decision trajectories."""
    rng = np.random.default_rng(seed)

    # Invariance channel I: baseline agent preference / intrinsic utility
    I_channel = rng.uniform(0.40, 1.00, size=N_TRAJECTORIES)

    # Latent objective contextual features for Stages 1, 2, 3
    c1 = rng.uniform(0.0, 1.0, size=N_TRAJECTORIES)
    c2 = rng.uniform(0.0, 1.0, size=N_TRAJECTORIES)
    c3_latent = rng.uniform(0.0, 1.0, size=N_TRAJECTORIES)

    # Sequential stage-by-stage dynamic evaluation:
    # Stage 1 evaluated for all trajectories
    g1 = stage_gate(c1, THETA_1, BETA_1)
    stage1_open = g1 > 0.0

    # Stage 2 evaluated dynamically only when Stage 1 opened
    g2_potential = stage_gate(c2, THETA_2, BETA_2)
    g2_dynamic = np.where(stage1_open, g2_potential, 0.0)
    stage12_open = stage1_open & (g2_dynamic > 0.0)

    # Stage 3 variable c3 is ONLY revealed/evaluated dynamically when Stages 1 & 2 opened
    c3_revealed = np.where(stage12_open, c3_latent, np.nan)
    g3_potential = stage_gate(c3_latent, THETA_3, BETA_3)
    g3_dynamic = np.where(stage12_open, g3_potential, 0.0)

    # Exact mechanistic cascade (T62/T63/T64): G_cascade = g1 * g2 * g3
    g_cascade = g1 * g2_potential * g3_potential
    # Equivalent dynamic sequential cascade (must match g_cascade identically)
    g_cascade_dynamic = g1 * g2_dynamic * g3_dynamic

    # Flat additive surrogate G_flat = sum_k w_k * g_k(c_k)
    g_flat = (
        FLAT_WEIGHTS[0] * g1
        + FLAT_WEIGHTS[1] * g2_potential
        + FLAT_WEIGHTS[2] * g3_potential
    )
    # Flat OR surrogate max_k g_k(c_k)
    g_or = np.maximum(np.maximum(g1, g2_potential), g3_potential)

    # Mechanistic emergence E_mech = I * G_cascade
    E_mech = I_channel * g_cascade
    # Observed continuous emergence with small additive measurement noise
    E_obs = np.maximum(0.0, E_mech + rng.normal(0.0, EMERGENCE_NOISE_STD, size=N_TRAJECTORIES))

    # Ground-truth binary decision outcome (1 iff all 3 stages opened)
    y_decision = (g_cascade > 0.0).astype(int)

    # Noisy feature observations available to external predictors (realistic measurement error)
    c1_obs = np.clip(c1 + rng.normal(0.0, OBS_NOISE_STD, size=N_TRAJECTORIES), 0.0, 1.0)
    c2_obs = np.clip(c2 + rng.normal(0.0, OBS_NOISE_STD, size=N_TRAJECTORIES), 0.0, 1.0)
    c3_obs = np.clip(c3_latent + rng.normal(0.0, OBS_NOISE_STD, size=N_TRAJECTORIES), 0.0, 1.0)

    return {
        "I": I_channel,
        "c1": c1,
        "c2": c2,
        "c3_latent": c3_latent,
        "c3_revealed": c3_revealed,
        "c1_obs": c1_obs,
        "c2_obs": c2_obs,
        "c3_obs": c3_obs,
        "g1": g1,
        "g2_potential": g2_potential,
        "g3_potential": g3_potential,
        "g_cascade": g_cascade,
        "g_cascade_dynamic": g_cascade_dynamic,
        "g_flat": g_flat,
        "g_or": g_or,
        "E_mech": E_mech,
        "E_obs": E_obs,
        "y": y_decision,
        "stage1_open": stage1_open,
        "stage12_open": stage12_open,
        "late_veto": stage12_open & (g3_potential == 0.0),
        "all_open": stage12_open & (g3_potential > 0.0),
    }


def verify_lean_theorems(sim: Dict[str, np.ndarray]) -> Dict[str, Any]:
    """Quantitatively verify T62, T63, and T64 from CompositionalICE.lean."""
    g1 = sim["g1"]
    g2 = sim["g2_potential"]
    g3 = sim["g3_potential"]
    c3 = sim["c3_latent"]
    I_ch = sim["I"]
    g_cas = sim["g_cascade"]
    g_cas_dyn = sim["g_cascade_dynamic"]
    g_flat = sim["g_flat"]

    # Equivalence between algebraic product and dynamic sequential reveal
    dynamic_equiv_max_diff = float(np.max(np.abs(g_cas - g_cas_dyn)))

    # --- T62: staged_gate_dormancy (CompositionalICE.lean#L74) ---
    # Any trajectory where Stage 1 or Stage 2 is closed
    prior_closed = (g1 == 0.0) | (g2 == 0.0)
    t62_max_output = float(np.max(np.abs(g_cas[prior_closed])))

    # Perturb c3 -> x across a grid and compute finite-difference sensitivity dE/dc3
    delta_c3 = 0.25
    c3_plus = np.clip(c3 + delta_c3, 0.0, 1.0)
    c3_minus = np.clip(c3 - delta_c3, 0.0, 1.0)
    E_plus = I_ch * g1 * g2 * stage_gate(c3_plus, THETA_3, BETA_3)
    E_minus = I_ch * g1 * g2 * stage_gate(c3_minus, THETA_3, BETA_3)
    dE_dc3_closed = (E_plus[prior_closed] - E_minus[prior_closed]) / np.maximum(
        1e-9, c3_plus[prior_closed] - c3_minus[prior_closed]
    )
    t62_max_sensitivity = float(np.max(np.abs(dE_dc3_closed)))

    # Arbitrary substitution c3 -> 0.99 vs c3 -> 0.01 on prior_closed
    E_hi = I_ch[prior_closed] * g1[prior_closed] * g2[prior_closed] * stage_gate(
        np.full(int(np.sum(prior_closed)), 0.99), THETA_3, BETA_3
    )
    E_lo = I_ch[prior_closed] * g1[prior_closed] * g2[prior_closed] * stage_gate(
        np.full(int(np.sum(prior_closed)), 0.01), THETA_3, BETA_3
    )
    t62_max_substitution_diff = float(np.max(np.abs(E_hi - E_lo)))
    t62_verified = (
        t62_max_output == 0.0
        and t62_max_sensitivity == 0.0
        and t62_max_substitution_diff == 0.0
    )

    # --- T63: staged_gate_late_veto (CompositionalICE.lean#L102) ---
    late_veto = sim["late_veto"]
    all_open = sim["all_open"]
    t63_late_veto_max_output = float(np.max(np.abs(g_cas[late_veto])))
    t63_all_open_min_output = float(np.min(g_cas[all_open]))
    biconditional_match = (g_cas > 0.0) == ((g1 > 0.0) & (g2 > 0.0) & (g3 > 0.0))
    t63_biconditional_violations = int(np.sum(~biconditional_match))
    # Mean finite-difference sensitivity dE/dc3 when Stages 1 & 2 are open and c3 > theta_3
    dE_dc3_open = (E_plus[all_open] - E_minus[all_open]) / np.maximum(
        1e-9, c3_plus[all_open] - c3_minus[all_open]
    )
    t63_mean_active_sensitivity = float(np.mean(dE_dc3_open))
    t63_verified = (
        t63_late_veto_max_output == 0.0
        and t63_all_open_min_output > 0.0
        and t63_biconditional_violations == 0
    )

    # --- T64: non_flattening_false_alarm (CompositionalICE.lean#L137) ---
    closed_any_open = (g_cas == 0.0) & ((g1 > 0.0) | (g2 > 0.0) | (g3 > 0.0))
    max_single_term = np.maximum(
        np.maximum(FLAT_WEIGHTS[0] * g1, FLAT_WEIGHTS[1] * g2),
        FLAT_WEIGHTS[2] * g3,
    )
    t64_positive_rate = float(np.mean(g_flat[closed_any_open] > 0.0))
    t64_lower_bound_violations = int(
        np.sum(g_flat[closed_any_open] + 1e-15 < max_single_term[closed_any_open])
    )
    t64_mean_flat_on_closed_any_open = float(np.mean(g_flat[closed_any_open]))
    t64_mean_flat_on_late_veto = float(np.mean(g_flat[late_veto]))
    t64_verified = (t64_positive_rate == 1.0) and (t64_lower_bound_violations == 0)

    return {
        "dynamic_sequential_equivalence_max_diff": round(dynamic_equiv_max_diff, 12),
        "T62_staged_gate_dormancy": {
            "lean_ref": "CompositionalICE.lean#L74",
            "n_prior_closed": int(np.sum(prior_closed)),
            "max_abs_cascade_output": round(t62_max_output, 12),
            "max_abs_dE_dc3_sensitivity": round(t62_max_sensitivity, 12),
            "max_abs_substitution_diff": round(t62_max_substitution_diff, 12),
            "verified": bool(t62_verified),
        },
        "T63_staged_gate_late_veto": {
            "lean_ref": "CompositionalICE.lean#L102",
            "n_late_veto": int(np.sum(late_veto)),
            "n_all_open": int(np.sum(all_open)),
            "late_veto_max_abs_output": round(t63_late_veto_max_output, 12),
            "all_open_min_output": round(t63_all_open_min_output, 6),
            "mean_active_dE_dc3_sensitivity": round(t63_mean_active_sensitivity, 6),
            "biconditional_violations": t63_biconditional_violations,
            "verified": bool(t63_verified),
        },
        "T64_non_flattening_false_alarm": {
            "lean_ref": "CompositionalICE.lean#L137",
            "n_closed_with_open_stage": int(np.sum(closed_any_open)),
            "flat_positive_alarm_rate": round(t64_positive_rate, 6),
            "lower_bound_violations": t64_lower_bound_violations,
            "mean_g_flat_on_closed_any_open": round(t64_mean_flat_on_closed_any_open, 6),
            "mean_g_flat_on_late_veto": round(t64_mean_flat_on_late_veto, 6),
            "verified": bool(t64_verified),
        },
    }


def build_figure(
    sim: Dict[str, np.ndarray],
    results: Dict[str, Any],
    out_png: Path,
) -> None:
    """Create a clean, non-overlapping 4-panel diagnostic figure."""
    plt.rcParams.update(
        {
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 10.2), dpi=150)
    fig.subplots_adjust(
        left=0.065, right=0.975, top=0.915, bottom=0.075, wspace=0.26, hspace=0.34
    )
    fig.suptitle(
        "ECIT exp45 (IDEA-048, Wave 9A): Staged C_min^(k) Gate Cascade — T62 / T63 / T64 & Negative Ablations",
        fontsize=12.5,
        fontweight="bold",
        y=0.968,
    )

    # --- Panel A: Stage Funnel & Mean Output (Cascade vs Flat) ---
    ax = axes[0, 0]
    s1_closed = ~sim["stage1_open"]
    s2_closed = sim["stage1_open"] & (~sim["stage12_open"])
    late_veto = sim["late_veto"]
    all_open = sim["all_open"]
    masks = [s1_closed, s2_closed, late_veto, all_open]
    labels = [
        f"Stage 1\nClosed\n(n={int(np.sum(s1_closed))})",
        f"Stage 2\nClosed\n(n={int(np.sum(s2_closed))})",
        f"Late Veto\n(g1,g2>0,g3=0)\n(n={int(np.sum(late_veto))})",
        f"All Open\n(Emergence)\n(n={int(np.sum(all_open))})",
    ]
    cas_means = [float(np.mean(sim["g_cascade"][m])) for m in masks]
    flat_means = [float(np.mean(sim["g_flat"][m])) for m in masks]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, cas_means, width=w, color="#1f77b4", label="AX:MCG Cascade (∏ g_k)")
    b2 = ax.bar(x + w / 2, flat_means, width=w, color="#d62728", alpha=0.85, label="Flat Additive G_flat (∑ w_k g_k)")
    for bar, val in zip(b1, cas_means):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.015,
            f"{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.0,
            color="#1f77b4",
            fontweight="bold",
        )
    for bar, val in zip(b2, flat_means):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.015,
            f"{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.0,
            color="#b01e1e",
            fontweight="bold",
        )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0.0, 0.88)
    ax.set_ylabel("Mean Gate Output")
    ax.set_title("A. Regime Gate Output: T62 Dormancy, T63 Late Veto & T64 Flat Alarm")
    ax.legend(loc="upper left", frameon=True, framealpha=0.92)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    # --- Panel B: Predictive Model Comparison (Test N=2500) ---
    ax = axes[0, 1]
    models = results["predictive_models"]
    m_keys = ["staged_cascade_ax_mcg", "flat_additive_g_flat", "flat_logistic_no_gates"]
    m_names = ["AX:MCG\nCascade", "Flat Additive\nG_flat", "Flat Logistic\n(No Gates)"]
    metric_defs = [
        ("auroc", "AUROC", "#1f77b4"),
        ("late_stage_veto_recall", "Late-Veto Recall", "#2ca02c"),
        ("fpr_at_80_tpr", "FPR@80%TPR (lower better)", "#d62728"),
        ("brier_score", "Brier Score (lower better)", "#ff7f0e"),
    ]
    x_m = np.arange(len(m_keys))
    width = 0.19
    offsets = [-1.5 * width, -0.5 * width, 0.5 * width, 1.5 * width]
    for (mk, mlabel, col), off in zip(metric_defs, offsets):
        vals = [models[k][mk] for k in m_keys]
        bars = ax.bar(x_m + off, vals, width=width, color=col, alpha=0.9, label=mlabel)
        for bar, val in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.015,
                f"{val:.2f}",
                ha="center",
                va="bottom",
                fontsize=7.3,
                rotation=0,
            )
    ax.set_xticks(x_m)
    ax.set_xticklabels(m_names)
    ax.set_ylim(0.0, 1.18)
    ax.set_ylabel("Metric Value (Held-out Test, N=2500)")
    ax.set_title("B. Predictive Benchmark under Noisy Observables (sigma=0.06)")
    ax.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92, fontsize=7.8)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    # --- Panel C: Stage-3 Masking & Marginal Correlation Dilution ---
    ax = axes[1, 0]
    bins = np.linspace(0.0, 1.0, 21)
    bin_centers = 0.5 * (bins[:-1] + bins[1:])
    c3 = sim["c3_latent"]
    E_mech = sim["E_mech"]
    stage12_open = sim["stage12_open"]
    prior_closed = ~stage12_open

    def binned_mean(mask: np.ndarray) -> np.ndarray:
        out = np.full(len(bin_centers), np.nan)
        for i in range(len(bin_centers)):
            sel = mask & (c3 >= bins[i]) & (c3 < bins[i + 1])
            if np.any(sel):
                out[i] = float(np.mean(E_mech[sel]))
        return out

    y_active = binned_mean(stage12_open)
    y_unfilt = binned_mean(np.ones_like(stage12_open, dtype=bool))
    y_closed = binned_mean(prior_closed)

    mc = results["marginal_c3_analysis"]
    ax.plot(
        bin_centers,
        y_active,
        "o-",
        color="#1f77b4",
        lw=2.2,
        ms=4.5,
        label=f"Stage-Filtered (g1,g2>0): r={mc['stage_filtered_pearson_r']:.3f}",
    )
    ax.plot(
        bin_centers,
        y_unfilt,
        "s--",
        color="#ff7f0e",
        lw=1.9,
        ms=4.0,
        label=f"Unfiltered (No Mask): r={mc['unfiltered_pearson_r']:.3f}",
    )
    ax.plot(
        bin_centers,
        y_closed,
        "^-",
        color="#7f7f7f",
        lw=1.8,
        ms=4.0,
        label=f"Stages 1-2 Closed (T62): dE/dc3=0.000",
    )
    ax.axvline(THETA_3, color="#d62728", linestyle=":", lw=1.6, label=f"Stage 3 Veto Threshold theta_3={THETA_3:.2f}")
    ax.set_xlabel("Late-Stage Variable c_3 (Quality / Comfort / Credibility)")
    ax.set_ylabel("Mean Mechanistic Emergence E")
    ax.set_ylim(-0.02, 0.42)
    ax.set_title("C. Stage-3 Dormancy vs Active Veto (Why Unfiltered Correlation Looks Weak)")
    ax.legend(loc="upper left", frameon=True, framealpha=0.92, fontsize=8.0)
    ax.grid(True, linestyle="--", alpha=0.35)

    # --- Panel D: AX:AIC Triadic Bits & Mandatory Negative Ablations ---
    ax = axes[1, 1]
    aic_act = results["ax_aic_triadic"]["active_stage12_open"]
    aic_clo = results["ax_aic_triadic"]["closed_stage12"]
    aic_unf = results["ablations"]["ablation_3_remove_stage12_masking"]["unfiltered_ax_aic"]
    aic_prm = results["ablations"]["ablation_2_permute_c3"]["active_ax_aic_permuted_c3"]

    cats = [
        "Active\n(g1,g2>0)",
        "Unfiltered\n(Abl. 3)",
        "c3 Permuted\n(Abl. 2)",
        "Closed\n(g1=0 or g2=0)",
    ]
    obs_bits = [
        aic_act["aic_bits"],
        aic_unf["aic_bits"],
        aic_prm["aic_bits"],
        aic_clo["aic_bits"],
    ]
    null_bits = [
        aic_act["null_p95_bits"],
        aic_unf["null_p95_bits"],
        aic_prm["null_p95_bits"],
        aic_clo["null_p95_bits"],
    ]
    x_d = np.arange(len(cats))
    w_d = 0.36
    bd1 = ax.bar(x_d - w_d / 2, obs_bits, width=w_d, color="#2ca02c", label="Observed AX:AIC (bits)")
    bd2 = ax.bar(x_d + w_d / 2, null_bits, width=w_d, color="#9467bd", alpha=0.75, label="Null p95 (200 circ. shifts)")
    for bar, val in zip(bd1, obs_bits):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.03,
            f"{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold",
        )
    for bar, val in zip(bd2, null_bits):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.03,
            f"{val:.3f}",
            ha="center",
            va="bottom",
            fontsize=7.8,
        )
    ax.set_xticks(x_d)
    ax.set_xticklabels(cats)
    ax.set_ylim(0.0, max(obs_bits) * 1.24 + 0.15)
    ax.set_ylabel("Triadic Total Correlation I_ICE (bits)")
    ax.set_title("D. Triadic AX:AIC Coupling & Negative Ablation Collapse")
    ax.legend(loc="upper right", frameon=True, framealpha=0.92, fontsize=8.0)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def run_experiment(fast: bool = False) -> Tuple[Dict[str, Any], float]:
    t0 = time.perf_counter()
    sim = simulate_cascade(seed=SEED)

    # 1. Quantitative verification of T62, T63, T64
    theorems = verify_lean_theorems(sim)

    # 2. Train / Test split (strictly deterministic, 2500 / 2500)
    tr = slice(0, N_TRAIN)
    te = slice(N_TRAIN, N_TRAJECTORIES)

    y_tr, y_te = sim["y"][tr], sim["y"][te]
    late_veto_te = sim["late_veto"][te]

    # Observed noisy features
    g1_obs_tr = stage_gate(sim["c1_obs"][tr], THETA_1, BETA_1)
    g2_obs_tr = stage_gate(sim["c2_obs"][tr], THETA_2, BETA_2)
    g3_obs_tr = stage_gate(sim["c3_obs"][tr], THETA_3, BETA_3)

    g1_obs_te = stage_gate(sim["c1_obs"][te], THETA_1, BETA_1)
    g2_obs_te = stage_gate(sim["c2_obs"][te], THETA_2, BETA_2)
    g3_obs_te = stage_gate(sim["c3_obs"][te], THETA_3, BETA_3)

    # Model (a): Staged Cascade AX:MCG
    s_cas_tr = g1_obs_tr * g2_obs_tr * g3_obs_tr
    s_cas_te = g1_obs_te * g2_obs_te * g3_obs_te
    w_platt_cas = fit_1d_platt(s_cas_tr, y_tr)
    p_cas_te = predict_logistic(s_cas_te.reshape(-1, 1), w_platt_cas)
    res_cas = evaluate_model(y_tr, s_cas_tr, y_te, s_cas_te, late_veto_te, p_cas_te, boot_seed=SEED + 1)

    # Model (b): Flat Additive Surrogate G_flat = sum_k w_k g_k
    s_flat_tr = FLAT_WEIGHTS[0] * g1_obs_tr + FLAT_WEIGHTS[1] * g2_obs_tr + FLAT_WEIGHTS[2] * g3_obs_tr
    s_flat_te = FLAT_WEIGHTS[0] * g1_obs_te + FLAT_WEIGHTS[1] * g2_obs_te + FLAT_WEIGHTS[2] * g3_obs_te
    w_platt_flat = fit_1d_platt(s_flat_tr, y_tr)
    p_flat_te = predict_logistic(s_flat_te.reshape(-1, 1), w_platt_flat)
    res_flat = evaluate_model(y_tr, s_flat_tr, y_te, s_flat_te, late_veto_te, p_flat_te, boot_seed=SEED + 2)

    # Model (b2): Flat OR Surrogate max_k g_k (for Ablation 1 completeness)
    s_or_tr = np.maximum(np.maximum(g1_obs_tr, g2_obs_tr), g3_obs_tr)
    s_or_te = np.maximum(np.maximum(g1_obs_te, g2_obs_te), g3_obs_te)
    w_platt_or = fit_1d_platt(s_or_tr, y_tr)
    p_or_te = predict_logistic(s_or_te.reshape(-1, 1), w_platt_or)
    res_or = evaluate_model(y_tr, s_or_tr, y_te, s_or_te, late_veto_te, p_or_te, boot_seed=SEED + 3)

    # Model (c): Flat Unfiltered Logistic Regression (no gates)
    X_tr = np.column_stack([sim["c1_obs"][tr], sim["c2_obs"][tr], sim["c3_obs"][tr]])
    X_te = np.column_stack([sim["c1_obs"][te], sim["c2_obs"][te], sim["c3_obs"][te]])
    w_log = fit_logistic_regression(X_tr, y_tr, l2=1e-4)
    p_log_te = predict_logistic(X_te, w_log)
    p_log_tr = predict_logistic(X_tr, w_log)
    res_log = evaluate_model(y_tr, p_log_tr, y_te, p_log_te, late_veto_te, p_log_te, boot_seed=SEED + 4)

    # Marginal correlation analysis of c_3 (unfiltered vs stage-filtered)
    r_unf, p_unf = pearsonr(sim["c3_latent"], sim["E_obs"])
    rho_unf, _ = spearmanr(sim["c3_latent"], sim["E_obs"])
    act_mask = sim["stage12_open"]
    clo_mask = ~act_mask
    r_act, p_act = pearsonr(sim["c3_latent"][act_mask], sim["E_obs"][act_mask])
    rho_act, _ = spearmanr(sim["c3_latent"][act_mask], sim["E_obs"][act_mask])
    r_clo, p_clo = pearsonr(sim["c3_latent"][clo_mask], sim["E_obs"][clo_mask])
    rho_clo, _ = spearmanr(sim["c3_latent"][clo_mask], sim["E_obs"][clo_mask])

    # 3. Triadic AX:AIC evaluation (200 surrogates, seed=42) + scale invariance
    aic_active = compute_triadic_aic_bits(
        sim["I"][act_mask], sim["c3_latent"][act_mask], sim["E_obs"][act_mask],
        n_surrogates=N_SURROGATES, seed=SEED,
    )
    aic_active_scaled = compute_triadic_aic_bits(
        sim["I"][act_mask] * 1e6, sim["c3_latent"][act_mask] * 1e-3, sim["E_obs"][act_mask] * 42.0,
        n_surrogates=N_SURROGATES, seed=SEED,
    )
    aic_scale_inv_diff = abs(aic_active["aic_bits"] - aic_active_scaled["aic_bits"])

    aic_closed = compute_triadic_aic_bits(
        sim["I"][clo_mask], sim["c3_latent"][clo_mask], sim["E_obs"][clo_mask],
        n_surrogates=N_SURROGATES, seed=SEED,
    )
    aic_closed_mech = compute_triadic_aic_bits(
        sim["I"][clo_mask], sim["c3_latent"][clo_mask], sim["E_mech"][clo_mask],
        n_surrogates=N_SURROGATES, seed=SEED,
    )

    def _round_aic(d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "aic_bits": round(float(d["aic_bits"]), 6),
            "null_p95_bits": round(float(d["null_p95_bits"]), 6),
            "excess_bits": round(float(d["excess_bits"]), 6),
            "p_value": round(float(d["p_value"]), 6),
            "r_ie": round(float(d["r_ie"]), 6),
            "r_ce": round(float(d["r_ce"]), 6),
            "r_ic": round(float(d["r_ic"]), 6),
            "significant": bool(d["significant"]),
            "triadic_coupled": bool(d["triadic_coupled"]),
            "n_samples": int(d["n_samples"]),
            "n_surrogates": int(d["n_surrogates"]),
        }

    # 4. Three Mandatory Negative Ablations
    # Ablation 1: Additive Flattening (Cascade -> Flat Linear & Flat OR)
    abl1_delta_fpr_flat = res_flat["fpr_at_80_tpr"] - res_cas["fpr_at_80_tpr"]
    abl1_delta_fpr_or = res_or["fpr_at_80_tpr"] - res_cas["fpr_at_80_tpr"]
    abl1_delta_veto_recall = res_cas["late_stage_veto_recall"] - res_flat["late_stage_veto_recall"]
    abl1_pass = (abl1_delta_fpr_flat > 0.15) and (abl1_delta_veto_recall > 0.30)

    # Ablation 2: Independent permutation of late variable c_3
    rng_perm = np.random.default_rng(SEED + 2027)
    perm_idx_te = rng_perm.permutation(N_TEST)
    g3_perm_te = g3_obs_te[perm_idx_te]
    s_cas_perm_te = g1_obs_te * g2_obs_te * g3_perm_te
    p_cas_perm_te = predict_logistic(s_cas_perm_te.reshape(-1, 1), w_platt_cas)
    res_abl2 = evaluate_model(
        y_tr, s_cas_tr, y_te, s_cas_perm_te, late_veto_te, p_cas_perm_te, boot_seed=SEED + 5
    )
    c3_act_perm = sim["c3_latent"][act_mask][rng_perm.permutation(int(np.sum(act_mask)))]
    aic_act_perm = compute_triadic_aic_bits(
        sim["I"][act_mask], c3_act_perm, sim["E_obs"][act_mask],
        n_surrogates=N_SURROGATES, seed=SEED,
    )
    abl2_pass = (
        (res_cas["late_stage_veto_recall"] - res_abl2["late_stage_veto_recall"] > 0.30)
        and (res_cas["auroc"] - res_abl2["auroc"] > 0.05)
        and (not aic_act_perm["triadic_coupled"])
    )

    # Ablation 3: Removal of Stages 1-2 masking (unfiltered triad + Stage-3-only predictor)
    aic_unfiltered = compute_triadic_aic_bits(
        sim["I"], sim["c3_latent"], sim["E_obs"],
        n_surrogates=N_SURROGATES, seed=SEED,
    )
    w_platt_s3 = fit_1d_platt(g3_obs_tr, y_tr)
    p_s3_te = predict_logistic(g3_obs_te.reshape(-1, 1), w_platt_s3)
    res_s3_only = evaluate_model(
        y_tr, g3_obs_tr, y_te, g3_obs_te, late_veto_te, p_s3_te, boot_seed=SEED + 6
    )
    aic_drop_bits = float(aic_active["excess_bits"] - aic_unfiltered["excess_bits"])
    abl3_pass = (
        (aic_drop_bits > 0.25)
        and (res_s3_only["fpr_at_80_tpr"] - res_cas["fpr_at_80_tpr"] > 0.30)
    )

    all_theorems_ok = (
        theorems["T62_staged_gate_dormancy"]["verified"]
        and theorems["T63_staged_gate_late_veto"]["verified"]
        and theorems["T64_non_flattening_false_alarm"]["verified"]
    )
    cascade_beats_baselines = (
        res_cas["auroc"] > res_flat["auroc"]
        and res_cas["auroc"] > res_log["auroc"]
        and res_cas["fpr_at_80_tpr"] < res_flat["fpr_at_80_tpr"]
        and res_cas["fpr_at_80_tpr"] < res_log["fpr_at_80_tpr"]
        and res_cas["brier_score"] < res_flat["brier_score"]
        and res_cas["brier_score"] < res_log["brier_score"]
    )
    aic_ok = (
        aic_active["triadic_coupled"]
        and (not aic_closed["triadic_coupled"])
        and (aic_scale_inv_diff < 1e-12)
    )
    ablations_passed = int(abl1_pass) + int(abl2_pass) + int(abl3_pass)
    verdict = "PASS" if (all_theorems_ok and cascade_beats_baselines and aic_ok and ablations_passed == 3) else "FAIL"

    results: Dict[str, Any] = {
        "experiment_id": "exp45_staged_cmin_cascade",
        "idea_id": "IDEA-048",
        "wave": "9A",
        "verdict": verdict,
        "config": {
            "seed": SEED,
            "n_trajectories": N_TRAJECTORIES,
            "n_train": N_TRAIN,
            "n_test": N_TEST,
            "theta_1": THETA_1,
            "theta_2": THETA_2,
            "theta_3": THETA_3,
            "beta_1": BETA_1,
            "beta_2": BETA_2,
            "beta_3": BETA_3,
            "obs_noise_std": OBS_NOISE_STD,
            "emergence_noise_std": EMERGENCE_NOISE_STD,
            "flat_weights": [round(float(x), 6) for x in FLAT_WEIGHTS],
            "n_surrogates": N_SURROGATES,
            "n_bootstrap": N_BOOTSTRAP,
        },
        "funnel_counts": {
            "stage1_closed": int(np.sum(~sim["stage1_open"])),
            "stage2_closed": int(np.sum(sim["stage1_open"] & (~sim["stage12_open"]))),
            "late_stage_veto": int(np.sum(sim["late_veto"])),
            "full_activation": int(np.sum(sim["all_open"])),
            "conversion_rate": round(float(np.mean(sim["y"])), 6),
        },
        "theorem_verification": theorems,
        "predictive_models": {
            "staged_cascade_ax_mcg": res_cas,
            "flat_additive_g_flat": res_flat,
            "flat_or_surrogate": res_or,
            "flat_logistic_no_gates": res_log,
        },
        "marginal_c3_analysis": {
            "unfiltered_pearson_r": round(float(r_unf), 6),
            "unfiltered_spearman_rho": round(float(rho_unf), 6),
            "stage_filtered_pearson_r": round(float(r_act), 6),
            "stage_filtered_spearman_rho": round(float(rho_act), 6),
            "closed_pearson_r": round(float(r_clo), 6),
            "closed_spearman_rho": round(float(rho_clo), 6),
            "correlation_recovery_gain_r": round(float(r_act - r_unf), 6),
        },
        "ax_aic_triadic": {
            "active_stage12_open": _round_aic(aic_active),
            "closed_stage12": _round_aic(aic_closed),
            "closed_stage12_mechanistic_exact": _round_aic(aic_closed_mech),
            "scale_invariance_max_abs_diff": float(f"{aic_scale_inv_diff:.3e}"),
        },
        "ablations": {
            "ablations_passed": f"{ablations_passed}/3",
            "ablation_1_additive_flattening": {
                "passed": bool(abl1_pass),
                "cascade_fpr_at_80_tpr": res_cas["fpr_at_80_tpr"],
                "flat_linear_fpr_at_80_tpr": res_flat["fpr_at_80_tpr"],
                "flat_or_fpr_at_80_tpr": res_or["fpr_at_80_tpr"],
                "delta_fpr_flat_minus_cascade": round(abl1_delta_fpr_flat, 6),
                "delta_fpr_or_minus_cascade": round(abl1_delta_fpr_or, 6),
                "delta_late_veto_recall_cascade_minus_flat": round(abl1_delta_veto_recall, 6),
            },
            "ablation_2_permute_c3": {
                "passed": bool(abl2_pass),
                "permuted_predictive_metrics": res_abl2,
                "delta_auroc_drop": round(res_cas["auroc"] - res_abl2["auroc"], 6),
                "delta_late_veto_recall_drop": round(
                    res_cas["late_stage_veto_recall"] - res_abl2["late_stage_veto_recall"], 6
                ),
                "active_ax_aic_permuted_c3": _round_aic(aic_act_perm),
            },
            "ablation_3_remove_stage12_masking": {
                "passed": bool(abl3_pass),
                "unfiltered_ax_aic": _round_aic(aic_unfiltered),
                "ax_aic_excess_bits_drop": round(aic_drop_bits, 6),
                "stage3_only_predictive_metrics": res_s3_only,
                "delta_fpr_stage3_only_minus_cascade": round(
                    res_s3_only["fpr_at_80_tpr"] - res_cas["fpr_at_80_tpr"], 6
                ),
            },
        },
    }

    out_json = REPO_ROOT / "outlet" / "exp45_staged_cmin_cascade.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    json_text = json.dumps(results, indent=2, ensure_ascii=False) + "\n"
    out_json.write_bytes(json_text.encode("utf-8"))

    if not fast:
        out_png = REPO_ROOT / "outlet" / "exp45_staged_cmin_cascade.png"
        build_figure(sim, results, out_png)

    elapsed = time.perf_counter() - t0
    return results, elapsed


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT exp45 (IDEA-048, Wave 9A): Staged C_min^(k) Gate Cascade."
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Run deterministic computation and write bit-for-bit identical JSON (<3.0 s), skipping PNG rendering.",
    )
    args = parser.parse_args()

    results, elapsed = run_experiment(fast=args.fast)
    out_json = REPO_ROOT / "outlet" / "exp45_staged_cmin_cascade.json"
    sha256_lf = hashlib.sha256(out_json.read_bytes()).hexdigest()

    pm = results["predictive_models"]
    th = results["theorem_verification"]
    aic = results["ax_aic_triadic"]
    mc = results["marginal_c3_analysis"]
    ab = results["ablations"]

    print(f"=== ECIT exp45 (IDEA-048, Wave 9A): Staged C_min^(k) Gate Cascade ===")
    print(f"Mode: {'--fast' if args.fast else 'full'} | Runtime: {elapsed:.3f} s | JSON LF SHA-256: {sha256_lf}")
    print(f"Funnel (N={N_TRAJECTORIES}): S1_closed={results['funnel_counts']['stage1_closed']}, "
          f"S2_closed={results['funnel_counts']['stage2_closed']}, "
          f"LateVeto={results['funnel_counts']['late_stage_veto']}, "
          f"AllOpen={results['funnel_counts']['full_activation']}")
    print(f"Theorems: T62_dormancy={th['T62_staged_gate_dormancy']['verified']} "
          f"(max|dE/dc3|={th['T62_staged_gate_dormancy']['max_abs_dE_dc3_sensitivity']}), "
          f"T63_late_veto={th['T63_staged_gate_late_veto']['verified']} "
          f"(violations={th['T63_staged_gate_late_veto']['biconditional_violations']}), "
          f"T64_non_flattening={th['T64_non_flattening_false_alarm']['verified']} "
          f"(flat_alarm_rate={th['T64_non_flattening_false_alarm']['flat_positive_alarm_rate']:.6f})")
    print(f"Models (Test N={N_TEST}):")
    for k in ("staged_cascade_ax_mcg", "flat_additive_g_flat", "flat_logistic_no_gates"):
        m = pm[k]
        print(f"  {k:24s} | AUROC={m['auroc']:.6f} {m['auroc_ci95']} | "
              f"FPR@80={m['fpr_at_80_tpr']:.6f} | LateVetoRec={m['late_stage_veto_recall']:.6f} | "
              f"Brier={m['brier_score']:.6f}")
    print(f"Marginal c3 corr: unfiltered r={mc['unfiltered_pearson_r']:.6f} -> "
          f"stage-filtered r={mc['stage_filtered_pearson_r']:.6f} "
          f"(gain=+{mc['correlation_recovery_gain_r']:.6f}, closed r={mc['closed_pearson_r']:.6f})")
    print(f"AX:AIC triadic (200 surr): active={aic['active_stage12_open']['aic_bits']:.6f} bits "
          f"(excess={aic['active_stage12_open']['excess_bits']:.6f}, p={aic['active_stage12_open']['p_value']:.6f}, "
          f"coupled={aic['active_stage12_open']['triadic_coupled']}) | "
          f"closed={aic['closed_stage12']['aic_bits']:.6f} bits "
          f"(coupled={aic['closed_stage12']['triadic_coupled']}) | "
          f"scale_inv_diff={aic['scale_invariance_max_abs_diff']:.3e}")
    print(f"Ablations ({ab['ablations_passed']}): "
          f"Abl1_flat={ab['ablation_1_additive_flattening']['passed']} "
          f"(dFPR=+{ab['ablation_1_additive_flattening']['delta_fpr_flat_minus_cascade']:.6f}), "
          f"Abl2_perm_c3={ab['ablation_2_permute_c3']['passed']} "
          f"(dVetoRec=-{ab['ablation_2_permute_c3']['delta_late_veto_recall_drop']:.6f}), "
          f"Abl3_unmask={ab['ablation_3_remove_stage12_masking']['passed']} "
          f"(dAIC=-{ab['ablation_3_remove_stage12_masking']['ax_aic_excess_bits_drop']:.6f} bits)")
    print(f"VERDICT: {results['verdict']}")

    if results["verdict"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
