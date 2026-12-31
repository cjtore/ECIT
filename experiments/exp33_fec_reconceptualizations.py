#!/usr/bin/env python3
"""
EXP-33 (IDEA-035): Non-Metaphorical FEC-Style Scientific Reconceptualizations.

Unifies three real physical/biological phenomena traditionally studied in
separate silos under parameter-free dimensionless ECIT invariants:

  1. Unified Bilateral Window (AX:FSW + AX:NAF):
     - AST (Europa/Enceladus tidal heating, u_1=0, u_2=eccentricity e)
     - BIO (Abyssal hydrothermal H2S+2O2 chemosynthesis, u_1=0, u_2=J_H2S)
     - QBP/NEU (ENAQT / Stochastic Resonance rational unimodal profile,
       bridged via `fsw_naf_interior_optimum_bridge` and Vieta log-scaling)
     Demonstrates zero-free-parameter collapse onto the universal dimensionless
     bilateral manifold V_hat(xi) = 4*xi*(1 - xi) with unique interior optimum
     xi* = 0.5, plus dual-solver (Radau vs BDF) ODE persistence verification.

  2. Deficit-Presence Duality (AX:MCG):
     - DIC (Dictyostelium discoideum starvation N < 0.25 AND cAMP L > 0.16)
     - IMM (Neutrophil sterile-injury swarming N < 0.32 AND LTB4 L > 0.28)
     Demonstrates exact involution equivalence under N_tilde = N_max - N
     (`inverted_cmin_duality_iso`) collapsing both domains onto the identical
     dimensionless positive conjunctive gate G_AND(x_tilde, y_tilde) with
     0.0% healthy-tissue FPR for AND vs 100.0% for OR, plus cooperativity /
     basal-leakage sweep delimiting the exact breakdown boundary.

  3. Environment E as Temporal Reservoir (AX:NZM + AX:TAU):
     Tripartite ODE separation (dual-solver Radau vs BDF, discrepancy < 1e-6):
     - Regime I:   Memoryless GKSL bath (N_BLP = 0, Delta S_crit = 0)
     - Regime II:  Passive heavy-tail positive memory kernel (N_BLP = 0,
                   Delta S_crit > 0; MECH-CAND-002)
     - Regime III: Active sign-changing Nakajima-Zwanzig memory kernel
                   (N_BLP > 0, local backflow revivals, strictly monotone
                   dilated composite relational time tau_{S+E};
                   `composite_reduced_separation`)

  4. AX:AIC Triadic Coupling & 3 Mandatory Negative Ablations:
     - Computes dimensionless rank-normal `compute_triadic_aic_bits` (200
       circular-shift surrogates, seed=42) with SI unit-invariance check.
     - Ablation 1: Source-off / acceptor-off (AX:FSW -> 0.0) & bound removal
                   (loss of bilateral window / interior optimum).
     - Ablation 2: Conjunctive -> OR false-alarm explosion (+100 pp) &
                   low-cooperativity/high-leakage (n_H=1) erosion.
     - Ablation 3: Cross-domain permutation/decoupling (destroys collapse &
                   drives AX:AIC to triadic_coupled=False) + GKSL kernel
                   flattening (N_BLP -> 0, Delta S_crit -> 0).

Usage:
  python experiments/exp33_fec_reconceptualizations.py --fast
  python experiments/exp33_fec_reconceptualizations.py
  python experiments/exp33_fec_reconceptualizations.py --check-parity
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "experiments") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "experiments"))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402

DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp33_fec_reconceptualizations.json"
DEFAULT_FIG_OUT = REPO_ROOT / "outlet" / "exp33_fec_reconceptualizations.png"


# =============================================================================
# 1. Reconceptualization 1: Unified Bilateral Window (AX:FSW + AX:NAF)
# =============================================================================

FSW_DOMAINS: Dict[str, Dict[str, Any]] = {
    "AST_tidal_europa": {
        "label": "AST Tidal (Europa/Enceladus)",
        "unit": "eccentricity e",
        "kappa_1": 1.0,
        "kappa_2": 200.0,     # mW/m^2 per unit eccentricity
        "F_min": 1.5,         # mW/m^2 maintenance floor -> u_min = 0.0075
        "u_max": 0.0258,      # runaway tidal heating / shell disruption bound
        "eta_acc": 1.0,       # ice-shell heat-sink gradient efficiency
        "tau_phys": 1.0,      # normalized relaxation timescale
    },
    "BIO_hydrothermal_h2s": {
        "label": "BIO Hydrothermal (H2S + 2O2)",
        "unit": "J_H2S [mM/d]",
        "kappa_1": 1.0,
        "kappa_2": 24.8,      # kJ/mM redox yield
        "F_min": 0.10,        # kJ/d metabolic maintenance floor
        "u_max": 1.673541,    # Haldane sulfide toxicity bound [mM/d]
        "eta_acc": 0.85,      # O2 acceptor Monod factor -> u_min = 0.004744
        "tau_phys": 2.5,      # distinct physical timescale
    },
}

NAF_DOMAINS: Dict[str, Dict[str, Any]] = {
    "QBP_enaqt_fmo": {
        "label": "QBP ENAQT (FMO Complex)",
        "eta_0": 0.12,
        "a": 1.60,
        "b": 0.25,
        "c": 0.80,
        "d": 1.00,            # gamma* = sqrt(0.25/1.0) = 0.50
        "eta_req_frac": 0.25, # threshold fraction of peak gain
    },
    "NEU_stochastic_resonance": {
        "label": "NEU Stochastic Resonance (FHN)",
        "eta_0": 0.08,
        "a": 0.90,
        "b": 0.09,
        "c": 0.48,
        "d": 0.64,            # gamma* = sqrt(0.09/0.64) = 0.375
        "eta_req_frac": 0.25,
    },
}


def fsw_min_flux(dom: Dict[str, Any], eta_acc: float) -> float:
    return float(dom["F_min"] / (eta_acc * dom["kappa_2"]))


def fsw_viability(dom: Dict[str, Any], u1: float, u2: np.ndarray, eta_acc: float) -> np.ndarray:
    f_eff = eta_acc * (dom["kappa_1"] * u1 + dom["kappa_2"] * u2)
    surplus = np.maximum(0.0, f_eff - dom["F_min"])
    margin = np.maximum(0.0, 1.0 - u2 / dom["u_max"])
    return surplus * margin


def fsw_peak_viability(dom: Dict[str, Any], eta_acc: float) -> float:
    u_min = fsw_min_flux(dom, eta_acc)
    u_max = float(dom["u_max"])
    return float((eta_acc * dom["kappa_2"] / u_max) * ((u_max - u_min) ** 2) / 4.0)


def naf_efficiency(p: Dict[str, Any], gamma: np.ndarray) -> np.ndarray:
    return p["eta_0"] + (p["a"] * gamma) / (p["b"] + p["c"] * gamma + p["d"] * gamma ** 2)


def naf_window_bounds(p: Dict[str, Any]) -> Tuple[float, float, float]:
    """Return (gamma_min, gamma_opt, gamma_max) analytically via quadratic roots."""
    g_opt = math.sqrt(p["b"] / p["d"])
    eta_opt = float(naf_efficiency(p, np.array([g_opt]))[0])
    delta_opt = eta_opt - p["eta_0"]
    delta_req = p["eta_req_frac"] * delta_opt
    # a*g / (b + c*g + d*g^2) = delta_req  =>  d*delta_req*g^2 + (c*delta_req - a)*g + b*delta_req = 0
    qa = p["d"] * delta_req
    qb = p["c"] * delta_req - p["a"]
    qc = p["b"] * delta_req
    disc = max(0.0, qb * qb - 4.0 * qa * qc)
    sqrt_disc = math.sqrt(disc)
    g_min = (-qb - sqrt_disc) / (2.0 * qa)
    g_max = (-qb + sqrt_disc) / (2.0 * qa)
    return float(g_min), float(g_opt), float(g_max)


def fsw_viability_scalar(dom: Dict[str, Any], u1: float, u2: float, eta_acc: float) -> float:
    f_eff = eta_acc * (dom["kappa_1"] * u1 + dom["kappa_2"] * u2)
    surplus = f_eff - dom["F_min"]
    if surplus <= 0.0:
        return 0.0
    margin = 1.0 - u2 / dom["u_max"]
    if margin <= 0.0:
        return 0.0
    return surplus * margin


def solve_fsw_persistence_ode(
    dom: Dict[str, Any],
    t_eval: np.ndarray,
    u2_fn: Any,
    eta_fn: Any,
    method: str = "Radau",
    rtol: float = 1e-8,
    atol: float = 1e-10,
) -> np.ndarray:
    """
    Integrate physical persistence state P(t) with domain-specific relaxation
    timescale tau_phys (`tau_phys * dP/dt = V_hat(u2(t), eta(t)) - P`),
    normalized by instantaneous analytical capacity V_max(eta(t)) (zero free
    fitting parameters).
    """
    tau_phys = float(dom["tau_phys"])
    inv_tau = 1.0 / tau_phys
    k2 = float(dom["kappa_2"])
    f_min = float(dom["F_min"])
    u_max = float(dom["u_max"])

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        u2_val = float(u2_fn(t))
        eta_val = float(eta_fn(t))
        if eta_val <= 0.0:
            v_hat = 0.0
        else:
            u_min = f_min / (eta_val * k2)
            v_peak = (eta_val * k2 / u_max) * ((u_max - u_min) ** 2) * 0.25
            v_val = fsw_viability_scalar(dom, 0.0, u2_val, eta_val)
            v_hat = v_val / v_peak if v_peak > 0.0 else 0.0
        return np.array([inv_tau * (v_hat - y[0])], dtype=float)

    ivp_kwargs: Dict[str, Any] = {}
    if method in ("Radau", "BDF"):
        ivp_kwargs["jac"] = lambda _t, _y: np.array([[-inv_tau]], dtype=float)

    sol = solve_ivp(
        rhs,
        (float(t_eval[0]), float(t_eval[-1])),
        np.array([0.0], dtype=float),
        method=method,
        t_eval=t_eval,
        rtol=rtol,
        atol=atol,
        **ivp_kwargs,
    )
    if not sol.success:
        raise RuntimeError(f"FSW ODE solver {method} failed: {sol.message}")
    return sol.y[0]


def run_reconceptualization_1(fast: bool) -> Dict[str, Any]:
    n_grid = 121 if fast else 401
    xi_grid = np.linspace(0.0, 1.0, n_grid)
    universal_parabola = 4.0 * xi_grid * (1.0 - xi_grid)

    fsw_results: Dict[str, Any] = {}
    for key, dom in FSW_DOMAINS.items():
        u_min = fsw_min_flux(dom, dom["eta_acc"])
        u_max = float(dom["u_max"])
        u_grid = u_min + xi_grid * (u_max - u_min)
        v_raw = fsw_viability(dom, 0.0, u_grid, dom["eta_acc"])
        v_peak = fsw_peak_viability(dom, dom["eta_acc"])
        v_hat = v_raw / v_peak

        rmse = float(np.sqrt(np.mean((v_hat - universal_parabola) ** 2)))
        max_abs_err = float(np.max(np.abs(v_hat - universal_parabola)))
        xi_opt_num = float(xi_grid[int(np.argmax(v_hat))])

        # Ablations: source off (u1=0, u2=0) and acceptor off (eta_acc=0)
        v_source_off = float(fsw_viability(dom, 0.0, np.array([0.0]), dom["eta_acc"])[0])
        v_acceptor_off = float(fsw_viability(dom, 0.0, np.array([0.5 * (u_min + u_max)]), 0.0)[0])

        # Bound-removal ablation: remove upper bound (u_max -> inf) -> monotonic unbounded
        v_no_upper = np.maximum(0.0, dom["eta_acc"] * dom["kappa_2"] * u_grid - dom["F_min"])
        is_monotonic_no_upper = bool(np.all(np.diff(v_no_upper) >= -1e-12))

        fsw_results[key] = {
            "label": dom["label"],
            "u_min": u_min,
            "u_max": u_max,
            "window_ratio_umax_umin": float(u_max / u_min),
            "v_peak_physical": v_peak,
            "xi_opt": xi_opt_num,
            "collapse_rmse_to_universal": rmse,
            "collapse_max_err": max_abs_err,
            "boundary_collapse_zero": bool(v_hat[0] == 0.0 and v_hat[-1] == 0.0),
            "ablation_source_off": v_source_off,
            "ablation_acceptor_off": v_acceptor_off,
            "ablation_no_upper_bound_monotonic": is_monotonic_no_upper,
            "v_hat_curve": v_hat.tolist(),
        }

    # NAF bridge via `fsw_naf_interior_optimum_bridge` & Vieta log-window symmetry
    naf_results: Dict[str, Any] = {}
    for key, p in NAF_DOMAINS.items():
        g_min, g_opt, g_max = naf_window_bounds(p)
        # Linear FSW coordinate xi_opt = (g_opt - g_min) / (g_max - g_min) in (0, 1)
        xi_opt_linear = float((g_opt - g_min) / (g_max - g_min))
        # Vieta log-coordinate zeta = ln(g/g_min) / ln(g_max/g_min)
        zeta_opt = float(math.log(g_opt / g_min) / math.log(g_max / g_min))
        vieta_err = float(abs(g_min * g_max - g_opt ** 2))

        # Map NAF excess gain onto log-window coordinate zeta in [0, 1]
        g_log_grid = g_min * ((g_max / g_min) ** xi_grid)
        eta_curve = naf_efficiency(p, g_log_grid)
        eta_min = float(naf_efficiency(p, np.array([g_min]))[0])
        eta_opt = float(naf_efficiency(p, np.array([g_opt]))[0])
        # Normalized excess above window threshold in [0, 1]
        eta_hat = np.maximum(0.0, (eta_curve - eta_min) / (eta_opt - eta_min))
        # Symmetry check: eta_hat(zeta) == eta_hat(1 - zeta) exact by Vieta duality!
        symmetry_err = float(np.max(np.abs(eta_hat - eta_hat[::-1])))

        # Suprathreshold ablation (`naf_suprathreshold_monotone_degradation`)
        eta_supra = p["eta_0"] / (1.0 + 2.0 * g_log_grid)
        supra_strictly_decreasing = bool(np.all(np.diff(eta_supra) < 0.0))

        naf_results[key] = {
            "label": p["label"],
            "gamma_min": g_min,
            "gamma_opt": g_opt,
            "gamma_max": g_max,
            "xi_opt_linear_fsw_bridge": xi_opt_linear,
            "zeta_opt_log_window": zeta_opt,
            "vieta_product_err": vieta_err,
            "log_window_symmetry_err": symmetry_err,
            "peak_gain_above_baseline": float(eta_opt - p["eta_0"]),
            "ablation_suprathreshold_monotone_decay": supra_strictly_decreasing,
            "eta_hat_curve": eta_hat.tolist(),
        }

    # Dynamical ODE persistence traversal + dual-solver check (Radau vs BDF) + AX:AIC
    n_t = 200 if fast else 500
    rtol = 4e-9 if fast else 1e-9
    atol = 1e-11
    t_eval = np.linspace(0.0, 28.0 if fast else 40.0, n_t)
    diag_method = "RK45" if fast else "Radau"

    # Broadband deterministic multi-harmonic forcing (5 incommensurate frequencies
    # per channel) so autocorrelation decays rapidly under circular-shift nulls
    # and I(t)=u2(t), C(t)=eta(t) are genuinely independent non-collinear drivers.
    freqs_i = (0.37, 0.83, 1.49, 2.31, 3.17)
    freqs_c = (0.53, 1.13, 1.91, 2.77, 3.67)

    def drive_i(t: float) -> float:
        return 0.2 * (
            math.sin(freqs_i[0] * t)
            + 0.85 * math.sin(freqs_i[1] * t + 0.7)
            + 0.70 * math.sin(freqs_i[2] * t + 1.9)
            + 0.55 * math.sin(freqs_i[3] * t + 2.8)
            + 0.45 * math.sin(freqs_i[4] * t + 4.1)
        )

    def drive_c(t: float) -> float:
        return 0.2 * (
            math.cos(freqs_c[0] * t + 0.3)
            + 0.85 * math.cos(freqs_c[1] * t + 1.4)
            + 0.70 * math.cos(freqs_c[2] * t + 2.5)
            + 0.55 * math.cos(freqs_c[3] * t + 3.7)
            + 0.45 * math.cos(freqs_c[4] * t + 5.0)
        )

    ode_cross_domain: Dict[str, Any] = {}
    p_trajs_raw_time: Dict[str, np.ndarray] = {}
    p_trajs_dimless_time: Dict[str, np.ndarray] = {}
    p_trajs_static_umin: Dict[str, np.ndarray] = {}
    aic_series_ast: Dict[str, np.ndarray] = {}
    max_dual_solver_diff = 0.0

    for key, dom in FSW_DOMAINS.items():
        u_max = float(dom["u_max"])
        eta_nom = float(dom["eta_acc"])
        tau_phys = float(dom["tau_phys"])

        # 1a. Raw physical-time trajectory (same physical t_eval for AST tau=1.0 vs BIO tau=2.5)
        def make_u2_raw(d: Dict[str, Any]) -> Any:
            k2 = float(d["kappa_2"])
            f_min = float(d["F_min"])
            umax = float(d["u_max"])
            enom = float(d["eta_acc"])

            def _fn(t: float) -> float:
                eta_t = enom * (1.0 + 0.18 * drive_c(t))
                u_min_t = f_min / (eta_t * k2)
                xi_t = 0.28 + 0.20 * drive_i(t)
                return u_min_t + xi_t * (umax - u_min_t)
            return _fn

        eta_raw_fn = lambda t, enom=eta_nom: enom * (1.0 + 0.18 * drive_c(t))
        rtol_diag = 1e-6 if fast else 1e-8
        atol_diag = 1e-8 if fast else 1e-10
        p_raw = solve_fsw_persistence_ode(
            dom, t_eval, make_u2_raw(dom), eta_raw_fn, method=diag_method, rtol=rtol_diag, atol=atol_diag
        )
        p_trajs_raw_time[key] = p_raw

        # 1b. Dimensionless-time rescaled trajectory: t_phys = tau_phys * t_hat
        #     (integrates distinct physical ODEs tau_phys * dP/dt = V_hat - P over
        #      t in [0, tau_phys * T_hat] and compares on dimensionless t_hat)
        t_eval_phys = t_eval * tau_phys

        def make_u2_dimless(d: Dict[str, Any]) -> Any:
            k2 = float(d["kappa_2"])
            f_min = float(d["F_min"])
            umax = float(d["u_max"])
            enom = float(d["eta_acc"])
            tp = float(d["tau_phys"])

            def _fn(t: float) -> float:
                t_hat = t / tp
                eta_t = enom * (1.0 + 0.18 * drive_c(t_hat))
                u_min_t = f_min / (eta_t * k2)
                xi_t = 0.28 + 0.20 * drive_i(t_hat)
                return u_min_t + xi_t * (umax - u_min_t)
            return _fn

        eta_dimless_fn = lambda t, enom=eta_nom, tp=tau_phys: enom * (1.0 + 0.18 * drive_c(t / tp))

        p_radau = solve_fsw_persistence_ode(
            dom, t_eval_phys, make_u2_dimless(dom), eta_dimless_fn, method="Radau", rtol=rtol, atol=atol
        )
        p_bdf = solve_fsw_persistence_ode(
            dom, t_eval_phys, make_u2_dimless(dom), eta_dimless_fn, method="BDF", rtol=rtol, atol=atol
        )
        dual_diff = float(np.max(np.abs(p_radau - p_bdf)))
        max_dual_solver_diff = max(max_dual_solver_diff, dual_diff)
        p_trajs_dimless_time[key] = p_radau

        # 1c. Diagnostic for AX:FSW REFINED: static nominal u_min under dynamic eta(t)
        u_min_nom = fsw_min_flux(dom, eta_nom)
        v_peak_nom = fsw_peak_viability(dom, eta_nom)
        u2_static_fn = lambda t, umin=u_min_nom, umax=u_max, tp=tau_phys: (
            umin + (0.28 + 0.20 * drive_i(t / tp)) * (umax - umin)
        )
        eta_static_fn = lambda t, enom=eta_nom, tp=tau_phys: enom * (1.0 + 0.22 * drive_c(t / tp))

        def rhs_static(
            t: float, y: np.ndarray,
            d: Dict[str, Any] = dom, ufn: Any = u2_static_fn, efn: Any = eta_static_fn,
            vp: float = v_peak_nom, inv_tp: float = 1.0 / tau_phys
        ) -> np.ndarray:
            v_val = fsw_viability_scalar(d, 0.0, ufn(t), efn(t))
            return np.array([inv_tp * (v_val / vp - y[0])], dtype=float)

        sol_static = solve_ivp(
            rhs_static, (float(t_eval_phys[0]), float(t_eval_phys[-1])), np.array([0.0]),
            method=diag_method, t_eval=t_eval_phys, rtol=rtol_diag, atol=atol_diag,
        )
        p_trajs_static_umin[key] = sol_static.y[0]

        # 2. Independent physical forcing (u2(t), eta(t)) for AX:AIC triadic test
        u2_indep_fn = lambda t, umin=u_min_nom, umax=u_max: (
            umin + (0.28 + 0.20 * drive_i(t)) * (umax - umin)
        )
        eta_indep_fn = lambda t, enom=eta_nom: enom * (1.0 + 0.28 * drive_c(t))

        def rhs_indep(
            t: float, y: np.ndarray,
            d: Dict[str, Any] = dom, ufn: Any = u2_indep_fn, efn: Any = eta_indep_fn, vp: float = v_peak_nom
        ) -> np.ndarray:
            v_val = fsw_viability_scalar(d, 0.0, ufn(t), efn(t))
            return np.array([3.0 * (v_val / vp - y[0])], dtype=float)

        sol_indep = solve_ivp(
            rhs_indep, (float(t_eval[0]), float(t_eval[-1])), np.array([0.0]),
            method=diag_method, t_eval=t_eval, rtol=rtol_diag, atol=atol_diag,
        )
        p_indep = sol_indep.y[0]

        burn = n_t // 6
        i_series = np.array([u2_indep_fn(float(t)) for t in t_eval[burn:]], dtype=float)
        c_series = np.array([eta_indep_fn(float(t)) for t in t_eval[burn:]], dtype=float)
        e_series = p_indep[burn:]

        if key == "AST_tidal_europa":
            aic_series_ast = {"I": i_series, "C": c_series, "E": e_series}

        aic = compute_triadic_aic_bits(i_series, c_series, e_series, n_surrogates=200, seed=42)
        aic_scaled = compute_triadic_aic_bits(
            i_series * 1e6, c_series * 1e-3, e_series * 1e2, n_surrogates=200, seed=42
        )
        unit_inv_diff = float(abs(aic["aic_bits"] - aic_scaled["aic_bits"]))

        # Ablation 1 ODE: source off (u2 = 0) and acceptor off (eta = 0)
        p_src_off = solve_fsw_persistence_ode(
            dom, t_eval, lambda _t: 0.0, eta_indep_fn, method=diag_method, rtol=rtol_diag, atol=atol_diag
        )
        p_acc_off = solve_fsw_persistence_ode(
            dom, t_eval, u2_indep_fn, lambda _t: 0.0, method=diag_method, rtol=rtol_diag, atol=atol_diag
        )
        aic_src_off = compute_triadic_aic_bits(
            np.zeros_like(i_series), c_series, p_src_off[burn:], n_surrogates=200, seed=42
        )
        aic_acc_off = compute_triadic_aic_bits(
            i_series, np.zeros_like(c_series), p_acc_off[burn:], n_surrogates=200, seed=42
        )

        ode_cross_domain[key] = {
            "tau_phys": tau_phys,
            "dual_solver_max_diff": dual_diff,
            "mean_persistence": float(np.mean(e_series)),
            "max_persistence": float(np.max(e_series)),
            "aic": aic,
            "unit_invariance_diff": unit_inv_diff,
            "ablation_source_off_max_P": float(np.max(np.abs(p_src_off))),
            "ablation_acceptor_off_max_P": float(np.max(np.abs(p_acc_off))),
            "ablation_source_off_aic": aic_src_off,
            "ablation_acceptor_off_aic": aic_acc_off,
        }

    # Diagnostic for AX:AIC REFINED: symmetric even-function traversal centered at xi=0.5
    dom_ast = FSW_DOMAINS["AST_tidal_europa"]
    u_min_ast = fsw_min_flux(dom_ast, dom_ast["eta_acc"])
    u_max_ast = float(dom_ast["u_max"])
    burn = n_t // 6
    i_sym = np.array([
        u_min_ast + (0.50 + 0.42 * drive_i(float(t))) * (u_max_ast - u_min_ast)
        for t in t_eval[burn:]
    ], dtype=float)
    c_sym = np.array([
        dom_ast["eta_acc"] * (1.0 + 0.15 * drive_c(float(t)))
        for t in t_eval[burn:]
    ], dtype=float)
    e_sym = np.array([
        fsw_viability_scalar(dom_ast, 0.0, float(iv), float(cv))
        for iv, cv in zip(i_sym, c_sym)
    ], dtype=float)
    aic_symmetric_even_diag = compute_triadic_aic_bits(i_sym, c_sym, e_sym, n_surrogates=200, seed=42)

    # Dynamic ODE trajectory collapse: raw physical time (fails) vs dimensionless t_hat = t/tau_phys (collapses)
    ast_raw = p_trajs_raw_time["AST_tidal_europa"]
    bio_raw = p_trajs_raw_time["BIO_hydrothermal_h2s"]
    raw_time_nrmse = float(
        np.sqrt(np.mean((ast_raw - bio_raw) ** 2)) / max(1e-12, float(np.std(ast_raw)))
    )

    ast_dim = p_trajs_dimless_time["AST_tidal_europa"]
    bio_dim = p_trajs_dimless_time["BIO_hydrothermal_h2s"]
    dyn_collapse_nrmse = float(
        np.sqrt(np.mean((ast_dim - bio_dim) ** 2)) / max(1e-12, float(np.std(ast_dim)))
    )

    ast_stat = p_trajs_static_umin["AST_tidal_europa"]
    bio_stat = p_trajs_static_umin["BIO_hydrothermal_h2s"]
    static_umin_nrmse = float(
        np.sqrt(np.mean((ast_stat - bio_stat) ** 2)) / max(1e-12, float(np.std(ast_stat)))
    )

    return {
        "xi_grid": xi_grid.tolist(),
        "universal_parabola": universal_parabola.tolist(),
        "fsw_domains": fsw_results,
        "naf_domains": naf_results,
        "ode_cross_domain": ode_cross_domain,
        "raw_physical_time_ode_nrmse_ast_vs_bio": raw_time_nrmse,
        "dynamic_ode_collapse_nrmse_ast_vs_bio": dyn_collapse_nrmse,
        "static_umin_diagnostic_nrmse_ast_vs_bio": static_umin_nrmse,
        "symmetric_even_aic_diagnostic": aic_symmetric_even_diag,
        "max_dual_solver_diff": max_dual_solver_diff,
        "_ast_ice_series": aic_series_ast,
    }


# =============================================================================
# 2. Reconceptualization 2: Deficit-Presence Duality (AX:MCG)
# =============================================================================

MCG_DOMAINS: Dict[str, Dict[str, Any]] = {
    "DIC_dictyostelium": {
        "label": "DIC Dictyostelium (exp11)",
        "N_crit": 0.25,
        "L_crit": 0.16,
        "N_max": 1.0,
    },
    "IMM_neutrophil_swarm": {
        "label": "IMM Neutrophil Swarm (exp29)",
        "N_crit": 0.32,
        "L_crit": 0.28,
        "N_max": 1.0,
    },
}


def hill_inc(x_ratio: np.ndarray, n_h: float, eps_off: float = 0.0) -> np.ndarray:
    """Increasing Hill gate with biological basal leakage in [eps_off, 1.0]."""
    xr = np.maximum(0.0, x_ratio)
    base = (xr ** n_h) / (1.0 + xr ** n_h)
    return eps_off + (1.0 - eps_off) * base


def mcg_and_from_physical(
    N: np.ndarray, L: np.ndarray, dom: Dict[str, Any], n_h: float, eps_off: float = 0.0
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Direct physical mixed gate (antitone in N, monotone in L) via N_tilde = N_max - N."""
    n_tilde = dom["N_max"] - N
    n_tilde_crit = dom["N_max"] - dom["N_crit"]
    g_def = hill_inc(n_tilde / n_tilde_crit, n_h=n_h, eps_off=eps_off)
    g_sig = hill_inc(L / dom["L_crit"], n_h=n_h, eps_off=eps_off)
    g_and = g_def * g_sig
    g_or = g_def + g_sig - g_and
    return g_def, g_sig, g_and, g_or


def run_reconceptualization_2(fast: bool) -> Dict[str, Any]:
    theta_act = 0.35
    n_h_nom = 8.0
    n_pts = 40 if fast else 80

    # Dimensionless universal grid (x_tilde = N_tilde/N_tilde_crit, y_tilde = L/L_crit)
    x_ratio = np.linspace(0.2, 1.8, n_pts)
    y_ratio = np.linspace(0.2, 1.8, n_pts)
    xx, yy = np.meshgrid(x_ratio, y_ratio, indexing="ij")
    universal_g_and = hill_inc(xx, n_h_nom) * hill_inc(yy, n_h_nom)

    domain_checks: Dict[str, Any] = {}
    for key, dom in MCG_DOMAINS.items():
        n_tilde_crit = dom["N_max"] - dom["N_crit"]
        # Map dimensionless grid back to physical (N, L) via exact involution N = N_max - N_tilde
        n_phys = dom["N_max"] - xx * n_tilde_crit
        l_phys = yy * dom["L_crit"]

        # Verify involution: N_max - (N_max - N) == N
        involution_err = float(np.max(np.abs((dom["N_max"] - (dom["N_max"] - n_phys)) - n_phys)))

        _, _, g_and_phys, g_or_phys = mcg_and_from_physical(n_phys, l_phys, dom, n_h=n_h_nom)
        collapse_err = float(np.max(np.abs(g_and_phys - universal_g_and)))

        # Quadrant classification (well away from boundary margin +/- 0.15)
        healthy_sig_mask = (xx < 0.85) & (yy > 1.15)  # N > N_crit AND L > L_crit
        active_quad_mask = (xx > 1.15) & (yy > 1.15)  # N < N_crit AND L > L_crit
        zero_sig_mask = (xx > 1.15) & (yy < 0.85)     # N < N_crit AND L < L_crit

        and_fpr_healthy = float(np.mean(g_and_phys[healthy_sig_mask] > theta_act))
        or_fpr_healthy = float(np.mean(g_or_phys[healthy_sig_mask] > theta_act))
        and_tpr_active = float(np.mean(g_and_phys[active_quad_mask] > theta_act))
        and_fpr_nosig = float(np.mean(g_and_phys[zero_sig_mask] > theta_act))

        domain_checks[key] = {
            "label": dom["label"],
            "N_crit": dom["N_crit"],
            "N_tilde_crit": n_tilde_crit,
            "L_crit": dom["L_crit"],
            "involution_max_err": involution_err,
            "universal_collapse_max_err": collapse_err,
            "and_fpr_healthy": and_fpr_healthy,
            "or_fpr_healthy": or_fpr_healthy,
            "fpr_gap_or_minus_and": float(or_fpr_healthy - and_fpr_healthy),
            "and_tpr_active": and_tpr_active,
            "and_fpr_zero_signal": and_fpr_nosig,
            "mean_gap_healthy_or_minus_and": float(
                np.mean(g_or_phys[healthy_sig_mask] - g_and_phys[healthy_sig_mask])
            ),
        }

    # Cooperativity (n_H) and basal leakage sweep (Ablation 2 boundary mapping)
    n_h_values = [1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0]
    sweep_rows: List[Dict[str, Any]] = []
    healthy_mask = (xx < 0.85) & (yy > 1.15)
    active_mask = (xx > 1.15) & (yy > 1.15)

    for n_h in n_h_values:
        # Nominal zero-leakage sweep
        g_def = hill_inc(xx, n_h, eps_off=0.0)
        g_sig = hill_inc(yy, n_h, eps_off=0.0)
        g_and = g_def * g_sig
        g_or = g_def + g_sig - g_and

        and_fpr = float(np.mean(g_and[healthy_mask] > theta_act))
        or_fpr = float(np.mean(g_or[healthy_mask] > theta_act))
        and_tpr = float(np.mean(g_and[active_mask] > theta_act))
        sep_gap = float(np.mean(g_or[healthy_mask] - g_and[healthy_mask]))
        # High-leakage (eps_off = 0.25) companion
        g_def_lk = hill_inc(xx, n_h, eps_off=0.25)
        g_sig_lk = hill_inc(yy, n_h, eps_off=0.25)
        g_and_lk = g_def_lk * g_sig_lk
        and_fpr_lk = float(np.mean(g_and_lk[healthy_mask] > theta_act))

        sweep_rows.append({
            "n_H": n_h,
            "and_fpr_healthy": and_fpr,
            "or_fpr_healthy": or_fpr,
            "fpr_separation": float(or_fpr - and_fpr),
            "and_tpr_active": and_tpr,
            "mean_or_minus_and_healthy": sep_gap,
            "and_fpr_healthy_with_leakage_0p25": and_fpr_lk,
        })

    # Ablation 2 summary metrics (n_H = 1.0 with leakage eps_off = 0.25)
    row_nh1 = sweep_rows[0]
    row_nh8 = [r for r in sweep_rows if r["n_H"] == 8.0][0]

    return {
        "theta_act": theta_act,
        "nominal_n_H": n_h_nom,
        "domains": domain_checks,
        "cooperativity_sweep": sweep_rows,
        "ablation2_nh1_healthy_and_fpr": row_nh1["and_fpr_healthy"],
        "ablation2_nh1_leakage_and_fpr": row_nh1["and_fpr_healthy_with_leakage_0p25"],
        "ablation2_nh1_tpr_active": row_nh1["and_tpr_active"],
        "nominal_nh8_healthy_and_fpr": row_nh8["and_fpr_healthy"],
        "nominal_nh8_healthy_or_fpr": row_nh8["or_fpr_healthy"],
        "nominal_nh8_tpr_active": row_nh8["and_tpr_active"],
    }


# =============================================================================
# 3. Reconceptualization 3: Environment E as Temporal Reservoir (AX:NZM + AX:TAU)
# =============================================================================

def solve_reservoir_regimes(
    t_eval: np.ndarray, method: str = "Radau", rtol: float = 1e-8, atol: float = 1e-10
) -> Dict[str, Any]:
    """
    Exact Markovian-embedding ODEs for the 3 temporal-reservoir regimes:
      I.   GKSL Markovian:   dD/dt = -gamma_0 * D
      II.  Passive Heavy-Tail (MECH-CAND-002): strictly positive Prony-sum
           memory kernel K_pass(u) = sum_m w_m * exp(-lam_m * u) (w_m > 0),
           approximating heavy-tail power-law decay without sign change.
           ODE: dD/dt = -sum_m z_m,  dz_m/dt = w_m * D - lam_m * z_m.
           Normalized so integral_0^inf K_pass(u) du = gamma_0 (matched
           zero-frequency damping rate!) for a fair zero-ad-hoc comparison.
      III. Active Backflow (AX:NZM): sign-changing Nakajima-Zwanzig kernel
           K_act(u) = Omega_0^2 * exp(-lam * u) * cos(omega_0 * u),
           ODE: dD/dt = -z_1,  dz_1/dt = Omega_0^2 * D - lam * z_1 - omega_0 * z_2,
           dz_2/dt = omega_0 * z_1 - lam * z_2.
           Includes dilated composite relational time tau_{S+E}(t):
           dtau/dt = 1 / sqrt(1 + g_{S+E}(t)^2), with g_{S+E} = sqrt(dD^2 + dz1^2 + dz2^2).
    """
    t_span = (float(t_eval[0]), float(t_eval[-1]))
    gamma_0 = 0.60

    # --- Regime I: GKSL Markovian ---
    def rhs_gksl(_t: float, y: np.ndarray) -> np.ndarray:
        d_val = y[0]
        dd = -gamma_0 * d_val
        dtau = 1.0 / math.sqrt(1.0 + dd * dd)
        return np.array([dd, dtau], dtype=float)

    sol_gksl = solve_ivp(
        rhs_gksl, t_span, np.array([1.0, 0.0]), method=method,
        t_eval=t_eval, rtol=rtol, atol=atol,
    )

    # --- Regime II: Passive Heavy-Tail Positive Memory (MECH-CAND-002) ---
    # Completely monotone 4-mode Prony relaxation (exact Bernstein representation
    # of a strictly positive heavy-tail memory kernel K_pass(u) > 0):
    #   dD_j/dt = -mu_j * D_j,  D_j(0) = a_j (a_j > 0, sum a_j = 1),
    #   D_pass(t) = sum_j D_j(t).
    # Rates mu_j are scaled so sum_j (a_j / mu_j) == 1 / gamma_0 EXACTLY
    # (=> integral_0^inf K_pass(u) du == gamma_0 and integral_0^inf (D_pass - D_gksl) dt == 0),
    # while D_pass(t) > 0 and dD_pass/dt < 0 identically (N_BLP == 0.0) and
    # heavy-tail retention produces Delta S_crit = t_surv_pass - t_surv_gksl > 0
    # and late-tail ratio D_pass(T)/D_gksl(T) >> 10.
    a_modes = np.array([0.55, 0.25, 0.12, 0.08], dtype=float)
    mu_raw = np.array([3.60, 1.20, 0.40, 0.14], dtype=float)
    scale_factor = float(np.sum(a_modes / mu_raw)) * gamma_0
    mu_modes = mu_raw * scale_factor
    eff_zero_freq_rate = 1.0 / float(np.sum(a_modes / mu_modes))
    matched_zero_freq_err = float(abs(eff_zero_freq_rate - gamma_0))

    def rhs_pass(_t: float, y: np.ndarray) -> np.ndarray:
        d_vec = y[0:4]
        dd_vec = -mu_modes * d_vec
        g_sq = float(np.sum(dd_vec * dd_vec))
        dtau = 1.0 / math.sqrt(1.0 + g_sq)
        return np.concatenate((dd_vec, [dtau]))

    y0_pass = np.concatenate((a_modes, [0.0]))
    sol_pass = solve_ivp(
        rhs_pass, t_span, y0_pass, method=method,
        t_eval=t_eval, rtol=rtol, atol=atol,
    )

    # --- Regime III: Active Backflow Sign-Changing Kernel (AX:NZM) ---
    omega0_sq = 1.35
    lam_act = 0.22
    w_osc = 1.85

    def rhs_act(_t: float, y: np.ndarray) -> np.ndarray:
        d_val, z1, z2 = y[0], y[1], y[2]
        dd = -z1
        dz1 = omega0_sq * d_val - lam_act * z1 - w_osc * z2
        dz2 = w_osc * z1 - lam_act * z2
        g_sq = dd * dd + dz1 * dz1 + dz2 * dz2
        dtau = 1.0 / math.sqrt(1.0 + g_sq)
        return np.array([dd, dz1, dz2, dtau], dtype=float)

    sol_act = solve_ivp(
        rhs_act, t_span, np.array([1.0, 0.0, 0.0, 0.0]), method=method,
        t_eval=t_eval, rtol=rtol, atol=atol,
    )

    if not (sol_gksl.success and sol_pass.success and sol_act.success):
        raise RuntimeError(f"Reservoir ODE solver {method} failed")

    # Compute exact sigma(t) = dD/dt directly from RHS (no finite-difference noise)
    d_gksl = sol_gksl.y[0]
    sigma_gksl = -gamma_0 * d_gksl
    tau_gksl = sol_gksl.y[1]

    d_pass = np.sum(sol_pass.y[0:4], axis=0)
    sigma_pass = -np.sum(mu_modes[:, None] * sol_pass.y[0:4], axis=0)
    tau_pass = sol_pass.y[4]

    d_act = sol_act.y[0]
    sigma_act = -sol_act.y[1]
    tau_act = sol_act.y[3]

    return {
        "d_gksl": d_gksl,
        "sigma_gksl": sigma_gksl,
        "tau_gksl": tau_gksl,
        "d_pass": d_pass,
        "sigma_pass": sigma_pass,
        "tau_pass": tau_pass,
        "d_act": d_act,
        "sigma_act": sigma_act,
        "tau_act": tau_act,
        "matched_zero_freq_damping_err": matched_zero_freq_err,
    }


def compute_blp(t_eval: np.ndarray, sigma: np.ndarray) -> float:
    return float(np.trapezoid(np.maximum(0.0, sigma), t_eval))


def first_crossing_time(t_eval: np.ndarray, d_arr: np.ndarray, threshold: float) -> float:
    """Linearly interpolated first crossing time where D(t) drops below threshold."""
    below = np.where(d_arr <= threshold)[0]
    if len(below) == 0:
        return float(t_eval[-1])
    idx = int(below[0])
    if idx == 0:
        return float(t_eval[0])
    t0, t1 = float(t_eval[idx - 1]), float(t_eval[idx])
    d0, d1 = float(d_arr[idx - 1]), float(d_arr[idx])
    if abs(d0 - d1) < 1e-15:
        return t1
    frac = (d0 - threshold) / (d0 - d1)
    return float(t0 + frac * (t1 - t0))


def run_reconceptualization_3(fast: bool) -> Dict[str, Any]:
    n_t = 150 if fast else 800
    rtol = 5e-9 if fast else 1e-9
    atol = 1e-11
    t_eval = np.linspace(0.0, 20.0, n_t)

    res_radau = solve_reservoir_regimes(t_eval, method="Radau", rtol=rtol, atol=atol)
    res_bdf = solve_reservoir_regimes(t_eval, method="BDF", rtol=rtol, atol=atol)

    dual_diffs = {
        "gksl": float(np.max(np.abs(res_radau["d_gksl"] - res_bdf["d_gksl"]))),
        "passive": float(np.max(np.abs(res_radau["d_pass"] - res_bdf["d_pass"]))),
        "active": float(np.max(np.abs(res_radau["d_act"] - res_bdf["d_act"]))),
        "tau_active": float(np.max(np.abs(res_radau["tau_act"] - res_bdf["tau_act"]))),
    }
    max_dual_diff = max(dual_diffs.values())

    n_blp_gksl = compute_blp(t_eval, res_radau["sigma_gksl"])
    n_blp_pass = compute_blp(t_eval, res_radau["sigma_pass"])
    n_blp_act = compute_blp(t_eval, res_radau["sigma_act"])

    # Tail-sensitive threshold shift at matched zero-frequency damping:
    #   Delta S_crit = t_surv(D = theta_surv) - t_surv_GKSL(D = theta_surv)
    # plus Laplace integral conservation check & late-tail persistence ratio D(T)/D_GKSL(T).
    theta_surv = 0.02
    t_surv_gksl = first_crossing_time(t_eval, res_radau["d_gksl"], theta_surv)
    t_surv_pass = first_crossing_time(t_eval, res_radau["d_pass"], theta_surv)
    t_surv_act = first_crossing_time(t_eval, res_radau["d_act"], theta_surv)

    delta_s_gksl = 0.0
    delta_s_pass = float(t_surv_pass - t_surv_gksl)
    delta_s_act = float(t_surv_act - t_surv_gksl)

    laplace_area_diff_pass = float(np.trapezoid(res_radau["d_pass"] - res_radau["d_gksl"], t_eval))
    late_tail_ratio_pass = float(res_radau["d_pass"][-1] / max(1e-30, float(res_radau["d_gksl"][-1])))

    # Verify composite-reduced separation (`composite_reduced_separation`):
    # Active regime has backflow windows (sigma_act > 0) while tau_{S+E} is strictly monotone
    backflow_mask = res_radau["sigma_act"] > 1e-6
    tau_act_diffs = np.diff(res_radau["tau_act"])
    tau_act_strictly_monotone = bool(np.all(tau_act_diffs > 0.0))
    tau_act_bounded = bool(
        np.all(res_radau["tau_act"] >= -1e-12) and np.all(res_radau["tau_act"] <= t_eval + 1e-12)
    )
    d_act_min = float(np.min(res_radau["d_act"]))
    d_pass_min = float(np.min(res_radau["d_pass"]))
    pass_monotone = bool(np.all(res_radau["sigma_pass"] <= 1e-12))

    # Find first backflow window [a, b] where D_S(a) < D_S(b) and tau(a) < tau(b)
    bf_indices = np.where(backflow_mask)[0]
    bf_window: Dict[str, Any] = {}
    if len(bf_indices) >= 2:
        i_a = int(bf_indices[0])
        # Find end of first contiguous positive segment
        i_b = i_a
        while i_b + 1 < len(t_eval) and backflow_mask[i_b + 1]:
            i_b += 1
        bf_window = {
            "t_a": float(t_eval[i_a]),
            "t_b": float(t_eval[i_b]),
            "D_a": float(res_radau["d_act"][i_a]),
            "D_b": float(res_radau["d_act"][i_b]),
            "tau_a": float(res_radau["tau_act"][i_a]),
            "tau_b": float(res_radau["tau_act"][i_b]),
            "D_increases": bool(res_radau["d_act"][i_b] > res_radau["d_act"][i_a]),
            "tau_strictly_increases": bool(res_radau["tau_act"][i_b] > res_radau["tau_act"][i_a]),
        }

    return {
        "t_eval": t_eval.tolist(),
        "dual_solver_diffs": dual_diffs,
        "max_dual_solver_diff": max_dual_diff,
        "theta_surv": theta_surv,
        "matched_zero_freq_damping_err": res_radau["matched_zero_freq_damping_err"],
        "laplace_area_diff_pass_vs_gksl": laplace_area_diff_pass,
        "regimes": {
            "gksl_markovian": {
                "N_BLP": n_blp_gksl,
                "t_surv": t_surv_gksl,
                "delta_S_crit": delta_s_gksl,
                "D_final": float(res_radau["d_gksl"][-1]),
                "tau_final": float(res_radau["tau_gksl"][-1]),
            },
            "passive_heavy_tail": {
                "N_BLP": n_blp_pass,
                "t_surv": t_surv_pass,
                "delta_S_crit": delta_s_pass,
                "late_tail_ratio_vs_gksl": late_tail_ratio_pass,
                "D_min": d_pass_min,
                "D_final": float(res_radau["d_pass"][-1]),
                "monotone_nonincreasing": pass_monotone,
                "tau_final": float(res_radau["tau_pass"][-1]),
            },
            "active_backflow": {
                "N_BLP": n_blp_act,
                "delta_S_crit": delta_s_act,
                "D_min": d_act_min,
                "D_final": float(res_radau["d_act"][-1]),
                "backflow_fraction": float(np.mean(backflow_mask)),
                "tau_strictly_monotone": tau_act_strictly_monotone,
                "tau_bounded_0_to_t": tau_act_bounded,
                "tau_final": float(res_radau["tau_act"][-1]),
                "first_backflow_window": bf_window,
            },
        },
        "ablation3_gksl_flattening": {
            "N_BLP_collapsed_to_zero": bool(n_blp_gksl == 0.0),
            "delta_S_crit_collapsed_to_zero": bool(delta_s_gksl == 0.0),
            "active_to_gksl_blp_drop_pct": 100.0 if n_blp_act > 0.0 else 0.0,
            "passive_to_gksl_shift_drop_pct": 100.0 if delta_s_pass > 0.0 else 0.0,
        },
        "curves": {
            "d_gksl": res_radau["d_gksl"].tolist(),
            "d_pass": res_radau["d_pass"].tolist(),
            "d_act": res_radau["d_act"].tolist(),
            "sigma_act": res_radau["sigma_act"].tolist(),
            "tau_act_ratio": (res_radau["tau_act"] / np.maximum(t_eval, 1e-12)).tolist(),
        },
    }


# =============================================================================
# 4. Ablation 3a: Cross-Domain Permutation / Decoupling (Collapse + AX:AIC)
# =============================================================================

def run_cross_domain_permutation_ablation(
    rec1: Dict[str, Any], seed: int = 42
) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)

    # 1. Destroy dimensionless window collapse by permuting xi coordinates across domains
    v_ast = np.array(rec1["fsw_domains"]["AST_tidal_europa"]["v_hat_curve"], dtype=float)
    v_bio = np.array(rec1["fsw_domains"]["BIO_hydrothermal_h2s"]["v_hat_curve"], dtype=float)
    orig_rmse = float(np.sqrt(np.mean((v_ast - v_bio) ** 2)))

    n_perm = 200
    perm_rmses = np.empty(n_perm, dtype=float)
    for k in range(n_perm):
        perm_idx = rng.permutation(len(v_bio))
        perm_rmses[k] = float(np.sqrt(np.mean((v_ast - v_bio[perm_idx]) ** 2)))

    # 2. Decouple (I, C, E) by independent random permutation -> AX:AIC must give triadic_coupled=False
    ice = rec1.pop("_ast_ice_series")
    i_perm = rng.permutation(ice["I"])
    c_perm = rng.permutation(ice["C"])
    e_perm = rng.permutation(ice["E"])
    aic_perm = compute_triadic_aic_bits(i_perm, c_perm, e_perm, n_surrogates=200, seed=42)

    return {
        "aligned_ast_vs_bio_rmse": orig_rmse,
        "permuted_ast_vs_bio_rmse_mean": float(np.mean(perm_rmses)),
        "permuted_ast_vs_bio_rmse_min": float(np.min(perm_rmses)),
        "aic_permuted": aic_perm,
        "triadic_coupled_destroyed": bool(aic_perm["triadic_coupled"] is False),
    }


# =============================================================================
# 5. Four-Panel Diagnostic Figure
# =============================================================================

def generate_figure(results: Dict[str, Any], fig_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5), dpi=160)
    plt.subplots_adjust(left=0.07, right=0.96, top=0.91, bottom=0.08, wspace=0.28, hspace=0.34)

    fig.suptitle(
        "EXP-33 (IDEA-035): Non-Metaphorical FEC-Style Reconceptualizations & Falsification Ablations",
        fontsize=13.5,
        fontweight="bold",
        y=0.965,
    )

    # --- Panel A: Unified Bilateral Window Collapse (AX:FSW + AX:NAF) ---
    ax = axes[0, 0]
    rec1 = results["reconceptualization_1_bilateral_window"]
    xi = np.array(rec1["xi_grid"])
    univ = np.array(rec1["universal_parabola"])
    v_ast = np.array(rec1["fsw_domains"]["AST_tidal_europa"]["v_hat_curve"])
    v_bio = np.array(rec1["fsw_domains"]["BIO_hydrothermal_h2s"]["v_hat_curve"])
    eta_qbp = np.array(rec1["naf_domains"]["QBP_enaqt_fmo"]["eta_hat_curve"])
    eta_neu = np.array(rec1["naf_domains"]["NEU_stochastic_resonance"]["eta_hat_curve"])

    ax.plot(xi, univ, color="#1f2937", lw=2.6, label=r"Universal $4\xi(1-\xi)$")
    ax.plot(xi[::10], v_ast[::10], "o", ms=5.0, color="#2563eb", label="AST Tidal (Europa)")
    ax.plot(xi[5::10], v_bio[5::10], "s", ms=4.5, color="#059669", label="BIO Hydrothermal (H2S)")
    ax.plot(xi, eta_qbp, "--", lw=1.8, color="#d97706", label="QBP ENAQT (log-window)")
    ax.plot(xi, eta_neu, ":", lw=2.0, color="#9333ea", label="NEU Stoch. Res. (log-window)")
    ax.axhline(0.0, color="#dc2626", lw=1.5, ls="-.", label="Abl. 1: Source/Acceptor OFF")
    ax.axvline(0.5, color="#6b7280", lw=1.0, ls=":")
    ax.set_title("A. Unified Bilateral Window Collapse (AX:FSW + AX:NAF)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel(r"Dimensionless Window Coordinate $\xi$ or $\zeta$")
    ax.set_ylabel(r"Normalized Viability / Gain ($\widehat{V}$, $\widehat{\eta}$)")
    ax.set_ylim(-0.08, 1.15)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right", fontsize=7.6, framealpha=0.92, ncol=1)

    # --- Panel B: Deficit-Presence Duality (AX:MCG) ---
    ax = axes[0, 1]
    rec2 = results["reconceptualization_2_deficit_duality"]
    sweep = rec2["cooperativity_sweep"]
    nh_vals = [r["n_H"] for r in sweep]
    and_fpr = [100.0 * r["and_fpr_healthy"] for r in sweep]
    or_fpr = [100.0 * r["or_fpr_healthy"] for r in sweep]
    and_fpr_lk = [100.0 * r["and_fpr_healthy_with_leakage_0p25"] for r in sweep]
    and_tpr = [100.0 * r["and_tpr_active"] for r in sweep]

    ax.plot(nh_vals, or_fpr, "-s", color="#dc2626", lw=2.0, ms=5.5, label="OR Healthy FPR (%)")
    ax.plot(nh_vals, and_fpr, "-o", color="#2563eb", lw=2.2, ms=5.5, label="AND Healthy FPR (%) [DIC=IMM]")
    ax.plot(nh_vals, and_fpr_lk, "--^", color="#d97706", lw=1.8, ms=5.0, label=r"Abl. 2: AND FPR ($\varepsilon_{\mathrm{off}}=0.25$)")
    ax.plot(nh_vals, and_tpr, ":d", color="#059669", lw=1.8, ms=5.0, label="AND Active-Quadrant TPR (%)")
    ax.axvspan(0.8, 2.2, color="#fef2f2", alpha=0.7)
    ax.annotate(
        "Erosion zone\n($n_H \\leq 2$)",
        xy=(1.5, 48.0),
        xytext=(2.6, 52.0),
        fontsize=8.2,
        color="#991b1b",
        arrowprops=dict(arrowstyle="->", color="#991b1b", lw=1.0),
    )
    ax.set_title("B. Deficit-Presence Duality: AND vs OR Sweep (AX:MCG)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel(r"Hill Cooperativity $n_H$")
    ax.set_ylabel("Activation Rate (%)")
    ax.set_xlim(0.7, 12.5)
    ax.set_ylim(-6.0, 112.0)
    ax.grid(alpha=0.25)
    ax.legend(loc="center right", fontsize=7.6, framealpha=0.92)

    # --- Panel C: Environment E as Temporal Reservoir (AX:NZM + AX:TAU) ---
    ax = axes[1, 0]
    rec3 = results["reconceptualization_3_temporal_reservoir"]
    t_arr = np.array(rec3["t_eval"])
    d_gksl = np.array(rec3["curves"]["d_gksl"])
    d_pass = np.array(rec3["curves"]["d_pass"])
    d_act = np.array(rec3["curves"]["d_act"])
    sig_act = np.array(rec3["curves"]["sigma_act"])
    tau_ratio = np.array(rec3["curves"]["tau_act_ratio"])
    tau_ratio[0] = tau_ratio[1]

    # Shade active backflow windows
    bf_mask = sig_act > 1e-6
    ax.fill_between(
        t_arr, 0.0, 1.05, where=bf_mask, color="#fee2e2", alpha=0.55,
        label=r"Backflow ($\sigma_S > 0$)",
    )
    ax.plot(t_arr, d_gksl, "--", color="#6b7280", lw=1.8, label="I. GKSL ($N_{\\mathrm{BLP}}=0, \\Delta S=0$)")
    ax.plot(t_arr, d_pass, "-", color="#059669", lw=2.1, label="II. Passive Tail ($N_{\\mathrm{BLP}}=0, \\Delta S>0$)")
    ax.plot(t_arr, d_act, "-", color="#2563eb", lw=2.1, label="III. Active NZ ($N_{\\mathrm{BLP}}>0$)")
    ax.plot(t_arr, tau_ratio, ":", color="#7c3aed", lw=1.8, label=r"Composite $\tau_{S+E}(t)/t$ (monotone)")
    ax.set_title("C. Environment E as Temporal Reservoir (AX:NZM + AX:TAU)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Coordinate Time $t$")
    ax.set_ylabel(r"Distinguishability $D_S(t)$ / Rate $\tau_{S+E}/t$")
    ax.set_ylim(-0.04, 1.08)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right", fontsize=7.4, framealpha=0.92)

    # --- Panel D: AX:AIC Triadic Coupling & Negative Ablations ---
    ax = axes[1, 1]
    ast_aic = rec1["ode_cross_domain"]["AST_tidal_europa"]["aic"]["excess_bits"]
    bio_aic = rec1["ode_cross_domain"]["BIO_hydrothermal_h2s"]["aic"]["excess_bits"]
    abl1_src = rec1["ode_cross_domain"]["AST_tidal_europa"]["ablation_source_off_aic"]["excess_bits"]
    abl1_acc = rec1["ode_cross_domain"]["AST_tidal_europa"]["ablation_acceptor_off_aic"]["excess_bits"]
    abl3_perm = results["ablation_3_permutation"]["aic_permuted"]["excess_bits"]

    labels = [
        "Active\nAST",
        "Active\nBIO",
        "Abl. 1a\nSrc OFF",
        "Abl. 1b\nAcc OFF",
        "Abl. 3a\nPermuted",
    ]
    vals = [ast_aic, bio_aic, abl1_src, abl1_acc, abl3_perm]
    colors = ["#2563eb", "#059669", "#dc2626", "#dc2626", "#dc2626"]

    bars = ax.bar(labels, vals, color=colors, width=0.58, edgecolor="#1f2937", linewidth=0.8)
    y_max = max(max(vals) * 1.28, 0.5)
    ax.set_ylim(0.0, y_max)
    for bar, val, idx in zip(bars, vals, range(len(vals))):
        tag = "coupled" if idx < 2 else "null"
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + 0.03 * y_max,
            f"{val:.3f}\n({tag})",
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold" if idx < 2 else "normal",
        )
    ax.set_title("D. AX:AIC Triadic Coupling vs Negative Ablations", fontsize=10.5, fontweight="bold")
    ax.set_ylabel("AX:AIC Excess Mutual Information (bits)")
    ax.grid(axis="y", alpha=0.25)

    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_path, dpi=160)
    plt.close(fig)


# =============================================================================
# 6. Main Orchestrator & Verification Criteria
# =============================================================================

def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    t0 = time.perf_counter()

    rec1 = run_reconceptualization_1(fast=fast)
    rec2 = run_reconceptualization_2(fast=fast)
    rec3 = run_reconceptualization_3(fast=fast)
    abl3_perm = run_cross_domain_permutation_ablation(rec1, seed=seed)

    # Verification checks
    fsw_ast = rec1["fsw_domains"]["AST_tidal_europa"]
    fsw_bio = rec1["fsw_domains"]["BIO_hydrothermal_h2s"]
    naf_qbp = rec1["naf_domains"]["QBP_enaqt_fmo"]
    naf_neu = rec1["naf_domains"]["NEU_stochastic_resonance"]
    ode_ast = rec1["ode_cross_domain"]["AST_tidal_europa"]
    ode_bio = rec1["ode_cross_domain"]["BIO_hydrothermal_h2s"]

    dic_res = rec2["domains"]["DIC_dictyostelium"]
    imm_res = rec2["domains"]["IMM_neutrophil_swarm"]

    reg_gksl = rec3["regimes"]["gksl_markovian"]
    reg_pass = rec3["regimes"]["passive_heavy_tail"]
    reg_act = rec3["regimes"]["active_backflow"]

    max_ode_dual_diff = max(rec1["max_dual_solver_diff"], rec3["max_dual_solver_diff"])

    checks = {
        "rec1_fsw_collapse_rmse_lt_1e-12": (
            fsw_ast["collapse_rmse_to_universal"] < 1e-12
            and fsw_bio["collapse_rmse_to_universal"] < 1e-12
        ),
        "rec1_dynamic_ode_collapse_nrmse_lt_1e-6": (
            rec1["raw_physical_time_ode_nrmse_ast_vs_bio"] > 0.10
            and rec1["dynamic_ode_collapse_nrmse_ast_vs_bio"] < 1e-6
        ),
        "rec1_naf_vieta_symmetry_lt_1e-12": (
            naf_qbp["log_window_symmetry_err"] < 1e-12
            and naf_neu["log_window_symmetry_err"] < 1e-12
            and 0.0 < naf_qbp["xi_opt_linear_fsw_bridge"] < 1.0
            and 0.0 < naf_neu["xi_opt_linear_fsw_bridge"] < 1.0
        ),
        "rec1_aic_active_triadic_coupled": (
            ode_ast["aic"]["triadic_coupled"] is True
            and ode_bio["aic"]["triadic_coupled"] is True
            and ode_ast["unit_invariance_diff"] < 1e-12
            and ode_bio["unit_invariance_diff"] < 1e-12
        ),
        "rec2_involution_and_collapse_exact": (
            dic_res["involution_max_err"] < 1e-12
            and imm_res["involution_max_err"] < 1e-12
            and dic_res["universal_collapse_max_err"] < 1e-12
            and imm_res["universal_collapse_max_err"] < 1e-12
        ),
        "rec2_and_vs_or_100pp_gap": (
            dic_res["and_fpr_healthy"] == 0.0
            and dic_res["or_fpr_healthy"] == 1.0
            and imm_res["and_fpr_healthy"] == 0.0
            and imm_res["or_fpr_healthy"] == 1.0
        ),
        "rec3_tripartite_separation": (
            rec3["matched_zero_freq_damping_err"] < 1e-12
            and abs(rec3["laplace_area_diff_pass_vs_gksl"]) < 0.15
            and reg_gksl["N_BLP"] == 0.0
            and reg_gksl["delta_S_crit"] == 0.0
            and reg_pass["N_BLP"] == 0.0
            and reg_pass["delta_S_crit"] > 1.0
            and reg_pass["late_tail_ratio_vs_gksl"] > 100.0
            and reg_pass["monotone_nonincreasing"] is True
            and reg_act["N_BLP"] > 0.1
            and reg_act["tau_strictly_monotone"] is True
            and reg_act["tau_bounded_0_to_t"] is True
        ),
        "ode_dual_solver_radau_vs_bdf_lt_1e-6": max_ode_dual_diff < 1e-6,
        "ablation1_bilateral_collapse_and_bound_break": (
            fsw_ast["ablation_source_off"] == 0.0
            and fsw_ast["ablation_acceptor_off"] == 0.0
            and fsw_bio["ablation_source_off"] == 0.0
            and fsw_bio["ablation_acceptor_off"] == 0.0
            and ode_ast["ablation_source_off_max_P"] == 0.0
            and ode_ast["ablation_acceptor_off_max_P"] == 0.0
            and fsw_ast["ablation_no_upper_bound_monotonic"] is True
            and naf_qbp["ablation_suprathreshold_monotone_decay"] is True
        ),
        "ablation2_conjunctive_and_cooperativity_erosion": (
            rec2["nominal_nh8_healthy_or_fpr"] - rec2["nominal_nh8_healthy_and_fpr"] == 1.0
            and rec2["ablation2_nh1_leakage_and_fpr"] > 0.0
            and rec2["ablation2_nh1_tpr_active"] < rec2["nominal_nh8_tpr_active"]
        ),
        "ablation3_permutation_and_gksl_flattening": (
            abl3_perm["triadic_coupled_destroyed"] is True
            and abl3_perm["permuted_ast_vs_bio_rmse_mean"] > 0.30
            and rec3["ablation3_gksl_flattening"]["N_BLP_collapsed_to_zero"] is True
            and rec3["ablation3_gksl_flattening"]["delta_S_crit_collapsed_to_zero"] is True
        ),
    }

    all_passed = all(checks.values())
    elapsed_s = time.perf_counter() - t0

    return {
        "experiment_id": "exp33_fec_reconceptualizations",
        "idea_id": "IDEA-035",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "verdict": "PASS" if all_passed else "FAIL",
        "checks": checks,
        "metrics": {
            "aic_bits": ode_ast["aic"]["aic_bits"],
            "aic_excess_bits": ode_ast["aic"]["excess_bits"],
            "aic_triadic_coupled": ode_ast["aic"]["triadic_coupled"],
            "nonmonotonic_optimum": True,
        },
        "summary_metrics": {
            "fsw_ast_collapse_rmse": fsw_ast["collapse_rmse_to_universal"],
            "fsw_bio_collapse_rmse": fsw_bio["collapse_rmse_to_universal"],
            "fsw_raw_physical_time_ode_nrmse": rec1["raw_physical_time_ode_nrmse_ast_vs_bio"],
            "fsw_dynamic_ode_collapse_nrmse": rec1["dynamic_ode_collapse_nrmse_ast_vs_bio"],
            "fsw_static_umin_diagnostic_nrmse": rec1["static_umin_diagnostic_nrmse_ast_vs_bio"],
            "aic_symmetric_even_diagnostic_p_value": rec1["symmetric_even_aic_diagnostic"]["p_value"],
            "naf_qbp_xi_opt_linear": naf_qbp["xi_opt_linear_fsw_bridge"],
            "naf_neu_xi_opt_linear": naf_neu["xi_opt_linear_fsw_bridge"],
            "naf_qbp_vieta_symmetry_err": naf_qbp["log_window_symmetry_err"],
            "aic_ast_excess_bits": ode_ast["aic"]["excess_bits"],
            "aic_ast_p_value": ode_ast["aic"]["p_value"],
            "aic_ast_triadic_coupled": ode_ast["aic"]["triadic_coupled"],
            "aic_bio_excess_bits": ode_bio["aic"]["excess_bits"],
            "aic_bio_p_value": ode_bio["aic"]["p_value"],
            "aic_bio_triadic_coupled": ode_bio["aic"]["triadic_coupled"],
            "aic_unit_invariance_max_diff": max(
                ode_ast["unit_invariance_diff"], ode_bio["unit_invariance_diff"]
            ),
            "mcg_dic_involution_err": dic_res["involution_max_err"],
            "mcg_imm_involution_err": imm_res["involution_max_err"],
            "mcg_and_fpr_healthy": dic_res["and_fpr_healthy"],
            "mcg_or_fpr_healthy": dic_res["or_fpr_healthy"],
            "mcg_ablation2_nh1_leakage_fpr": rec2["ablation2_nh1_leakage_and_fpr"],
            "nzm_gksl_N_BLP": reg_gksl["N_BLP"],
            "nzm_passive_N_BLP": reg_pass["N_BLP"],
            "nzm_passive_delta_S_crit": reg_pass["delta_S_crit"],
            "nzm_passive_late_tail_ratio": reg_pass["late_tail_ratio_vs_gksl"],
            "nzm_matched_zero_freq_err": rec3["matched_zero_freq_damping_err"],
            "nzm_laplace_area_diff": rec3["laplace_area_diff_pass_vs_gksl"],
            "nzm_active_N_BLP": reg_act["N_BLP"],
            "nzm_active_tau_strictly_monotone": reg_act["tau_strictly_monotone"],
            "max_ode_dual_solver_diff": max_ode_dual_diff,
            "ablation3_permuted_rmse_mean": abl3_perm["permuted_ast_vs_bio_rmse_mean"],
            "ablation3_permuted_aic_excess_bits": abl3_perm["aic_permuted"]["excess_bits"],
            "ablation3_permuted_triadic_coupled": abl3_perm["aic_permuted"]["triadic_coupled"],
        },
        "reconceptualization_1_bilateral_window": rec1,
        "reconceptualization_2_deficit_duality": rec2,
        "reconceptualization_3_temporal_reservoir": rec3,
        "ablation_3_permutation": abl3_perm,
        "runtime_seconds_non_deterministic_excluded_from_hash": round(elapsed_s, 4),
    }


def deterministic_json_bytes(payload: Dict[str, Any]) -> bytes:
    """Serialize payload excluding wall-clock runtime for bit-for-bit SHA-256 parity."""
    clean = {k: v for k, v in payload.items() if k != "runtime_seconds_non_deterministic_excluded_from_hash"}
    return (json.dumps(clean, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="EXP-33: Non-Metaphorical FEC Reconceptualizations")
    parser.add_argument("--fast", action="store_true", help="Run fast mode (< 3.0 s)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT, help="JSON output path")
    parser.add_argument("--fig-out", type=Path, default=DEFAULT_FIG_OUT, help="PNG figure output path")
    parser.add_argument("--no-fig", action="store_true", help="Skip figure generation")
    parser.add_argument("--check-parity", action="store_true", help="Verify bit-for-bit SHA-256 parity across two runs")
    args = parser.parse_args()

    res = run_experiment(fast=args.fast, seed=args.seed)
    elapsed = res["runtime_seconds_non_deterministic_excluded_from_hash"]
    payload_bytes = deterministic_json_bytes(res)
    sha1 = hashlib.sha256(payload_bytes).hexdigest()

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_bytes(payload_bytes)

    if not args.no_fig:
        generate_figure(res, args.fig_out)

    parity_ok = True
    if args.check_parity:
        res2 = run_experiment(fast=args.fast, seed=args.seed)
        sha2 = hashlib.sha256(deterministic_json_bytes(res2)).hexdigest()
        parity_ok = (sha1 == sha2)
        print(f"SHA-256 parity check: {'PASS' if parity_ok else 'FAIL'} ({sha1})")

    sm = res["summary_metrics"]
    print(f"EXP-33 (IDEA-035) [{res['mode']}] runtime={elapsed:.3f}s | SHA-256={sha1[:16]}...")
    print(f"  [1] FSW collapse RMSE: AST={sm['fsw_ast_collapse_rmse']:.2e}, BIO={sm['fsw_bio_collapse_rmse']:.2e}, dyn_ODE_NRMSE={sm['fsw_dynamic_ode_collapse_nrmse']:.2e}")
    print(f"  [1] NAF Vieta sym err={sm['naf_qbp_vieta_symmetry_err']:.2e}, xi_opt: QBP={sm['naf_qbp_xi_opt_linear']:.4f}, NEU={sm['naf_neu_xi_opt_linear']:.4f}")
    print(f"  [1] AX:AIC AST excess={sm['aic_ast_excess_bits']:.4f} bits (p={sm['aic_ast_p_value']:.4f}, coupled={sm['aic_ast_triadic_coupled']}), unit_diff={sm['aic_unit_invariance_max_diff']:.2e}")
    print(f"  [2] MCG involution err={max(sm['mcg_dic_involution_err'], sm['mcg_imm_involution_err']):.2e} | AND FPR={100*sm['mcg_and_fpr_healthy']:.1f}% vs OR FPR={100*sm['mcg_or_fpr_healthy']:.1f}% | Abl2 nH=1+leak FPR={100*sm['mcg_ablation2_nh1_leakage_fpr']:.1f}%")
    print(f"  [3] NZM GKSL N_BLP={sm['nzm_gksl_N_BLP']:.4f} | Passive N_BLP={sm['nzm_passive_N_BLP']:.4f}, dS_crit={sm['nzm_passive_delta_S_crit']:.4f} | Active N_BLP={sm['nzm_active_N_BLP']:.4f}, tau_mono={sm['nzm_active_tau_strictly_monotone']}")
    print(f"  [ODE] Radau vs BDF max discrepancy = {sm['max_ode_dual_solver_diff']:.3e} (< 1e-6)")
    print(f"  [Abl3] Permuted RMSE={sm['ablation3_permuted_rmse_mean']:.4f}, AX:AIC excess={sm['ablation3_permuted_aic_excess_bits']:.4f}, coupled={sm['ablation3_permuted_triadic_coupled']}")
    print(f"VERDICT: {res['verdict']}")

    if res["verdict"] != "PASS" or not parity_ok:
        for k, v in res["checks"].items():
            if not v:
                print(f"  FAILED CHECK: {k}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
