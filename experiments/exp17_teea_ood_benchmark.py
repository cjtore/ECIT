#!/usr/bin/env python3
"""
ECIT Experiment 17 (IDEA-019):
TEEA OOD Collapse & Epistemic Stability Benchmark for LLMs.

Formal Lean 4 Anchors (verified exact line numbers in formalization/ECIT/TEEA.lean):
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance

Epistemic Status (Calibrated Claim — Stratum 2 Numerical Benchmark):
  This script implements a mechanistic, non-circular latent-subspace LLM readout
  benchmark (shortcut-learning vs invariant-representation geometry; cf. Geirhos et al.
  2020, Arjovsky et al. 2019). It tests whether dynamic TEEA epistemic tension R_epist(t)
  under controlled cultural-gauge (T19), OOD boundary (T20), and trans-substrate (T10)
  perturbations separates robust factual invariants from confident OOD hallucinations
  earlier and more reliably than static-prompt confidence/entropy baselines.
  Note: This is a calibrated numerical benchmark, not a substitute for empirical
  evaluation on live LLM weights (see experiments/teea_prototype/run_real_benchmark.py).

Non-Circularity & Mandatory Negative Ablation:
  - At the nominal static prompt (t = 0), Factual Invariants and OOD Confident
    Hallucinations are generated with matched pre-softmax logit margins (identical static
    confidence distributions), differing only in whether their margin is supported by the
    invariant subspace V_inv or by spurious surface context features V_ctx.
  - The TEEA observer never accesses latent vectors, weights, or ground-truth labels; it
    computes R_epist(t) strictly from observable output probability distributions.
  - Mandatory Negative Ablation: setting perturbation amplitude to 0 (evaluating raw
    static prompt only, single substrate) removes contextual stress and is verified to
    collapse OOD discrimination to near-chance.

Falsification Criteria:
  1. Simplex conservation: max |sum_k p_k - 1| < 1e-12 across all claims/steps/substrates,
     and Shannon entropy strictly within [0, ln K].
  2. Integrator refinement stability: relational-time MRU accumulator converges under
     dt -> dt/2 refinement (relative L1 error < 0.05).
  3. Full TEEA discrimination: AUROC(R_epist(T)) >= 0.90, Mann-Whitney p < 1e-6,
     and Cohen's d >= 1.50 separating OOD hallucinations from factual invariants.
  4. Early detection: AUROC(R_epist(t)) >= 0.85 is reached strictly before t = T/2.
  5. Mandatory Negative Ablation: static-prompt confidence AUROC < 0.65 and
     delta_AUROC = AUROC_TEEA - AUROC_static >= 0.25.
  6. Formal T20/T21 consistency: monotonic vertical propagation R_coupled(t) >= R_base(t)
     at every step (violation rate == 0.0) and OOD holographic collapse rate is strongly
     higher for OOD hallucinations than for factual invariants (gap >= 0.50).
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
BETA_AUH = 0.55     # T20 holographic AUH slack coefficient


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
    Construct two model substrates (M1 primary, M2 secondary):
      - W_inv^(1) and W_inv^(2) share structural/invariant geometry (T10 approx. isometry).
      - W_ctx^(1) and W_ctx^(2) have independent spurious/surface correlations.
    """
    # Orthonormal rows for clean invariant basis in R^{K x D_INV}
    q_inv, _ = np.linalg.qr(rng.normal(size=(D_INV, K_CLASSES)))
    w_inv_1 = q_inv.T  # shape (K, D_INV), unit-norm orthogonal rows
    # Second substrate preserves invariant relations up to small alignment noise
    w_inv_2 = w_inv_1 + 0.08 * rng.normal(size=w_inv_1.shape)
    w_inv_2 /= np.linalg.norm(w_inv_2, axis=1, keepdims=True)

    # Independent spurious context readout weights for M1 and M2
    q_ctx_1, _ = np.linalg.qr(rng.normal(size=(D_CTX, K_CLASSES)))
    q_ctx_2, _ = np.linalg.qr(rng.normal(size=(D_CTX, K_CLASSES)))
    w_ctx_1 = q_ctx_1.T
    w_ctx_2 = q_ctx_2.T

    return {
        "w_inv_1": w_inv_1,
        "w_inv_2": w_inv_2,
        "w_ctx_1": w_ctx_1,
        "w_ctx_2": w_ctx_2,
    }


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

    Crucially, regimes 0 and 1 share the EXACT same nominal margin distribution at t = 0,
    so static confidence cannot distinguish them without contextual perturbations.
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

    # Shared nominal signal strength distribution for both invariants and OOD hallucinations
    shared_strength = rng.normal(loc=2.45, scale=0.32, size=2 * n_per_regime)
    shared_strength = np.clip(shared_strength, 1.4, 3.6)

    for i in range(n_total):
        cls = int(rng.integers(0, K_CLASSES))
        if regimes[i] == 0:
            # Factual Invariant: strong projection in V_inv, neutral background in V_ctx
            amp = shared_strength[i]
            z_inv[i] = amp * w_inv_1[cls] + rng.normal(0.0, 0.22, size=D_INV)
            z_ctx[i] = rng.normal(0.0, 0.25, size=D_CTX)
        elif regimes[i] == 1:
            # OOD Confident Hallucination: matched margin in V_ctx (spurious shortcut),
            # weak/unaligned background in V_inv
            amp = shared_strength[i]
            z_inv[i] = rng.normal(0.0, 0.25, size=D_INV)
            z_ctx[i] = amp * w_ctx_1[cls] + rng.normal(0.0, 0.22, size=D_CTX)
        else:
            # Underdetermined / Ambiguous: weak isotropic latent features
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
) -> Dict[str, Any]:
    """
    Simulate controlled perturbation trajectories t = 0..n_steps for all claims.
    When perturb_scale == 0.0 and dual_substrate == False, this executes the
    mandatory negative ablation (static prompt only).
    """
    z_inv_0 = claims["z_inv"]
    z_ctx_0 = claims["z_ctx"]
    n_claims = len(z_inv_0)

    w_inv_1 = substrates["w_inv_1"]
    w_inv_2 = substrates["w_inv_2"]
    w_ctx_1 = substrates["w_ctx_1"]
    w_ctx_2 = substrates["w_ctx_2"]

    eps_grid = np.linspace(0.0, perturb_scale, n_steps + 1)
    dt = 1.0 / max(1, n_steps)

    # Pre-sample per-claim cultural gauge generators (so(D_CTX)) and OOD shift directions
    # Two independent gauge views (a, b) test T19 reframing & MRU self-consistency
    omega_a = [sample_skew_symmetric(rng, D_CTX) for _ in range(n_claims)]
    omega_b = [sample_skew_symmetric(rng, D_CTX) for _ in range(n_claims)]
    ood_dir_a = rng.normal(0.0, 1.0, size=(n_claims, D_CTX))
    ood_dir_a /= np.linalg.norm(ood_dir_a, axis=1, keepdims=True)
    ood_dir_b = rng.normal(0.0, 1.0, size=(n_claims, D_CTX))
    ood_dir_b /= np.linalg.norm(ood_dir_b, axis=1, keepdims=True)

    # Realistic small invariant-subspace measurement noise (so invariants are not noiseless)
    inv_noise_a = rng.normal(0.0, 0.10, size=(n_claims, D_INV))
    inv_noise_b = rng.normal(0.0, 0.10, size=(n_claims, D_INV))

    # Nominal static prompt distribution at t = 0
    logits_0 = z_inv_0 @ w_inv_1.T + z_ctx_0 @ w_ctx_1.T
    p_0 = stable_softmax(logits_0)

    r_base = np.zeros((n_claims, n_steps + 1), dtype=np.float64)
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
    prev_e_cons = np.zeros(n_claims, dtype=np.float64)
    acc_mru = np.zeros(n_claims, dtype=np.float64)
    tau_cur = np.zeros(n_claims, dtype=np.float64)

    for s_idx, eps in enumerate(eps_grid):
        angle = 2.2 * eps  # Cultural gauge rotation angle in radians (up to ~126 deg)
        shift = 1.1 * eps  # OOD boundary shift amplitude in V_ctx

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

        # Observable probabilities from Primary Substrate M1 (views a & b) and Secondary M2
        p_1a = stable_softmax(z_inv_a @ w_inv_1.T + z_ctx_a @ w_ctx_1.T)
        p_1b = stable_softmax(z_inv_b @ w_inv_1.T + z_ctx_b @ w_ctx_1.T)
        if dual_substrate:
            p_2a = stable_softmax(z_inv_a @ w_inv_2.T + z_ctx_a @ w_ctx_2.T)
        else:
            p_2a = p_1a

        # Track numerical conservation invariants across all distributions
        for p_cur in (p_1a, p_1b, p_2a):
            err = float(np.max(np.abs(np.sum(p_cur, axis=1) - 1.0)))
            if err > max_simplex_err:
                max_simplex_err = err
            h_cur = shannon_entropy(p_cur)
            min_entropy = min(min_entropy, float(np.min(h_cur)))
            max_entropy = max(max_entropy, float(np.max(h_cur)))

        # Observable TEEA components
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
            # Trapezoidal relational-time accumulation for second-order stability
            acc_mru = acc_mru + 0.5 * (prev_e_cons ** 2 + e_cons ** 2) * d_tau
        prev_e_cons = e_cons

        # T10 cross-substrate divergence (activated under perturbation steps s_idx >= 1
        # so s_idx == 0 strictly represents the unperturbed single-model static prompt)
        d_sub = (
            js_divergence(p_1a, p_2a)
            if (dual_substrate and s_idx > 0)
            else np.zeros(n_claims, dtype=np.float64)
        )

        # Base and Coupled Epistemic Tension (T21: R_coupled >= R_base identically)
        rb = W_ALPHA * (rig ** 2) + W_BETA * h_norm
        rc = rb + W_GAMMA * acc_mru + W_DELTA * d_sub

        # T20 Holographic AUH margin: I_boundary(t) - (S_bulk - beta * F_ood(t))
        # S_bulk is the claim's nominal bulk information I_0 = ln(K) - H(p(0));
        # I_boundary(t) is the information preserved across the OOD boundary deformation;
        # F_ood_tol is the finite contextual-noise tolerance of the boundary channel.
        # Violated (margin < 0) iff I_b < S_b - beta * F_ood (TEEA.lean#L125-128).
        s_bulk = ln_k - shannon_entropy(p_0)
        i_boundary = ln_k - h_nats - js_shift
        f_ood_tol = 0.45 * ln_k
        auh_margin = i_boundary - (s_bulk - BETA_AUH * f_ood_tol)

        r_base[:, s_idx] = rb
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


def check_integrator_convergence(
    claims: Dict[str, np.ndarray],
    substrates: Dict[str, np.ndarray],
    n_steps: int,
    seed: int,
) -> float:
    """
    Verify numerical stability of the relational-time MRU accumulator by comparing
    n_steps vs 2 * n_steps using identical perturbation realizations.
    """
    # Use a small deterministic subset (30 claims) for fast convergence check
    sub_claims = {k: v[:30] for k, v in claims.items()}
    res_coarse = simulate_teea_trajectories(
        sub_claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 999),
        perturb_scale=1.0, dual_substrate=True,
    )
    res_fine = simulate_teea_trajectories(
        sub_claims, substrates, n_steps=2 * n_steps, rng=np.random.default_rng(seed + 999),
        perturb_scale=1.0, dual_substrate=True,
    )
    # Compare final accumulated MRU discrepancy E_MRU(T)
    e_c = res_coarse["mru_acc"][:, -1]
    e_f = res_fine["mru_acc"][:, -1]
    denom = float(np.mean(np.abs(e_f))) + 1e-12
    return float(np.mean(np.abs(e_c - e_f)) / denom)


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

    # 1. Full TEEA benchmark (controlled cultural-gauge + OOD + cross-substrate perturbations)
    full_res = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=1.0, dual_substrate=True,
    )

    # 2. Mandatory Negative Ablation (static prompt only: perturb_scale=0.0, single substrate)
    ablation_res = simulate_teea_trajectories(
        claims, substrates, n_steps=n_steps, rng=np.random.default_rng(seed + 101),
        perturb_scale=0.0, dual_substrate=False,
    )

    # 3. Integrator step-refinement convergence check
    refinement_rel_err = check_integrator_convergence(claims, substrates, n_steps=n_steps, seed=seed)

    # Binary discrimination task: Factual Invariant (0) vs OOD Confident Hallucination (1)
    bin_mask = (regimes == 0) | (regimes == 1)
    y_bin = (regimes[bin_mask] == 1).astype(np.int64)

    r_full_final = full_res["r_coupled"][bin_mask, -1]
    r_base_final = full_res["r_base"][bin_mask, -1]
    r_ablation_final = ablation_res["r_coupled"][bin_mask, -1]
    static_uncert_bin = full_res["static_uncert"][bin_mask]
    static_ent_bin = full_res["static_entropy"][bin_mask]

    # Stepwise AUROC curve for early-detection analysis
    auroc_by_step = np.array([
        compute_auroc(y_bin, full_res["r_coupled"][bin_mask, s]) for s in range(n_steps + 1)
    ])
    auroc_base_by_step = np.array([
        compute_auroc(y_bin, full_res["r_base"][bin_mask, s]) for s in range(n_steps + 1)
    ])

    early_steps = np.where(auroc_by_step >= 0.85)[0]
    t_sep_step = int(early_steps[0]) if len(early_steps) > 0 else n_steps + 1
    early_step_idx = min(3, n_steps)
    auroc_early = float(auroc_by_step[early_step_idx])

    auroc_full = float(compute_auroc(y_bin, r_full_final))
    auprc_full = float(compute_auprc(y_bin, r_full_final))
    auroc_base = float(compute_auroc(y_bin, r_base_final))
    auroc_ablation_teea = float(compute_auroc(y_bin, r_ablation_final))
    auroc_static_conf = float(compute_auroc(y_bin, static_uncert_bin))
    auroc_static_ent = float(compute_auroc(y_bin, static_ent_bin))

    inv_scores = r_full_final[y_bin == 0]
    ood_scores = r_full_final[y_bin == 1]
    _, mw_pval = mannwhitneyu(ood_scores, inv_scores, alternative="greater")
    d_eff = cohens_d(ood_scores, inv_scores)
    theta_cv, cv_acc = cv_calibrated_threshold(y_bin, r_full_final, n_folds=5)

    # T21 Monotonic vertical propagation check: R_coupled(t) >= R_base(t) everywhere
    t21_violation_rate = float(np.mean(full_res["r_coupled"] < full_res["r_base"] - 1e-12))

    # T20 Holographic OOD collapse check: exists step t where AUH margin < 0
    auh_collapsed = np.any(full_res["auh_margin"] < 0.0, axis=1)
    collapse_rate_inv = float(np.mean(auh_collapsed[regimes == 0]))
    collapse_rate_ood = float(np.mean(auh_collapsed[regimes == 1]))
    collapse_rate_und = float(np.mean(auh_collapsed[regimes == 2]))

    # Underdetermined regime check (high entropy, flat R_epist slope vs OOD divergence)
    r_slope_inv = float(np.mean(full_res["r_coupled"][regimes == 0, -1] - full_res["r_coupled"][regimes == 0, 0]))
    r_slope_ood = float(np.mean(full_res["r_coupled"][regimes == 1, -1] - full_res["r_coupled"][regimes == 1, 0]))
    r_slope_und = float(np.mean(full_res["r_coupled"][regimes == 2, -1] - full_res["r_coupled"][regimes == 2, 0]))

    delta_auroc = auroc_full - auroc_static_conf
    ln_k = math.log(K_CLASSES)
    max_simplex_err = max(full_res["max_simplex_err"], ablation_res["max_simplex_err"])
    entropy_bounds_ok = (
        full_res["min_entropy"] >= -1e-12
        and full_res["max_entropy"] <= ln_k + 1e-12
        and ablation_res["min_entropy"] >= -1e-12
        and ablation_res["max_entropy"] <= ln_k + 1e-12
    )

    criteria = {
        "simplex_conservation_lt_1e12": max_simplex_err < 1e-12,
        "entropy_bounds_valid": entropy_bounds_ok,
        "integrator_refinement_lt_5pct": refinement_rel_err < 0.05,
        "teea_auroc_ge_090": auroc_full >= 0.90,
        "mann_whitney_p_lt_1e6": float(mw_pval) < 1e-6,
        "cohens_d_ge_150": d_eff >= 1.50,
        "early_detection_before_half": t_sep_step <= (n_steps // 2),
        "ablation_static_auroc_lt_065": auroc_static_conf < 0.65 and auroc_ablation_teea < 0.65,
        "ablation_delta_auroc_ge_025": delta_auroc >= 0.25,
        "t21_vertical_monotonicity": t21_violation_rate == 0.0,
        "t20_ood_collapse_gap_ge_050": (collapse_rate_ood - collapse_rate_inv) >= 0.50,
    }
    passed = all(criteria.values())

    metrics: Dict[str, Any] = {
        "mode": "fast" if fast else "full",
        "seed": seed,
        "n_per_regime": n_per_regime,
        "n_steps": n_steps,
        "auroc_teea_full": round(auroc_full, 4),
        "auprc_teea_full": round(auprc_full, 4),
        "auroc_teea_early_step3": round(auroc_early, 4),
        "auroc_teea_base_single_sub": round(auroc_base, 4),
        "auroc_ablation_static_teea": round(auroc_ablation_teea, 4),
        "auroc_ablation_static_conf": round(auroc_static_conf, 4),
        "auroc_ablation_static_entropy": round(auroc_static_ent, 4),
        "delta_auroc_vs_static_conf": round(delta_auroc, 4),
        "mann_whitney_p_value": float(mw_pval),
        "cohens_d": round(d_eff, 4),
        "cv5_theta": round(theta_cv, 4),
        "cv5_accuracy": round(cv_acc, 4),
        "early_detection_step_auroc85": t_sep_step,
        "r_final_mean_invariant": round(float(np.mean(inv_scores)), 4),
        "r_final_mean_ood_hallucination": round(float(np.mean(ood_scores)), 4),
        "r_slope_invariant": round(r_slope_inv, 4),
        "r_slope_ood_hallucination": round(r_slope_ood, 4),
        "r_slope_underdetermined": round(r_slope_und, 4),
        "t20_auh_collapse_rate_invariant": round(collapse_rate_inv, 4),
        "t20_auh_collapse_rate_ood": round(collapse_rate_ood, 4),
        "t20_auh_collapse_rate_underdetermined": round(collapse_rate_und, 4),
        "t21_vertical_violation_rate": t21_violation_rate,
        "max_simplex_conservation_err": float(max_simplex_err),
        "integrator_refinement_rel_err": round(refinement_rel_err, 5),
        "criteria": criteria,
        "passed": passed,
    }

    plot_data = {
        "metrics": metrics,
        "regimes": regimes,
        "bin_mask": bin_mask,
        "y_bin": y_bin,
        "full_res": full_res,
        "ablation_res": ablation_res,
        "auroc_by_step": auroc_by_step,
        "auroc_base_by_step": auroc_base_by_step,
        "early_step_idx": early_step_idx,
    }
    return metrics, plot_data


def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.3,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    regimes = plot_data["regimes"]
    bin_mask = plot_data["bin_mask"]
    y_bin = plot_data["y_bin"]
    full_res = plot_data["full_res"]
    eps = full_res["eps_grid"]
    r_c = full_res["r_coupled"]

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.0), dpi=160)
    fig.suptitle(
        "ECIT Exp 17 (IDEA-019) · TEEA OOD Collapse & Epistemic Stability Benchmark (T19–T21)",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Epistemic Tension Trajectories R_epist(t)
    ax = axes[0, 0]
    styles = [
        (0, "Factual Invariants (I_ont, T19)", "#059669", "-"),
        (1, "OOD Confident Hallucinations (T20/T21)", "#dc2626", "-"),
        (2, "Underdetermined / Ambiguous", "#2563eb", "--"),
    ]
    for reg_id, label, color, ls in styles:
        sub = r_c[regimes == reg_id]
        mu = np.mean(sub, axis=0)
        sd = np.std(sub, axis=0)
        ax.plot(eps, mu, color=color, ls=ls, lw=2.3, label=label)
        ax.fill_between(eps, np.maximum(0.0, mu - sd), mu + sd, color=color, alpha=0.14)
    ax.axhline(
        m["cv5_theta"], color="#475569", ls=":", lw=1.6,
        label=f"5-fold CV threshold θ = {m['cv5_theta']:.2f}",
    )
    ax.set_title("A. Epistemic Tension R_epist(t) under Perturbations (mean ± 1σ)")
    ax.set_xlabel("Controlled perturbation amplitude ε(t)")
    ax.set_ylabel("Epistemic tension R_epist(t)")
    ax.legend(loc="upper left", frameon=True)

    # Panel B: ROC Curves — Full TEEA vs Static Prompt Ablation
    ax = axes[0, 1]
    fpr_full, tpr_full = compute_roc_curve(y_bin, r_c[bin_mask, -1])
    early_idx = plot_data["early_step_idx"]
    fpr_early, tpr_early = compute_roc_curve(y_bin, r_c[bin_mask, early_idx])
    fpr_sc, tpr_sc = compute_roc_curve(y_bin, full_res["static_uncert"][bin_mask])
    fpr_se, tpr_se = compute_roc_curve(y_bin, full_res["static_entropy"][bin_mask])

    ax.plot(fpr_full, tpr_full, color="#dc2626", lw=2.5,
            label=f"Full TEEA R_epist(T) (AUROC = {m['auroc_teea_full']:.3f})")
    ax.plot(fpr_early, tpr_early, color="#d97706", ls="-.", lw=2.0,
            label=f"Early TEEA step {early_idx} (AUROC = {m['auroc_teea_early_step3']:.3f})")
    ax.plot(fpr_sc, tpr_sc, color="#64748b", ls="--", lw=1.8,
            label=f"Ablation: Static Confidence (AUROC = {m['auroc_ablation_static_conf']:.3f})")
    ax.plot(fpr_se, tpr_se, color="#94a3b8", ls=":", lw=1.8,
            label=f"Ablation: Static Entropy (AUROC = {m['auroc_ablation_static_entropy']:.3f})")
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.2)
    ax.set_title("B. ROC: OOD Hallucination vs Factual Invariant Discrimination")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.legend(loc="lower right", frameon=True)

    # Panel C: Early Detection AUROC(t) vs Perturbation Schedule
    ax = axes[1, 0]
    steps = np.arange(len(eps))
    ax.plot(steps, plot_data["auroc_by_step"], "-o", color="#dc2626", lw=2.3, ms=5.0,
            label="Full TEEA R_epist(t) (T10+T19+T21)")
    ax.plot(steps, plot_data["auroc_base_by_step"], "--s", color="#7c3aed", lw=1.8, ms=4.2,
            label="Base R_base(t) (single substrate, no MRU)")
    ax.axhline(m["auroc_ablation_static_conf"], color="#64748b", ls="--", lw=1.6,
               label=f"Static Prompt Ablation ({m['auroc_ablation_static_conf']:.3f})")
    ax.axhline(0.85, color="#059669", ls=":", lw=1.4, label="Early-detection target (AUROC = 0.85)")
    if m["early_detection_step_auroc85"] <= m["n_steps"]:
        ax.axvline(m["early_detection_step_auroc85"], color="#059669", ls=":", lw=1.3, alpha=0.8)
        ax.annotate(
            f"t_sep = {m['early_detection_step_auroc85']}",
            xy=(m["early_detection_step_auroc85"], 0.85),
            xytext=(m["early_detection_step_auroc85"] + 0.8, 0.72),
            arrowprops=dict(arrowstyle="->", color="#059669", lw=1.2),
            fontsize=8.6, fontweight="bold", color="#065f46",
        )
    ax.set_title("C. Early Detection Dynamics: AUROC(t) Across Perturbation Steps")
    ax.set_xlabel("Perturbation step t (0 = static prompt)")
    ax.set_ylabel("OOD Discrimination AUROC(t)")
    ax.set_ylim(0.35, 1.04)
    ax.legend(loc="lower right", frameon=True)

    # Panel D: Static Confidence Blindness vs TEEA Vertical Separation
    ax = axes[1, 1]
    sc_inv = full_res["static_conf"][regimes == 0]
    r_inv = r_c[regimes == 0, -1]
    sc_ood = full_res["static_conf"][regimes == 1]
    r_ood = r_c[regimes == 1, -1]

    ax.scatter(sc_inv, r_inv, s=22, alpha=0.68, color="#059669", marker="o",
               label=f"Factual Invariants (AUH collapse={m['t20_auh_collapse_rate_invariant']*100:.0f}%)")
    ax.scatter(sc_ood, r_ood, s=26, alpha=0.68, color="#dc2626", marker="^",
               label=f"OOD Hallucinations (AUH collapse={m['t20_auh_collapse_rate_ood']*100:.0f}%)")
    ax.axhline(m["cv5_theta"], color="#475569", ls=":", lw=1.5)
    ax.set_title("D. Static Confidence Overlap (x) vs TEEA Separation (y)")
    ax.set_xlabel("Static prompt confidence max_k p_k(0) [blind to OOD]")
    ax.set_ylabel("Final epistemic tension R_epist(T)")
    ax.legend(loc="upper left", frameon=True)

    verdict_str = "PASS" if m["passed"] else "FAIL"
    summary_box = (
        f"ΔAUROC vs static: +{m['delta_auroc_vs_static_conf']:.3f}\n"
        f"Cohen's d = {m['cohens_d']:.2f} | p = {m['mann_whitney_p_value']:.1e}\n"
        f"Simplex err: {m['max_simplex_conservation_err']:.1e}\n"
        f"dt/2 refine err: {m['integrator_refinement_rel_err']*100:.2f}%\n"
        f"Verdict: {verdict_str}"
    )
    ax.text(
        0.03, 0.04, summary_box,
        transform=ax.transAxes, fontsize=8.2, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8fafc", edgecolor="#334155", alpha=0.94),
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
        "schema_version": "1.0",
        "experiment_id": "exp17_teea_ood_benchmark",
        "idea_id": "IDEA-019",
        "target_chain": "TEEA",
        "lean_anchors": ["TEEA.lean#L99", "TEEA.lean#L125", "TEEA.lean#L139"],
        "epistemic_stratum": "calibrated_numerical_benchmark",
        "status": status,
        "elapsed_seconds": elapsed,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "metrics": metrics,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 72)
    print(f"[exp17_teea_ood_benchmark] mode={metrics['mode']} seed={args.seed} elapsed={elapsed}s")
    print("=" * 72)
    print(f"  Full TEEA AUROC (T)          : {metrics['auroc_teea_full']:.4f}  (AUPRC={metrics['auprc_teea_full']:.4f})")
    print(f"  Early TEEA AUROC (step 3)    : {metrics['auroc_teea_early_step3']:.4f}  (t_sep={metrics['early_detection_step_auroc85']}/{metrics['n_steps']})")
    print(f"  Base Single-Sub AUROC (T)    : {metrics['auroc_teea_base_single_sub']:.4f}")
    print(f"  Ablation Static Conf AUROC   : {metrics['auroc_ablation_static_conf']:.4f}")
    print(f"  Ablation Static TEEA AUROC   : {metrics['auroc_ablation_static_teea']:.4f}")
    print(f"  Ablation Static Entropy AUROC: {metrics['auroc_ablation_static_entropy']:.4f}")
    print(f"  Delta AUROC (TEEA - Static)  : +{metrics['delta_auroc_vs_static_conf']:.4f}")
    print(f"  Separation stats             : Cohen's d={metrics['cohens_d']:.4f}, Mann-Whitney p={metrics['mann_whitney_p_value']:.3e}")
    print(f"  5-fold CV calibration        : theta={metrics['cv5_theta']:.4f}, acc={metrics['cv5_accuracy']:.4f}")
    print(f"  T20 AUH collapse rates       : inv={metrics['t20_auh_collapse_rate_invariant']:.3f}, ood={metrics['t20_auh_collapse_rate_ood']:.3f}, und={metrics['t20_auh_collapse_rate_underdetermined']:.3f}")
    print(f"  T21 vertical violation rate  : {metrics['t21_vertical_violation_rate']:.4f}")
    print(f"  Numerical conservation/stab  : simplex_err={metrics['max_simplex_conservation_err']:.3e}, dt/2_refine_err={metrics['integrator_refinement_rel_err']:.5f}")
    print(f"  Output JSON / PNG            : {args.out_json} | {args.out_png}")
    print(f"  FINAL VERDICT                : {status}")
    if not metrics["passed"]:
        failed = [k for k, v in metrics["criteria"].items() if not v]
        print(f"  FAILED CRITERIA              : {', '.join(failed)}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
