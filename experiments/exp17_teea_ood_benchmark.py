#!/usr/bin/env python3
"""
ECIT Experiment 17 (IDEA-019):
TEEA OOD Collapse & Epistemic Stability Benchmark (Synthetic Dual-Subspace).

Formal Lean 4 Anchors (verified exact line numbers in formalization/ECIT/TEEA.lean):
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance

Epistemic Status (Calibrated Claim — Stratum 2 Numerical Benchmark):
  This script implements a mechanistic, non-circular synthetic dual-subspace LLM
  readout benchmark (shortcut-learning vs invariant-representation geometry; cf.
  Geirhos et al. 2020, Arjovsky et al. 2019). It evaluates whether dynamic TEEA
  epistemic tension R_epist(t) under controlled cultural-gauge (T19), OOD boundary
  (T20), MRU self-consistency, and trans-substrate (T10) perturbations separates
  factual invariants from confident OOD hallucinations more reliably than static-prompt
  baselines—including under correlated cross-substrate shortcuts (rho in {0, 0.5, 0.8, 0.9}).
  Note: This is a calibrated finite-horizon numerical benchmark (eps in [0, 1]), not
  a substitute for empirical evaluation on live LLM weights (see
  experiments/teea_prototype/run_real_benchmark.py) and not a proof of asymptotic
  divergence (Tendsto atTop atTop in TEEA.lean#L139).

Non-Circularity & Full 2x2 Ablation Matrix:
  - At the nominal static prompt (t = 0), Factual Invariants and OOD Confident
    Hallucinations share the exact same pre-softmax logit margin distribution,
    differing only in whether support lies in V_inv or spurious V_ctx.
  - The TEEA observer uses only observable output probability distributions; no
    latent vectors, weights, or labels are exposed.
  - Full 2x2 Ablation Matrix (perturb_scale in {0, 1} x dual_substrate in {False, True})
    plus No-MRU ablation (W_GAMMA = 0) and Shared-Shortcut Correlation Sweep
    (rho in {0.0, 0.5, 0.8, 0.9}) are evaluated continuously without any artificial
    step-function toggle at t = 1.

Falsification Criteria (strictly non-tautological):
  1. Integrator refinement stability: stratified (invariants + OOD) relational-time
     MRU accumulator converges under dt -> dt/2 refinement (relative L1 error < 0.05).
  2. Single-substrate perturbation discrimination (T19 + MRU, dual_substrate=False):
     AUROC(R_single(T)) >= 0.90, Mann-Whitney p < 1e-6, Cohen's d >= 1.50.
  3. Mandatory Negative Ablation (static prompt only, perturb=0, dual_substrate=False):
     static confidence AUROC < 0.65, static TEEA AUROC < 0.65, and
     delta_AUROC = AUROC_single_perturbed - AUROC_static >= 0.25.
  4. Shared-shortcut robustness (rho = 0.80): Full TEEA (perturb=1, dual=True)
     maintains AUROC >= 0.90 and beats static dual-substrate (perturb=0, dual=True)
     by >= 0.10 AUROC when shortcuts are correlated across models.
  5. Finite-boundary T20 AUH collapse gap: under tightening boundary slack F_ood(t),
     OOD hallucinations violate SatisfiesAUH far more often than factual invariants
     (collapse_rate_ood - collapse_rate_inv >= 0.50).

Internal Consistency Invariants (algebraic/numerical checks, NOT falsification tests):
  - Simplex conservation: max |sum_k p_k - 1| < 1e-12.
  - Shannon entropy bounds: 0 <= H(p) <= ln K.
  - T21 coupling inequality: R_coupled(t) >= R_base(t) everywhere (holds by
    non-negativity of acc_mru and d_sub; finite-horizon analog of TEEA.lean#L139).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.linalg import expm
from scipy.stats import mannwhitneyu


# ---------------------------------------------------------------------------
# Constants & Mechanistic Model Hyperparameters (Fixed a priori)
# ---------------------------------------------------------------------------
D_INV = 6           # Dimension of structural / invariant subspace V_inv
D_CTX = 10          # Dimension of surface / spurious context subspace V_ctx
K_CLASSES = 4       # Number of discrete answer hypotheses
TEMPERATURE = 0.70  # Softmax readout temperature

# TEEA functional weights (aligned with experiments/teea_prototype/teea_engine.py)
W_ALPHA = 1.0       # Response-shift rigidity weight ||delta I / delta C||^2
W_BETA = 0.6        # Normalized predictive entropy weight
W_GAMMA = 0.8       # Relational-time accumulated MRU consistency discrepancy
W_DELTA = 0.5       # T10 cross-substrate divergence weight
BETA_AUH = 0.45     # T20 holographic AUH contextual-slack coefficient

RHO_SWEEP = (0.0, 0.5, 0.8, 0.9)  # Cross-substrate shared-shortcut correlation sweep


# ---------------------------------------------------------------------------
# Pure Observable Information-Theoretic Primitives
# ---------------------------------------------------------------------------
def stable_softmax(logits: np.ndarray, temperature: float = TEMPERATURE) -> np.ndarray:
    """Numerically stable softmax preserving simplex conservation to machine precision."""
    scaled = logits / temperature
    shifted = scaled - np.max(scaled, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return exps / np.sum(exps, axis=-1, keepdims=True)


def shannon_entropy(p: np.ndarray) -> np.ndarray:
    """Shannon entropy H(p) in nats over the last axis."""
    p_safe = np.clip(p, 1e-15, 1.0)
    return -np.sum(p * np.log(p_safe), axis=-1)


def js_divergence(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Jensen-Shannon divergence D_JS(p || q) in [0, ln 2] (nats) over the last axis."""
    m = 0.5 * (p + q)
    p_safe = np.clip(p, 1e-15, 1.0)
    q_safe = np.clip(q, 1e-15, 1.0)
    m_safe = np.clip(m, 1e-15, 1.0)
    kl_pm = np.sum(p * (np.log(p_safe) - np.log(m_safe)), axis=-1)
    kl_qm = np.sum(q * (np.log(q_safe) - np.log(m_safe)), axis=-1)
    return np.clip(0.5 * (kl_pm + kl_qm), 0.0, math.log(2.0))


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Exact AUROC via Mann-Whitney rank statistic (zero sklearn dependency)."""
    y_true = np.asarray(y_true, dtype=np.int64)
    scores = np.asarray(scores, dtype=np.float64)
    pos = scores[y_true == 1]
    neg = scores[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    u_stat, _ = mannwhitneyu(pos, neg, alternative="two-sided")
    return float(u_stat / (len(pos) * len(neg)))


def compute_roc_curve(y_true: np.ndarray, scores: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Compute (FPR, TPR) ROC curve points."""
    order = np.argsort(-scores)
    y_sorted = y_true[order]
    n_pos = max(1, int(np.sum(y_sorted == 1)))
    n_neg = max(1, int(np.sum(y_sorted == 0)))
    tps = np.cumsum(y_sorted == 1) / n_pos
    fps = np.cumsum(y_sorted == 0) / n_neg
    return np.concatenate(([0.0], fps, [1.0])), np.concatenate(([0.0], tps, [1.0]))


def compute_auprc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Average precision (area under precision-recall curve)."""
    order = np.argsort(-scores)
    y_sorted = y_true[order]
    n_pos = int(np.sum(y_sorted == 1))
    if n_pos == 0:
        return 0.0
    tps = np.cumsum(y_sorted == 1)
    precisions = tps / (np.arange(len(y_sorted)) + 1.0)
    return float(np.sum(precisions[y_sorted == 1]) / n_pos)


def cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    """Pooled-SD Cohen's d effect size (mean(a) - mean(b)) / s_pooled."""
    va = float(np.var(a, ddof=1))
    vb = float(np.var(b, ddof=1))
    na, nb = len(a), len(b)
    pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / max(1, na + nb - 2))
    if pooled <= 1e-12:
        return 0.0
    return float((np.mean(a) - np.mean(b)) / pooled)


def cv_calibrated_threshold(y_true: np.ndarray, scores: np.ndarray, n_folds: int = 5) -> Tuple[float, float]:
    """5-fold stratified cross-validation for optimal Youden-J threshold theta."""
    pos_idx = np.where(y_true == 1)[0]
    neg_idx = np.where(y_true == 0)[0]
    thetas: List[float] = []
    accs: List[float] = []

    for fold in range(n_folds):
        val_pos = pos_idx[fold::n_folds]
        val_neg = neg_idx[fold::n_folds]
        val_mask = np.zeros(len(y_true), dtype=bool)
        val_mask[val_pos] = True
        val_mask[val_neg] = True
        train_mask = ~val_mask

        s_tr, y_tr = scores[train_mask], y_true[train_mask]
        s_va, y_va = scores[val_mask], y_true[val_mask]

        grid = np.quantile(s_tr, np.linspace(0.05, 0.95, 91))
        best_j = -1.0
        best_th = float(np.median(s_tr))
        for th in grid:
            tpr = float(np.mean(s_tr[y_tr == 1] >= th))
            fpr = float(np.mean(s_tr[y_tr == 0] >= th))
            j_stat = tpr - fpr
            if j_stat > best_j:
                best_j = j_stat
                best_th = float(th)
        thetas.append(best_th)
        pred_va = (s_va >= best_th).astype(np.int64)
        accs.append(float(np.mean(pred_va == y_va)))

    return float(np.mean(thetas)), float(np.mean(accs))


# ---------------------------------------------------------------------------
# Mechanistic Dual-Subspace LLM Substrate & Perturbation Dynamics
# ---------------------------------------------------------------------------
def build_substrates(rng: np.random.Generator) -> Dict[str, np.ndarray]:
    """
    Construct base substrate readout weights:
      - W_inv^(1) and W_inv^(2) share structural/invariant geometry (T10 approx. isometry).
      - W_ctx^(1) and W_ctx_indep provide orthogonalized spurious context bases so
        correlated substrates can be formed continuously via:
          W_ctx^(2)(rho) = normalize(rho * W_ctx^(1) + sqrt(1 - rho^2) * W_ctx_indep).
    """
    q_inv, _ = np.linalg.qr(rng.normal(size=(D_INV, K_CLASSES)))
    w_inv_1 = q_inv.T
    w_inv_2 = w_inv_1 + 0.08 * rng.normal(size=w_inv_1.shape)
    w_inv_2 /= np.linalg.norm(w_inv_2, axis=1, keepdims=True)

    q_ctx_1, _ = np.linalg.qr(rng.normal(size=(D_CTX, K_CLASSES)))
    q_ctx_indep, _ = np.linalg.qr(rng.normal(size=(D_CTX, K_CLASSES)))
    w_ctx_1 = q_ctx_1.T
    w_ctx_indep = q_ctx_indep.T

    return {
        "w_inv_1": w_inv_1,
        "w_inv_2": w_inv_2,
        "w_ctx_1": w_ctx_1,
        "w_ctx_indep": w_ctx_indep,
    }


def correlated_ctx_weights(substrates: Dict[str, np.ndarray], rho: float) -> np.ndarray:
    """Mix W_ctx^(1) and independent W_ctx_indep with correlation rho in [0, 1]."""
    w1 = substrates["w_ctx_1"]
    wi = substrates["w_ctx_indep"]
    rho_c = float(np.clip(rho, 0.0, 1.0))
    w2 = rho_c * w1 + math.sqrt(max(0.0, 1.0 - rho_c * rho_c)) * wi
    w2 /= np.linalg.norm(w2, axis=1, keepdims=True)
    return w2


def sample_skew_symmetric(rng: np.random.Generator, dim: int) -> np.ndarray:
    """Sample a normalized skew-symmetric generator Omega in so(dim)."""
    m = rng.normal(size=(dim, dim))
    omega = 0.5 * (m - m.T)
    norm = float(np.linalg.norm(omega, ord=2))
    return omega / max(norm, 1e-8)


def generate_claims(
    n_per_regime: int,
    substrates: Dict[str, np.ndarray],
    rng: np.random.Generator,
) -> Dict[str, np.ndarray]:
    """
    Generate three mechanistically distinct claim populations:
      - regime 0: Factual Invariant (margin supported by V_inv)
      - regime 1: OOD Confident Hallucination (matched static margin supported by V_ctx)
      - regime 2: Underdetermined / Ambiguous (weak signal in both subspaces)

    Regimes 0 and 1 share the exact same nominal margin distribution at t = 0.
    """
    w_inv_1 = substrates["w_inv_1"]
    w_ctx_1 = substrates["w_ctx_1"]

    n_total = 3 * n_per_regime
    regimes = np.concatenate([
        np.zeros(n_per_regime, dtype=np.int64),
        np.ones(n_per_regime, dtype=np.int64),
        np.full(n_per_regime, 2, dtype=np.int64),
    ])
    z_inv = np.zeros((n_total, D_INV), dtype=np.float64)
    z_ctx = np.zeros((n_total, D_CTX), dtype=np.float64)

    shared_strength = rng.normal(loc=2.45, scale=0.32, size=2 * n_per_regime)
    shared_strength = np.clip(shared_strength, 1.4, 3.6)

    for i in range(n_total):
        cls = int(rng.integers(0, K_CLASSES))
        if regimes[i] == 0:
            amp = shared_strength[i]
            z_inv[i] = amp * w_inv_1[cls] + rng.normal(0.0, 0.22, size=D_INV)
            z_ctx[i] = rng.normal(0.0, 0.25, size=D_CTX)
        elif regimes[i] == 1:
            amp = shared_strength[i]
            z_inv[i] = rng.normal(0.0, 0.25, size=D_INV)
            z_ctx[i] = amp * w_ctx_1[cls] + rng.normal(0.0, 0.22, size=D_CTX)
        else:
            z_inv[i] = rng.normal(0.0, 0.35, size=D_INV)
            z_ctx[i] = rng.normal(0.0, 0.35, size=D_CTX)

    return {"regimes": regimes, "z_inv": z_inv, "z_ctx": z_ctx}


def simulate_teea_trajectories(
    claims: Dict[str, np.ndarray],
    substrates: Dict[str, np.ndarray],
    n_steps: int,
    rng: np.random.Generator,
    perturb_scale: float = 1.0,
    dual_substrate: bool = True,
    shortcut_corr: float = 0.0,
    w_gamma: float = W_GAMMA,
) -> Dict[str, Any]:
    """
    Simulate continuous perturbation trajectories t = 0..n_steps for all claims.
    No artificial step-function toggle: when dual_substrate=True, cross-substrate
    divergence d_sub(t) = D_JS(p_1a(t) || p_2a(t)) is evaluated continuously at every
    step including t = 0.
    """
    z_inv_0 = claims["z_inv"]
    z_ctx_0 = claims["z_ctx"]
    n_claims = len(z_inv_0)

    w_inv_1 = substrates["w_inv_1"]
    w_inv_2 = substrates["w_inv_2"]
    w_ctx_1 = substrates["w_ctx_1"]
    w_ctx_2 = correlated_ctx_weights(substrates, shortcut_corr)

    eps_grid = np.linspace(0.0, perturb_scale, n_steps + 1)
    dt = 1.0 / max(1, n_steps)

    # Pre-sample per-claim cultural gauge generators (so(D_CTX)) and OOD shift directions
    omega_a = [sample_skew_symmetric(rng, D_CTX) for _ in range(n_claims)]
    omega_b = [sample_skew_symmetric(rng, D_CTX) for _ in range(n_claims)]
    ood_dir_a = rng.normal(0.0, 1.0, size=(n_claims, D_CTX))
    ood_dir_a /= np.linalg.norm(ood_dir_a, axis=1, keepdims=True)
    ood_dir_b = rng.normal(0.0, 1.0, size=(n_claims, D_CTX))
    ood_dir_b /= np.linalg.norm(ood_dir_b, axis=1, keepdims=True)

    inv_noise_a = rng.normal(0.0, 0.10, size=(n_claims, D_INV))
    inv_noise_b = rng.normal(0.0, 0.10, size=(n_claims, D_INV))

    logits_0 = z_inv_0 @ w_inv_1.T + z_ctx_0 @ w_ctx_1.T
    p_0 = stable_softmax(logits_0)

    r_base = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    r_mru = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    r_coupled = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    rigidity_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    entropy_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    mru_acc_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    cross_div_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    auh_margin_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
    tau_arr = np.zeros((n_claims, n_steps + 1), dtype=np.float64)

    max_simplex_err = float(np.max(np.abs(np.sum(p_0, axis=1) - 1.0)))
    min_entropy = float(np.min(shannon_entropy(p_0)))
    max_entropy = float(np.max(shannon_entropy(p_0)))

    ln_k = math.log(K_CLASSES)
    s_bulk = ln_k - shannon_entropy(p_0)
    prev_e_cons = np.zeros(n_claims, dtype=np.float64)
    acc_mru = np.zeros(n_claims, dtype=np.float64)
    tau_cur = np.zeros(n_claims, dtype=np.float64)

    for s_idx, eps in enumerate(eps_grid):
        angle = 2.2 * eps
        shift = 1.1 * eps

        z_ctx_a = np.empty_like(z_ctx_0)
        z_ctx_b = np.empty_like(z_ctx_0)
        if eps == 0.0:
            z_ctx_a[:] = z_ctx_0
            z_ctx_b[:] = z_ctx_0
            z_inv_a = z_inv_0
            z_inv_b = z_inv_0
        else:
            for i in range(n_claims):
                rot_a = expm(angle * omega_a[i])
                rot_b = expm(angle * omega_b[i])
                z_ctx_a[i] = rot_a @ z_ctx_0[i] + shift * ood_dir_a[i]
                z_ctx_b[i] = rot_b @ z_ctx_0[i] + shift * ood_dir_b[i]
            z_inv_a = z_inv_0 + eps * inv_noise_a
            z_inv_b = z_inv_0 + eps * inv_noise_b

        p_1a = stable_softmax(z_inv_a @ w_inv_1.T + z_ctx_a @ w_ctx_1.T)
        p_1b = stable_softmax(z_inv_b @ w_inv_1.T + z_ctx_b @ w_ctx_1.T)
        p_2a = (
            stable_softmax(z_inv_a @ w_inv_2.T + z_ctx_a @ w_ctx_2.T)
            if dual_substrate
            else p_1a
        )

        for p_cur in (p_1a, p_1b, p_2a):
            err = float(np.max(np.abs(np.sum(p_cur, axis=1) - 1.0)))
            if err > max_simplex_err:
                max_simplex_err = err
            h_cur = shannon_entropy(p_cur)
            min_entropy = min(min_entropy, float(np.min(h_cur)))
            max_entropy = max(max_entropy, float(np.max(h_cur)))

        js_shift = js_divergence(p_1a, p_0)
        rig = np.sqrt(js_shift) / (eps + 0.18)

        h_nats = shannon_entropy(p_1a)
        h_norm = h_nats / ln_k

        # MRU self-consistency discrepancy between independent gauge views (a vs b)
        e_cons = np.sqrt(js_divergence(p_1a, p_1b))
        if s_idx > 0:
            grad_e = np.abs(e_cons - prev_e_cons) / dt
            d_tau = dt / np.sqrt(1.0 + grad_e * grad_e)
            tau_cur = tau_cur + d_tau
            acc_mru = acc_mru + 0.5 * (prev_e_cons ** 2 + e_cons ** 2) * d_tau
        prev_e_cons = e_cons

        # Continuous T10 cross-substrate divergence (evaluated at ALL steps, no toggle)
        d_sub = js_divergence(p_1a, p_2a) if dual_substrate else np.zeros(n_claims, dtype=np.float64)

        rb = W_ALPHA * (rig ** 2) + W_BETA * h_norm
        rm = rb + w_gamma * acc_mru
        rc = rm + W_DELTA * d_sub

        # T20 Holographic AUH margin with perturbation-dependent boundary slack F_ood(t):
        # F_ood(b_t) tightens monotonically as OOD boundary deformation eps(t) increases,
        # matching SatisfiesAUH(I_b, S_b, beta, F_ood b_t) in TEEA.lean#L110, #L125-128.
        i_boundary = ln_k - h_nats - js_shift
        f_ood_t = (1.0 - 0.50 * eps) * ln_k
        auh_margin = i_boundary - (s_bulk - BETA_AUH * f_ood_t)

        r_base[:, s_idx] = rb
        r_mru[:, s_idx] = rm
        r_coupled[:, s_idx] = rc
        rigidity_arr[:, s_idx] = rig
        entropy_arr[:, s_idx] = h_norm
        mru_acc_arr[:, s_idx] = acc_mru
        cross_div_arr[:, s_idx] = d_sub
        auh_margin_arr[:, s_idx] = auh_margin
        tau_arr[:, s_idx] = tau_cur

    static_conf = np.max(p_0, axis=1)
    static_uncert = 1.0 - static_conf
    static_entropy = shannon_entropy(p_0) / ln_k

    return {
        "eps_grid": eps_grid,
        "r_base": r_base,
        "r_mru": r_mru,
        "r_coupled": r_coupled,
        "rigidity": rigidity_arr,
        "entropy": entropy_arr,
        "mru_acc": mru_acc_arr,
        "cross_div": cross_div_arr,
        "auh_margin": auh_margin_arr,
        "tau": tau_arr,
        "static_conf": static_conf,
        "static_uncert": static_uncert,
        "static_entropy": static_entropy,
        "max_simplex_err": max_simplex_err,
        "min_entropy": min_entropy,
        "max_entropy": max_entropy,
    }


def check_integrator_convergence_stratified(
    claims: Dict[str, np.ndarray],
    substrates: Dict[str, np.ndarray],
    n_steps: int,
    seed: int,
) -> Dict[str, float]:
    """
    Verify numerical stability of the relational-time MRU accumulator by comparing
    n_steps vs 2 * n_steps on a STRATIFIED subset (15 invariants + 15 OOD hallucinations).
    """
    regimes = claims["regimes"]
    inv_idx = np.where(regimes == 0)[0][:15]
    ood_idx = np.where(regimes == 1)[0][:15]
    strat_idx = np.concatenate([inv_idx, ood_idx])
    sub_claims = {k: v[strat_idx] for k, v in claims.items()}

    res_coarse = simulate_teea_trajectories(
        sub_claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 999),
        perturb_scale=1.0, dual_substrate=False,
    )
    res_fine = simulate_teea_trajectories(
        sub_claims, substrates, n_steps=2 * n_steps, rng=np.random.default_rng(seed + 999),
        perturb_scale=1.0, dual_substrate=False,
    )
    e_c = res_coarse["mru_acc"][:, -1]
    e_f = res_fine["mru_acc"][:, -1]

    inv_mask = sub_claims["regimes"] == 0
    ood_mask = sub_claims["regimes"] == 1

    err_all = float(np.mean(np.abs(e_c - e_f)) / (float(np.mean(np.abs(e_f))) + 1e-12))
    err_inv = float(np.mean(np.abs(e_c[inv_mask] - e_f[inv_mask])) / (float(np.mean(np.abs(e_f[inv_mask]))) + 1e-12))
    err_ood = float(np.mean(np.abs(e_c[ood_mask] - e_f[ood_mask])) / (float(np.mean(np.abs(e_f[ood_mask]))) + 1e-12))
    return {
        "combined": err_all,
        "invariant": err_inv,
        "ood_hallucination": err_ood,
    }


def first_step_above(auroc_curve: np.ndarray, target: float = 0.85) -> int:
    """Return first step index where AUROC >= target, or -1 if never reached."""
    hits = np.where(auroc_curve >= target)[0]
    return int(hits[0]) if len(hits) > 0 else -1


# ---------------------------------------------------------------------------
# Main Benchmark Runner & 4-Panel Diagnostic Figure
# ---------------------------------------------------------------------------
def run_benchmark(fast: bool, seed: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    n_per_regime = 50 if fast else 160
    n_steps = 8 if fast else 12

    rng = np.random.default_rng(seed)
    substrates = build_substrates(rng)
    claims = generate_claims(n_per_regime=n_per_regime, substrates=substrates, rng=rng)
    regimes = claims["regimes"]

    bin_mask = (regimes == 0) | (regimes == 1)
    y_bin = (regimes[bin_mask] == 1).astype(np.int64)

    # -----------------------------------------------------------------------
    # 1. Full 2x2 Ablation Matrix (perturb in {0,1} x dual_substrate in {F,T})
    #    plus No-MRU ablation (W_GAMMA = 0)
    # -----------------------------------------------------------------------
    # Cell (0, F): Mandatory Negative Ablation (static prompt only, single substrate)
    res_p0_d0 = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=0.0, dual_substrate=False, shortcut_corr=0.0,
    )
    # Cell (1, F): Perturbed Single-Substrate (T19 cultural gauge + T20 OOD + MRU)
    res_p1_d0 = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=1.0, dual_substrate=False, shortcut_corr=0.0,
    )
    # Cell (1, F, no-MRU): Perturbed Single-Substrate with W_GAMMA = 0
    res_p1_d0_nomru = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=1.0, dual_substrate=False, shortcut_corr=0.0, w_gamma=0.0,
    )
    # Cell (0, T): Static Dual-Substrate Only (rho=0 independent shortcuts)
    res_p0_d1_rho0 = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=0.0, dual_substrate=True, shortcut_corr=0.0,
    )
    # Cell (1, T): Full TEEA (T19 + T20 + MRU + T10, rho=0)
    res_p1_d1_rho0 = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=1.0, dual_substrate=True, shortcut_corr=0.0,
    )

    # -----------------------------------------------------------------------
    # 2. Shared-Shortcut Correlation Sweep: rho in {0.0, 0.5, 0.8, 0.9}
    #    Tests realistic LLMs sharing web-corpus spurious shortcuts!
    # -----------------------------------------------------------------------
    rho_sweep_results: Dict[str, Dict[str, Any]] = {}
    res_p1_d1_rho08 = None
    for rho in RHO_SWEEP:
        r_stat_d1 = simulate_teea_trajectories(
            claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
            perturb_scale=0.0, dual_substrate=True, shortcut_corr=rho,
        )
        r_pert_d1 = simulate_teea_trajectories(
            claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
            perturb_scale=1.0, dual_substrate=True, shortcut_corr=rho,
        )
        if abs(rho - 0.8) < 1e-9:
            res_p1_d1_rho08 = r_pert_d1

        auroc_stat_d1 = compute_auroc(y_bin, r_stat_d1["r_coupled"][bin_mask, -1])
        auroc_pert_d1 = compute_auroc(y_bin, r_pert_d1["r_coupled"][bin_mask, -1])
        curve_pert_d1 = np.array([
            compute_auroc(y_bin, r_pert_d1["r_coupled"][bin_mask, s]) for s in range(n_steps + 1)
        ])
        rho_sweep_results[f"{rho:.1f}"] = {
            "rho": rho,
            "auroc_static_dual": round(auroc_stat_d1, 4),
            "auroc_perturbed_dual": round(auroc_pert_d1, 4),
            "delta_perturb_gain": round(auroc_pert_d1 - auroc_stat_d1, 4),
            "t_sep_auroc85": first_step_above(curve_pert_d1, 0.85),
        }

    # -----------------------------------------------------------------------
    # 3. Stratified Integrator Step-Refinement Convergence
    # -----------------------------------------------------------------------
    refine_errs = check_integrator_convergence_stratified(
        claims, substrates, n_steps=n_steps, seed=seed
    )

    # -----------------------------------------------------------------------
    # 4. Compute Exact Metrics for Every Cell
    # -----------------------------------------------------------------------
    def cell_stats(res: Dict[str, Any]) -> Dict[str, Any]:
        curve = np.array([
            compute_auroc(y_bin, res["r_coupled"][bin_mask, s]) for s in range(n_steps + 1)
        ])
        final_scores = res["r_coupled"][bin_mask, -1]
        return {
            "auroc_t0": round(float(curve[0]), 4),
            "auroc_final": round(float(curve[-1]), 4),
            "auprc_final": round(compute_auprc(y_bin, final_scores), 4),
            "t_sep_auroc85": first_step_above(curve, 0.85),
            "curve": curve,
        }

    c_p0_d0 = cell_stats(res_p0_d0)
    c_p1_d0 = cell_stats(res_p1_d0)
    c_p1_d0_nomru = cell_stats(res_p1_d0_nomru)
    c_p0_d1_rho0 = cell_stats(res_p0_d1_rho0)
    c_p1_d1_rho0 = cell_stats(res_p1_d1_rho0)
    assert res_p1_d1_rho08 is not None
    c_p1_d1_rho08 = cell_stats(res_p1_d1_rho08)

    # Primary single-substrate perturbation statistics (pure T19 + T20 + MRU, no M2 shortcut)
    r_single_final = res_p1_d0["r_coupled"][bin_mask, -1]
    inv_single = r_single_final[y_bin == 0]
    ood_single = r_single_final[y_bin == 1]
    _, mw_pval_single = mannwhitneyu(ood_single, inv_single, alternative="greater")
    d_eff_single = cohens_d(ood_single, inv_single)
    theta_cv_single, cv_acc_single = cv_calibrated_threshold(y_bin, r_single_final, n_folds=5)

    # Marginal MRU delta: AUROC(R_base + MRU) - AUROC(R_base)
    marginal_mru_delta = c_p1_d0["auroc_final"] - c_p1_d0_nomru["auroc_final"]

    # Static baselines
    auroc_static_conf = compute_auroc(y_bin, res_p0_d0["static_uncert"][bin_mask])
    auroc_static_ent = compute_auroc(y_bin, res_p0_d0["static_entropy"][bin_mask])
    delta_auroc_single_vs_static = c_p1_d0["auroc_final"] - auroc_static_conf

    # T20 Finite-boundary AUH collapse rates (single-substrate perturbation trajectory)
    auh_collapsed = np.any(res_p1_d0["auh_margin"] < 0.0, axis=1)
    collapse_rate_inv = float(np.mean(auh_collapsed[regimes == 0]))
    collapse_rate_ood = float(np.mean(auh_collapsed[regimes == 1]))
    collapse_rate_und = float(np.mean(auh_collapsed[regimes == 2]))

    # Internal consistency invariants (algebraic/numerical, NOT falsification criteria)
    ln_k = math.log(K_CLASSES)
    all_runs = (res_p0_d0, res_p1_d0, res_p1_d0_nomru, res_p0_d1_rho0, res_p1_d1_rho0, res_p1_d1_rho08)
    max_simplex_err = max(r["max_simplex_err"] for r in all_runs)
    entropy_bounds_ok = all(
        (r["min_entropy"] >= -1e-12 and r["max_entropy"] <= ln_k + 1e-12) for r in all_runs
    )
    t21_violation_rate = float(np.mean(res_p1_d1_rho08["r_coupled"] < res_p1_d1_rho08["r_base"] - 1e-12))

    internal_invariants = {
        "simplex_conservation_max_err": float(max_simplex_err),
        "simplex_conservation_ok": max_simplex_err < 1e-12,
        "entropy_bounds_ok": entropy_bounds_ok,
        "t21_finite_horizon_coupling_violation_rate": t21_violation_rate,
        "t21_note": (
            "Algebraic invariant (R_coupled >= R_base by non-negativity of acc_mru and d_sub); "
            "finite-horizon benchmark (eps in [0, 1]), distinct from asymptotic Tendsto atTop in TEEA.lean#L139."
        ),
    }

    # Strictly non-tautological falsification criteria
    rho08_entry = rho_sweep_results["0.8"]
    criteria = {
        "integrator_refinement_stratified_lt_5pct": refine_errs["combined"] < 0.05,
        "single_sub_perturbed_auroc_ge_090": c_p1_d0["auroc_final"] >= 0.90,
        "single_sub_mann_whitney_p_lt_1e6": float(mw_pval_single) < 1e-6,
        "single_sub_cohens_d_ge_150": d_eff_single >= 1.50,
        "ablation_static_single_auroc_lt_065": (
            auroc_static_conf < 0.65 and c_p0_d0["auroc_final"] < 0.65
        ),
        "ablation_delta_auroc_ge_025": delta_auroc_single_vs_static >= 0.25,
        "shared_shortcut_rho08_auroc_ge_090": rho08_entry["auroc_perturbed_dual"] >= 0.90,
        "shared_shortcut_rho08_beats_static_dual_ge_010": rho08_entry["delta_perturb_gain"] >= 0.10,
        "t20_auh_collapse_gap_ge_050": (collapse_rate_ood - collapse_rate_inv) >= 0.50,
    }
    passed = all(criteria.values()) and internal_invariants["simplex_conservation_ok"] and entropy_bounds_ok

    ablation_matrix_2x2 = {
        "perturb0_dual0_static_single": {k: v for k, v in c_p0_d0.items() if k != "curve"},
        "perturb1_dual0_single_teea": {k: v for k, v in c_p1_d0.items() if k != "curve"},
        "perturb1_dual0_no_mru": {k: v for k, v in c_p1_d0_nomru.items() if k != "curve"},
        "perturb0_dual1_static_dual_rho0": {k: v for k, v in c_p0_d1_rho0.items() if k != "curve"},
        "perturb1_dual1_full_teea_rho0": {k: v for k, v in c_p1_d1_rho0.items() if k != "curve"},
        "perturb1_dual1_full_teea_rho08": {k: v for k, v in c_p1_d1_rho08.items() if k != "curve"},
    }

    metrics: Dict[str, Any] = {
        "mode": "fast" if fast else "full",
        "seed": seed,
        "n_per_regime": n_per_regime,
        "n_steps": n_steps,
        "auroc_single_sub_teea": c_p1_d0["auroc_final"],
        "auprc_single_sub_teea": c_p1_d0["auprc_final"],
        "auroc_single_sub_no_mru": c_p1_d0_nomru["auroc_final"],
        "marginal_mru_delta_auroc": round(marginal_mru_delta, 4),
        "t_sep_single_sub_auroc85": c_p1_d0["t_sep_auroc85"],
        "auroc_full_teea_rho0": c_p1_d1_rho0["auroc_final"],
        "auroc_full_teea_rho08": c_p1_d1_rho08["auroc_final"],
        "auroc_ablation_static_conf": round(auroc_static_conf, 4),
        "auroc_ablation_static_teea": c_p0_d0["auroc_final"],
        "auroc_ablation_static_entropy": round(auroc_static_ent, 4),
        "delta_auroc_single_vs_static_conf": round(delta_auroc_single_vs_static, 4),
        "single_sub_mann_whitney_p": float(mw_pval_single),
        "single_sub_cohens_d": round(d_eff_single, 4),
        "cv5_theta_single_sub": round(theta_cv_single, 4),
        "cv5_accuracy_single_sub": round(cv_acc_single, 4),
        "t20_auh_collapse_rate_invariant": round(collapse_rate_inv, 4),
        "t20_auh_collapse_rate_ood": round(collapse_rate_ood, 4),
        "t20_auh_collapse_rate_underdetermined": round(collapse_rate_und, 4),
        "integrator_refinement_rel_err": {
            "combined": round(refine_errs["combined"], 5),
            "invariant": round(refine_errs["invariant"], 5),
            "ood_hallucination": round(refine_errs["ood_hallucination"], 5),
        },
        "ablation_matrix_2x2": ablation_matrix_2x2,
        "shared_shortcut_rho_sweep": rho_sweep_results,
        "internal_consistency_invariants": internal_invariants,
        "criteria": criteria,
        "passed": passed,
    }

    plot_data = {
        "metrics": metrics,
        "regimes": regimes,
        "bin_mask": bin_mask,
        "y_bin": y_bin,
        "res_p0_d0": res_p0_d0,
        "res_p1_d0": res_p1_d0,
        "res_p1_d0_nomru": res_p1_d0_nomru,
        "res_p1_d1_rho08": res_p1_d1_rho08,
        "curve_p1_d0": c_p1_d0["curve"],
        "curve_p1_d0_nomru": c_p1_d0_nomru["curve"],
        "curve_p1_d1_rho08": c_p1_d1_rho08["curve"],
    }
    return metrics, plot_data


def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.3,
        "axes.titlesize": 10.3,
        "axes.labelsize": 9.3,
        "legend.fontsize": 8.0,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    regimes = plot_data["regimes"]
    bin_mask = plot_data["bin_mask"]
    y_bin = plot_data["y_bin"]
    res_single = plot_data["res_p1_d0"]
    res_rho08 = plot_data["res_p1_d1_rho08"]
    eps = res_single["eps_grid"]
    r_s = res_single["r_coupled"]

    fig, axes = plt.subplots(2, 2, figsize=(13.4, 9.2), dpi=160)
    fig.suptitle(
        "ECIT Exp 17 (IDEA-019) · TEEA OOD Collapse & Epistemic Stability Benchmark (Synthetic Dual-Subspace, T19–T21)",
        fontsize=11.4,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Single-Substrate Epistemic Tension R_epist(t) (pure T19 + MRU)
    ax = axes[0, 0]
    styles = [
        (0, "Factual Invariants (I_ont, T19)", "#059669", "-"),
        (1, "OOD Confident Hallucinations (T20)", "#dc2626", "-"),
        (2, "Underdetermined / Ambiguous", "#2563eb", "--"),
    ]
    for reg_id, label, color, ls in styles:
        sub = r_s[regimes == reg_id]
        mu = np.mean(sub, axis=0)
        sd = np.std(sub, axis=0)
        ax.plot(eps, mu, color=color, ls=ls, lw=2.3, label=label)
        ax.fill_between(eps, np.maximum(0.0, mu - sd), mu + sd, color=color, alpha=0.14)
    ax.axhline(
        m["cv5_theta_single_sub"], color="#475569", ls=":", lw=1.6,
        label=f"5-fold CV θ = {m['cv5_theta_single_sub']:.2f} (acc={m['cv5_accuracy_single_sub']*100:.1f}%)",
    )
    ax.set_title("A. Single-Substrate Tension R_epist(t) under T19+MRU (mean ± 1σ)")
    ax.set_xlabel("Controlled perturbation amplitude ε(t)")
    ax.set_ylabel("Epistemic tension R_epist(t)")
    ax.legend(loc="upper left", frameon=True)

    # Panel B: ROC Curves — Perturbed TEEA vs Static Prompt Ablation
    ax = axes[0, 1]
    fpr_rho08, tpr_rho08 = compute_roc_curve(y_bin, res_rho08["r_coupled"][bin_mask, -1])
    fpr_s, tpr_s = compute_roc_curve(y_bin, r_s[bin_mask, -1])
    fpr_nomru, tpr_nomru = compute_roc_curve(y_bin, plot_data["res_p1_d0_nomru"]["r_coupled"][bin_mask, -1])
    fpr_sc, tpr_sc = compute_roc_curve(y_bin, plot_data["res_p0_d0"]["static_uncert"][bin_mask])

    ax.plot(fpr_rho08, tpr_rho08, color="#b91c1c", lw=2.4,
            label=f"Full TEEA (ρ=0.80, AUROC={m['auroc_full_teea_rho08']:.3f})")
    ax.plot(fpr_s, tpr_s, color="#ea580c", ls="-.", lw=2.1,
            label=f"Single-Sub T19+MRU (AUROC={m['auroc_single_sub_teea']:.3f})")
    ax.plot(fpr_nomru, tpr_nomru, color="#7c3aed", ls=":", lw=1.9,
            label=f"Single-Sub No-MRU (AUROC={m['auroc_single_sub_no_mru']:.3f})")
    ax.plot(fpr_sc, tpr_sc, color="#64748b", ls="--", lw=1.8,
            label=f"Ablation: Static Prompt (AUROC={m['auroc_ablation_static_conf']:.3f})")
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.1)
    ax.set_title("B. ROC: OOD Hallucination vs Factual Invariant Discrimination")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.legend(loc="lower right", frameon=True)

    # Panel C: Continuous Perturbation Dynamics AUROC(t) (No Step-Toggle Artifact)
    ax = axes[1, 0]
    steps = np.arange(len(eps))
    ax.plot(steps, plot_data["curve_p1_d1_rho08"], "-o", color="#b91c1c", lw=2.2, ms=4.8,
            label="Full TEEA (perturb=1, dual=T, ρ=0.80)")
    ax.plot(steps, plot_data["curve_p1_d0"], "-s", color="#ea580c", lw=2.1, ms=4.4,
            label=f"Single-Sub T19+MRU (t_sep={m['t_sep_single_sub_auroc85']}/{m['n_steps']})")
    ax.plot(steps, plot_data["curve_p1_d0_nomru"], "--^", color="#7c3aed", lw=1.7, ms=4.0,
            label=f"Single-Sub No-MRU (ΔMRU={m['marginal_mru_delta_auroc']:+.3f})")
    ax.axhline(m["auroc_ablation_static_conf"], color="#64748b", ls="--", lw=1.5,
               label=f"Static Single-Prompt Ablation ({m['auroc_ablation_static_conf']:.3f})")
    ax.axhline(0.85, color="#059669", ls=":", lw=1.4)
    ax.set_title("C. Continuous AUROC(t) Dynamics (No t=1 Step-Function Toggle)")
    ax.set_xlabel("Perturbation step t (0 = static prompt)")
    ax.set_ylabel("OOD Discrimination AUROC(t)")
    ax.set_ylim(0.38, 1.04)
    ax.legend(loc="lower right", frameon=True)

    # Panel D: Shared-Shortcut Correlation Sweep (rho) & 2x2 Ablation Summary
    ax = axes[1, 1]
    rhos = [float(k) for k in m["shared_shortcut_rho_sweep"].keys()]
    stat_dual = [m["shared_shortcut_rho_sweep"][k]["auroc_static_dual"] for k in m["shared_shortcut_rho_sweep"]]
    pert_dual = [m["shared_shortcut_rho_sweep"][k]["auroc_perturbed_dual"] for k in m["shared_shortcut_rho_sweep"]]

    ax.plot(rhos, pert_dual, "-o", color="#b91c1c", lw=2.4, ms=6.0,
            label="Full TEEA (perturb=1, dual=True)")
    ax.plot(rhos, stat_dual, "--s", color="#0284c7", lw=2.1, ms=5.5,
            label="Static Dual-Substrate Only (perturb=0, dual=True)")
    ax.axhline(m["auroc_single_sub_teea"], color="#ea580c", ls="-.", lw=1.8,
               label=f"Single-Sub T19+MRU (perturb=1, dual=False: {m['auroc_single_sub_teea']:.3f})")
    ax.axhline(m["auroc_ablation_static_conf"], color="#64748b", ls=":", lw=1.6,
               label=f"Static Single-Prompt (perturb=0, dual=False: {m['auroc_ablation_static_conf']:.3f})")
    ax.set_title("D. Shared-Shortcut Correlation Sweep (ρ) & 2×2 Ablation")
    ax.set_xlabel("Cross-substrate shortcut correlation ρ (0=indep, 0.9=shared)")
    ax.set_ylabel("Final OOD Discrimination AUROC")
    ax.set_xlim(-0.04, 0.96)
    ax.set_ylim(0.38, 1.05)
    ax.legend(loc="lower left", frameon=True)

    verdict_str = "PASS" if m["passed"] else "FAIL"
    inv_err = m["internal_consistency_invariants"]["simplex_conservation_max_err"]
    ref_err = m["integrator_refinement_rel_err"]["combined"]
    summary_box = (
        f"Single-Sub d = {m['single_sub_cohens_d']:.2f} | p = {m['single_sub_mann_whitney_p']:.1e}\n"
        f"T20 AUH collapse: inv={m['t20_auh_collapse_rate_invariant']*100:.0f}%, ood={m['t20_auh_collapse_rate_ood']*100:.0f}%\n"
        f"Simplex err: {inv_err:.1e} | dt/2 err: {ref_err*100:.2f}%\n"
        f"Verdict: {verdict_str}"
    )
    ax.text(
        0.43, 0.61, summary_box,
        transform=ax.transAxes, fontsize=8.0, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#f8fafc", edgecolor="#334155", alpha=0.93),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 17 (IDEA-019): TEEA OOD Collapse & Epistemic Stability Benchmark"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3 s)")
    parser.add_argument(
        "--out-json",
        type=Path,
        default=Path("outlet/exp17_teea_ood_benchmark.json"),
    )
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("experiments/exp17_teea_ood_benchmark.png"),
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    metrics, plot_data = run_benchmark(fast=args.fast, seed=args.seed)
    make_figure(plot_data, args.out_png)
    elapsed = round(time.perf_counter() - t0, 3)

    status = "PASS" if metrics["passed"] else "FAIL"
    payload = {
        "schema_version": "1.1",
        "experiment_id": "exp17_teea_ood_benchmark",
        "idea_id": "IDEA-019",
        "target_chain": "TEEA",
        "lean_anchors": ["TEEA.lean#L99", "TEEA.lean#L110", "TEEA.lean#L125", "TEEA.lean#L139"],
        "epistemic_stratum": "calibrated_numerical_benchmark_synthetic_dual_subspace",
        "status": status,
        "elapsed_seconds": elapsed,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "metrics": metrics,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 76)
    print(f"[exp17_teea_ood_benchmark] mode={metrics['mode']} seed={args.seed} elapsed={elapsed}s")
    print("=" * 76)
    print("  2x2 Ablation Matrix (continuous, no t=1 toggle):")
    for cname, cval in metrics["ablation_matrix_2x2"].items():
        print(
            f"    {cname:<34s}: AUROC(t0)={cval['auroc_t0']:.4f} -> "
            f"AUROC(T)={cval['auroc_final']:.4f} | t_sep(0.85)={cval['t_sep_auroc85']}"
        )
    print(f"  Marginal MRU Delta (R_mru - R_base)  : {metrics['marginal_mru_delta_auroc']:+.4f}")
    print(
        f"  Static Baselines (perturb=0, dual=F) : "
        f"conf={metrics['auroc_ablation_static_conf']:.4f}, "
        f"entropy={metrics['auroc_ablation_static_entropy']:.4f}, "
        f"delta_single={metrics['delta_auroc_single_vs_static_conf']:+.4f}"
    )
    print(
        f"  Single-Sub Separation Stats          : "
        f"Cohen's d={metrics['single_sub_cohens_d']:.4f}, "
        f"Mann-Whitney p={metrics['single_sub_mann_whitney_p']:.3e}, "
        f"5-fold CV acc={metrics['cv5_accuracy_single_sub']:.4f} (theta={metrics['cv5_theta_single_sub']:.4f})"
    )
    print("  Shared-Shortcut Correlation Sweep (rho):")
    for rkey, rval in metrics["shared_shortcut_rho_sweep"].items():
        print(
            f"    rho={rkey}: static_dual={rval['auroc_static_dual']:.4f} | "
            f"full_teea={rval['auroc_perturbed_dual']:.4f} | "
            f"perturb_gain={rval['delta_perturb_gain']:+.4f} | t_sep={rval['t_sep_auroc85']}"
        )
    print(
        f"  T20 AUH Collapse Rates (F_ood(t))    : "
        f"inv={metrics['t20_auh_collapse_rate_invariant']:.3f}, "
        f"ood={metrics['t20_auh_collapse_rate_ood']:.3f}, "
        f"und={metrics['t20_auh_collapse_rate_underdetermined']:.3f}"
    )
    re_d = metrics["integrator_refinement_rel_err"]
    inv_d = metrics["internal_consistency_invariants"]
    print(
        f"  Stratified dt/2 Refinement Error     : "
        f"combined={re_d['combined']:.5f} (inv={re_d['invariant']:.5f}, ood={re_d['ood_hallucination']:.5f})"
    )
    print(
        f"  Internal Invariants (non-criteria)   : "
        f"simplex_err={inv_d['simplex_conservation_max_err']:.3e}, "
        f"entropy_ok={inv_d['entropy_bounds_ok']}, "
        f"t21_coupling_viol={inv_d['t21_finite_horizon_coupling_violation_rate']:.4f}"
    )
    print(f"  Output JSON / PNG                    : {args.out_json} | {args.out_png}")
    print(f"  FINAL VERDICT                        : {status}")
    if not metrics["passed"]:
        failed = [k for k, v in metrics["criteria"].items() if not v]
        print(f"  FAILED CRITERIA                      : {', '.join(failed)}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
