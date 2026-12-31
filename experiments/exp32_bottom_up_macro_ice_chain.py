#!/usr/bin/env python3
"""
ECIT Experiment 32 (IDEA-034):
Bottom-Up 3-Level Ascending ICE Chain (Micro/Local -> Mesoscale -> Macroscopic).

Demonstrates quantitatively how microscopic mechanisms governed by promoted ECIT v4
secondary axioms (AX:MCG mixed conjunctive gate + AX:FSW bilateral energy window)
couple via conservative mesoscale diffusion (Level 1) and subsume (CH:SUBSUMPTION,
AX:MRU) without free fitting parameters into a 3-ODE macroscopic effective law
(Level 2) governed by foundational axioms:
  - AX:ETA: strictly positive macroscopic dissipative entropy production
            sigma_dot_macro > 0 (and coarse-graining inequality sigma_dot_micro >= sigma_dot_macro).
  - AX:PCP: macroscopic order-creation work strictly bounded by dissipative entropy export.
  - AX:APC: exact discrete internal diffusive flux closure (sum_i D*(L X)_i = 0) and
            macroscopic integral mass/flux balance closure.
  - AX:AIC: dimensionless, non-tautological triadic total correlation in bits
            (via ecit_metrics.compute_triadic_aic_bits, 200 circular-shift surrogates).

Model (M = 20 spatially coupled heterogeneous patches on a 1D periodic ring):
  Level 0 (Micro/Local, 3M = 60 coupled ODEs):
    dN_i/dt = D_N*(L N)_i + r_{N,i}*(N_eq - N_i) - kappa_dam*psi(t)*S_{N,i}*N_i
              - eta_A*A_i*N_i/(K_N + N_i)
    dL_i/dt = D_L*(L L)_i + q_0*psi(t)*S_{L,i} + alpha_relay*A_i*G(N_i, L_i) - gamma_{L,i}*L_i
    dA_i/dt = D_A*(L A)_i + W_FSW(u_{2,i})*G(N_i, L_i)*(A_max - A_i) - mu_A*A_i

  Level 1 (Mesoscale):
    Conservative periodic discrete Laplacian (L X)_i = (X_{i-1} - 2 X_i + X_{i+1}) / dx^2
    synchronizes spatially separated focal signal emission (S_L) and metabolic deficit (S_N),
    driving collective recruitment across all M patches.

  Level 2 (Macroscopic Effective Model, 3 ODEs, zero free fitting parameters):
    Coarse-graining operator Phi: R^{3M} -> R^3, X_macro = (1/M) * sum_i X_i.
    Because sum_i (L X)_i = 0 identically, internal diffusion cancels exactly, leaving
    the mean-field macroscopic ODE system with inherited spatial-mean parameters.

Mandatory Verifications & 3 Negative Ablations:
  1. Ablation 1 (Zero spatial coupling, D = 0): collapses mesoscale coherence, global
     recruitment A_macro, dissipative entropy production, and AX:AIC triadic coupling.
  2. Ablation 2 (Local gate OFF / zero energy source u_2 = 0): ascending collapse across
     all 3 levels (A_macro -> 0, sigma_dot_macro -> 0, AX:AIC -> null).
  3. Ablation 3 (Microscopic AND -> OR substitution in healthy regime, kappa_dam = 0):
     local false alarms propagate upward to macroscale, degrading homeostasis and
     dissipative efficiency (quantifies macro AND vs OR gap).
  4. Dual integrator convergence (Radau vs BDF), unit/scale invariance of AX:AIC,
     and bit-for-bit JSON determinism (seed = 42).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import lil_matrix

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402


@dataclass(frozen=True)
class MultiscaleICEParams:
    M: int = 20
    L_dom: float = 1.0
    t_end: float = 40.0
    n_t: int = 401
    # Pulse train centers & width (4 resolving physiological stress pulses)
    pulse_centers: Tuple[float, ...] = (6.0, 15.0, 24.0, 33.0)
    pulse_sigma: float = 2.0
    # Level 0: Resource / metabolic integrity N_i
    N_eq: float = 0.85
    r_N: float = 0.70
    kappa_dam: float = 1.45
    eta_A: float = 0.12
    K_N: float = 0.25
    N_crit: float = 0.42
    # Level 0: Diffusive signal L_i
    q_0: float = 0.65
    alpha_relay: float = 0.55
    gamma_L: float = 0.75
    L_crit: float = 0.30
    # Level 0: AX:MCG Hill cooperativity (matches exp31)
    hill_n: int = 10
    # Level 0: AX:FSW bilateral energy window (u_1 = 0, substitute source u_2)
    eta_acc: float = 1.0
    k_2: float = 1.50
    u_2: float = 2.00
    u_max: float = 4.00
    F_min: float = 0.45
    # Level 0: Emergent activity / biomass A_i
    A_max: float = 1.00
    mu_A: float = 0.55
    A_init: float = 0.0
    # Level 1: Mesoscale physical diffusion coefficients
    D_N_phys: float = 0.12
    D_L_phys: float = 0.12
    D_A_phys: float = 0.08
    # Microscopic zero-mean heterogeneity amplitudes
    het_r_amp: float = 0.08
    het_g_amp: float = 0.08
    het_u_amp: float = 0.06
    # Number of focal emitter patches (disjoint from deficit patches)
    n_emit: int = 2
    # Observation floor for macroscopic AX:AIC (~0.8% of peak amplitude 0.64; prevents rescaling 1e-4 off-state Hill tails)
    sigma_obs: float = 5.0e-3
    # Surrogates for compute_triadic_aic_bits
    n_surrogates: int = 200


def pulse_envelope(t: float | np.ndarray, p: MultiscaleICEParams) -> float | np.ndarray:
    """Smooth 4-pulse physiological stress envelope psi(t)."""
    inv_2s2 = 0.5 / (p.pulse_sigma * p.pulse_sigma)
    if isinstance(t, np.ndarray):
        out = np.zeros_like(t, dtype=float)
        for tc in p.pulse_centers:
            out += np.exp(-((t - tc) ** 2) * inv_2s2)
        return out
    val = 0.0
    for tc in p.pulse_centers:
        d = t - tc
        val += math.exp(-(d * d) * inv_2s2)
    return val


def fsw_window(u: np.ndarray | float, p: MultiscaleICEParams, eta_acc: float | None = None) -> np.ndarray | float:
    """AX:FSW bilateral energy window W_FSW(u) = max(0, eta_acc * k_2 * u * (1 - u/u_max) - F_min)."""
    acc = p.eta_acc if eta_acc is None else eta_acc
    raw = acc * p.k_2 * u * (1.0 - u / p.u_max) - p.F_min
    if isinstance(raw, np.ndarray):
        return np.maximum(0.0, raw)
    return max(0.0, float(raw))


def mcg_gate(
    N: np.ndarray | float,
    L: np.ndarray | float,
    p: MultiscaleICEParams,
    mode: str = "AND",
) -> np.ndarray | float:
    """AX:MCG mixed conjunctive gate (AND), disjunctive OR ablation, or OFF ablation."""
    if mode == "OFF":
        return np.zeros_like(N, dtype=float) if isinstance(N, np.ndarray) else 0.0
    N_pos = np.maximum(N, 0.0) if isinstance(N, np.ndarray) else max(float(N), 0.0)
    L_pos = np.maximum(L, 0.0) if isinstance(L, np.ndarray) else max(float(L), 0.0)
    n = p.hill_n
    nc_n = p.N_crit ** n
    lc_n = p.L_crit ** n
    g_def = nc_n / (nc_n + (N_pos ** n))
    g_sig = (L_pos ** n) / (lc_n + (L_pos ** n))
    if mode == "AND":
        return g_def * g_sig
    if mode == "OR":
        return 1.0 - (1.0 - g_def) * (1.0 - g_sig)
    raise ValueError(f"Unknown gate mode: {mode}")


def discrete_laplacian_periodic(x: np.ndarray, dx: float) -> np.ndarray:
    """Conservative 1D periodic discrete Laplacian (sum_i (L x)_i = 0 identically)."""
    return (np.roll(x, -1) - 2.0 * x + np.roll(x, 1)) / (dx * dx)


def build_jac_sparsity(M: int) -> Any:
    """Periodic block-tridiagonal Jacobian sparsity pattern for 3M coupled ODEs."""
    n_tot = 3 * M
    mat = lil_matrix((n_tot, n_tot), dtype=int)
    for sp_row in range(3):
        r0 = sp_row * M
        for i in range(M):
            for sp_col in range(3):
                c0 = sp_col * M
                mat[r0 + i, c0 + i] = 1
                mat[r0 + i, c0 + ((i - 1) % M)] = 1
                mat[r0 + i, c0 + ((i + 1) % M)] = 1
    return mat.tocsc()


def build_micro_heterogeneity(p: MultiscaleICEParams, seed: int) -> Dict[str, np.ndarray]:
    """Deterministic zero-mean microscopic parameter heterogeneity and mean-preserving spatial profiles."""
    rng = np.random.default_rng(seed)

    def _zero_mean_uniform(amp: float) -> np.ndarray:
        raw = rng.uniform(-amp, amp, size=p.M)
        return raw - float(np.mean(raw))

    eps_r = _zero_mean_uniform(p.het_r_amp)
    eps_g = _zero_mean_uniform(p.het_g_amp)
    eps_u = _zero_mean_uniform(p.het_u_amp)

    # Spatially disjoint focal signal emitter (S_L) and deficit zone (S_N), both with exact mean = 1.0
    S_L = np.zeros(p.M, dtype=float)
    S_L[: p.n_emit] = float(p.M) / float(p.n_emit)

    S_N = np.zeros(p.M, dtype=float)
    S_N[p.n_emit :] = float(p.M) / float(p.M - p.n_emit)

    return {
        "r_N_i": p.r_N * (1.0 + eps_r),
        "gamma_L_i": p.gamma_L * (1.0 + eps_g),
        "u_2_scale_i": 1.0 + eps_u,
        "S_L": S_L,
        "S_N": S_N,
    }


def simulate_micro_system(
    p: MultiscaleICEParams,
    het: Dict[str, np.ndarray],
    *,
    D_scale: float = 1.0,
    gate_mode: str = "AND",
    u_2_override: float | None = None,
    kappa_dam_override: float | None = None,
    method: str = "Radau",
    rtol: float = 1e-7,
    atol: float = 1e-9,
) -> Dict[str, Any]:
    """Integrate the 3M-variable Level-0/Level-1 microscopic reaction-diffusion system."""
    M = p.M
    dx = p.L_dom / float(M)
    t_eval = np.linspace(0.0, p.t_end, p.n_t)

    D_N = p.D_N_phys * D_scale
    D_L = p.D_L_phys * D_scale
    D_A = p.D_A_phys * D_scale
    kappa_dam = p.kappa_dam if kappa_dam_override is None else kappa_dam_override
    u_2_base = p.u_2 if u_2_override is None else u_2_override
    u_2_i = u_2_base * het["u_2_scale_i"]
    W_i = fsw_window(u_2_i, p)

    r_N_i = het["r_N_i"]
    gamma_L_i = het["gamma_L_i"]
    S_L = het["S_L"]
    S_N = het["S_N"]

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        N = y[0:M]
        L = y[M : 2 * M]
        A = y[2 * M : 3 * M]
        psi = pulse_envelope(t, p)
        G = mcg_gate(N, L, p, mode=gate_mode)

        lap_N = discrete_laplacian_periodic(N, dx) if D_N > 0.0 else 0.0
        lap_L = discrete_laplacian_periodic(L, dx) if D_L > 0.0 else 0.0
        lap_A = discrete_laplacian_periodic(A, dx) if D_A > 0.0 else 0.0

        N_pos = np.maximum(N, 0.0)
        dN = D_N * lap_N + r_N_i * (p.N_eq - N) - kappa_dam * psi * S_N * N_pos - p.eta_A * A * N_pos / (p.K_N + N_pos)
        dL = D_L * lap_L + p.q_0 * psi * S_L + p.alpha_relay * A * G - gamma_L_i * L
        dA = D_A * lap_A + W_i * G * (p.A_max - A) - p.mu_A * A
        return np.concatenate([dN, dL, dA])

    y0 = np.concatenate([
        np.full(M, p.N_eq, dtype=float),
        np.zeros(M, dtype=float),
        np.full(M, p.A_init, dtype=float),
    ])

    jac_sp = build_jac_sparsity(M) if D_scale > 0.0 else None
    sol = solve_ivp(
        rhs,
        (0.0, p.t_end),
        y0,
        method=method,
        t_eval=t_eval,
        rtol=rtol,
        atol=atol,
        jac_sparsity=jac_sp,
    )
    if not sol.success:
        raise RuntimeError(f"Micro simulation failed ({method}): {sol.message}")

    N_mat = sol.y[0:M, :]          # (M, n_t)
    L_mat = sol.y[M : 2 * M, :]    # (M, n_t)
    A_mat = sol.y[2 * M : 3 * M, :]

    # Coarse-graining operator Phi: R^{3M} -> R^3
    N_macro = np.mean(N_mat, axis=0)
    L_macro = np.mean(L_mat, axis=0)
    A_macro = np.mean(A_mat, axis=0)

    # Exact AX:APC internal diffusive flux cancellation check & integral balance closure
    psi_arr = pulse_envelope(t_eval, p)
    max_diff_flux_err = 0.0
    rxn_N_mean = np.zeros(p.n_t, dtype=float)
    rxn_L_mean = np.zeros(p.n_t, dtype=float)
    rxn_A_mean = np.zeros(p.n_t, dtype=float)

    # Microscopic thermodynamic entropy production rate (local driven cycle + diffusive gradient dissipation)
    eps_sig = 1e-12
    sigma_micro_rxn = np.zeros(p.n_t, dtype=float)
    sigma_micro_diff = np.zeros(p.n_t, dtype=float)
    affinity_i = np.log(1.0 + W_i / p.mu_A)  # dimensionless FSW chemical affinity per patch

    for k in range(p.n_t):
        Nk = N_mat[:, k]
        Lk = L_mat[:, k]
        Ak = A_mat[:, k]
        psik = float(psi_arr[k])
        Gk = mcg_gate(Nk, Lk, p, mode=gate_mode)
        Nk_pos = np.maximum(Nk, 0.0)

        if D_scale > 0.0:
            err_N = abs(float(np.mean(D_N * discrete_laplacian_periodic(Nk, dx))))
            err_L = abs(float(np.mean(D_L * discrete_laplacian_periodic(Lk, dx))))
            err_A = abs(float(np.mean(D_A * discrete_laplacian_periodic(Ak, dx))))
            max_diff_flux_err = max(max_diff_flux_err, err_N, err_L, err_A)

            # Fickian spatial diffusive entropy production >= 0
            dL_grad = np.roll(Lk, -1) - Lk
            L_edge = 0.5 * (np.maximum(np.roll(Lk, -1), 0.0) + np.maximum(Lk, 0.0)) + 1e-6
            dA_grad = np.roll(Ak, -1) - Ak
            A_edge = 0.5 * (np.maximum(np.roll(Ak, -1), 0.0) + np.maximum(Ak, 0.0)) + 1e-6
            sigma_micro_diff[k] = float(
                np.mean(D_L * (dL_grad ** 2) / (dx * dx * L_edge) + D_A * (dA_grad ** 2) / (dx * dx * A_edge))
            )

        rxn_N_mean[k] = float(np.mean(r_N_i * (p.N_eq - Nk) - kappa_dam * psik * S_N * Nk_pos - p.eta_A * Ak * Nk_pos / (p.K_N + Nk_pos)))
        rxn_L_mean[k] = float(np.mean(p.q_0 * psik * S_L + p.alpha_relay * Ak * Gk - gamma_L_i * Lk))

        Jp_i = W_i * Gk * np.maximum(p.A_max - Ak, 0.0)
        Jm_i = p.mu_A * np.maximum(Ak, 0.0)
        rxn_A_mean[k] = float(np.mean(Jp_i - Jm_i))

        sig_hk = Jp_i * affinity_i
        sig_rel = (Jp_i - Jm_i) * np.log((Jp_i + eps_sig) / (Jm_i + eps_sig))
        sigma_micro_rxn[k] = float(np.mean(sig_hk + np.maximum(0.0, sig_rel)))

    sigma_micro_total = sigma_micro_rxn + sigma_micro_diff

    # Integral balance closure residuals (AX:APC)
    bal_N = abs((N_macro[-1] - N_macro[0]) - float(np.trapezoid(rxn_N_mean, t_eval)))
    bal_L = abs((L_macro[-1] - L_macro[0]) - float(np.trapezoid(rxn_L_mean, t_eval)))
    bal_A = abs((A_macro[-1] - A_macro[0]) - float(np.trapezoid(rxn_A_mean, t_eval)))
    max_balance_err = max(bal_N, bal_L, bal_A)

    # Mesoscale spatial coherence & recruitment metrics
    denom_a2 = float(np.trapezoid(np.mean(A_mat ** 2, axis=0), t_eval))
    num_a_mean2 = float(np.trapezoid(A_macro ** 2, t_eval))
    coherence_index = num_a_mean2 / denom_a2 if denom_a2 > 1e-12 else 0.0
    patch_peaks = np.max(A_mat, axis=1)
    recruited_fraction = float(np.mean(patch_peaks > 0.15))
    spatial_std_A_mean = float(np.mean(np.std(A_mat, axis=0)))

    # Also compute macroscopic effective entropy production directly on the coarse-grained trajectory
    W_macro_eff = float(fsw_window(u_2_base, p))
    G_macro_arr = mcg_gate(N_macro, L_macro, p, mode=gate_mode)
    Jp_macro = W_macro_eff * G_macro_arr * np.maximum(p.A_max - A_macro, 0.0)
    Jm_macro = p.mu_A * np.maximum(A_macro, 0.0)
    aff_macro = math.log(1.0 + W_macro_eff / p.mu_A) if W_macro_eff > 0.0 else 0.0
    sigma_macro_from_micro = Jp_macro * aff_macro + np.maximum(
        0.0, (Jp_macro - Jm_macro) * np.log((Jp_macro + eps_sig) / (Jm_macro + eps_sig))
    )

    return {
        "t": t_eval,
        "N_mat": N_mat,
        "L_mat": L_mat,
        "A_mat": A_mat,
        "N_macro": N_macro,
        "L_macro": L_macro,
        "A_macro": A_macro,
        "sigma_micro_rxn": sigma_micro_rxn,
        "sigma_micro_diff": sigma_micro_diff,
        "sigma_micro_total": sigma_micro_total,
        "sigma_macro_from_micro": sigma_macro_from_micro,
        "apc_max_diff_flux_err": float(max_diff_flux_err),
        "apc_max_integral_balance_err": float(max_balance_err),
        "coherence_index": float(coherence_index),
        "recruited_fraction": float(recruited_fraction),
        "spatial_std_A_mean": float(spatial_std_A_mean),
        "A_macro_peak": float(np.max(A_macro)),
        "A_macro_mean": float(np.mean(A_macro)),
        "N_macro_min": float(np.min(N_macro)),
        "N_macro_mean": float(np.mean(N_macro)),
        "sigma_micro_rxn_mean": float(np.mean(sigma_micro_rxn)),
        "sigma_micro_rxn_integral": float(np.trapezoid(sigma_micro_rxn, t_eval)),
        "sigma_micro_mean": float(np.mean(sigma_micro_total)),
        "sigma_micro_integral": float(np.trapezoid(sigma_micro_total, t_eval)),
        "sigma_macro_from_micro_integral": float(np.trapezoid(sigma_macro_from_micro, t_eval)),
    }


def simulate_macro_effective_ode(
    p: MultiscaleICEParams,
    *,
    gate_mode: str = "AND",
    u_2_override: float | None = None,
    kappa_dam_override: float | None = None,
    method: str = "Radau",
    rtol: float = 1e-8,
    atol: float = 1e-10,
) -> Dict[str, Any]:
    """Integrate the 3-ODE macroscopic effective model (Level 2, zero free fitting parameters)."""
    t_eval = np.linspace(0.0, p.t_end, p.n_t)
    kappa_dam = p.kappa_dam if kappa_dam_override is None else kappa_dam_override
    u_2_val = p.u_2 if u_2_override is None else u_2_override
    W_macro = float(fsw_window(u_2_val, p))

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        N_m, L_m, A_m = float(y[0]), float(y[1]), float(y[2])
        psi = float(pulse_envelope(t, p))
        G_m = float(mcg_gate(N_m, L_m, p, mode=gate_mode))
        N_pos = max(N_m, 0.0)
        dN = p.r_N * (p.N_eq - N_m) - kappa_dam * psi * N_pos - p.eta_A * A_m * N_pos / (p.K_N + N_pos)
        dL = p.q_0 * psi + p.alpha_relay * A_m * G_m - p.gamma_L * L_m
        dA = W_macro * G_m * (p.A_max - A_m) - p.mu_A * A_m
        return np.array([dN, dL, dA], dtype=float)

    y0 = np.array([p.N_eq, 0.0, p.A_init], dtype=float)
    sol = solve_ivp(rhs, (0.0, p.t_end), y0, method=method, t_eval=t_eval, rtol=rtol, atol=atol)
    if not sol.success:
        raise RuntimeError(f"Macro effective ODE failed ({method}): {sol.message}")

    N_ode = sol.y[0, :]
    L_ode = sol.y[1, :]
    A_ode = sol.y[2, :]

    # Macroscopic AX:ETA entropy production & AX:PCP order-creation bound
    eps_sig = 1e-12
    G_arr = mcg_gate(N_ode, L_ode, p, mode=gate_mode)
    Jp = W_macro * G_arr * np.maximum(p.A_max - A_ode, 0.0)
    Jm = p.mu_A * np.maximum(A_ode, 0.0)
    affinity_macro = math.log(1.0 + W_macro / p.mu_A) if W_macro > 0.0 else 0.0
    sigma_hk = Jp * affinity_macro
    sigma_rel = np.maximum(0.0, (Jp - Jm) * np.log((Jp + eps_sig) / (Jm + eps_sig)))
    sigma_macro = sigma_hk + sigma_rel

    # AX:PCP: positive order-creation work (integral of max(0, dA/dt)) vs total entropy export
    dA_dt = Jp - Jm
    order_creation_work = float(np.trapezoid(np.maximum(0.0, dA_dt), t_eval))
    total_entropy_export = float(np.trapezoid(sigma_macro, t_eval))
    pcp_ratio = order_creation_work / total_entropy_export if total_entropy_export > 1e-12 else 0.0

    return {
        "t": t_eval,
        "N_ode": N_ode,
        "L_ode": L_ode,
        "A_ode": A_ode,
        "sigma_macro": sigma_macro,
        "sigma_macro_mean": float(np.mean(sigma_macro)),
        "sigma_macro_peak": float(np.max(sigma_macro)),
        "sigma_macro_integral": total_entropy_export,
        "order_creation_work": order_creation_work,
        "pcp_work_to_entropy_ratio": float(pcp_ratio),
        "pcp_bound_satisfied": bool(total_entropy_export > order_creation_work) if order_creation_work > 1e-6 else True,
        "A_ode_peak": float(np.max(A_ode)),
        "A_ode_mean": float(np.mean(A_ode)),
    }


def compute_subsumption_error(micro: Dict[str, Any], macro: Dict[str, Any]) -> Dict[str, float]:
    """Quantify CH:SUBSUMPTION discrepancy between aggregated 3M micro trajectories and 3-ODE macro model."""
    def _nrmse(y_micro: np.ndarray, y_ode: np.ndarray) -> float:
        rmse = float(np.sqrt(np.mean((y_micro - y_ode) ** 2)))
        scale = max(float(np.max(np.abs(y_ode))), 1e-6)
        return rmse / scale

    def _mae(y_micro: np.ndarray, y_ode: np.ndarray) -> float:
        return float(np.mean(np.abs(y_micro - y_ode)))

    nrmse_N = _nrmse(micro["N_macro"], macro["N_ode"])
    nrmse_L = _nrmse(micro["L_macro"], macro["L_ode"])
    nrmse_A = _nrmse(micro["A_macro"], macro["A_ode"])
    combined_nrmse = float((nrmse_N + nrmse_L + nrmse_A) / 3.0)
    return {
        "nrmse_N": nrmse_N,
        "nrmse_L": nrmse_L,
        "nrmse_A": nrmse_A,
        "combined_nrmse": combined_nrmse,
        "mae_N": _mae(micro["N_macro"], macro["N_ode"]),
        "mae_L": _mae(micro["L_macro"], macro["L_ode"]),
        "mae_A": _mae(micro["A_macro"], macro["A_ode"]),
        "max_abs_diff_A": float(np.max(np.abs(micro["A_macro"] - macro["A_ode"]))),
    }


def evaluate_meso_bridge_aic(
    micro: Dict[str, Any],
    p: MultiscaleICEParams,
    seed: int,
) -> Dict[str, Any]:
    """Evaluate exact noise-free AX:AIC across the Level 0->1->2 mesoscale bridge (L_emit, L_bulk, A_bulk)."""
    I_ch = np.mean(micro["L_mat"][: p.n_emit, :], axis=0)
    C_ch = np.mean(micro["L_mat"][p.n_emit :, :], axis=0)
    E_ch = np.mean(micro["A_mat"][p.n_emit :, :], axis=0)
    res = compute_triadic_aic_bits(I_ch, C_ch, E_ch, n_surrogates=p.n_surrogates, seed=seed)
    res_scaled = compute_triadic_aic_bits(
        I_ch * 1e6, C_ch * 1e-3, E_ch * 1e2, n_surrogates=p.n_surrogates, seed=seed
    )
    res["unit_invariance_diff"] = float(abs(res["aic_bits"] - res_scaled["aic_bits"]))
    return res


def evaluate_macro_aic(
    micro: Dict[str, Any],
    p: MultiscaleICEParams,
    seed: int,
) -> Dict[str, Any]:
    """Evaluate AX:AIC on macroscopic channels (I=deficit, C=signal, E=activity) with realistic obs floor."""
    rng = np.random.default_rng(seed + 1000)
    n = micro["N_macro"].shape[0]
    I_ch = (p.N_eq - micro["N_macro"]) + rng.normal(0.0, p.sigma_obs, size=n)
    C_ch = micro["L_macro"] + rng.normal(0.0, p.sigma_obs, size=n)
    E_ch = micro["A_macro"] + rng.normal(0.0, p.sigma_obs, size=n)
    res = compute_triadic_aic_bits(I_ch, C_ch, E_ch, n_surrogates=p.n_surrogates, seed=seed)

    # Unit/scale invariance verification (I * 1e6, C * 1e-3, E * 1e2)
    res_scaled = compute_triadic_aic_bits(
        I_ch * 1e6, C_ch * 1e-3, E_ch * 1e2, n_surrogates=p.n_surrogates, seed=seed
    )
    res["unit_invariance_diff"] = float(abs(res["aic_bits"] - res_scaled["aic_bits"]))
    return res


def make_diagnostic_figure(
    p: MultiscaleICEParams,
    active_micro: Dict[str, Any],
    active_macro: Dict[str, Any],
    abl1_D0: Dict[str, Any],
    abl2_off: Dict[str, Any],
    abl3_healthy_and: Dict[str, Any],
    abl3_healthy_or: Dict[str, Any],
    d_sweep: List[Dict[str, float]],
    aic_summary: Dict[str, Dict[str, Any]],
    out_png: Path,
) -> None:
    """Create a clean 4-panel diagnostic figure without overlapping text."""
    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.2,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.8), dpi=160)
    t = active_micro["t"]

    # Panel A: 3-Level Spatiotemporal Dynamics (Micro patches -> Macro aggregate)
    ax = axes[0, 0]
    A_mat = active_micro["A_mat"]
    for i in range(p.M):
        lbl = "Level 0: M=20 patches A_i(t)" if i == 0 else None
        ax.plot(t, A_mat[i, :], color="#9ecae1", alpha=0.55, lw=0.85, label=lbl)
    ax.plot(t, active_micro["A_macro"], color="#08519c", lw=2.3, label="Level 1->2: Phi(A_i) = A_macro(t)")
    ax.plot(t, active_macro["A_ode"], color="#e6550d", lw=1.9, ls="--", label="Level 2: 3-ODE Macro Model")
    ax.plot(t, active_micro["N_macro"], color="#31a354", lw=1.5, ls=":", label="Macro integrity N_macro(t)")
    ax.axhline(p.N_crit, color="#31a354", lw=0.9, ls="-.", alpha=0.6, label=f"N_crit = {p.N_crit:.2f}")
    ax.set_title("A. 3-Level Ascending ICE Dynamics (Micro -> Meso -> Macro)")
    ax.set_xlabel("Time t")
    ax.set_ylabel("State amplitude")
    ax.set_ylim(-0.04, 1.02)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", framealpha=0.92, ncol=1)

    # Panel B: CH:SUBSUMPTION Convergence vs Mesoscale Diffusion D
    ax = axes[0, 1]
    d_vals = [row["D_scale"] for row in d_sweep]
    nrmse_vals = [row["combined_nrmse"] * 100.0 for row in d_sweep]
    coh_vals = [row["coherence_index"] * 100.0 for row in d_sweep]
    ax2 = ax.twinx()
    l1 = ax.plot(d_vals, nrmse_vals, "o-", color="#d95f02", lw=2.1, ms=5.5, label="Subsumption NRMSE (%)")
    l2 = ax2.plot(d_vals, coh_vals, "s--", color="#1b9e77", lw=2.1, ms=5.5, label="Spatial coherence (%)")
    ax.set_title("B. CH:SUBSUMPTION Error & Mesoscale Coherence vs Diffusion")
    ax.set_xlabel("Normalized mesoscale diffusion D / D_active")
    ax.set_ylabel("Micro-to-Macro NRMSE (%)", color="#d95f02")
    ax2.set_ylabel("Mesoscale Coherence (%)", color="#1b9e77")
    ax.set_ylim(0.0, max(nrmse_vals) * 1.15)
    ax2.set_ylim(0.0, 108.0)
    ax.grid(True, alpha=0.25)
    lines = l1 + l2
    labels = [l.get_label() for l in lines]
    ax.legend(lines, labels, loc="center right", framealpha=0.92)

    # Panel C: Foundational Axioms AX:ETA (Entropy Production) & AX:AIC (Triadic Bits)
    ax = axes[1, 0]
    ax.plot(t, active_micro["sigma_micro_total"], color="#756bb1", lw=1.8, label="Micro total (rxn+diff)")
    ax.plot(t, active_macro["sigma_macro"], color="#3f007d", lw=2.1, ls="--", label="Macro 3-ODE sigma_dot")
    ax.plot(t, abl1_D0["sigma_micro_rxn"], color="#de2d26", lw=1.6, ls=":", label="Abl 1 (D=0) active")
    ax.plot(t, abl2_off["sigma_micro_rxn"], color="#636363", lw=1.6, ls="-.", label="Abl 2 (OFF) active")
    ax.set_title("C. AX:ETA Dissipative Entropy Production & Coarse-Graining Bound")
    ax.set_xlabel("Time t")
    ax.set_ylabel("Entropy production rate sigma_dot")
    ax.set_ylim(-0.04, 2.05)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", framealpha=0.92, fontsize=8.0)
    # Compact AX:AIC inset box in upper-left white headroom above the t=5 peak
    aic_act = aic_summary["active"]
    aic_d0 = aic_summary["ablation_1_D0"]
    aic_off = aic_summary["ablation_2_off"]
    info_txt = (
        f"AX:AIC (200 surrogates)\n"
        f"Active: triadic={aic_act['triadic_coupled']} (+{aic_act['excess_bits']:.2f}b, r_min={aic_act['min_pair_corr']:.2f})\n"
        f"Abl 1 (D=0): triadic={aic_d0['triadic_coupled']} (meso=0.00)\n"
        f"Abl 2 (OFF): triadic={aic_off['triadic_coupled']} (meso=0.00)"
    )
    ax.text(
        0.02, 0.97, info_txt,
        transform=ax.transAxes,
        va="top", ha="left", fontsize=7.5,
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#f7f7f7", edgecolor="#bdbdbd", alpha=0.94),
    )

    # Panel D: Mandatory 3 Negative Ablations (Macro Peak Activity & Healthy AND vs OR Gap)
    ax = axes[1, 1]
    regimes = [
        "Active\n(D>0, AND)",
        "Abl 1\n(D=0)",
        "Abl 2\n(Gate/FSW OFF)",
        "Healthy\n(AND guard)",
        "Abl 3\n(Healthy OR)",
    ]
    peaks = [
        active_micro["A_macro_peak"],
        abl1_D0["A_macro_peak"],
        abl2_off["A_macro_peak"],
        abl3_healthy_and["A_macro_peak"],
        abl3_healthy_or["A_macro_peak"],
    ]
    colors = ["#2171b5", "#cb181d", "#737373", "#238b45", "#fd8d3c"]
    x_pos = np.arange(len(regimes))
    bars = ax.bar(x_pos, peaks, color=colors, width=0.58, edgecolor="#252525", lw=0.8)
    for bar, val in zip(bars, peaks):
        ax.text(
            bar.get_x() + bar.get_width() * 0.5,
            val + 0.02,
            f"{val:.3f}",
            ha="center", va="bottom", fontsize=8.5, fontweight="bold",
        )
    ax.set_xticks(x_pos)
    ax.set_xticklabels(regimes)
    ax.set_ylabel("Macroscopic peak activity max(A_macro)")
    ax.set_ylim(0.0, max(peaks) * 1.22)
    ax.set_title("D. 3 Mandatory Negative Ablations & Macro AND vs OR Gap")
    ax.grid(True, axis="y", alpha=0.25)

    fig.suptitle(
        "ECIT exp32 (IDEA-034): 3-Level Bottom-Up Ascending ICE Chain (AX:MCG + AX:FSW -> AX:ETA / AX:APC / AX:AIC)",
        fontsize=11.5,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.96))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, json_out: Path | None, png_out: Path | None) -> int:
    t0 = time.perf_counter()
    p = MultiscaleICEParams()
    het = build_micro_heterogeneity(p, seed=seed)

    # 1. Active regime: Level 0+1 (3M micro ODEs) & Level 2 (3-ODE macro effective model)
    rtol_m = 1e-6 if fast else 1e-7
    atol_m = 1e-8 if fast else 1e-9
    active_micro_bdf = simulate_micro_system(p, het, D_scale=1.0, gate_mode="AND", method="BDF", rtol=rtol_m, atol=atol_m)
    active_micro_radau = simulate_micro_system(p, het, D_scale=1.0, gate_mode="AND", method="Radau", rtol=rtol_m, atol=atol_m)
    active_macro_radau = simulate_macro_effective_ode(p, gate_mode="AND", method="Radau")
    active_macro_bdf = simulate_macro_effective_ode(p, gate_mode="AND", method="BDF")

    micro_radau_vs_bdf = float(max(
        np.max(np.abs(active_micro_radau["N_macro"] - active_micro_bdf["N_macro"])),
        np.max(np.abs(active_micro_radau["L_macro"] - active_micro_bdf["L_macro"])),
        np.max(np.abs(active_micro_radau["A_macro"] - active_micro_bdf["A_macro"])),
    ))
    macro_radau_vs_bdf = float(max(
        np.max(np.abs(active_macro_radau["N_ode"] - active_macro_bdf["N_ode"])),
        np.max(np.abs(active_macro_radau["L_ode"] - active_macro_bdf["L_ode"])),
        np.max(np.abs(active_macro_radau["A_ode"] - active_macro_bdf["A_ode"])),
    ))

    subsumption_active = compute_subsumption_error(active_micro_radau, active_macro_radau)

    # 2. Three mandatory negative ablations (use BDF for fast stiff integration, verified against Radau above)
    # Ablation 1: D = 0 (no spatial coupling)
    abl1_D0 = simulate_micro_system(p, het, D_scale=0.0, gate_mode="AND", method="BDF", rtol=rtol_m, atol=atol_m)
    subsumption_D0 = compute_subsumption_error(abl1_D0, active_macro_radau)

    # Ablation 2a: Local gate OFF; Ablation 2b: Zero energy source u_2 = 0 (AX:FSW collapsed)
    abl2_gate_off = simulate_micro_system(p, het, D_scale=1.0, gate_mode="OFF", method="BDF", rtol=rtol_m, atol=atol_m)
    abl2_fsw_zero = simulate_micro_system(p, het, D_scale=1.0, gate_mode="AND", u_2_override=0.0, method="BDF", rtol=rtol_m, atol=atol_m)

    # Ablation 3: Healthy regime (kappa_dam = 0) AND vs OR upward false-alarm propagation
    abl3_healthy_and = simulate_micro_system(p, het, D_scale=1.0, gate_mode="AND", kappa_dam_override=0.0, method="BDF", rtol=rtol_m, atol=atol_m)
    abl3_healthy_or = simulate_micro_system(p, het, D_scale=1.0, gate_mode="OR", kappa_dam_override=0.0, method="BDF", rtol=rtol_m, atol=atol_m)

    # 3. AX:AIC non-tautological triadic coupling (200 circular-shift surrogates)
    #    Evaluated both on global macroscopic variables (with 0.8% sensor floor) and
    #    noise-free across the Level 0->1->2 mesoscale recruitment bridge (L_emit, L_bulk, A_bulk).
    aic_active = evaluate_macro_aic(active_micro_radau, p, seed=seed)
    aic_abl1_D0 = evaluate_macro_aic(abl1_D0, p, seed=seed)
    aic_abl2_gate_off = evaluate_macro_aic(abl2_gate_off, p, seed=seed)
    aic_abl2_fsw_zero = evaluate_macro_aic(abl2_fsw_zero, p, seed=seed)

    aic_meso_active = evaluate_meso_bridge_aic(active_micro_radau, p, seed=seed)
    aic_meso_D0 = evaluate_meso_bridge_aic(abl1_D0, p, seed=seed)
    aic_meso_off = evaluate_meso_bridge_aic(abl2_fsw_zero, p, seed=seed)

    # 4. Mesoscale diffusion sweep (fast uses endpoints; full uses 7 points for smooth Panel B)
    d_grid = [0.0, 1.0] if fast else [0.0, 0.05, 0.15, 0.30, 0.60, 1.0, 1.5]
    d_sweep: List[Dict[str, float]] = []
    for ds in d_grid:
        if ds == 0.0:
            sim_d = abl1_D0
            sub_d = subsumption_D0
        elif ds == 1.0:
            sim_d = active_micro_radau
            sub_d = subsumption_active
        else:
            sim_d = simulate_micro_system(p, het, D_scale=ds, gate_mode="AND", method="BDF", rtol=rtol_m, atol=atol_m)
            sub_d = compute_subsumption_error(sim_d, active_macro_radau)
        d_sweep.append({
            "D_scale": float(ds),
            "combined_nrmse": float(sub_d["combined_nrmse"]),
            "nrmse_A": float(sub_d["nrmse_A"]),
            "coherence_index": float(sim_d["coherence_index"]),
            "recruited_fraction": float(sim_d["recruited_fraction"]),
            "A_macro_peak": float(sim_d["A_macro_peak"]),
        })

    # 5. Quantitative collapse & gap metrics
    act_peak = active_micro_radau["A_macro_peak"]
    abl1_collapse_pct = 100.0 * (1.0 - abl1_D0["A_macro_peak"] / act_peak)
    abl2_gate_collapse_pct = 100.0 * (1.0 - abl2_gate_off["A_macro_peak"] / act_peak)
    abl2_fsw_collapse_pct = 100.0 * (1.0 - abl2_fsw_zero["A_macro_peak"] / act_peak)

    # Healthy AND vs OR gap (active dissipative entropy production)
    or_vs_and_peak_gap = abl3_healthy_or["A_macro_peak"] - abl3_healthy_and["A_macro_peak"]
    or_vs_and_sigma_ratio = (
        abl3_healthy_or["sigma_micro_rxn_integral"] / max(abl3_healthy_and["sigma_micro_rxn_integral"], 1e-12)
    )
    healthy_integrity_loss_and = p.N_eq - abl3_healthy_and["N_macro_min"]
    healthy_integrity_loss_or = p.N_eq - abl3_healthy_or["N_macro_min"]

    # Coarse-graining thermodynamic inequality: sigma_micro_integral >= sigma_macro_integral > 0
    dpi_satisfied = bool(
        active_micro_radau["sigma_micro_integral"] >= active_macro_radau["sigma_macro_integral"] > 0.0
    )

    # 6. Strict acceptance criteria checks
    checks = {
        "integrator_convergence": bool(micro_radau_vs_bdf < 1e-4 and macro_radau_vs_bdf < 1e-5),
        "subsumption_nrmse_below_0_08": bool(subsumption_active["combined_nrmse"] < 0.08),
        "mesoscale_recruitment_full": bool(
            active_micro_radau["recruited_fraction"] >= 0.95 and active_micro_radau["coherence_index"] >= 0.95
        ),
        "ax_eta_positive_and_dpi": bool(active_macro_radau["sigma_macro_mean"] > 0.05 and dpi_satisfied),
        "ax_pcp_bound_satisfied": bool(active_macro_radau["pcp_bound_satisfied"]),
        "ax_apc_exact_flux_closure": bool(
            active_micro_radau["apc_max_diff_flux_err"] < 1e-12
            and active_micro_radau["apc_max_integral_balance_err"] < 1e-3
        ),
        "ax_aic_active_triadic_and_invariant": bool(
            aic_active["triadic_coupled"]
            and aic_active["p_value"] < 0.05
            and aic_active["excess_bits"] > 0.5
            and aic_active["unit_invariance_diff"] < 1e-12
            and aic_meso_active["triadic_coupled"]
            and aic_meso_active["p_value"] < 0.05
        ),
        "ablation_1_D0_collapse": bool(
            abl1_collapse_pct >= 90.0
            and abl1_D0["recruited_fraction"] == 0.0
            and (not aic_abl1_D0["triadic_coupled"])
            and (not aic_meso_D0["triadic_coupled"])
            and aic_meso_D0["aic_bits"] == 0.0
            and subsumption_D0["combined_nrmse"] > 5.0 * subsumption_active["combined_nrmse"]
        ),
        "ablation_2_local_off_collapse": bool(
            abl2_gate_collapse_pct >= 95.0
            and abl2_fsw_collapse_pct >= 95.0
            and abl2_gate_off["sigma_micro_rxn_integral"] < 1e-5
            and abl2_fsw_zero["sigma_micro_rxn_integral"] < 1e-5
            and (not aic_abl2_gate_off["triadic_coupled"])
            and (not aic_abl2_fsw_zero["triadic_coupled"])
            and (not aic_meso_off["triadic_coupled"])
        ),
        "ablation_3_healthy_and_vs_or_gap": bool(
            abl3_healthy_and["A_macro_peak"] < 0.02
            and abl3_healthy_or["A_macro_peak"] > 0.45
            and or_vs_and_peak_gap > 0.40
            and healthy_integrity_loss_or > 5.0 * max(healthy_integrity_loss_and, 1e-4)
        ),
    }
    all_passed = all(checks.values())

    if png_out is not None and not fast:
        make_diagnostic_figure(
            p=p,
            active_micro=active_micro_radau,
            active_macro=active_macro_radau,
            abl1_D0=abl1_D0,
            abl2_off=abl2_fsw_zero,
            abl3_healthy_and=abl3_healthy_and,
            abl3_healthy_or=abl3_healthy_or,
            d_sweep=d_sweep,
            aic_summary={
                "active": aic_active,
                "ablation_1_D0": aic_abl1_D0,
                "ablation_2_off": aic_abl2_fsw_zero,
            },
            out_png=png_out,
        )

    payload: Dict[str, Any] = {
        "experiment_id": "exp32_bottom_up_macro_ice_chain",
        "idea_id": "IDEA-034",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "verdict": "PASS" if all_passed else "FAIL",
        "parameters": {
            "M": p.M,
            "L_dom": p.L_dom,
            "t_end": p.t_end,
            "n_t": p.n_t,
            "N_eq": p.N_eq,
            "N_crit": p.N_crit,
            "L_crit": p.L_crit,
            "hill_n": p.hill_n,
            "u_2": p.u_2,
            "u_max": p.u_max,
            "F_min": p.F_min,
            "D_N_phys": p.D_N_phys,
            "D_L_phys": p.D_L_phys,
            "D_A_phys": p.D_A_phys,
            "n_emit": p.n_emit,
            "n_surrogates": p.n_surrogates,
        },
        "integrator_convergence": {
            "micro_radau_vs_bdf_max_diff": micro_radau_vs_bdf,
            "macro_radau_vs_bdf_max_diff": macro_radau_vs_bdf,
        },
        "active_3level_chain": {
            "subsumption_ch": subsumption_active,
            "mesoscale_coherence_index": active_micro_radau["coherence_index"],
            "mesoscale_recruited_fraction": active_micro_radau["recruited_fraction"],
            "mesoscale_spatial_std_A_mean": active_micro_radau["spatial_std_A_mean"],
            "A_macro_peak": active_micro_radau["A_macro_peak"],
            "A_macro_mean": active_micro_radau["A_macro_mean"],
            "A_ode_peak": active_macro_radau["A_ode_peak"],
            "ax_eta": {
                "sigma_macro_mean": active_macro_radau["sigma_macro_mean"],
                "sigma_macro_peak": active_macro_radau["sigma_macro_peak"],
                "sigma_macro_integral": active_macro_radau["sigma_macro_integral"],
                "sigma_micro_mean": active_micro_radau["sigma_micro_mean"],
                "sigma_micro_integral": active_micro_radau["sigma_micro_integral"],
                "coarse_graining_dpi_satisfied": dpi_satisfied,
            },
            "ax_pcp": {
                "order_creation_work": active_macro_radau["order_creation_work"],
                "total_entropy_export": active_macro_radau["sigma_macro_integral"],
                "work_to_entropy_ratio": active_macro_radau["pcp_work_to_entropy_ratio"],
                "bound_satisfied": active_macro_radau["pcp_bound_satisfied"],
            },
            "ax_apc": {
                "max_internal_diffusive_flux_err": active_micro_radau["apc_max_diff_flux_err"],
                "max_integral_balance_err": active_micro_radau["apc_max_integral_balance_err"],
            },
            "ax_aic": aic_active,
            "ax_aic_meso_bridge": aic_meso_active,
        },
        "ablations": {
            "ablation_1_zero_diffusion_D0": {
                "A_macro_peak": abl1_D0["A_macro_peak"],
                "A_macro_mean": abl1_D0["A_macro_mean"],
                "collapse_pct": abl1_collapse_pct,
                "coherence_index": abl1_D0["coherence_index"],
                "recruited_fraction": abl1_D0["recruited_fraction"],
                "sigma_active_integral": abl1_D0["sigma_micro_rxn_integral"],
                "subsumption_combined_nrmse": subsumption_D0["combined_nrmse"],
                "ax_aic": aic_abl1_D0,
                "ax_aic_meso_bridge": aic_meso_D0,
            },
            "ablation_2_local_off": {
                "gate_off_A_macro_peak": abl2_gate_off["A_macro_peak"],
                "gate_off_collapse_pct": abl2_gate_collapse_pct,
                "gate_off_sigma_active_integral": abl2_gate_off["sigma_micro_rxn_integral"],
                "gate_off_sigma_passive_diff_integral": abl2_gate_off["sigma_micro_integral"],
                "gate_off_ax_aic": aic_abl2_gate_off,
                "fsw_zero_A_macro_peak": abl2_fsw_zero["A_macro_peak"],
                "fsw_zero_collapse_pct": abl2_fsw_collapse_pct,
                "fsw_zero_sigma_active_integral": abl2_fsw_zero["sigma_micro_rxn_integral"],
                "fsw_zero_sigma_passive_diff_integral": abl2_fsw_zero["sigma_micro_integral"],
                "fsw_zero_ax_aic": aic_abl2_fsw_zero,
            },
            "ablation_3_healthy_and_vs_or": {
                "healthy_and_A_macro_peak": abl3_healthy_and["A_macro_peak"],
                "healthy_or_A_macro_peak": abl3_healthy_or["A_macro_peak"],
                "macro_peak_gap_or_minus_and": or_vs_and_peak_gap,
                "healthy_and_sigma_active_integral": abl3_healthy_and["sigma_micro_rxn_integral"],
                "healthy_or_sigma_active_integral": abl3_healthy_or["sigma_micro_rxn_integral"],
                "wasted_dissipation_ratio_or_over_and": or_vs_and_sigma_ratio,
                "healthy_and_integrity_loss": healthy_integrity_loss_and,
                "healthy_or_integrity_loss": healthy_integrity_loss_or,
            },
        },
        "diffusion_sweep": d_sweep,
        "checks": checks,
    }

    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    elapsed_s = time.perf_counter() - t0
    print("=" * 78)
    print(f"ECIT exp32 (IDEA-034) | mode={payload['mode']} | seed={seed} | runtime={elapsed_s:.3f}s")
    print("=" * 78)
    print(
        f"[Subsumption CH:SUBSUMPTION] combined_NRMSE={subsumption_active['combined_nrmse']:.5f} "
        f"(N={subsumption_active['nrmse_N']:.5f}, L={subsumption_active['nrmse_L']:.5f}, "
        f"A={subsumption_active['nrmse_A']:.5f}) | coherence={active_micro_radau['coherence_index']:.4f} "
        f"| recruited={active_micro_radau['recruited_fraction']*100:.1f}%"
    )
    print(
        f"[Foundational Axioms] AX:ETA sigma_macro_mean={active_macro_radau['sigma_macro_mean']:.5f} "
        f"(int macro={active_macro_radau['sigma_macro_integral']:.4f} <= micro={active_micro_radau['sigma_micro_integral']:.4f}) | "
        f"AX:PCP work/entropy={active_macro_radau['pcp_work_to_entropy_ratio']:.4f} | "
        f"AX:APC diff_err={active_micro_radau['apc_max_diff_flux_err']:.2e}, bal_err={active_micro_radau['apc_max_integral_balance_err']:.2e}"
    )
    print(
        f"[AX:AIC Active] macro_aic={aic_active['aic_bits']:.4f} bits (excess={aic_active['excess_bits']:.4f}, "
        f"p={aic_active['p_value']:.4f}, triadic={aic_active['triadic_coupled']}, unit_diff={aic_active['unit_invariance_diff']:.2e}) | "
        f"meso_bridge_excess={aic_meso_active['excess_bits']:.4f} bits (triadic={aic_meso_active['triadic_coupled']})"
    )
    print(
        f"[Ablation 1: D=0] A_peak={abl1_D0['A_macro_peak']:.5f} (collapse={abl1_collapse_pct:.2f}%), "
        f"recruited={abl1_D0['recruited_fraction']*100:.1f}%, sub_NRMSE={subsumption_D0['combined_nrmse']:.4f}, "
        f"macro_AIC={aic_abl1_D0['triadic_coupled']} (excess={aic_abl1_D0['excess_bits']:.4f}), "
        f"meso_AIC={aic_meso_D0['triadic_coupled']} (aic={aic_meso_D0['aic_bits']:.4f})"
    )
    print(
        f"[Ablation 2: OFF] GateOFF peak={abl2_gate_off['A_macro_peak']:.5f} ({abl2_gate_collapse_pct:.2f}%, "
        f"sigma_act={abl2_gate_off['sigma_micro_rxn_integral']:.2e}, AIC={aic_abl2_gate_off['triadic_coupled']}) | "
        f"FSW_u2=0 peak={abl2_fsw_zero['A_macro_peak']:.5f} ({abl2_fsw_collapse_pct:.2f}%, "
        f"sigma_act={abl2_fsw_zero['sigma_micro_rxn_integral']:.2e}, AIC={aic_abl2_fsw_zero['triadic_coupled']})"
    )
    print(
        f"[Ablation 3: Healthy AND vs OR] AND peak={abl3_healthy_and['A_macro_peak']:.5f} vs "
        f"OR peak={abl3_healthy_or['A_macro_peak']:.5f} (gap=+{or_vs_and_peak_gap:.4f}), "
        f"dissipation_ratio={or_vs_and_sigma_ratio:.1f}x, "
        f"integrity_loss AND={healthy_integrity_loss_and:.5f} vs OR={healthy_integrity_loss_or:.5f}"
    )
    print(
        f"[Integrators Radau vs BDF] micro_max_diff={micro_radau_vs_bdf:.3e}, "
        f"macro_max_diff={macro_radau_vs_bdf:.3e}"
    )
    for k, v in checks.items():
        if not v:
            print(f"  [FAILED CHECK] {k}")
    print(f"VERDICT: {payload['verdict']} | JSON: {json_out} | PNG: {png_out if not fast else 'skipped(--fast)'}")
    return 0 if all_passed else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT exp32 (IDEA-034): 3-Level Bottom-Up Ascending ICE Chain.")
    parser.add_argument("--fast", action="store_true", help="Run fast CI verification (< 3 s, skips PNG).")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed (default: 42).")
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Output JSON path (defaults to outlet/exp32_bottom_up_macro_ice_chain.json in full mode).",
    )
    parser.add_argument(
        "--png-out",
        type=Path,
        default=_REPO_ROOT / "experiments" / "exp32_bottom_up_macro_ice_chain.png",
        help="Output 4-panel PNG path (used in full mode).",
    )
    args = parser.parse_args()

    json_out = args.json_out
    if json_out is None and not args.fast:
        json_out = _REPO_ROOT / "outlet" / "exp32_bottom_up_macro_ice_chain.json"

    rc = run_experiment(fast=args.fast, seed=args.seed, json_out=json_out, png_out=args.png_out)
    sys.exit(rc)


if __name__ == "__main__":
    main()
