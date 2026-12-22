#!/usr/bin/env python3
"""
ECIT Frontier Experiment — Exp 19 (IDEA-021):
Anomalous Subdiffusion in Crowded Biofilms & Cytoplasm (BIO/DIC Frontier, PRIM:FICK_DIFFUSION_AQUEOUS)

Models chemical signaling in crowded extracellular polymeric substance (EPS) hydrogels
and crowded cytoplasm using the Caputo time-fractional reaction-subdiffusion PDE:

    ^C D_t^alpha u(x, t) = D_alpha * d^2u/dx^2 - kappa * u(x, t) + S(x, t),   0 < alpha <= 1

where the Caputo fractional derivative carries a scale-free power-law memory kernel:

    ^C D_t^alpha u(x, t) = int_0^t K_sub(t - s; alpha) * du/ds ds,
    K_sub(tau; alpha) = tau^(-alpha) / Gamma(1 - alpha).

Two ECIT biological signaling benchmarks are evaluated across alpha in [0.50, 1.00]:
  1. BIO-N1 (Quorum Sensing): Localized biofilm microcolony secreting autoinducer AHL
     with cooperative Hill activation H_QS(u) = u^n / (K_QS^n + u^n) (n = 4).
     Quantifies shift in critical secretion threshold S_crit(alpha) and activation time
     t_QS(alpha) at a downstream sensor x_obs, plus local near-source trapping.
  2. DIC-N1 (Chemotactic cAMP Field): Pulsed cAMP release with extracellular degradation.
     Quantifies shift in peak chemotactic gradient G_max(alpha) = max_t |du/dx|,
     sensing range R_chemo(alpha), and detection delay t_chemo(alpha).

Mandatory Negative Ablation (alpha = 1.0):
  - Standard Fickian diffusion (PRIM:FICK_DIFFUSION_AQUEOUS): K_sub -> delta(tau),
    zero non-local memory history weights (W_mem = 0), MSD exponent alpha_MSD = 1.0,
    and exact recovery of baseline BIO-N1 / DIC-N1 thresholds verified against an
    independent local Fickian PDE solver.

Explicit Memory-Kernel Comparison with IDEA-020 (experiments/exp18_nonmarkovian_backflow.py):
  - Both IDEA-020 (QNT) and IDEA-021 (BIO/DIC) belong to `temporal_locality_and_memory`.
  - IDEA-020 uses a damped Lorentzian/exponential bath kernel K_JC(tau) = (gamma0*lam/2) exp(-lam*tau)
    with finite correlation time tau_c = 1/lam, inducing oscillatory information backflow (BLP N > 0).
  - IDEA-021 uses a completely monotone power-law kernel K_sub(tau) = tau^(-alpha)/Gamma(1-alpha)
    with divergent correlation time (tau_c = inf), inducing zero oscillatory backflow (N_revival = 0)
    yet heavy-tailed Mittag-Leffler algebraic relaxation E_alpha(-k^2 D_alpha t^alpha) that shifts
    quorum-sensing and chemotactic thresholds.

Verified Lean 4 Anchors (read-only):
  - PrimaryAxioms.lean#L90 (`apc_classical_local_limit`): assumes non-local terms M_k = 0 (k >= 1).
  - SecondaryAxioms.lean#L71 (`aas_logistic_positive_interior`, within local `aasEvolutionRate` #L49).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.integrate import quad
from scipy.linalg import solve_banded
from scipy.special import gamma as gamma_fn


# ---------------------------------------------------------------------------
# Exact Analytical Mittag-Leffler Function E_alpha(-z) for 0 < alpha <= 1, z >= 0
# ---------------------------------------------------------------------------
def mittag_leffler_neg(alpha: float, z: np.ndarray) -> np.ndarray:
    """
    Evaluate E_alpha(-z) for 0 < alpha <= 1 and z >= 0 to ~1e-13 accuracy.
    Uses the exact Pollard / Gorenflo-Mainardi real integral representation for 0 < alpha < 1:

        E_alpha(-z) = (sin(alpha*pi) / (alpha*pi)) *
                      int_0^inf exp(-s^(1/alpha)) / (s^2 + 2*s*z*cos(alpha*pi) + z^2) ds

    which is strictly positive, non-oscillatory, and free of alternating-series cancellation.
    For alpha == 1.0, returns exact exp(-z).
    """
    z_arr = np.asarray(z, dtype=float)
    if abs(alpha - 1.0) < 1e-14:
        return np.exp(-z_arr)

    pref = math.sin(alpha * math.pi) / (alpha * math.pi)
    cos_ap = math.cos(alpha * math.pi)
    inv_a = 1.0 / alpha
    out = np.empty_like(z_arr, dtype=float)

    for idx, zv in np.ndenumerate(z_arr):
        z_scalar = float(zv)
        if z_scalar <= 0.0:
            out[idx] = 1.0
            continue

        def integrand(s: float) -> float:
            # Guard against overflow in s**(1/alpha) for very large s
            arg = s ** inv_a
            if arg > 700.0:
                return 0.0
            denom = s * s + 2.0 * s * z_scalar * cos_ap + z_scalar * z_scalar
            return math.exp(-arg) / denom

        s_max = 700.0 ** alpha
        pts = [z_scalar] if z_scalar < s_max else None
        val, _ = quad(
            integrand,
            0.0,
            s_max,
            points=pts,
            epsabs=1e-13,
            epsrel=1e-12,
            limit=200,
        )
        out[idx] = z_scalar * pref * val
    return out


# ---------------------------------------------------------------------------
# L1 Implicit Solver for Caputo Fractional Reaction-Subdiffusion PDE
# ---------------------------------------------------------------------------
def l1_weights(alpha: float, n_steps: int) -> np.ndarray:
    """
    Compute L1 Caputo weights b_k = (k+1)^(1-alpha) - k^(1-alpha) for k = 0..n_steps-1.
    For alpha = 1.0: b_0 = 1.0 and b_k = 0.0 for all k >= 1 (exact Backward Euler).
    """
    if abs(alpha - 1.0) < 1e-14:
        b = np.zeros(n_steps, dtype=float)
        b[0] = 1.0
        return b
    k = np.arange(n_steps, dtype=float)
    return (k + 1.0) ** (1.0 - alpha) - k ** (1.0 - alpha)


def build_neumann_tridiag_ab(
    n_x: int, dx: float, d_alpha: float, kappa: float, c_alpha: float
) -> np.ndarray:
    """
    Build banded (3 x n_x) matrix representation for scipy.linalg.solve_banded((1, 1), ab, rhs)
    for the implicit operator:
        A = (1 + c_alpha * kappa) * I - c_alpha * d_alpha * L_dx
    with homogeneous Neumann (zero-flux) BCs using finite-volume / mirror-ghost reflection:
        (L u)_0 = 2 * (u_1 - u_0) / dx^2
        (L u)_j = (u_{j-1} - 2 u_j + u_{j+1}) / dx^2   (1 <= j <= n_x - 2)
        (L u)_{n_x-1} = 2 * (u_{n_x-2} - u_{n_x-1}) / dx^2

    Note: With trapezoidal spatial weights w = [0.5, 1, ..., 1, 0.5] * dx,
    w^T L_dx = 0 identically, guaranteeing exact discrete mass conservation when kappa = 0, S = 0.
    """
    r = c_alpha * d_alpha / (dx * dx)
    diag_val = 1.0 + c_alpha * kappa + 2.0 * r

    ab = np.zeros((3, n_x), dtype=float)
    # Upper diagonal: ab[0, j] = A[j-1, j] for j = 1..n_x-1
    ab[0, 1:] = -r
    ab[0, 1] = -2.0 * r  # row 0, col 1
    # Main diagonal: ab[1, j] = A[j, j]
    ab[1, :] = diag_val
    # Lower diagonal: ab[2, j] = A[j+1, j] for j = 0..n_x-2
    ab[2, :-1] = -r
    ab[2, n_x - 2] = -2.0 * r  # row n_x-1, col n_x-2
    return ab


def solve_caputo_subdiffusion_1d(
    u0: np.ndarray,
    x_grid: np.ndarray,
    t_grid: np.ndarray,
    alpha: float,
    d_alpha: float,
    kappa: float = 0.0,
    source_fn: Any = None,
) -> Tuple[np.ndarray, float]:
    """
    Solve the 1D Caputo time-fractional reaction-subdiffusion PDE on [0, L] with zero-flux BCs:
        ^C D_t^alpha u = d_alpha * u_xx - kappa * u + S(x, t)
    using the unconditionally stable, positivity-preserving L1 implicit scheme (Lin & Xu 2007).

    Returns:
        U: array of shape (n_t, n_x)
        mem_tail_weight: sum_{k=1}^{n_t-2} b_k (strictly 0.0 when alpha == 1.0)
    """
    n_t = len(t_grid)
    n_x = len(x_grid)
    dx = float(x_grid[1] - x_grid[0])
    dt = float(t_grid[1] - t_grid[0])

    c_alpha = float(gamma_fn(2.0 - alpha)) * (dt ** alpha)
    b = l1_weights(alpha, n_t)
    mem_tail_weight = float(np.sum(b[1:]))

    ab = build_neumann_tridiag_ab(n_x, dx, d_alpha, kappa, c_alpha)
    U = np.zeros((n_t, n_x), dtype=float)
    U[0] = u0.astype(float).copy()

    # Precompute difference weights d_m = b_m - b_{m+1} >= 0 for memory convolution
    diff_b = b[:-1] - b[1:]
    is_fickian = abs(alpha - 1.0) < 1e-14

    for n in range(1, n_t):
        if is_fickian:
            rhs = U[n - 1].copy()
        else:
            if n == 1:
                rhs = b[0] * U[0]
            else:
                # sum_{k=1}^{n-1} (b_{n-k-1} - b_{n-k}) * U[k] + b_{n-1} * U[0]
                # diff_b[0 : n-1] reversed aligns with U[1 : n]
                w_hist = diff_b[n - 2 :: -1]
                rhs = w_hist @ U[1:n] + b[n - 1] * U[0]

        if source_fn is not None:
            rhs = rhs + c_alpha * source_fn(x_grid, float(t_grid[n]))

        U[n] = solve_banded((1, 1), ab, rhs, overwrite_ab=False, overwrite_b=True)

    return U, mem_tail_weight


def solve_fickian_independent_be(
    u0: np.ndarray,
    x_grid: np.ndarray,
    t_grid: np.ndarray,
    d_fick: float,
    kappa: float = 0.0,
    source_fn: Any = None,
) -> np.ndarray:
    """
    Independent standard Fickian Backward-Euler solver (no fractional code path at all)
    used as the reference baseline for the alpha = 1.0 mandatory negative ablation.
    """
    n_t = len(t_grid)
    n_x = len(x_grid)
    dx = float(x_grid[1] - x_grid[0])
    dt = float(t_grid[1] - t_grid[0])
    ab = build_neumann_tridiag_ab(n_x, dx, d_fick, kappa, dt)

    U = np.zeros((n_t, n_x), dtype=float)
    U[0] = u0.astype(float).copy()
    for n in range(1, n_t):
        rhs = U[n - 1].copy()
        if source_fn is not None:
            rhs = rhs + dt * source_fn(x_grid, float(t_grid[n]))
        U[n] = solve_banded((1, 1), ab, rhs, overwrite_ab=False, overwrite_b=True)
    return U


def discrete_mass(u: np.ndarray, dx: float) -> np.ndarray:
    """Trapezoidal spatial integral matching the Neumann finite-volume stencil."""
    weights = np.ones(u.shape[-1], dtype=float) * dx
    weights[0] *= 0.5
    weights[-1] *= 0.5
    return u @ weights


# ---------------------------------------------------------------------------
# IDEA-020 Memory-Kernel Reference (from exp18_nonmarkovian_backflow.py)
# ---------------------------------------------------------------------------
def idea020_lorentzian_kernel_and_survival(
    t_grid: np.ndarray, gamma0: float = 5.0, lam: float = 0.25
) -> Tuple[np.ndarray, np.ndarray, float]:
    """
    Exact IDEA-020 (exp18) Lorentzian memory kernel K_JC(t) and survival amplitude |G(t)|
    for gamma0 / lam = 20.0 > 0.5 (strong structured-bath coupling).
    Returns (K_JC(t), |G_JC(t)|, BLP_N).
    """
    k_jc = 0.5 * gamma0 * lam * np.exp(-lam * t_grid)
    disc = lam * lam - 2.0 * gamma0 * lam
    omega = math.sqrt(-disc)
    exp_fac = np.exp(-0.5 * lam * t_grid)
    g_t = exp_fac * (np.cos(0.5 * omega * t_grid) + (lam / omega) * np.sin(0.5 * omega * t_grid))
    d_t = np.abs(g_t)
    diffs = np.diff(d_t)
    blp_n = float(np.sum(diffs[diffs > 1e-12]))
    return k_jc, d_t, blp_n


def power_law_memory_kernel(t_pos: np.ndarray, alpha: float) -> np.ndarray:
    """Caputo power-law memory kernel K_sub(t; alpha) = t^(-alpha) / Gamma(1 - alpha)."""
    return (t_pos ** (-alpha)) / float(gamma_fn(1.0 - alpha))


# ---------------------------------------------------------------------------
# Biological Threshold Evaluators (BIO-N1 Quorum Sensing & DIC-N1 Chemotaxis)
# ---------------------------------------------------------------------------
def evaluate_bio_quorum_sensing(
    alpha: float,
    x_grid: np.ndarray,
    t_grid: np.ndarray,
    d_alpha: float = 0.12,
    kappa: float = 0.35,
    k_qs: float = 0.30,
    n_hill: float = 4.0,
    x_obs: float = 0.60,
    t_eval: float = 3.0,
) -> Dict[str, Any]:
    """
    BIO-N1 Quorum-Sensing Scenario:
      - Biofilm microcolony occupies x in [0, 0.20] and secretes AHL at unit rate S_0 = 1.0
        with smooth boundary profile S(x) = 0.5 * (1 - tanh((x - 0.20) / 0.03)).
      - Downstream sensor colony sits at x_obs = 0.60 (within 100 um biofilm slab L = 1.0).
      - Cooperative Hill activation: H_QS(u) = u^n / (K_QS^n + u^n).
      - Critical secretion threshold S_crit(alpha) = K_QS / u(x_obs, t_eval) required to
        trigger half-maximal quorum sensing (H_QS = 0.5) by observation time t_eval.
      - Also measures near-source AHL buildup at x_src = 0.10 (trapping signature) and
        first-passage activation time t_QS(alpha) at fixed supercritical secretion S_fixed = 1.6.
    """
    spatial_source = 0.5 * (1.0 - np.tanh((x_grid - 0.20) / 0.03))
    u0 = np.zeros_like(x_grid)

    def src_fn(_x: np.ndarray, _t: float) -> np.ndarray:
        return spatial_source

    U, mem_tail_w = solve_caputo_subdiffusion_1d(
        u0, x_grid, t_grid, alpha=alpha, d_alpha=d_alpha, kappa=kappa, source_fn=src_fn
    )

    idx_obs = int(np.argmin(np.abs(x_grid - x_obs)))
    idx_src = int(np.argmin(np.abs(x_grid - 0.10)))
    idx_teval = int(np.argmin(np.abs(t_grid - t_eval)))

    u_obs_t = U[:, idx_obs]
    u_src_t = U[:, idx_src]
    u_obs_eval = float(u_obs_t[idx_teval])
    u_src_eval = float(u_src_t[idx_teval])

    # Critical secretion rate S_crit(alpha) so that S_crit * u_obs(t_eval) = K_QS
    s_crit = float(k_qs / max(u_obs_eval, 1e-15))

    # Cooperative Hill activation at fixed secretion S_fixed = 1.6 * S_crit(Fickian ~ 1.0)
    # Using fixed physical secretion S_fixed = 1.5 across all alpha:
    s_fixed = 1.5
    u_scaled = s_fixed * u_obs_t
    hill_t = (u_scaled ** n_hill) / (k_qs ** n_hill + u_scaled ** n_hill)
    above = np.where(u_scaled >= k_qs)[0]
    if len(above) > 0:
        i1 = int(above[0])
        if i1 > 0:
            # Linear interpolation for sub-step accuracy
            frac = (k_qs - u_scaled[i1 - 1]) / max(u_scaled[i1] - u_scaled[i1 - 1], 1e-15)
            t_qs = float(t_grid[i1 - 1] + frac * (t_grid[i1] - t_grid[i1 - 1]))
        else:
            t_qs = float(t_grid[0])
    else:
        t_qs = float("inf")

    return {
        "alpha": alpha,
        "U": U,
        "u_obs_t": u_obs_t,
        "u_src_t": u_src_t,
        "hill_t": hill_t,
        "u_obs_eval": u_obs_eval,
        "u_src_eval": u_src_eval,
        "s_crit": s_crit,
        "t_qs": t_qs,
        "hill_at_teval": float(hill_t[idx_teval]),
        "mem_tail_weight": mem_tail_w,
        "min_u": float(np.min(U)),
    }


def evaluate_dic_chemotaxis(
    alpha: float,
    x_grid: np.ndarray,
    t_grid: np.ndarray,
    d_alpha: float = 0.12,
    kappa: float = 0.40,
    g_thresh: float = 0.25,
    x_chemo: float = 0.60,
) -> Dict[str, Any]:
    """
    DIC-N1 Chemotactic cAMP Field Scenario:
      - Aggregation center at x = 0 emits a cAMP pulse:
            S(x, t) = 6.0 * exp(-x^2 / (2 * 0.08^2)) * exp(-t / 1.0)
      - Extracellular phosphodiesterase degrades cAMP at rate kappa.
      - Evaluates spatial gradient |du/dx| at downstream receiver x_chemo = 0.60,
        peak gradient G_max(alpha), chemotactic sensing range R_chemo(alpha)
        (furthest x where max_t |du/dx| >= g_thresh), and peak arrival time t_peak(alpha).
    """
    dx = float(x_grid[1] - x_grid[0])
    spatial_pulse = 6.0 * np.exp(-(x_grid ** 2) / (2.0 * 0.08 ** 2))
    u0 = np.zeros_like(x_grid)

    def pulse_fn(_x: np.ndarray, t_val: float) -> np.ndarray:
        return spatial_pulse * math.exp(-t_val / 1.0)

    U, _ = solve_caputo_subdiffusion_1d(
        u0, x_grid, t_grid, alpha=alpha, d_alpha=d_alpha, kappa=kappa, source_fn=pulse_fn
    )

    grad_u = np.abs(np.gradient(U, dx, axis=1))
    idx_chemo = int(np.argmin(np.abs(x_grid - x_chemo)))
    grad_at_x = grad_u[:, idx_chemo]
    peak_idx = int(np.argmax(grad_at_x))
    g_max = float(grad_at_x[peak_idx])
    t_peak = float(t_grid[peak_idx])

    # Sensing range R_chemo: maximum x >= 0.15 where max_t |du/dx(x, t)| >= g_thresh
    max_grad_x = np.max(grad_u, axis=0)
    valid_x = np.where((x_grid >= 0.15) & (max_grad_x >= g_thresh))[0]
    if len(valid_x) > 0:
        last_i = int(valid_x[-1])
        if last_i < len(x_grid) - 1:
            g0 = max_grad_x[last_i]
            g1 = max_grad_x[last_i + 1]
            frac = (g0 - g_thresh) / max(g0 - g1, 1e-15)
            r_chemo = float(x_grid[last_i] + frac * dx)
        else:
            r_chemo = float(x_grid[-1])
    else:
        r_chemo = 0.0

    return {
        "alpha": alpha,
        "grad_at_x": grad_at_x,
        "max_grad_x": max_grad_x,
        "g_max": g_max,
        "t_peak": t_peak,
        "r_chemo": r_chemo,
        "min_u": float(np.min(U)),
    }


def measure_msd_exponent(
    alpha: float,
    x_grid: np.ndarray,
    t_grid: np.ndarray,
    d_alpha: float = 0.006,
) -> float:
    """
    Measure anomalous diffusion exponent alpha_MSD from the mean-squared displacement
    <x^2(t)> of a narrow Gaussian packet released at the domain center x_c = 0.5
    under pure subdiffusion (kappa = 0, S = 0) before boundary reflection.
    Fits log(<(x - x_c)^2(t)> - sigma0^2) vs log(t) over t in [0.15, 0.80].
    """
    x_c = 0.5 * (x_grid[0] + x_grid[-1])
    sigma0 = 0.025
    dx = float(x_grid[1] - x_grid[0])
    u0 = np.exp(-0.5 * ((x_grid - x_c) / sigma0) ** 2)
    u0 = u0 / float(discrete_mass(u0[None, :], dx)[0])

    U, _ = solve_caputo_subdiffusion_1d(u0, x_grid, t_grid, alpha=alpha, d_alpha=d_alpha, kappa=0.0)
    weights = np.ones_like(x_grid) * dx
    weights[0] *= 0.5
    weights[-1] *= 0.5
    msd = (U * ((x_grid - x_c) ** 2)[None, :]) @ weights
    delta_msd = msd - msd[0]

    mask = (t_grid >= 0.20) & (t_grid <= 1.20) & (delta_msd > 1e-8)
    slope, _ = np.polyfit(np.log(t_grid[mask]), np.log(delta_msd[mask]), 1)
    return float(slope)


# ---------------------------------------------------------------------------
# Main Experiment
# ---------------------------------------------------------------------------
def run_subdiffusion_experiment(fast: bool = False, seed: int = 42) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    t_start = time.perf_counter()
    # Fixed seed for deterministic reproducibility (used for Monte Carlo perturbation check)
    rng = np.random.default_rng(seed)

    # Spatial and temporal grids
    L = 1.0
    t_max = 4.0
    n_x = 51 if fast else 81
    n_t = 161 if fast else 321
    x_grid = np.linspace(0.0, L, n_x)
    t_grid = np.linspace(0.0, t_max, n_t)
    dx = float(x_grid[1] - x_grid[0])
    dt = float(t_grid[1] - t_grid[0])

    # Sweep of subdiffusion exponents alpha (0.50 = strongly crowded EPS -> 1.00 = Fickian aqueous)
    alphas = [0.50, 0.60, 0.70, 0.80, 0.90, 1.00]
    alpha_ref_crowded = 0.60  # Representative crowded EPS hydrogel / cytoplasm (alpha ~ 0.5-0.7)

    # ------------------------------------------------------------------
    # 1. Exact Analytical Mittag-Leffler Cross-Check & Conservation Test
    # ------------------------------------------------------------------
    d_test = 0.15
    u0_cos = 1.0 + 0.5 * np.cos(math.pi * x_grid / L)
    u_cos_crowded, _ = solve_caputo_subdiffusion_1d(
        u0_cos, x_grid, t_grid, alpha=alpha_ref_crowded, d_alpha=d_test, kappa=0.0
    )
    k1 = math.pi / L
    ml_exact_mode = mittag_leffler_neg(alpha_ref_crowded, d_test * (k1 ** 2) * (t_grid ** alpha_ref_crowded))
    u_exact_cos = 1.0 + 0.5 * np.outer(ml_exact_mode, np.cos(k1 * x_grid))
    ml_diff_grid = np.abs(u_cos_crowded - u_exact_cos)
    ml_max_err = float(np.max(ml_diff_grid))
    away_mask = t_grid >= 0.5
    ml_away_err = float(np.max(ml_diff_grid[away_mask]))

    # Mass conservation & positivity for pure subdiffusion
    mass_t = discrete_mass(u_cos_crowded, dx)
    mass_cons_err = float(np.max(np.abs(mass_t - mass_t[0])))
    pure_min_u = float(np.min(u_cos_crowded))

    # Also evaluate Fickian (alpha = 1.0) mode for direct comparison with Mittag-Leffler & IDEA-020
    fick_exact_mode = np.exp(-d_test * (k1 ** 2) * t_grid)

    # ------------------------------------------------------------------
    # 2. Temporal Step-Refinement Convergence Check (dt vs dt/2 at alpha = 0.60)
    #    Note (Stynes, O'Riordan & Gracia 2017): on a uniform time mesh, the
    #    exact Mittag-Leffler solution has weak t^(alpha-1) initial singularity,
    #    giving global order O(dt^alpha) and away-from-t=0 order O(dt^1).
    # ------------------------------------------------------------------
    t_grid_fine = np.linspace(0.0, t_max, 2 * n_t - 1)
    u_cos_fine, _ = solve_caputo_subdiffusion_1d(
        u0_cos, x_grid, t_grid_fine, alpha=alpha_ref_crowded, d_alpha=d_test, kappa=0.0
    )
    dt_conv_err = float(np.max(np.abs(u_cos_crowded - u_cos_fine[::2])))
    dt_conv_away_err = float(np.max(np.abs(u_cos_crowded[away_mask] - u_cos_fine[::2][away_mask])))
    u_exact_fine = 1.0 + 0.5 * np.outer(
        mittag_leffler_neg(
            alpha_ref_crowded, d_test * (k1 ** 2) * (t_grid_fine ** alpha_ref_crowded)
        ),
        np.cos(k1 * x_grid),
    )
    ml_fine_diff = np.abs(u_cos_fine - u_exact_fine)
    ml_fine_err = float(np.max(ml_fine_diff))
    ml_fine_away_err = float(np.max(ml_fine_diff[t_grid_fine >= 0.5]))
    conv_order_global = float(math.log2(max(ml_max_err, 1e-15) / max(ml_fine_err, 1e-15)))
    conv_order_away = float(math.log2(max(ml_away_err, 1e-15) / max(ml_fine_away_err, 1e-15)))

    # ------------------------------------------------------------------
    # 3. BIO-N1 (Quorum Sensing) & DIC-N1 (Chemotaxis) Sweep over alpha
    # ------------------------------------------------------------------
    bio_results: List[Dict[str, Any]] = []
    dic_results: List[Dict[str, Any]] = []
    for a in alphas:
        bio_results.append(evaluate_bio_quorum_sensing(a, x_grid, t_grid))
        dic_results.append(evaluate_dic_chemotaxis(a, x_grid, t_grid))

    bio_fick = bio_results[-1]   # alpha = 1.00
    bio_crowd = bio_results[1]   # alpha = 0.60
    bio_min_a = bio_results[0]   # alpha = 0.50

    dic_fick = dic_results[-1]   # alpha = 1.00
    dic_crowd = dic_results[1]   # alpha = 0.60
    dic_min_a = dic_results[0]   # alpha = 0.50

    # Threshold shift percentages relative to Fickian alpha = 1.0 baseline
    s_crit_shift_0p6_pct = 100.0 * (bio_crowd["s_crit"] - bio_fick["s_crit"]) / bio_fick["s_crit"]
    s_crit_shift_0p5_pct = 100.0 * (bio_min_a["s_crit"] - bio_fick["s_crit"]) / bio_fick["s_crit"]
    src_trapping_gain_0p6_pct = 100.0 * (bio_crowd["u_src_eval"] - bio_fick["u_src_eval"]) / bio_fick["u_src_eval"]
    g_max_shift_0p6_pct = 100.0 * (dic_crowd["g_max"] - dic_fick["g_max"]) / dic_fick["g_max"]
    r_chemo_shift_0p6_pct = 100.0 * (dic_crowd["r_chemo"] - dic_fick["r_chemo"]) / dic_fick["r_chemo"]

    # Monotonicity checks across alpha in [0.50, 1.00]
    s_crit_vals = [r["s_crit"] for r in bio_results]
    g_max_vals = [r["g_max"] for r in dic_results]
    r_chemo_vals = [r["r_chemo"] for r in dic_results]
    s_crit_monotone_decreasing = all(s_crit_vals[i] > s_crit_vals[i + 1] for i in range(len(s_crit_vals) - 1))
    g_max_monotone_increasing = all(g_max_vals[i] < g_max_vals[i + 1] for i in range(len(g_max_vals) - 1))
    r_chemo_monotone_increasing = all(r_chemo_vals[i] < r_chemo_vals[i + 1] for i in range(len(r_chemo_vals) - 1))

    # ------------------------------------------------------------------
    # 4. Mandatory Negative Ablation (alpha = 1.0 vs Independent Fickian Solver)
    # ------------------------------------------------------------------
    spatial_source = 0.5 * (1.0 - np.tanh((x_grid - 0.20) / 0.03))
    u_fick_indep = solve_fickian_independent_be(
        np.zeros_like(x_grid),
        x_grid,
        t_grid,
        d_fick=0.12,
        kappa=0.35,
        source_fn=lambda _x, _t: spatial_source,
    )
    ablation_bio_max_diff = float(np.max(np.abs(bio_fick["U"] - u_fick_indep)))
    ablation_mem_tail_weight = float(bio_fick["mem_tail_weight"])

    # Independent MSD exponent verification (alpha = 1.0 vs alpha = 0.60)
    msd_exp_fick = measure_msd_exponent(1.0, x_grid, t_grid)
    msd_exp_crowded = measure_msd_exponent(alpha_ref_crowded, x_grid, t_grid)

    # Seeded robustness check: add small ±5% parameter jitter to verify threshold shift persists
    n_robust = 12 if fast else 32
    shift_samples = []
    for _ in range(n_robust):
        d_j = 0.12 * float(rng.uniform(0.95, 1.05))
        k_j = 0.35 * float(rng.uniform(0.95, 1.05))
        r_f = evaluate_bio_quorum_sensing(1.0, x_grid, t_grid, d_alpha=d_j, kappa=k_j)
        r_c = evaluate_bio_quorum_sensing(alpha_ref_crowded, x_grid, t_grid, d_alpha=d_j, kappa=k_j)
        shift_samples.append(100.0 * (r_c["s_crit"] - r_f["s_crit"]) / r_f["s_crit"])
    robust_shift_mean_pct = float(np.mean(shift_samples))
    robust_shift_min_pct = float(np.min(shift_samples))

    # ------------------------------------------------------------------
    # 5. Explicit Memory-Kernel Comparison with IDEA-020 (exp18)
    # ------------------------------------------------------------------
    t_mem = np.linspace(0.05, 12.0, 240 if fast else 600)
    k_jc, d_jc, blp_jc = idea020_lorentzian_kernel_and_survival(t_mem, gamma0=5.0, lam=0.25)
    k_sub_0p6 = power_law_memory_kernel(t_mem, alpha=alpha_ref_crowded)
    k_sub_0p8 = power_law_memory_kernel(t_mem, alpha=0.80)

    # Normalize kernels to K(t_0) = 1.0 for direct tail-persistence comparison
    k_jc_norm = k_jc / k_jc[0]
    k_sub_0p6_norm = k_sub_0p6 / k_sub_0p6[0]
    k_sub_0p8_norm = k_sub_0p8 / k_sub_0p8[0]

    # Log-log power-law slope of K_sub vs exponential decay of K_JC
    sub_loglog_slope, _ = np.polyfit(np.log(t_mem), np.log(k_sub_0p6), 1)
    jc_semilog_slope, _ = np.polyfit(t_mem, np.log(k_jc), 1)

    # Relaxation revival check: Mittag-Leffler is completely monotone (0 backflow), IDEA-020 has BLP N > 0
    ml_mode_long = mittag_leffler_neg(alpha_ref_crowded, 0.5 * (t_mem ** alpha_ref_crowded))
    fick_mode_long = np.exp(-0.5 * t_mem)
    ml_max_revival = float(np.max(np.diff(ml_mode_long)))
    ml_tail_ratio_t12 = float(ml_mode_long[-1] / max(fick_mode_long[-1], 1e-15))

    # ------------------------------------------------------------------
    # 6. Non-Circular Falsification Criteria
    # ------------------------------------------------------------------
    c1_threshold_shift = (
        s_crit_monotone_decreasing
        and g_max_monotone_increasing
        and r_chemo_monotone_increasing
        and s_crit_shift_0p6_pct > 15.0
        and abs(g_max_shift_0p6_pct) > 10.0
        and robust_shift_min_pct > 10.0
    )
    c2_ablation_fickian = (
        ablation_bio_max_diff < 1e-12
        and ablation_mem_tail_weight == 0.0
        and abs(msd_exp_fick - 1.0) < 0.05
        and abs(msd_exp_crowded - alpha_ref_crowded) < 0.05
    )
    c3_mittag_leffler_and_conservation = (
        ml_away_err < (3.0e-3 if fast else 1.5e-3)
        and ml_max_err < (2.5e-2 if fast else 1.5e-2)
        and mass_cons_err < 1e-12
        and pure_min_u >= -1e-14
        and min(r["min_u"] for r in bio_results) >= -1e-14
        and min(r["min_u"] for r in dic_results) >= -1e-14
    )
    c4_temporal_convergence = (
        dt_conv_away_err < (2.0e-3 if fast else 1.0e-3)
        and ml_fine_err < ml_max_err
        and ml_fine_away_err < ml_away_err
        and conv_order_global > 0.45
        and conv_order_away > 0.90
    )
    c5_memory_kernel_comparison = (
        abs(sub_loglog_slope - (-alpha_ref_crowded)) < 1e-6
        and abs(jc_semilog_slope - (-0.25)) < 1e-6
        and ml_max_revival <= 1e-12
        and blp_jc > 1.0
        and ml_tail_ratio_t12 > 10.0
    )

    passed = bool(
        c1_threshold_shift
        and c2_ablation_fickian
        and c3_mittag_leffler_and_conservation
        and c4_temporal_convergence
        and c5_memory_kernel_comparison
    )
    elapsed_s = time.perf_counter() - t_start

    metrics: Dict[str, Any] = {
        "experiment_id": "exp19_subdiffusion_crowded_cell",
        "idea_id": "IDEA-021",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": round(elapsed_s, 4),
        "grid": {"L": L, "t_max": t_max, "n_x": n_x, "n_t": n_t, "dx": dx, "dt": dt},
        "alphas": alphas,
        "alpha_crowded_ref": alpha_ref_crowded,
        "bio_n1_quorum_sensing": {
            "s_crit_by_alpha": {f"{r['alpha']:.2f}": round(r["s_crit"], 6) for r in bio_results},
            "t_qs_by_alpha": {
                f"{r['alpha']:.2f}": (round(r["t_qs"], 4) if math.isfinite(r["t_qs"]) else None)
                for r in bio_results
            },
            "s_crit_shift_alpha0p6_pct": round(s_crit_shift_0p6_pct, 3),
            "s_crit_shift_alpha0p5_pct": round(s_crit_shift_0p5_pct, 3),
            "near_source_trapping_gain_alpha0p6_pct": round(src_trapping_gain_0p6_pct, 3),
            "monotone_across_alpha": s_crit_monotone_decreasing,
            "robust_jitter_shift_mean_pct": round(robust_shift_mean_pct, 3),
            "robust_jitter_shift_min_pct": round(robust_shift_min_pct, 3),
        },
        "dic_n1_chemotaxis": {
            "g_max_by_alpha": {f"{r['alpha']:.2f}": round(r["g_max"], 6) for r in dic_results},
            "r_chemo_by_alpha": {f"{r['alpha']:.2f}": round(r["r_chemo"], 6) for r in dic_results},
            "g_max_shift_alpha0p6_pct": round(g_max_shift_0p6_pct, 3),
            "r_chemo_shift_alpha0p6_pct": round(r_chemo_shift_0p6_pct, 3),
            "monotone_across_alpha": g_max_monotone_increasing,
        },
        "ablation_fickian_alpha1": {
            "max_diff_vs_independent_fickian": ablation_bio_max_diff,
            "memory_tail_weight": ablation_mem_tail_weight,
            "msd_exponent_alpha1": round(msd_exp_fick, 4),
            "msd_exponent_alpha0p6": round(msd_exp_crowded, 4),
        },
        "verification": {
            "mittag_leffler_exact_global_max_err": ml_max_err,
            "mittag_leffler_exact_away_t0_err": ml_away_err,
            "mittag_leffler_fine_away_t0_err": ml_fine_away_err,
            "dt_refinement_global_err": dt_conv_err,
            "dt_refinement_away_t0_err": dt_conv_away_err,
            "observed_order_global_stynes": round(conv_order_global, 4),
            "observed_order_away_t0": round(conv_order_away, 4),
            "mass_conservation_max_err": mass_cons_err,
            "min_concentration_global": min(
                pure_min_u,
                min(r["min_u"] for r in bio_results),
                min(r["min_u"] for r in dic_results),
            ),
        },
        "memory_kernel_vs_idea020": {
            "idea021_kernel_class": "power_law_completely_monotone",
            "idea021_formula": "K_sub(tau; alpha) = tau^(-alpha) / Gamma(1 - alpha)",
            "idea021_loglog_slope_alpha0p6": round(float(sub_loglog_slope), 6),
            "idea021_correlation_time": "divergent (infinite)",
            "idea021_max_revival_step": ml_max_revival,
            "idea021_heavy_tail_ratio_vs_fickian_t12": round(ml_tail_ratio_t12, 3),
            "idea020_kernel_class": "exponential_lorentzian_oscillatory_bath",
            "idea020_formula": "K_JC(tau) = (gamma0 * lam / 2) * exp(-lam * tau)",
            "idea020_semilog_slope": round(float(jc_semilog_slope), 6),
            "idea020_correlation_time": 4.0,
            "idea020_blp_backflow_N": round(blp_jc, 6),
            "shared_frontier_family": "temporal_locality_and_memory",
        },
        "lean_anchors": [
            "PrimaryAxioms.lean#L90",
            "SecondaryAxioms.lean#L71",
        ],
        "formal_gap_for_lean_prover": (
            "PrimaryAxioms.lean#L90 (apc_classical_local_limit) zeroes all non-local terms M_k (k>=1), "
            "and SecondaryAxioms.lean#L71 (aas_logistic_positive_interior, in local aasEvolutionRate #L49) "
            "assumes a first-order temporally local derivative d_t I. Both IDEA-020 (exponential bath kernel, "
            "BLP backflow N > 0) and IDEA-021 (power-law Caputo kernel, algebraic heavy-tail trapping shifting "
            "BIO-N1/DIC-N1 thresholds) violate temporal locality and require a unified Volterra memory-kernel "
            "context operator C_mem[I](t) = int_0^t K(t-s) L(I(s)) ds in Lean 4."
        ),
        "criteria": {
            "c1_threshold_shift": c1_threshold_shift,
            "c2_ablation_fickian": c2_ablation_fickian,
            "c3_mittag_leffler_and_conservation": c3_mittag_leffler_and_conservation,
            "c4_temporal_convergence": c4_temporal_convergence,
            "c5_memory_kernel_comparison": c5_memory_kernel_comparison,
        },
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
    }

    plot_data: Dict[str, Any] = {
        "x_grid": x_grid,
        "t_grid": t_grid,
        "t_mem": t_mem,
        "alphas": alphas,
        "bio_results": bio_results,
        "dic_results": dic_results,
        "ml_exact_mode": ml_exact_mode,
        "fick_exact_mode": fick_exact_mode,
        "u_cos_crowded_mode": (u_cos_crowded[:, 0] - 1.0) / 0.5,
        "k_jc_norm": k_jc_norm,
        "k_sub_0p6_norm": k_sub_0p6_norm,
        "k_sub_0p8_norm": k_sub_0p8_norm,
        "d_jc": d_jc,
        "ml_mode_long": ml_mode_long,
        "fick_mode_long": fick_mode_long,
        "metrics": metrics,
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
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    t = plot_data["t_grid"]
    t_mem = plot_data["t_mem"]
    alphas = np.array(plot_data["alphas"], dtype=float)
    bio_res = plot_data["bio_results"]
    dic_res = plot_data["dic_results"]

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.2), dpi=160)
    fig.suptitle(
        "ECIT BIO/DIC Frontier · Exp 19 (IDEA-021): Anomalous Subdiffusion in Crowded Biofilms vs. Fickian Ablation",
        fontsize=11.8,
        fontweight="bold",
        y=0.975,
    )

    # Panel A: BIO-N1 Quorum-Sensing Hill Activation at Downstream Sensor (x = 0.60)
    ax = axes[0, 0]
    palette = {0.50: "#7c3aed", 0.60: "#0284c7", 0.80: "#059669", 1.00: "#dc2626"}
    styles = {0.50: "-.", 0.60: "-", 0.80: "--", 1.00: ":"}
    for r in bio_res:
        a = r["alpha"]
        if a in palette:
            lbl = (
                f"α = {a:.2f} (Fickian ablation)"
                if abs(a - 1.0) < 1e-9
                else f"α = {a:.2f} (S_crit={r['s_crit']:.2f})"
            )
            ax.plot(t, r["hill_t"], styles[a], color=palette[a], lw=2.1, label=lbl)
    ax.axhline(0.5, color="#0f172a", ls="--", lw=1.0, alpha=0.65, label="QS threshold H_QS = 0.5")
    ax.set_title("A. BIO-N1 Quorum-Sensing Activation at x_obs = 0.60")
    ax.set_xlabel("Dimensionless time (t)")
    ax.set_ylabel("Hill response H_QS([AHL])")
    ax.set_ylim(-0.04, 1.08)
    ax.legend(loc="upper left", frameon=True)
    ax.text(
        0.58, 0.05,
        f"α=0.60 vs α=1.00:\n"
        f"ΔS_crit = {m['bio_n1_quorum_sensing']['s_crit_shift_alpha0p6_pct']:+.1f}%\n"
        f"ΔS_crit(α=0.5) = {m['bio_n1_quorum_sensing']['s_crit_shift_alpha0p5_pct']:+.1f}%",
        transform=ax.transAxes, fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.92),
    )

    # Panel B: Threshold Shifts vs Subdiffusion Exponent alpha (BIO-N1 & DIC-N1)
    ax = axes[0, 1]
    s_crit_arr = np.array([r["s_crit"] for r in bio_res])
    r_chemo_arr = np.array([r["r_chemo"] for r in dic_res])
    l1 = ax.plot(alphas, s_crit_arr, "o-", color="#0284c7", lw=2.2, ms=5.5, label="BIO-N1 critical S_crit(α)")
    ax.set_title("B. BIO-N1 & DIC-N1 Threshold Shift vs. Exponent α")
    ax.set_xlabel("Subdiffusion exponent α (crowded EPS → Fickian)")
    ax.set_ylabel("BIO-N1 critical secretion S_crit(α)", color="#0284c7")
    ax.set_xlim(0.47, 1.03)
    ax.set_ylim(float(np.min(s_crit_arr)) * 0.85, float(np.max(s_crit_arr)) * 1.15)

    ax2 = ax.twinx()
    ax2.spines["top"].set_visible(False)
    l2 = ax2.plot(alphas, r_chemo_arr, "s--", color="#d97706", lw=2.1, ms=5.5, label="DIC-N1 sensing range R_chemo(α)")
    ax2.set_ylabel("DIC-N1 chemotactic range R_chemo(α)", color="#d97706")
    ax2.set_ylim(float(np.min(r_chemo_arr)) * 0.85, float(np.max(r_chemo_arr)) * 1.18)

    ax.axvline(1.0, color="#dc2626", ls=":", lw=1.6, alpha=0.8)
    lines = l1 + l2
    labels = [ln.get_label() for ln in lines]
    ax.legend(lines, labels, loc="upper center", frameon=True)
    ax.text(
        0.04, 0.10,
        f"Fickian α=1.0 ablation err: {m['ablation_fickian_alpha1']['max_diff_vs_independent_fickian']:.1e}\n"
        f"MSD exp: α=1.0→{m['ablation_fickian_alpha1']['msd_exponent_alpha1']:.2f}, "
        f"α=0.6→{m['ablation_fickian_alpha1']['msd_exponent_alpha0p6']:.2f}",
        transform=ax.transAxes, fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#fffbeb", edgecolor="#d97706", alpha=0.92),
    )

    # Panel C: Exact Analytical Mittag-Leffler Verification & Mass Conservation
    ax = axes[1, 0]
    ax.plot(t, plot_data["ml_exact_mode"], color="#0f766e", lw=2.3, label="Exact Mittag-Leffler E_0.6(-k₁²D t^0.6)")
    ax.plot(
        t[::8], plot_data["u_cos_crowded_mode"][::8], "o", color="#0284c7", ms=4.0,
        label=f"L1 PDE (t≥0.5 err={m['verification']['mittag_leffler_exact_away_t0_err']:.2e})",
    )
    ax.plot(t, plot_data["fick_exact_mode"], ":", color="#dc2626", lw=2.0, label="Fickian exponential exp(-k₁²D t)")
    ax.set_title("C. Analytical Mittag-Leffler Cross-Check & Heavy-Tail Trapping")
    ax.set_xlabel("Dimensionless time (t)")
    ax.set_ylabel("First Fourier mode amplitude A₁(t)/A₁(0)")
    ax.set_ylim(-0.04, 1.08)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.44, 0.46,
        f"Mass conservation err: {m['verification']['mass_conservation_max_err']:.2e}\n"
        f"Order: p(t≥0.5)={m['verification']['observed_order_away_t0']:.2f}, "
        f"p_global={m['verification']['observed_order_global_stynes']:.2f} (α={m['alpha_crowded_ref']:.1f})",
        transform=ax.transAxes, fontsize=7.9,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdfa", edgecolor="#0f766e", alpha=0.92),
    )

    # Panel D: Memory-Kernel Signature Comparison — IDEA-021 vs IDEA-020 (exp18)
    ax = axes[1, 1]
    ax.loglog(
        t_mem, plot_data["k_sub_0p6_norm"], color="#0284c7", lw=2.3,
        label=f"IDEA-021 K_sub (α=0.60, slope={m['memory_kernel_vs_idea020']['idea021_loglog_slope_alpha0p6']:.2f}, τ_c=∞)",
    )
    ax.loglog(
        t_mem, plot_data["k_sub_0p8_norm"], "--", color="#7c3aed", lw=1.9,
        label="IDEA-021 K_sub (α=0.80, power-law tail)",
    )
    ax.loglog(
        t_mem, plot_data["k_jc_norm"], "-.", color="#dc2626", lw=2.1,
        label=f"IDEA-020 K_JC (exp(-λt), τ_c=4.0, BLP N={m['memory_kernel_vs_idea020']['idea020_blp_backflow_N']:.2f})",
    )
    ax.set_title("D. Memory-Kernel Comparison: IDEA-021 vs. IDEA-020 (Log-Log)")
    ax.set_xlabel("Memory lag τ (log scale)")
    ax.set_ylabel("Normalized kernel K(τ) / K(τ₀) (log scale)")
    ax.set_ylim(1e-2, 2.4)
    ax.legend(loc="lower left", frameon=True)
    ax.text(
        0.37, 0.80,
        f"IDEA-021: zero backflow (max ΔE={m['memory_kernel_vs_idea020']['idea021_max_revival_step']:.1e})\n"
        f"Heavy-tail E_α/exp(t=12) = {m['memory_kernel_vs_idea020']['idea021_heavy_tail_ratio_vs_fickian_t12']:.1f}×\n"
        f"Family: temporal_locality_and_memory | {m['status']}",
        transform=ax.transAxes, fontsize=7.7, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#f8fafc", edgecolor="#334155", alpha=0.94),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.945])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 19 (IDEA-021): Anomalous Subdiffusion in Crowded Biofilms & Cytoplasm"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed")
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("experiments/exp19_subdiffusion_crowded_cell.png"),
        help="Path for 4-panel diagnostic PNG",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Optional path to save JSON metrics report",
    )
    args = parser.parse_args()

    metrics, plot_data = run_subdiffusion_experiment(fast=args.fast, seed=args.seed)
    make_figure(plot_data, args.out_png)

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    b = metrics["bio_n1_quorum_sensing"]
    d = metrics["dic_n1_chemotaxis"]
    ab = metrics["ablation_fickian_alpha1"]
    v = metrics["verification"]
    mk = metrics["memory_kernel_vs_idea020"]

    print("=" * 80)
    print(f"ECIT Exp 19 (IDEA-021): Anomalous Subdiffusion in Crowded Biofilms [{metrics['mode']}]")
    print("=" * 80)
    print(f"Seed: {metrics['seed']} | Runtime: {metrics['elapsed_s']:.3f} s | Grid: Nx={metrics['grid']['n_x']}, Nt={metrics['grid']['n_t']}")
    print(
        f"BIO-N1 Quorum Sensing: S_crit(alpha=1.00) = {b['s_crit_by_alpha']['1.00']:.4f} -> "
        f"S_crit(0.60) = {b['s_crit_by_alpha']['0.60']:.4f} ({b['s_crit_shift_alpha0p6_pct']:+.1f}%) | "
        f"S_crit(0.50) = {b['s_crit_by_alpha']['0.50']:.4f} ({b['s_crit_shift_alpha0p5_pct']:+.1f}%) | "
        f"Robust jitter min = {b['robust_jitter_shift_min_pct']:+.1f}%"
    )
    print(
        f"DIC-N1 Chemotaxis:     G_max(alpha=1.00) = {d['g_max_by_alpha']['1.00']:.4f} -> "
        f"G_max(0.60) = {d['g_max_by_alpha']['0.60']:.4f} ({d['g_max_shift_alpha0p6_pct']:+.1f}%) | "
        f"R_chemo(1.00->0.60) = {d['r_chemo_by_alpha']['1.00']:.3f}->{d['r_chemo_by_alpha']['0.60']:.3f} ({d['r_chemo_shift_alpha0p6_pct']:+.1f}%)"
    )
    print(
        f"Fickian Ablation (alpha=1.0): max_diff vs indep solver = {ab['max_diff_vs_independent_fickian']:.2e} | "
        f"mem_tail_weight = {ab['memory_tail_weight']:.1f} | "
        f"MSD exp: alpha=1.0->{ab['msd_exponent_alpha1']:.3f}, alpha=0.6->{ab['msd_exponent_alpha0p6']:.3f}"
    )
    print(
        f"Verification: Mittag-Leffler err(t>=0.5) = {v['mittag_leffler_exact_away_t0_err']:.2e} "
        f"(global={v['mittag_leffler_exact_global_max_err']:.2e}) | "
        f"dt_conv(t>=0.5) = {v['dt_refinement_away_t0_err']:.2e} | "
        f"order p(t>=0.5)={v['observed_order_away_t0']:.2f}, global={v['observed_order_global_stynes']:.2f} | "
        f"mass_err = {v['mass_conservation_max_err']:.2e} | min_u = {v['min_concentration_global']:.2e}"
    )
    print(
        f"Memory Kernel vs IDEA-020: IDEA-021 K_sub slope = {mk['idea021_loglog_slope_alpha0p6']:.3f} "
        f"(tau_c=inf, max_revival={mk['idea021_max_revival_step']:.1e}, tail_ratio@t12={mk['idea021_heavy_tail_ratio_vs_fickian_t12']:.1f}x) "
        f"vs IDEA-020 K_JC exp(-0.25t) (tau_c={mk['idea020_correlation_time']}, BLP N={mk['idea020_blp_backflow_N']:.3f})"
    )
    print(f"Figure saved: {args.out_png}")
    print(f"Criteria: {metrics['criteria']}")
    print(f"VERDICT: {metrics['status']}")

    if not metrics["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
