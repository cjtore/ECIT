#!/usr/bin/env python3
"""
EXP-38 (IDEA-041): Pure Statistical Emergence from Memoryless i.i.d. Randomness
(CLT, Poisson Spatial Invariance, and Large Deviations) vs. Dynamically Coupled
Emergence (AX:AIC Demarcation).

Formally and empirically demarcates two distinct classes of macroscopic emergence
under ECIT:
  Class A — Pure Statistical Emergence (i.i.d., memoryless):
    Micro-micro dynamical coupling is null (AX:AIC ~ 0, triadic_coupled=False),
    yet rigid macroscopic invariances emerge as renormalization fixed points
    under minimal statistical context C = {independence, finite variance}:
      1. Fair 6-sided dice sums -> Gaussian CLT attractor with Berry-Esseen
         O(N^{-1/2}) KS decay and Cramer Large Deviations rate function.
      2. 2D uniform i.i.d. raindrops -> Poisson spatial invariance (Fano ~ 1.00,
         chi-square goodness-of-fit pass) and Exponential inter-arrival times.
  Class B — Dynamically Coupled Emergence:
    3. Minimal coupled triadic recurrence with feedback -> AX:AIC > 0
       (triadic_coupled=True, p < 0.05) at identical sample size.

Mandatory Negative Ablations (breaking contextual boundaries C):
  Ablation 1: Finite-variance violation (Cauchy alpha=1 and Levy alpha=1.5)
              collapses convergence to the Gaussian attractor (high KS,
              diverging empirical variance).
  Ablation 2: Spatial independence violation (2D Neyman-Scott Thomas cluster
              process on periodic torus) collapses Poisson invariance
              (Fano >> 1.0, chi-square p << 1e-10).
  Ablation 3: Coupling destruction (zero feedback) and channel permutation in
              the dynamical control collapse AX:AIC from triadic_coupled=True
              to False (excess_bits = 0.0).

Usage:
  python experiments/exp38_statistical_emergence_iid_clt.py --fast
  python experiments/exp38_statistical_emergence_iid_clt.py
  python experiments/exp38_statistical_emergence_iid_clt.py --check-parity
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import chi2, expon, kstest, norm, poisson

# Ensure sibling import of ecit_metrics works from any working directory
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ecit_metrics import compute_triadic_aic_bits


REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp38_statistical_emergence_iid_clt.json"
DEFAULT_FIG_OUT = REPO_ROOT / "experiments" / "exp38_statistical_emergence_iid_clt.png"

N_GRID = [1, 2, 5, 10, 30, 100, 300]
BERRY_ESSEEN_C = 0.4748  # Shevtsova (2011) sharp constant for i.i.d. summands


# =============================================================================
# Helpers
# =============================================================================

def strip_volatile_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Remove wall-clock runtime fields before deterministic parity comparison."""
    clean = copy.deepcopy(payload)
    clean.pop("runtime_s_observed", None)
    return clean


def _kl_divergence_vs_standard_normal(samples: np.ndarray, n_bins: int = 40, lo: float = -4.5, hi: float = 4.5) -> float:
    """
    Discrete-bin KL divergence D_KL(P_emp || P_N(0,1)) in nats over [lo, hi]
    plus two tail bins (-inf, lo) and (hi, +inf), so total probability mass
    equals 1.0 exactly for both empirical and analytical Gaussian distributions.
    """
    edges = np.linspace(lo, hi, n_bins + 1)
    # Full partition of R: (-inf, lo), interior bins, (hi, +inf)
    full_edges = np.concatenate(([-np.inf], edges, [np.inf]))
    counts, _ = np.histogram(samples, bins=full_edges)
    p_emp = counts.astype(float) / float(samples.size)

    cdf_vals = norm.cdf(edges)
    q_gauss = np.empty(n_bins + 2, dtype=float)
    q_gauss[0] = cdf_vals[0]
    q_gauss[1:-1] = np.diff(cdf_vals)
    q_gauss[-1] = 1.0 - cdf_vals[-1]

    # Small floor only on zero-count bins; exact sum over positive empirical support
    mask = p_emp > 0.0
    q_safe = np.maximum(q_gauss[mask], 1e-300)
    kl = float(np.sum(p_emp[mask] * np.log(p_emp[mask] / q_safe)))
    return max(0.0, kl)


def _sample_symmetric_levy_stable(rng: np.random.Generator, alpha: float, size: Tuple[int, ...]) -> np.ndarray:
    """
    Exact Chambers-Mallows-Stuck (1976) vectorized sampler for symmetric
    alpha-stable S(alpha, beta=0, scale=1, loc=0) distributions.
    """
    if abs(alpha - 1.0) < 1e-12:
        return rng.standard_cauchy(size=size)
    u = rng.uniform(-0.5 * math.pi, 0.5 * math.pi, size=size)
    w = rng.exponential(scale=1.0, size=size)
    sin_au = np.sin(alpha * u)
    cos_u = np.cos(u)
    term1 = sin_au / np.power(cos_u, 1.0 / alpha)
    term2 = np.power(np.cos(u * (1.0 - alpha)) / w, (1.0 - alpha) / alpha)
    return term1 * term2


def _cramer_rate_fair_die(a: float) -> float:
    """
    Exact Cramer Large Deviations rate function I(a) = sup_theta [theta*a - Lambda(theta)]
    for a fair 6-sided die X in {1, 2, 3, 4, 5, 6}.
    """
    faces = np.arange(1.0, 7.0)

    def neg_obj(theta: float) -> float:
        # Log-sum-exp stabilized cumulant generating function
        t_faces = theta * faces
        m = float(np.max(t_faces))
        lam = m + math.log(float(np.mean(np.exp(t_faces - m))))
        return -(theta * a - lam)

    res = minimize_scalar(neg_obj, bounds=(-10.0, 10.0), method="bounded")
    return float(max(0.0, -res.fun))


def _poisson_chi2_gof(counts: np.ndarray, lam_theo: float) -> Dict[str, Any]:
    """
    Pearson chi-square goodness-of-fit test of cell counts against exact
    Poisson(lam_theo), pooling low-expected tail bins (< 5 expected counts).
    """
    n_cells = int(counts.size)
    k_max = max(int(np.max(counts)), int(lam_theo + 5.0 * math.sqrt(lam_theo)))
    obs_raw = np.bincount(counts, minlength=k_max + 1).astype(float)

    # Analytical probabilities for k = 0..k_max-1 and upper tail >= k_max
    k_vals = np.arange(k_max + 1)
    probs = poisson.pmf(k_vals, lam_theo)
    probs[-1] = max(1e-15, 1.0 - float(np.sum(probs[:-1])))
    exp_raw = probs * float(n_cells)

    # Pool adjacent bins from left and right so every bin has expected >= 5.0
    obs_pooled: List[float] = []
    exp_pooled: List[float] = []
    acc_o = 0.0
    acc_e = 0.0
    for o, e in zip(obs_raw, exp_raw):
        acc_o += float(o)
        acc_e += float(e)
        if acc_e >= 5.0:
            obs_pooled.append(acc_o)
            exp_pooled.append(acc_e)
            acc_o = 0.0
            acc_e = 0.0
    if acc_e > 0.0:
        if obs_pooled:
            obs_pooled[-1] += acc_o
            exp_pooled[-1] += acc_e
        else:
            obs_pooled.append(acc_o)
            exp_pooled.append(acc_e)

    obs_arr = np.asarray(obs_pooled, dtype=float)
    exp_arr = np.asarray(exp_pooled, dtype=float)
    chi2_stat = float(np.sum((obs_arr - exp_arr) ** 2 / exp_arr))
    dof = max(1, int(obs_arr.size - 1))
    p_val = float(chi2.sf(chi2_stat, dof))
    return {
        "chi2_stat": chi2_stat,
        "dof": dof,
        "n_pooled_bins": int(obs_arr.size),
        "p_value": p_val,
    }


def _bootstrap_fano_ci95(rng: np.random.Generator, counts: np.ndarray, n_boot: int) -> Tuple[float, float]:
    """Vectorized bootstrap 95% CI for Fano factor Var(k)/E[k]."""
    n = counts.size
    # Process in chunks to keep memory modest
    chunk = 250
    fano_vals = np.empty(n_boot, dtype=float)
    idx_out = 0
    while idx_out < n_boot:
        b = min(chunk, n_boot - idx_out)
        samples = counts[rng.integers(0, n, size=(b, n))]
        means = np.mean(samples, axis=1)
        vars_ = np.var(samples, axis=1, ddof=1)
        fano_vals[idx_out:idx_out + b] = vars_ / np.maximum(means, 1e-12)
        idx_out += b
    lo, hi = np.percentile(fano_vals, [2.5, 97.5])
    return float(lo), float(hi)


# =============================================================================
# Experiment 1: i.i.d. Dice -> Gaussian Attractor (CLT) + Large Deviations
# =============================================================================

def run_exp1_dice_clt_and_ldp(
    rng: np.random.Generator,
    m_trials: int,
    t_aic: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
    """
    Fair 6-sided dice sums Z_N -> N(0, 1) across N in N_GRID,
    Large Deviations rate function check at N=30, and AX:AIC on micro-throws.
    """
    mu = 3.5
    var = 35.0 / 12.0
    sigma = math.sqrt(var)
    rho3 = float(np.mean(np.abs(np.arange(1.0, 7.0) - mu) ** 3))  # exact 5.25 / 2 = 2.625? Wait: mean(|k-3.5|^3) = (2.5^3+1.5^3+0.5^3)/3 = 6.375

    ks_list: List[float] = []
    kl_list: List[float] = []
    var_list: List[float] = []
    be_bound_list: List[float] = []
    z_samples_plot: Dict[str, np.ndarray] = {}

    for n in N_GRID:
        # Vectorized dice draws in {1..6}
        rolls = rng.integers(1, 7, size=(m_trials, n))
        sums = np.sum(rolls, axis=1, dtype=float)
        z_n = (sums - n * mu) / (sigma * math.sqrt(float(n)))

        ks_stat = float(kstest(z_n, "norm").statistic)
        kl_val = _kl_divergence_vs_standard_normal(z_n)
        emp_var = float(np.var(z_n, ddof=1))
        be_bound = float(BERRY_ESSEEN_C * rho3 / ((sigma ** 3) * math.sqrt(float(n))))

        ks_list.append(ks_stat)
        kl_list.append(kl_val)
        var_list.append(emp_var)
        be_bound_list.append(be_bound)

        if n in (1, 10, 300):
            z_samples_plot[f"dice_N{n}"] = z_n[:8000].copy()

    # Log-log Berry-Esseen slope of KS(N) vs N
    log_n = np.log10(np.asarray(N_GRID, dtype=float))
    log_ks = np.log10(np.asarray(ks_list, dtype=float))
    slope, intercept = np.polyfit(log_n, log_ks, 1)
    r2_loglog = float(np.corrcoef(log_n, log_ks)[0, 1] ** 2)

    # Large Deviations rate function check at N_ld = 30
    n_ld = 30
    m_ld = max(m_trials, 40000)
    rolls_ld = rng.integers(1, 7, size=(m_ld, n_ld))
    means_ld = np.mean(rolls_ld, axis=1)
    thresholds = [3.8, 4.0, 4.2, 4.4]
    ld_rows: List[Dict[str, Any]] = []
    for a in thresholds:
        p_emp = float(np.mean(means_ld >= a))
        i_emp = -math.log(p_emp) / float(n_ld) if p_emp > 0.0 else float("nan")
        i_theo = _cramer_rate_fair_die(a)
        ld_rows.append({
            "threshold_a": a,
            "empirical_tail_prob": p_emp,
            "empirical_rate_I_N": i_emp,
            "cramer_rate_I_exact": i_theo,
            "finite_N_gap": float(i_emp - i_theo) if math.isfinite(i_emp) else None,
        })

    # AX:AIC on pure i.i.d. dice micro-events (3 consecutive independent throws)
    micro_stream = rng.integers(1, 7, size=t_aic + 2).astype(float)
    aic_iid_dice = compute_triadic_aic_bits(
        micro_stream[:-2],
        micro_stream[1:-1],
        micro_stream[2:],
        n_surrogates=n_surrogates,
        seed=seed,
    )

    result = {
        "N_grid": N_GRID,
        "exact_mean": mu,
        "exact_var": var,
        "exact_third_abs_central_moment": rho3,
        "ks_distance": ks_list,
        "kl_divergence_nats": kl_list,
        "empirical_var_Z_N": var_list,
        "berry_esseen_upper_bound": be_bound_list,
        "ks_final_N300": ks_list[-1],
        "kl_final_N300": kl_list[-1],
        "berry_esseen_loglog_slope": float(slope),
        "berry_esseen_loglog_intercept": float(intercept),
        "berry_esseen_loglog_r2": r2_loglog,
        "all_ks_within_berry_esseen_bound": bool(all(k <= b for k, b in zip(ks_list, be_bound_list))),
        "large_deviations_N30": {
            "N": n_ld,
            "m_trials": m_ld,
            "points": ld_rows,
            "monotone_empirical_rate": bool(
                all(
                    ld_rows[i]["empirical_rate_I_N"] < ld_rows[i + 1]["empirical_rate_I_N"]
                    for i in range(len(ld_rows) - 1)
                )
            ),
        },
        "aic_micro_iid_dice": aic_iid_dice,
    }
    return result, z_samples_plot


# =============================================================================
# Experiment 2: 2D Spatial Raindrops -> Poisson Invariance & Exponential Gaps
# =============================================================================

def run_exp2_raindrops_poisson(
    rng: np.random.Generator,
    grid_side: int,
    lam_target: float,
    n_boot: int,
    t_aic: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], np.ndarray]:
    """
    2D uniform i.i.d. raindrop impacts on [0, 1]^2 partitioned into grid_side^2 cells.
    """
    n_cells = grid_side * grid_side
    n_drops = int(round(lam_target * n_cells))

    # Spatial coordinates uniform i.i.d. on [0, 1)^2
    x = rng.uniform(0.0, 1.0, size=n_drops)
    y = rng.uniform(0.0, 1.0, size=n_drops)
    ix = np.minimum((x * grid_side).astype(int), grid_side - 1)
    iy = np.minimum((y * grid_side).astype(int), grid_side - 1)
    cell_idx = ix * grid_side + iy
    counts = np.bincount(cell_idx, minlength=n_cells)

    mean_k = float(np.mean(counts))
    var_k = float(np.var(counts, ddof=1))
    fano = var_k / mean_k
    fano_ci_lo, fano_ci_hi = _bootstrap_fano_ci95(rng, counts, n_boot=n_boot)
    gof = _poisson_chi2_gof(counts, lam_theo=lam_target)

    # Inter-arrival times for uniform i.i.d. impacts over [0, T_obs]
    rate = lam_target
    t_obs = float(n_drops) / rate
    arrivals = np.sort(rng.uniform(0.0, t_obs, size=n_drops))
    inter_arrivals = np.diff(arrivals)
    exp_ks = kstest(inter_arrivals, "expon", args=(0.0, 1.0 / rate))
    ia_mean = float(np.mean(inter_arrivals))
    ia_std = float(np.std(inter_arrivals, ddof=1))
    ia_cv = ia_std / ia_mean

    # AX:AIC on independent raindrop coordinates / arrival gaps
    n_use = min(t_aic, inter_arrivals.size - 2)
    aic_rain = compute_triadic_aic_bits(
        x[:n_use],
        y[:n_use],
        inter_arrivals[:n_use],
        n_surrogates=n_surrogates,
        seed=seed,
    )

    result = {
        "grid_side": grid_side,
        "n_cells": n_cells,
        "n_drops": n_drops,
        "lambda_target": lam_target,
        "mean_count": mean_k,
        "var_count": var_k,
        "fano_factor": float(fano),
        "fano_ci95": [fano_ci_lo, fano_ci_hi],
        "fano_ci95_contains_one": bool(fano_ci_lo <= 1.0 <= fano_ci_hi),
        "poisson_chi2_gof": gof,
        "inter_arrival_exponential": {
            "rate": rate,
            "mean_dt": ia_mean,
            "theoretical_mean_dt": 1.0 / rate,
            "cv": float(ia_cv),
            "ks_stat": float(exp_ks.statistic),
            "ks_p_value": float(exp_ks.pvalue),
        },
        "aic_micro_iid_rain": aic_rain,
    }
    return result, counts


# =============================================================================
# Experiment 3: Coupled Positive Control (Triadic Recurrence, AX:AIC > 0)
# =============================================================================

def _simulate_triadic_coupled_system(
    rng: np.random.Generator,
    t_steps: int,
    coupled: bool = True,
    burn_in: int = 200,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Minimal 3-channel discrete stochastic dynamical system (I_t, C_t, E_t).
    When coupled=True, feedback weights link I -> C, C+I -> E, and E -> I.
    When coupled=False, all cross-channel weights are 0 (independent AR(1) channels).
    """
    total = t_steps + burn_in
    eta_i = rng.normal(0.0, 0.35, size=total)
    eta_c = rng.normal(0.0, 0.35, size=total)
    eta_e = rng.normal(0.0, 0.35, size=total)

    I = np.zeros(total, dtype=float)
    C = np.zeros(total, dtype=float)
    E = np.zeros(total, dtype=float)

    w_ei = 0.45 if coupled else 0.0
    w_ic = 0.45 if coupled else 0.0
    w_ie = 0.65 if coupled else 0.0
    w_ce = 0.65 if coupled else 0.0

    for t in range(total - 1):
        I[t + 1] = 0.55 * I[t] + w_ei * math.tanh(E[t]) + eta_i[t]
        C[t + 1] = 0.55 * C[t] + w_ic * math.tanh(I[t]) + eta_c[t]
        E[t + 1] = 0.40 * E[t] + w_ie * math.tanh(I[t + 1]) + w_ce * math.tanh(C[t + 1]) + 0.70 * eta_e[t]

    return I[burn_in:], C[burn_in:], E[burn_in:]


def run_exp3_coupled_control(
    rng: np.random.Generator,
    t_aic: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Run coupled positive control at the same sample size as the i.i.d. tests."""
    I_c, C_c, E_c = _simulate_triadic_coupled_system(rng, t_steps=t_aic, coupled=True)
    aic_coupled = compute_triadic_aic_bits(I_c, C_c, E_c, n_surrogates=n_surrogates, seed=seed)
    return {"aic_coupled_control": aic_coupled}, (I_c, C_c, E_c)


# =============================================================================
# 3 Mandatory Negative Ablations (Breaking Context Boundaries C)
# =============================================================================

def run_ablation1_heavy_tails(
    rng: np.random.Generator,
    m_trials: int,
) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
    """
    Ablation 1: Finite-variance violation (Cauchy alpha=1.0 and symmetric
    Levy alpha=1.5). Evaluates both CLT-scaled Z_N = sum(X)/sqrt(N) and
    self-normalized S_N / N^(1/alpha) against N(0, 1).
    """
    cauchy_ks_clt: List[float] = []
    cauchy_ks_rescaled: List[float] = []
    cauchy_emp_var: List[float] = []

    levy15_ks_clt: List[float] = []
    levy15_ks_rescaled: List[float] = []
    levy15_emp_var: List[float] = []

    plot_samples: Dict[str, np.ndarray] = {}

    for n in N_GRID:
        # Cauchy (alpha = 1.0)
        x_c = rng.standard_cauchy(size=(m_trials, n))
        s_c = np.sum(x_c, axis=1)
        z_c_clt = s_c / math.sqrt(float(n))
        z_c_self = s_c / float(n)  # exact stable scaling N^(1/1)
        cauchy_ks_clt.append(float(kstest(z_c_clt, "norm").statistic))
        cauchy_ks_rescaled.append(float(kstest(z_c_self, "norm").statistic))
        cauchy_emp_var.append(float(np.var(z_c_clt, ddof=1)))

        # Levy symmetric stable (alpha = 1.5)
        x_l = _sample_symmetric_levy_stable(rng, alpha=1.5, size=(m_trials, n))
        s_l = np.sum(x_l, axis=1)
        z_l_clt = s_l / math.sqrt(float(n))
        z_l_self = s_l / (float(n) ** (1.0 / 1.5))
        levy15_ks_clt.append(float(kstest(z_l_clt, "norm").statistic))
        levy15_ks_rescaled.append(float(kstest(z_l_self, "norm").statistic))
        levy15_emp_var.append(float(np.var(z_l_clt, ddof=1)))

        if n == 300:
            plot_samples["cauchy_clt_N300"] = z_c_clt[:8000].copy()
            plot_samples["cauchy_self_N300"] = z_c_self[:8000].copy()
            plot_samples["levy15_clt_N300"] = z_l_clt[:8000].copy()

    passed = bool(
        (cauchy_ks_clt[-1] > 0.30)
        and (cauchy_ks_rescaled[-1] > 0.05)
        and (levy15_ks_clt[-1] > 0.15)
        and (cauchy_emp_var[-1] > 100.0)
    )

    return {
        "N_grid": N_GRID,
        "cauchy_alpha1": {
            "ks_clt_scaling": cauchy_ks_clt,
            "ks_stable_scaling": cauchy_ks_rescaled,
            "empirical_var_clt_scaling": cauchy_emp_var,
            "ks_final_N300_clt": cauchy_ks_clt[-1],
            "ks_final_N300_stable": cauchy_ks_rescaled[-1],
            "empirical_var_N300": cauchy_emp_var[-1],
        },
        "levy_alpha15": {
            "ks_clt_scaling": levy15_ks_clt,
            "ks_stable_scaling": levy15_ks_rescaled,
            "empirical_var_clt_scaling": levy15_emp_var,
            "ks_final_N300_clt": levy15_ks_clt[-1],
            "ks_final_N300_stable": levy15_ks_rescaled[-1],
            "empirical_var_N300": levy15_emp_var[-1],
        },
        "passed": passed,
    }, plot_samples


def run_ablation2_clustered_rain(
    rng: np.random.Generator,
    grid_side: int,
    lam_target: float,
    n_boot: int,
    mu_offspring: float = 10.0,
    sigma_cluster: float = 0.025,
) -> Tuple[Dict[str, Any], np.ndarray]:
    """
    Ablation 2: Spatial independence violation via 2D Neyman-Scott Thomas
    cluster process on periodic torus [0, 1)^2 with identical expected mean
    density lam_target per cell.
    """
    n_cells = grid_side * grid_side
    expected_total = lam_target * float(n_cells)
    n_parents = max(1, int(round(expected_total / mu_offspring)))

    px = rng.uniform(0.0, 1.0, size=n_parents)
    py = rng.uniform(0.0, 1.0, size=n_parents)
    offspring_per_parent = rng.poisson(lam=mu_offspring, size=n_parents)

    parent_x_rep = np.repeat(px, offspring_per_parent)
    parent_y_rep = np.repeat(py, offspring_per_parent)
    n_drops = int(parent_x_rep.size)

    # Periodic torus wrapping preserves exact uniform 1-point marginal density
    x = np.mod(parent_x_rep + rng.normal(0.0, sigma_cluster, size=n_drops), 1.0)
    y = np.mod(parent_y_rep + rng.normal(0.0, sigma_cluster, size=n_drops), 1.0)

    ix = np.minimum((x * grid_side).astype(int), grid_side - 1)
    iy = np.minimum((y * grid_side).astype(int), grid_side - 1)
    cell_idx = ix * grid_side + iy
    counts = np.bincount(cell_idx, minlength=n_cells)

    mean_k = float(np.mean(counts))
    var_k = float(np.var(counts, ddof=1))
    fano = var_k / mean_k
    fano_ci_lo, fano_ci_hi = _bootstrap_fano_ci95(rng, counts, n_boot=n_boot)
    gof = _poisson_chi2_gof(counts, lam_theo=lam_target)

    passed = bool(
        (fano > 2.0)
        and (fano_ci_lo > 1.5)
        and (gof["p_value"] < 1e-6)
    )

    return {
        "process": "2D Neyman-Scott Thomas cluster process (periodic torus)",
        "n_parents": n_parents,
        "mu_offspring": mu_offspring,
        "sigma_cluster": sigma_cluster,
        "n_drops": n_drops,
        "mean_count": mean_k,
        "var_count": var_k,
        "fano_factor": float(fano),
        "fano_ci95": [fano_ci_lo, fano_ci_hi],
        "poisson_chi2_gof": gof,
        "passed": passed,
    }, counts


def run_ablation3_decoupled_control(
    rng: np.random.Generator,
    coupled_channels: Tuple[np.ndarray, np.ndarray, np.ndarray],
    t_aic: int,
    n_surrogates: int,
    seed: int,
) -> Dict[str, Any]:
    """
    Ablation 3: Destroy dynamical coupling in the positive control via:
      (a) Structural decoupling (feedback weights = 0, independent AR(1) channels)
      (b) Random permutation of I and C channels breaking cross-channel alignment.
    """
    # (a) Structural decoupling
    I_dec, C_dec, E_dec = _simulate_triadic_coupled_system(rng, t_steps=t_aic, coupled=False)
    aic_structural_decoupled = compute_triadic_aic_bits(
        I_dec, C_dec, E_dec, n_surrogates=n_surrogates, seed=seed
    )

    # (b) Random permutation of coupled trajectories
    I_c, C_c, E_c = coupled_channels
    I_perm = rng.permutation(I_c)
    C_perm = rng.permutation(C_c)
    aic_permuted = compute_triadic_aic_bits(
        I_perm, C_perm, E_c, n_surrogates=n_surrogates, seed=seed
    )

    passed = bool(
        (aic_structural_decoupled["triadic_coupled"] is False)
        and (aic_structural_decoupled["excess_bits"] == 0.0)
        and (aic_permuted["triadic_coupled"] is False)
        and (aic_permuted["excess_bits"] == 0.0)
    )

    return {
        "structural_decoupled": aic_structural_decoupled,
        "permuted_control": aic_permuted,
        "passed": passed,
    }


# =============================================================================
# 4-Panel Diagnostic Figure
# =============================================================================

def generate_figure(
    results: Dict[str, Any],
    dice_samples: Dict[str, np.ndarray],
    heavy_samples: Dict[str, np.ndarray],
    rain_iid_counts: np.ndarray,
    rain_cluster_counts: np.ndarray,
    fig_out: Path,
) -> None:
    """Create clean 4-panel publication-grade figure without overlapping labels."""
    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.4), dpi=180)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.90, bottom=0.08, wspace=0.25, hspace=0.33)
    fig.suptitle(
        "EXP-38 (IDEA-041): Pure i.i.d. Statistical Emergence vs. Dynamically Coupled Emergence",
        fontsize=12.5,
        fontweight="bold",
        y=0.965,
    )

    # --- Panel A: CLT Convergence (Dice N=300) vs Cauchy Divergence ---
    ax = axes[0, 0]
    x_grid = np.linspace(-4.5, 4.5, 400)
    bins = np.linspace(-4.5, 4.5, 37)

    z_dice300 = dice_samples["dice_N300"]
    z_cauchy_clt = heavy_samples["cauchy_clt_N300"]
    z_cauchy_clip = z_cauchy_clt[np.abs(z_cauchy_clt) <= 4.5]

    ax.hist(
        z_dice300,
        bins=bins,
        density=True,
        alpha=0.55,
        color="#2b6cb0",
        edgecolor="white",
        linewidth=0.5,
        label=f"i.i.d. Dice $Z_{{300}}$ (KS={results['exp1_dice_clt']['ks_final_N300']:.4f})",
    )
    # Show Cauchy density on [-4.5, 4.5] scaled by fraction inside window so mass loss is honest
    frac_in = float(z_cauchy_clip.size) / float(z_cauchy_clt.size)
    counts_c, edges_c = np.histogram(z_cauchy_clip, bins=bins)
    dens_c = (counts_c / float(z_cauchy_clt.size)) / np.diff(edges_c)
    centers_c = 0.5 * (edges_c[:-1] + edges_c[1:])
    ax.step(
        centers_c,
        dens_c,
        where="mid",
        color="#c53030",
        linewidth=1.9,
        label=f"Cauchy $Z_{{300}}$ ({frac_in*100:.1f}% in $[-4.5,4.5]$)",
    )
    ax.plot(x_grid, norm.pdf(x_grid), "k--", linewidth=1.8, label=r"Exact $\mathcal{N}(0, 1)$ attractor")
    ax.set_title("A. CLT Gaussian Attractor vs. Cauchy Collapse ($N=300$)")
    ax.set_xlabel(r"Standardized Sum $Z_N = (S_N - N\mu)/(\sigma\sqrt{N})$")
    ax.set_ylabel("Probability Density")
    ax.set_xlim(-4.5, 4.5)
    ax.set_ylim(0.0, 0.49)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    # --- Panel B: 2D Raindrops Poisson (Fano ~ 1) vs Neyman-Scott Clustering ---
    ax = axes[0, 1]
    lam = results["exp2_raindrops_poisson"]["lambda_target"]
    k_max_plot = 18
    k_bins = np.arange(0, k_max_plot + 1)
    pmf_theo = poisson.pmf(k_bins, lam)

    iid_hist = np.bincount(np.minimum(rain_iid_counts, k_max_plot), minlength=k_max_plot + 1) / float(rain_iid_counts.size)
    clu_hist = np.bincount(np.minimum(rain_cluster_counts, k_max_plot), minlength=k_max_plot + 1) / float(rain_cluster_counts.size)

    w = 0.38
    ax.bar(
        k_bins - w / 2.0,
        iid_hist,
        width=w,
        color="#2f855a",
        alpha=0.78,
        label=f"i.i.d. Rain (Fano={results['exp2_raindrops_poisson']['fano_factor']:.3f})",
    )
    ax.bar(
        k_bins + w / 2.0,
        clu_hist,
        width=w,
        color="#dd6b20",
        alpha=0.75,
        label=f"Neyman-Scott (Fano={results['ablations']['ablation_2_clustered_rain']['fano_factor']:.2f})",
    )
    ax.plot(k_bins, pmf_theo, "ko-", markersize=3.8, linewidth=1.4, label=f"Exact Poisson ($\\lambda={lam:.0f}$)")
    ax.set_title("B. 2D Spatial Raindrops: Poisson vs. Clustered Overdispersion")
    ax.set_xlabel("Impacts per Cell $k$ (last bin: $k \\geq 18$)")
    ax.set_ylabel("Cell Fraction")
    ax.set_xlim(-0.8, k_max_plot + 0.8)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    # --- Panel C: Berry-Esseen KS Decay O(N^-1/2) vs Heavy-Tail Failure ---
    ax = axes[1, 0]
    n_arr = np.asarray(N_GRID, dtype=float)
    ks_dice = np.asarray(results["exp1_dice_clt"]["ks_distance"], dtype=float)
    be_bnd = np.asarray(results["exp1_dice_clt"]["berry_esseen_upper_bound"], dtype=float)
    ks_cauchy = np.asarray(results["ablations"]["ablation_1_heavy_tails"]["cauchy_alpha1"]["ks_clt_scaling"], dtype=float)
    ks_levy15 = np.asarray(results["ablations"]["ablation_1_heavy_tails"]["levy_alpha15"]["ks_clt_scaling"], dtype=float)
    slope = results["exp1_dice_clt"]["berry_esseen_loglog_slope"]

    ax.loglog(n_arr, ks_dice, "o-", color="#2b6cb0", linewidth=2.0, markersize=5.5,
              label=f"i.i.d. Dice KS (slope={slope:.3f})")
    ax.loglog(n_arr, be_bnd, "--", color="#4a5568", linewidth=1.4,
              label=r"Berry-Esseen bound $C\rho/(\sigma^3\sqrt{N})$")
    ax.loglog(n_arr, ks_cauchy, "s-", color="#c53030", linewidth=1.9, markersize=5.0,
              label=r"Cauchy ($\alpha=1.0$, CLT scaling)")
    ax.loglog(n_arr, ks_levy15, "^-", color="#805ad5", linewidth=1.8, markersize=5.0,
              label=r"Levy ($\alpha=1.5$, CLT scaling)")
    ax.set_title("C. Berry-Esseen Convergence vs. Heavy-Tail Breakdown")
    ax.set_xlabel("Sample Aggregation Size $N$")
    ax.set_ylabel(r"KS Distance $D_{\mathrm{KS}}(Z_N, \mathcal{N}(0,1))$")
    ax.set_ylim(4e-3, 1.4)
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="lower left", frameon=True, framealpha=0.92)

    # --- Panel D: AX:AIC Demarcation (Pure i.i.d. vs Coupled vs Ablated) ---
    ax = axes[1, 1]
    aic_dice = results["exp1_dice_clt"]["aic_micro_iid_dice"]
    aic_rain = results["exp2_raindrops_poisson"]["aic_micro_iid_rain"]
    aic_cpl = results["exp3_coupled_control"]["aic_coupled_control"]
    aic_dec = results["ablations"]["ablation_3_decoupled_control"]["structural_decoupled"]
    aic_prm = results["ablations"]["ablation_3_decoupled_control"]["permuted_control"]

    labels = [
        "i.i.d. Dice\n(pure)",
        "i.i.d. Rain\n(pure)",
        "Coupled\nControl",
        "Abl. 3a:\nDecoupled",
        "Abl. 3b:\nPermuted",
    ]
    aic_vals = [
        aic_dice["aic_bits"],
        aic_rain["aic_bits"],
        aic_cpl["aic_bits"],
        aic_dec["aic_bits"],
        aic_prm["aic_bits"],
    ]
    null_vals = [
        aic_dice["null_p95_bits"],
        aic_rain["null_p95_bits"],
        aic_cpl["null_p95_bits"],
        aic_dec["null_p95_bits"],
        aic_prm["null_p95_bits"],
    ]
    coupled_flags = [
        aic_dice["triadic_coupled"],
        aic_rain["triadic_coupled"],
        aic_cpl["triadic_coupled"],
        aic_dec["triadic_coupled"],
        aic_prm["triadic_coupled"],
    ]
    colors = ["#2b6cb0", "#2f855a", "#d69e2e", "#718096", "#a0aec0"]

    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, aic_vals, width=0.56, color=colors, edgecolor="#2d3748", linewidth=0.8, alpha=0.88)
    ax.plot(x_pos, null_vals, "rD--", markersize=5.0, linewidth=1.3, label="Circular-shift null p95")

    y_max = max(max(aic_vals), max(null_vals)) * 1.28 + 0.05
    for bar, val, flag in zip(bars, aic_vals, coupled_flags):
        tag = "COUPLED" if flag else "NULL"
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + y_max * 0.03,
            f"{val:.3f}\n({tag})",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold" if flag else "normal",
            color="#975a16" if flag else "#2d3748",
        )

    ax.set_title("D. AX:AIC Triadic Demarcation (i.i.d. vs. Coupled Control)")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Triadic Total Correlation $I_{\\mathrm{ICE}}$ (bits)")
    ax.set_ylim(0.0, y_max)
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    fig_out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_out, dpi=180)
    plt.close(fig)


# =============================================================================
# Main Orchestrator
# =============================================================================

def run_experiment(seed: int = 42, fast: bool = False, fig_out: Optional[Path] = None) -> Dict[str, Any]:
    t0 = time.perf_counter()

    if fast:
        m_trials = 6000
        grid_side = 20       # 400 cells, 2000 drops
        n_boot = 400
        t_aic = 400
        n_surrogates = 200
        mode = "fast"
    else:
        m_trials = 30000
        grid_side = 32       # 1024 cells, 5120 drops
        n_boot = 2000
        t_aic = 1000
        n_surrogates = 200
        mode = "full"

    lam_target = 5.0

    # Independent seeded streams per sub-experiment for clean reproducibility
    ss = np.random.SeedSequence(seed)
    child_seeds = ss.spawn(6)
    rng_exp1 = np.random.default_rng(child_seeds[0])
    rng_exp2 = np.random.default_rng(child_seeds[1])
    rng_exp3 = np.random.default_rng(child_seeds[2])
    rng_abl1 = np.random.default_rng(child_seeds[3])
    rng_abl2 = np.random.default_rng(child_seeds[4])
    rng_abl3 = np.random.default_rng(child_seeds[5])

    exp1, dice_samples = run_exp1_dice_clt_and_ldp(
        rng=rng_exp1, m_trials=m_trials, t_aic=t_aic, n_surrogates=n_surrogates, seed=seed
    )
    exp2, rain_iid_counts = run_exp2_raindrops_poisson(
        rng=rng_exp2,
        grid_side=grid_side,
        lam_target=lam_target,
        n_boot=n_boot,
        t_aic=t_aic,
        n_surrogates=n_surrogates,
        seed=seed,
    )
    exp3, coupled_channels = run_exp3_coupled_control(
        rng=rng_exp3, t_aic=t_aic, n_surrogates=n_surrogates, seed=seed
    )

    abl1, heavy_samples = run_ablation1_heavy_tails(rng=rng_abl1, m_trials=m_trials)
    abl2, rain_cluster_counts = run_ablation2_clustered_rain(
        rng=rng_abl2, grid_side=grid_side, lam_target=lam_target, n_boot=n_boot
    )
    abl3 = run_ablation3_decoupled_control(
        rng=rng_abl3,
        coupled_channels=coupled_channels,
        t_aic=t_aic,
        n_surrogates=n_surrogates,
        seed=seed,
    )

    # Quantitative acceptance checks
    check_clt_slope = bool(-0.62 <= exp1["berry_esseen_loglog_slope"] <= -0.38)
    check_clt_ks_final = bool(exp1["ks_final_N300"] < 0.025 and exp1["all_ks_within_berry_esseen_bound"])
    check_ldp = bool(exp1["large_deviations_N30"]["monotone_empirical_rate"])
    check_iid_dice_aic_null = bool(
        (exp1["aic_micro_iid_dice"]["triadic_coupled"] is False)
        and (exp1["aic_micro_iid_dice"]["p_value"] >= 0.05)
    )
    check_poisson_fano = bool(exp2["fano_ci95_contains_one"] and (0.85 <= exp2["fano_factor"] <= 1.15))
    check_poisson_gof = bool(exp2["poisson_chi2_gof"]["p_value"] >= 0.05)
    check_expon_gaps = bool(exp2["inter_arrival_exponential"]["ks_p_value"] >= 0.05)
    check_iid_rain_aic_null = bool(
        (exp2["aic_micro_iid_rain"]["triadic_coupled"] is False)
        and (exp2["aic_micro_iid_rain"]["p_value"] >= 0.05)
    )
    check_coupled_positive = bool(
        (exp3["aic_coupled_control"]["triadic_coupled"] is True)
        and (exp3["aic_coupled_control"]["excess_bits"] > 0.30)
        and (exp3["aic_coupled_control"]["p_value"] < 0.05)
    )

    checks = {
        "clt_berry_esseen_slope": check_clt_slope,
        "clt_ks_final_and_bound": check_clt_ks_final,
        "large_deviations_monotone": check_ldp,
        "iid_dice_aic_null": check_iid_dice_aic_null,
        "poisson_fano_contains_one": check_poisson_fano,
        "poisson_chi2_gof_pass": check_poisson_gof,
        "exponential_interarrivals_pass": check_expon_gaps,
        "iid_rain_aic_null": check_iid_rain_aic_null,
        "coupled_control_aic_positive": check_coupled_positive,
        "ablation_1_heavy_tails_pass": abl1["passed"],
        "ablation_2_clustered_rain_pass": abl2["passed"],
        "ablation_3_decoupled_control_pass": abl3["passed"],
    }

    verdict = "PASS" if all(checks.values()) else "FAIL"
    runtime_s = time.perf_counter() - t0

    results: Dict[str, Any] = {
        "experiment_id": "exp38_statistical_emergence_iid_clt",
        "idea_id": "IDEA-041",
        "mode": mode,
        "seed": seed,
        "parameters": {
            "m_trials": m_trials,
            "grid_side": grid_side,
            "lambda_target": lam_target,
            "n_boot": n_boot,
            "t_aic": t_aic,
            "n_surrogates": n_surrogates,
            "N_grid": N_GRID,
        },
        "exp1_dice_clt": exp1,
        "exp2_raindrops_poisson": exp2,
        "exp3_coupled_control": exp3,
        "ablations": {
            "ablation_1_heavy_tails": abl1,
            "ablation_2_clustered_rain": abl2,
            "ablation_3_decoupled_control": abl3,
        },
        "checks": checks,
        "verdict": verdict,
        "runtime_s_observed": runtime_s,
    }

    if fig_out is not None:
        generate_figure(
            results=results,
            dice_samples=dice_samples,
            heavy_samples=heavy_samples,
            rain_iid_counts=rain_iid_counts,
            rain_cluster_counts=rain_cluster_counts,
            fig_out=fig_out,
        )

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EXP-38 (IDEA-041): Pure i.i.d. Statistical Emergence vs. Dynamically Coupled Emergence"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fast", action="store_true", help="Fast CI verification mode (< 3.0 s)")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--fig-out", type=Path, default=DEFAULT_FIG_OUT)
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Verify bit-for-bit parity (excluding runtime) against existing --json-out.",
    )
    args = parser.parse_args()

    results = run_experiment(
        seed=args.seed,
        fast=args.fast,
        fig_out=None if (args.fast or args.check_parity) else args.fig_out,
    )

    e1 = results["exp1_dice_clt"]
    e2 = results["exp2_raindrops_poisson"]
    e3 = results["exp3_coupled_control"]["aic_coupled_control"]
    a1 = results["ablations"]["ablation_1_heavy_tails"]
    a2 = results["ablations"]["ablation_2_clustered_rain"]
    a3 = results["ablations"]["ablation_3_decoupled_control"]

    print("=" * 80)
    print(f"EXP-38 (IDEA-041) | mode={results['mode']} | seed={args.seed}")
    print("-" * 80)
    print(
        f"[Exp 1] Dice i.i.d. CLT : Berry-Esseen slope={e1['berry_esseen_loglog_slope']:.4f} "
        f"(R^2={e1['berry_esseen_loglog_r2']:.4f}), KS(N=300)={e1['ks_final_N300']:.5f}, "
        f"KL(N=300)={e1['kl_final_N300']:.5f} nats, within_BE={e1['all_ks_within_berry_esseen_bound']}"
    )
    print(
        f"        i.i.d. Dice AIC : aic={e1['aic_micro_iid_dice']['aic_bits']:.4f} bits, "
        f"excess={e1['aic_micro_iid_dice']['excess_bits']:.4f}, "
        f"p={e1['aic_micro_iid_dice']['p_value']:.4f}, "
        f"triadic_coupled={e1['aic_micro_iid_dice']['triadic_coupled']}"
    )
    print(
        f"[Exp 2] Raindrops 2D    : Fano={e2['fano_factor']:.4f} "
        f"(95% CI [{e2['fano_ci95'][0]:.4f}, {e2['fano_ci95'][1]:.4f}], contains_1={e2['fano_ci95_contains_one']}), "
        f"chi2 p={e2['poisson_chi2_gof']['p_value']:.4f}, "
        f"Exp KS p={e2['inter_arrival_exponential']['ks_p_value']:.4f}, "
        f"CV={e2['inter_arrival_exponential']['cv']:.4f}"
    )
    print(
        f"        i.i.d. Rain AIC : aic={e2['aic_micro_iid_rain']['aic_bits']:.4f} bits, "
        f"excess={e2['aic_micro_iid_rain']['excess_bits']:.4f}, "
        f"p={e2['aic_micro_iid_rain']['p_value']:.4f}, "
        f"triadic_coupled={e2['aic_micro_iid_rain']['triadic_coupled']}"
    )
    print(
        f"[Exp 3] Coupled Control : aic={e3['aic_bits']:.4f} bits, "
        f"null_p95={e3['null_p95_bits']:.4f}, excess={e3['excess_bits']:.4f}, "
        f"p={e3['p_value']:.4f}, triadic_coupled={e3['triadic_coupled']}"
    )
    print("-" * 80)
    print(
        f"[Abl 1] Heavy Tails     : Cauchy KS_CLT(300)={a1['cauchy_alpha1']['ks_final_N300_clt']:.4f} "
        f"(stable={a1['cauchy_alpha1']['ks_final_N300_stable']:.4f}, var={a1['cauchy_alpha1']['empirical_var_N300']:.2e}), "
        f"Levy1.5 KS_CLT(300)={a1['levy_alpha15']['ks_final_N300_clt']:.4f}, passed={a1['passed']}"
    )
    print(
        f"[Abl 2] Clustered Rain  : Fano={a2['fano_factor']:.4f} "
        f"(95% CI [{a2['fano_ci95'][0]:.4f}, {a2['fano_ci95'][1]:.4f}]), "
        f"chi2 p={a2['poisson_chi2_gof']['p_value']:.2e}, passed={a2['passed']}"
    )
    print(
        f"[Abl 3] Decoupled Ctrl  : struct_coupled={a3['structural_decoupled']['triadic_coupled']} "
        f"(excess={a3['structural_decoupled']['excess_bits']:.4f}, p={a3['structural_decoupled']['p_value']:.4f}), "
        f"perm_coupled={a3['permuted_control']['triadic_coupled']} "
        f"(excess={a3['permuted_control']['excess_bits']:.4f}, p={a3['permuted_control']['p_value']:.4f}), "
        f"passed={a3['passed']}"
    )
    print("-" * 80)
    print(f"Runtime                 : {results['runtime_s_observed']:.3f} s")
    print(f"VERDICT                 : {results['verdict']}")
    print("=" * 80)

    if args.check_parity:
        if not args.json_out.exists():
            raise FileNotFoundError(f"Parity reference not found: {args.json_out}")
        ref = json.loads(args.json_out.read_text(encoding="utf-8"))
        ref_s = json.dumps(strip_volatile_fields(ref), sort_keys=True, indent=2)
        cur_s = json.dumps(strip_volatile_fields(results), sort_keys=True, indent=2)
        if ref_s != cur_s:
            raise AssertionError("Bit-for-bit parity check FAILED against outlet JSON!")
        print("[PARITY] Bit-for-bit parity against outlet JSON: PASS (0 diffs)")
        return

    if not args.fast:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        canonical = strip_volatile_fields(results)
        args.json_out.write_text(json.dumps(canonical, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[OUT] Wrote {args.json_out} and {args.fig_out}")

    if results["verdict"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
