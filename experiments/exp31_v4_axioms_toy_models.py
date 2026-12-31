#!/usr/bin/env python3
"""
ECIT Experiment 31 (IDEA-033): Minimal Hand-Verifiable Toy Models for the
4 Promoted ECIT v4 Secondary Axioms (AX:NZM, AX:NAF, AX:FSW, AX:MCG).

Each secondary axiom is instantiated as an elementary 1-2 variable dynamical
system with:
  1. Exact closed-form analytical solution verifiable by hand.
  2. Independent dual-integrator numerical verification (Radau vs BDF).
  3. Exact mandatory negative ablations proving collapse when the axiom's
     structural condition is removed.
  4. Dimensionless rank-normal AX:AIC triadic total-correlation check
     (experiments/ecit_metrics.py) with circular-shift surrogate null.
  5. Explicit quantitative bridges to foundational ECIT axioms (AX:TAU,
     AX:APC, AX:ETA, Triad C_min).

Outputs:
  - outlet/exp31_v4_axioms_toy_models.json
  - experiments/exp31_v4_axioms_toy_models.png (4-panel diagnostic figure)

Usage:
  python experiments/exp31_v4_axioms_toy_models.py --fast
  python experiments/exp31_v4_axioms_toy_models.py
"""

from __future__ import annotations

import argparse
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


# ============================================================================
# Shared Helpers
# ============================================================================

def _solve_dual_integrators(
    rhs,
    t_span: Tuple[float, float],
    y0: List[float],
    t_eval: np.ndarray,
    rtol: float = 1e-9,
    atol: float = 1e-11,
    jac=None,
) -> Tuple[np.ndarray, float]:
    """Integrate an ODE with both Radau and BDF and return (y_radau, max_abs_diff)."""
    sol_radau = solve_ivp(rhs, t_span, y0, method="Radau", t_eval=t_eval, rtol=rtol, atol=atol, jac=jac)
    sol_bdf = solve_ivp(rhs, t_span, y0, method="BDF", t_eval=t_eval, rtol=rtol, atol=atol, jac=jac)
    if not (sol_radau.success and sol_bdf.success):
        raise RuntimeError(f"ODE integration failed: Radau={sol_radau.message}, BDF={sol_bdf.message}")
    max_diff = float(np.max(np.abs(sol_radau.y - sol_bdf.y)))
    return sol_radau.y, max_diff


# ============================================================================
# Model 1: AX:NZM — Non-Markovian Memory (Damped Qubit + Single Auxiliary Mode)
# ============================================================================

def _nzm_analytical_underdamped(t: np.ndarray, g: float, lam: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact solution of dx/dt = -g*y, dy/dt = g*x - lam*y for 2g > lam, x(0)=1, y(0)=0."""
    omega = math.sqrt(g * g - 0.25 * lam * lam)
    env = np.exp(-0.5 * lam * t)
    x = env * (np.cos(omega * t) + (lam / (2.0 * omega)) * np.sin(omega * t))
    y = env * (g / omega) * np.sin(omega * t)
    dx = -(g * g / omega) * env * np.sin(omega * t)
    return x, y, dx


def _nzm_analytical_overdamped(t: np.ndarray, g: float, lam: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact solution of dx/dt = -g*y, dy/dt = g*x - lam*y for 2g < lam, x(0)=1, y(0)=0."""
    mu = math.sqrt(0.25 * lam * lam - g * g)
    env = np.exp(-0.5 * lam * t)
    x = env * (np.cosh(mu * t) + (lam / (2.0 * mu)) * np.sinh(mu * t))
    y = env * (g / mu) * np.sinh(mu * t)
    dx = -(g * g / mu) * env * np.sinh(mu * t)
    return x, y, dx


def _nzm_analytical_blp(g: float, lam: float, t_max: float) -> float:
    """
    Exact analytical BLP measure N_BLP(T) = int_0^T max(0, d|x|/dt) dt
    for the underdamped 2-mode system (2g > lam) on [0, T].

    Because x(t) vanishes at t_k = (atan(-2*omega/lam) + k*pi) / omega (with k>=1)
    and achieves local extrema at t_m = m*pi / omega (where dx/dt = 0),
    |x(t)| increases strictly on each interval [t_zero_k, t_peak_k], so the
    revival contributed by each oscillation lobe is simply |x(t_peak_k)|!
    """
    omega = math.sqrt(g * g - 0.25 * lam * lam)
    # First zero of x(t): tan(omega*t) = -2*omega/lam -> theta0 in (pi/2, pi)
    theta0 = math.pi - math.atan(2.0 * omega / lam)
    total = 0.0
    k = 1
    while True:
        t_zero = (theta0 + (k - 1) * math.pi) / omega
        if t_zero >= t_max:
            break
        t_peak = (k * math.pi) / omega
        t_end = min(t_peak, t_max)
        # Value of |x(t_end)| (since x(t_zero) = 0)
        x_end, _, _ = _nzm_analytical_underdamped(np.array([t_end]), g, lam)
        total += float(abs(x_end[0]))
        k += 1
    return total


def run_model_1_nzm(fast: bool, seed: int) -> Dict[str, Any]:
    g_active, lam_active = 2.0, 0.8
    g_over, lam_over = 0.6, 2.5
    gamma_gksl = 0.8
    t_max = 10.0
    n_pts = 501 if fast else 2001
    t = np.linspace(0.0, t_max, n_pts)
    rtol = 1e-8 if fast else 1e-10
    atol = 1e-10 if fast else 1e-12

    # 1. Active underdamped (2g = 4.0 > lam = 0.8): sign-changing gamma_eff(t) < 0 -> N_BLP > 0
    jac_act = np.array([[0.0, -g_active], [g_active, -lam_active]])

    def rhs_active(_t: float, state: np.ndarray) -> List[float]:
        x_v, y_v = state
        return [-g_active * y_v, g_active * x_v - lam_active * y_v]

    y_act, radau_bdf_act = _solve_dual_integrators(rhs_active, (0.0, t_max), [1.0, 0.0], t, rtol=rtol, atol=atol, jac=lambda _t, _y: jac_act)
    x_act_num, y_bath_num = y_act[0], y_act[1]
    x_act_ana, y_bath_ana, dx_act_ana = _nzm_analytical_underdamped(t, g_active, lam_active)
    ana_err_act = float(np.max(np.abs(x_act_num - x_act_ana)))

    D_act = np.abs(x_act_num)
    # Exact derivative of D(t) = |x(t)| away from isolated zeros: sign(x) * (-g*y)
    sigma_act = np.where(x_act_num >= 0.0, -g_active * y_bath_num, g_active * y_bath_num)
    # Exact positive variation accounting for zero-crossings where |x| descends to 0 then rises to |x_{i+1}|
    sign_flip = (x_act_num[:-1] * x_act_num[1:]) < 0.0
    pos_inc = np.where(sign_flip, np.abs(x_act_num[1:]), np.maximum(0.0, np.diff(D_act)))
    n_blp_act_num = float(np.sum(pos_inc))
    n_blp_act_ana = _nzm_analytical_blp(g_active, lam_active, t_max)
    blp_ana_err = abs(n_blp_act_num - n_blp_act_ana)

    # Effective time-local decay rate gamma_eff(t) = -sigma(t)/D(t) where D(t) > 0.05
    safe_mask = D_act > 0.05
    gamma_eff_act = -sigma_act[safe_mask] / D_act[safe_mask]
    min_gamma_eff_act = float(np.min(gamma_eff_act))

    # 2. Ablation A: Markovian GKSL limit (memoryless: dx/dt = -gamma_gksl * x)
    jac_gksl = np.array([[-gamma_gksl]])

    def rhs_gksl(_t: float, state: np.ndarray) -> List[float]:
        return [-gamma_gksl * state[0]]

    y_gksl, radau_bdf_gksl = _solve_dual_integrators(rhs_gksl, (0.0, t_max), [1.0], t, rtol=rtol, atol=atol, jac=lambda _t, _y: jac_gksl)
    D_gksl = np.abs(y_gksl[0])
    D_gksl_ana = np.exp(-gamma_gksl * t)
    ana_err_gksl = float(np.max(np.abs(D_gksl - D_gksl_ana)))
    n_blp_gksl = float(np.sum(np.maximum(0.0, np.diff(D_gksl))))

    # 3. Ablation B: Strictly positive memory kernel (overdamped 2g = 1.2 < lam = 2.5)
    # Persistent finite memory tau_mem = 1/lam = 0.4 > 0, but gamma_eff(t) >= 0 -> N_BLP = 0
    jac_over = np.array([[0.0, -g_over], [g_over, -lam_over]])

    def rhs_over(_t: float, state: np.ndarray) -> List[float]:
        x_v, y_v = state
        return [-g_over * y_v, g_over * x_v - lam_over * y_v]

    y_over, radau_bdf_over = _solve_dual_integrators(rhs_over, (0.0, t_max), [1.0, 0.0], t, rtol=rtol, atol=atol, jac=lambda _t, _y: jac_over)
    x_over_num, y_over_bath = y_over[0], y_over[1]
    x_over_ana, _, _ = _nzm_analytical_overdamped(t, g_over, lam_over)
    ana_err_over = float(np.max(np.abs(x_over_num - x_over_ana)))
    D_over = np.abs(x_over_num)
    sigma_over = np.where(x_over_num >= 0.0, -g_over * y_over_bath, g_over * y_over_bath)
    n_blp_over = float(np.sum(np.maximum(0.0, np.diff(D_over))))
    min_gamma_eff_over = float(np.min(-sigma_over[D_over > 1e-6] / D_over[D_over > 1e-6]))

    # 4. Foundational bridge AX:TAU (T43 composite_reduced_separation):
    # Composite system+bath trajectory speed ||grad_SE|| = sqrt(dx^2 + dy^2)
    dx_act = -g_active * y_bath_num
    dy_act = g_active * x_act_num - lam_active * y_bath_num
    grad_se = np.sqrt(dx_act ** 2 + dy_act ** 2)
    dtau_dt = 1.0 / np.sqrt(1.0 + grad_se ** 2)
    tau_se = np.zeros_like(t)
    dt_arr = np.diff(t)
    tau_se[1:] = np.cumsum(0.5 * (dtau_dt[:-1] + dtau_dt[1:]) * dt_arr)
    tau_se_strictly_increasing = bool(np.all(np.diff(tau_se) > 0.0))
    backflow_fraction = float(np.mean(sigma_act > 0.0))

    # 5. AX:AIC triadic check (weakly driven probe with bath memory vs GKSL memoryless)
    n_surr = 50 if fast else 200
    # Active: I = |x(t)| (system state), C = |y(t)| (bath memory mode), E = |sigma(t)| (information flow)
    # Note: in GKSL, bath memory channel C(t) = 0 identically -> zero variance -> aic_bits = 0.0
    rng = np.random.default_rng(seed)
    n_aic = 140 if fast else 400
    t_aic = np.linspace(0.0, t_max, n_aic)
    x_a, y_a, _ = _nzm_analytical_underdamped(t_aic, g_active, lam_active)
    # Add tiny observation floor 1e-4 to avoid exact algebraic collinearity while preserving physics
    obs_noise = rng.normal(0.0, 1e-4, size=n_aic)
    I_nzm = np.abs(x_a)
    C_nzm = np.abs(y_a)
    # Instantaneous energy-exchange power P_ex = |x * y| combines both system and memory mode
    E_nzm = np.abs(x_a * y_a) + obs_noise
    aic_active = compute_triadic_aic_bits(I_nzm, C_nzm, E_nzm, n_surrogates=n_surr, seed=seed)
    aic_gksl = compute_triadic_aic_bits(
        np.exp(-gamma_gksl * t_aic),
        np.zeros(n_aic),
        gamma_gksl * np.exp(-gamma_gksl * t_aic),
        n_surrogates=n_surr,
        seed=seed,
    )

    passed = bool(
        n_blp_act_num > 0.35
        and blp_ana_err < 1e-3
        and ana_err_act < 1e-7
        and ana_err_gksl < 1e-7
        and ana_err_over < 1e-7
        and max(radau_bdf_act, radau_bdf_gksl, radau_bdf_over) < 1e-7
        and min_gamma_eff_act < -0.5
        and n_blp_gksl == 0.0
        and n_blp_over == 0.0
        and min_gamma_eff_over >= -1e-12
        and tau_se_strictly_increasing
        and aic_active["triadic_coupled"]
        and (not aic_gksl["triadic_coupled"])
    )

    return {
        "axiom": "AX:NZM",
        "passed": passed,
        "params": {
            "g_active": g_active,
            "lam_active": lam_active,
            "omega_active": math.sqrt(g_active ** 2 - 0.25 * lam_active ** 2),
            "g_overdamped": g_over,
            "lam_overdamped": lam_over,
            "tau_mem_overdamped": 1.0 / lam_over,
            "gamma_gksl": gamma_gksl,
            "t_max": t_max,
        },
        "active": {
            "n_blp_numerical": n_blp_act_num,
            "n_blp_analytical": n_blp_act_ana,
            "n_blp_abs_err": blp_ana_err,
            "min_gamma_eff": min_gamma_eff_act,
            "backflow_time_fraction": backflow_fraction,
            "analytical_max_err": ana_err_act,
            "radau_vs_bdf_max_diff": radau_bdf_act,
        },
        "ablation_gksl": {
            "n_blp": n_blp_gksl,
            "analytical_max_err": ana_err_gksl,
            "radau_vs_bdf_max_diff": radau_bdf_gksl,
        },
        "ablation_positive_memory": {
            "n_blp": n_blp_over,
            "min_gamma_eff": min_gamma_eff_over,
            "analytical_max_err": ana_err_over,
            "radau_vs_bdf_max_diff": radau_bdf_over,
        },
        "bridge_ax_tau": {
            "tau_se_final": float(tau_se[-1]),
            "tau_se_strictly_increasing": tau_se_strictly_increasing,
            "min_dtau_dt": float(np.min(dtau_dt)),
        },
        "ax_aic": {
            "active": aic_active,
            "ablation_gksl": aic_gksl,
        },
        "_plot": {
            "t": t,
            "D_act": D_act,
            "D_gksl": D_gksl,
            "D_over": D_over,
            "sigma_act": sigma_act,
        },
    }


# ============================================================================
# Model 2: AX:NAF — Noise-Assisted Facilitation (2-Site Quantum Dimer + Dephasing)
# ============================================================================

def _naf_analytical_efficiency(gamma: np.ndarray, delta: float, J: float, kappa: float, gamma_loss: float) -> np.ndarray:
    """
    Exact steady-state trapping efficiency eta(gamma) = kappa * int_0^inf rho_22(t) dt
    of the 2-site Lindblad dimer with detuning Delta, hopping J, dephasing gamma,
    sink rate kappa on site 2, and radiative loss gamma_loss on both sites.

    Matches NoiseAssistedFacilitation.lean `nafEfficiency`:
        eta(gamma_tilde) = (a * gamma_tilde) / (b + c * gamma_tilde + d * gamma_tilde^2)
    where gamma_tilde = gamma + gamma_loss + kappa / 2, with unique optimum at
        gamma_tilde* = sqrt(b / d) = |Delta|  =>  gamma* = |Delta| - gamma_loss - kappa / 2.
    For Delta = 0 (barrier-free / suprathreshold), b = 0 so:
        eta(gamma) = a / (c + gamma_tilde) = eta_0 / (1 + alpha * gamma)
    matching `nafSuprathreshold` (strictly monotonically decreasing).
    """
    g_tilde = gamma + gamma_loss + 0.5 * kappa
    a = (2.0 * kappa * J * J) / (gamma_loss * (kappa + gamma_loss))
    b = delta * delta
    c = (2.0 * J * J / gamma_loss) * (1.0 + gamma_loss / (kappa + gamma_loss))
    d = 1.0
    return (a * g_tilde) / (b + c * g_tilde + d * g_tilde ** 2)


def _naf_integrate_lindblad(
    gamma: float,
    delta: float,
    J: float,
    kappa: float,
    gamma_loss: float,
    fast: bool = False,
) -> Tuple[float, float]:
    """Numerically integrate the 2-site Lindblad ODE with Radau & BDF to compute eta(gamma)."""
    g_tilde = gamma + gamma_loss + 0.5 * kappa
    jac_mat = np.array(
        [
            [-gamma_loss, 0.0, 0.0, -2.0 * J, 0.0],
            [0.0, -(kappa + gamma_loss), 0.0, 2.0 * J, 0.0],
            [0.0, 0.0, -g_tilde, -delta, 0.0],
            [J, -J, delta, -g_tilde, 0.0],
            [0.0, kappa, 0.0, 0.0, 0.0],
        ],
        dtype=float,
    )

    # State: [p1, p2, u=Re(rho12), v=Im(rho12), trapped_sink]
    def rhs(_t: float, s: np.ndarray) -> np.ndarray:
        return jac_mat @ s

    # Integration horizon long enough that remaining population exp(-gamma_loss * T) < 1e-9
    t_end = 25.0 / gamma_loss
    t_eval = np.array([0.0, t_end])
    rtol = 1e-8 if fast else 1e-10
    atol = 1e-10 if fast else 1e-12
    y_radau, max_diff = _solve_dual_integrators(
        rhs, (0.0, t_end), [1.0, 0.0, 0.0, 0.0, 0.0], t_eval, rtol=rtol, atol=atol, jac=lambda _t, _y: jac_mat
    )
    eta_num = float(y_radau[4, -1])
    return eta_num, max_diff


def run_model_2_naf(fast: bool, seed: int) -> Dict[str, Any]:
    delta = 4.0
    J = 1.0
    kappa = 1.0
    gamma_loss = 0.2
    g_offset = gamma_loss + 0.5 * kappa  # 0.7
    gamma_star_ana = delta - g_offset    # 3.3 = sqrt(b/d) - (gamma_loss + kappa/2)

    gammas = np.logspace(-2, 2.5, 160 if fast else 300)
    gammas = np.concatenate(([0.0], gammas))
    eta_sub_ana = _naf_analytical_efficiency(gammas, delta, J, kappa, gamma_loss)
    eta_supra_ana = _naf_analytical_efficiency(gammas, 0.0, J, kappa, gamma_loss)

    # Verify key points numerically via 2-site Lindblad ODE (Radau vs BDF)
    probe_gammas = [0.0, gamma_star_ana, 100.0] if fast else [0.0, 0.5, gamma_star_ana, 15.0, 100.0]
    probe_results: List[Dict[str, float]] = []
    max_ana_err = 0.0
    max_radau_bdf = 0.0
    for g_val in probe_gammas:
        eta_num, diff_rb = _naf_integrate_lindblad(g_val, delta, J, kappa, gamma_loss, fast=fast)
        eta_ex = float(_naf_analytical_efficiency(np.array([g_val]), delta, J, kappa, gamma_loss)[0])
        err = abs(eta_num - eta_ex)
        max_ana_err = max(max_ana_err, err)
        max_radau_bdf = max(max_radau_bdf, diff_rb)
        probe_results.append({
            "gamma": float(g_val),
            "eta_num": eta_num,
            "eta_ana": eta_ex,
            "abs_err": err,
        })

    # Also verify suprathreshold (Delta = 0) at gamma = 0 and gamma = gamma_star_ana
    eta_supra_0_num, diff_s0 = _naf_integrate_lindblad(0.0, 0.0, J, kappa, gamma_loss, fast=fast)
    eta_supra_opt_num, diff_s1 = _naf_integrate_lindblad(gamma_star_ana, 0.0, J, kappa, gamma_loss, fast=fast)
    eta_supra_0_ex = float(_naf_analytical_efficiency(np.array([0.0]), 0.0, J, kappa, gamma_loss)[0])
    eta_supra_opt_ex = float(_naf_analytical_efficiency(np.array([gamma_star_ana]), 0.0, J, kappa, gamma_loss)[0])
    max_ana_err = max(max_ana_err, abs(eta_supra_0_num - eta_supra_0_ex), abs(eta_supra_opt_num - eta_supra_opt_ex))
    max_radau_bdf = max(max_radau_bdf, diff_s0, diff_s1)

    eta_zero = float(eta_sub_ana[0])
    eta_opt = float(_naf_analytical_efficiency(np.array([gamma_star_ana]), delta, J, kappa, gamma_loss)[0])
    eta_zeno = float(_naf_analytical_efficiency(np.array([100.0]), delta, J, kappa, gamma_loss)[0])
    gain_ratio = eta_opt / eta_zero

    # Check strict unimodality on subthreshold curve and strict monotone decrease on suprathreshold
    idx_peak = int(np.argmax(eta_sub_ana))
    gamma_peak_grid = float(gammas[idx_peak])
    strictly_monotone_supra = bool(np.all(np.diff(eta_supra_ana) < 0.0))

    # AX:AIC check: across contextual window around gamma*, vary coupling I=J(t) and dephasing C=gamma(t)
    # vs Zeno-collapsed regime (gamma >> gamma*) where eta -> 0
    n_surr = 50 if fast else 200
    rng = np.random.default_rng(seed + 1)
    n_aic = 140 if fast else 400
    J_samples = rng.uniform(0.6, 1.4, size=n_aic)
    gamma_win = rng.uniform(0.2, 2.5, size=n_aic)  # rising facilitation arm
    E_win = _naf_analytical_efficiency(gamma_win, delta, J_samples, kappa, gamma_loss)
    aic_active = compute_triadic_aic_bits(J_samples, gamma_win, E_win, n_surrogates=n_surr, seed=seed + 1)
    # Ablation: zero coupling J=0 (no coherent bridge) -> E=0 identically
    aic_ablation = compute_triadic_aic_bits(
        np.zeros(n_aic), gamma_win, np.zeros(n_aic), n_surrogates=n_surr, seed=seed + 1
    )

    passed = bool(
        eta_opt > eta_zero * 1.5
        and eta_zeno < eta_zero * 0.5
        and abs(gamma_peak_grid - gamma_star_ana) < 0.15
        and max_ana_err < 1e-6
        and max_radau_bdf < 1e-7
        and strictly_monotone_supra
        and (eta_supra_opt_num < eta_supra_0_num)
        and aic_active["triadic_coupled"]
        and (not aic_ablation["triadic_coupled"])
    )

    return {
        "axiom": "AX:NAF",
        "passed": passed,
        "params": {
            "delta": delta,
            "J": J,
            "kappa": kappa,
            "gamma_loss": gamma_loss,
            "gamma_tilde_opt_exact": delta,
            "gamma_star_exact": gamma_star_ana,
        },
        "active": {
            "eta_at_gamma_0": eta_zero,
            "eta_at_gamma_star": eta_opt,
            "gain_ratio_opt_over_zero": gain_ratio,
            "gamma_peak_grid": gamma_peak_grid,
            "analytical_max_err": max_ana_err,
            "radau_vs_bdf_max_diff": max_radau_bdf,
            "probe_points": probe_results,
        },
        "ablations": {
            "ablation_gamma_0_eta": eta_zero,
            "ablation_zeno_gamma_100_eta": eta_zeno,
            "ablation_suprathreshold_delta_0": {
                "eta_at_gamma_0": eta_supra_0_num,
                "eta_at_gamma_star": eta_supra_opt_num,
                "strictly_monotone_decreasing": strictly_monotone_supra,
            },
        },
        "ax_aic": {
            "active": aic_active,
            "ablation_zero_coupling": aic_ablation,
        },
        "_plot": {
            "gammas": gammas,
            "eta_sub": eta_sub_ana,
            "eta_supra": eta_supra_ana,
            "gamma_star": gamma_star_ana,
            "eta_opt": eta_opt,
            "probe_gammas": [p["gamma"] for p in probe_results],
            "probe_etas": [p["eta_num"] for p in probe_results],
        },
    }


# ============================================================================
# Model 3: AX:FSW — FEC Source Substitution (1-Variable Dissipative Balance)
# ============================================================================

def _fsw_ode_steady_state(u1: float, u2: float, eta_acc: float, k1: float, k2: float, f_min: float, u_max: float, mu: float) -> float:
    """
    Exact analytical steady state B* of the 1-variable dissipative reactor ODE:
        dB/dt = [ F_eff(u1, u2, eta_acc) * (1 - u2 / u_max) - F_min - mu * B ] * B
    where F_eff = eta_acc * (k1 * u1 + k2 * u2).
    """
    f_eff = eta_acc * (k1 * u1 + k2 * u2)
    r_net = f_eff * (1.0 - u2 / u_max) - f_min
    return max(0.0, r_net) / mu


def _fsw_lean_viability(u1: float, u2: float, eta_acc: float, k1: float, k2: float, f_min: float, u_max: float) -> float:
    """Exact Lean 4 `fswViability` (FECSubstitution.lean#L80)."""
    f_eff = eta_acc * (k1 * u1 + k2 * u2)
    return max(0.0, f_eff - f_min) * max(0.0, 1.0 - u2 / u_max)


def _fsw_integrate(
    u1: float,
    u2: float,
    eta_acc: float,
    k1: float,
    k2: float,
    f_min: float,
    u_max: float,
    mu: float,
    fast: bool = False,
) -> Tuple[float, float]:
    """Integrate the 1-variable dissipative balance ODE with Radau and BDF."""
    f_eff = eta_acc * (k1 * u1 + k2 * u2)
    r_net = f_eff * (1.0 - u2 / u_max) - f_min

    def rhs(_t: float, y: np.ndarray) -> List[float]:
        b_val = y[0]
        return [(r_net - mu * b_val) * b_val]

    def jac(_t: float, y: np.ndarray) -> np.ndarray:
        return np.array([[r_net - 2.0 * mu * y[0]]], dtype=float)

    t_end = 40.0
    t_eval = np.array([0.0, t_end])
    rtol = 1e-8 if fast else 1e-10
    atol = 1e-10 if fast else 1e-12
    y_radau, max_diff = _solve_dual_integrators(rhs, (0.0, t_end), [0.2], t_eval, rtol=rtol, atol=atol, jac=jac)
    return float(y_radau[0, -1]), max_diff


def run_model_3_fsw(fast: bool, seed: int) -> Dict[str, Any]:
    k1 = 1.0
    k2 = 2.0
    f_min = 0.5
    u_max = 4.0
    mu = 1.0
    eta_acc = 1.0

    # Under u1 = 0 (primary source completely absent):
    # r_net(u2) = eta_acc * k2 * u2 * (1 - u2 / u_max) - f_min > 0
    # Roots: u_minus, u_plus = (u_max/2) * (1 -/+ sqrt(1 - 4*f_min/(eta_acc*k2*u_max)))
    disc = 1.0 - (4.0 * f_min) / (eta_acc * k2 * u_max)
    u_minus = 0.5 * u_max * (1.0 - math.sqrt(disc))
    u_plus = 0.5 * u_max * (1.0 + math.sqrt(disc))
    u_opt_exact = 0.5 * u_max
    xi_opt_exact = (u_opt_exact - u_minus) / (u_plus - u_minus)  # exact 0.5

    # Lean fswViability window [u_min_lean, u_max]
    u_min_lean = f_min / (eta_acc * k2)
    u_opt_lean = 0.5 * (u_min_lean + u_max)

    u2_grid = np.linspace(0.0, u_max * 1.15, 160 if fast else 300)
    b_ana_grid = np.array([_fsw_ode_steady_state(0.0, float(u), eta_acc, k1, k2, f_min, u_max, mu) for u in u2_grid])
    v_lean_grid = np.array([_fsw_lean_viability(0.0, float(u), eta_acc, k1, k2, f_min, u_max) for u in u2_grid])

    # Numerical ODE verification (Radau vs BDF) across active + 3 ablations
    probe_u2 = [0.0, u_opt_exact, u_max] if fast else [0.0, 0.5 * (u_minus + u_opt_exact), u_opt_exact, 0.5 * (u_opt_exact + u_plus), u_max]
    probe_results: List[Dict[str, float]] = []
    max_ana_err = 0.0
    max_radau_bdf = 0.0
    for u_val in probe_u2:
        b_num, diff_rb = _fsw_integrate(0.0, u_val, eta_acc, k1, k2, f_min, u_max, mu, fast=fast)
        b_ex = _fsw_ode_steady_state(0.0, u_val, eta_acc, k1, k2, f_min, u_max, mu)
        err = abs(b_num - b_ex)
        max_ana_err = max(max_ana_err, err)
        max_radau_bdf = max(max_radau_bdf, diff_rb)
        probe_results.append({"u2": float(u_val), "b_num": b_num, "b_ana": b_ex, "abs_err": err})

    b_opt_num = next(p["b_num"] for p in probe_results if abs(p["u2"] - u_opt_exact) < 1e-12)
    b_opt_ana = _fsw_ode_steady_state(0.0, u_opt_exact, eta_acc, k1, k2, f_min, u_max, mu)

    # 3 Mandatory Negative Ablations (all with u1 = 0):
    # (1) No source (u1 = u2 = 0)
    b_abl_no_src = next(p["b_num"] for p in probe_results if p["u2"] == 0.0)
    # (2) No electron acceptor / gradient (eta_acc = 0 at u2 = u_opt)
    b_abl_no_acc, diff_a2 = _fsw_integrate(0.0, u_opt_exact, 0.0, k1, k2, f_min, u_max, mu, fast=fast)
    # (3) Toxic/thermal overload (u2 = u_max + 0.5 >= u_max)
    b_abl_overload, diff_a3 = _fsw_integrate(0.0, u_max + 0.5, eta_acc, k1, k2, f_min, u_max, mu, fast=fast)
    max_radau_bdf = max(max_radau_bdf, diff_a2, diff_a3)

    # Foundational bridge AX:ETA (dissipative entropy production at interior optimum):
    # Total free-energy flux F_eff = maintenance F_min + overload loss + steady-state dissipation mu*(B*)^2
    f_eff_opt = eta_acc * k2 * u_opt_exact
    sigma_diss_opt = f_min + mu * (b_opt_ana ** 2)

    # AX:AIC check: inside habitable window (I=u2, C=eta_acc, E=B*) vs acceptor-ablated (eta_acc=0)
    n_surr = 50 if fast else 200
    rng = np.random.default_rng(seed + 2)
    n_aic = 140 if fast else 400
    u2_samples = rng.uniform(0.6, 1.8, size=n_aic)  # rising habitable branch
    eta_samples = rng.uniform(0.7, 1.3, size=n_aic)
    b_samples = np.array([
        _fsw_ode_steady_state(0.0, float(u), float(e), k1, k2, f_min, u_max, mu)
        for u, e in zip(u2_samples, eta_samples)
    ])
    aic_active = compute_triadic_aic_bits(u2_samples, eta_samples, b_samples, n_surrogates=n_surr, seed=seed + 2)
    aic_no_acc = compute_triadic_aic_bits(
        u2_samples, np.zeros(n_aic), np.zeros(n_aic), n_surrogates=n_surr, seed=seed + 2
    )

    passed = bool(
        b_opt_num > 1.0
        and abs(b_opt_num - b_opt_ana) < 1e-6
        and max_ana_err < 1e-6
        and max_radau_bdf < 1e-7
        and b_abl_no_src < 1e-8
        and b_abl_no_acc < 1e-8
        and b_abl_overload < 1e-8
        and abs(xi_opt_exact - 0.5) < 1e-12
        and sigma_diss_opt > f_min
        and aic_active["triadic_coupled"]
        and (not aic_no_acc["triadic_coupled"])
    )

    return {
        "axiom": "AX:FSW",
        "passed": passed,
        "params": {
            "k1": k1,
            "k2": k2,
            "F_min": f_min,
            "u_max": u_max,
            "mu": mu,
            "eta_acc": eta_acc,
            "u1_aphotic": 0.0,
        },
        "active_window": {
            "ode_window": [u_minus, u_plus],
            "lean_window": [u_min_lean, u_max],
            "u_opt_exact": u_opt_exact,
            "xi_opt_exact": xi_opt_exact,
            "u_opt_lean": u_opt_lean,
            "b_opt_numerical": b_opt_num,
            "b_opt_analytical": b_opt_ana,
            "analytical_max_err": max_ana_err,
            "radau_vs_bdf_max_diff": max_radau_bdf,
            "probe_points": probe_results,
        },
        "ablations": {
            "ablation_1_zero_sources_b_star": b_abl_no_src,
            "ablation_2_zero_acceptor_b_star": b_abl_no_acc,
            "ablation_3_overload_b_star": b_abl_overload,
        },
        "bridge_ax_eta_apc": {
            "f_eff_at_opt": f_eff_opt,
            "sigma_diss_at_opt": sigma_diss_opt,
            "apc_zero_source_flux": 0.0,
        },
        "ax_aic": {
            "active": aic_active,
            "ablation_zero_acceptor": aic_no_acc,
        },
        "_plot": {
            "u2_grid": u2_grid,
            "b_ana": b_ana_grid,
            "v_lean": v_lean_grid,
            "u_minus": u_minus,
            "u_plus": u_plus,
            "u_opt": u_opt_exact,
            "b_opt": b_opt_ana,
            "probe_u2": [p["u2"] for p in probe_results],
            "probe_b": [p["b_num"] for p in probe_results],
        },
    }


# ============================================================================
# Model 4: AX:MCG — Mixed Conjunctive Gate / Inverted-Polarity C_min
# ============================================================================

def _mcg_channels(N: np.ndarray, L: np.ndarray, n_crit: float, l_crit: float, hill_n: int) -> Tuple[np.ndarray, np.ndarray]:
    """Antitone deficit channel g_def(N) and monotone signal channel g_sig(L)."""
    g_def = 1.0 / (1.0 + (np.maximum(N, 0.0) / n_crit) ** hill_n)
    l_pos = np.maximum(L, 0.0)
    g_sig = (l_pos ** hill_n) / (l_pos ** hill_n + l_crit ** hill_n)
    return g_def, g_sig


def _mcg_integrate_response(g_and: float, g_or: float, tau_a: float = 0.5) -> Tuple[float, float, float]:
    """Integrate 2-variable linear response ODE dA_and/dt = (G_AND - A_and)/tau, dA_or/dt = (G_OR - A_or)/tau."""
    def rhs(_t: float, y: np.ndarray) -> List[float]:
        return [(g_and - y[0]) / tau_a, (g_or - y[1]) / tau_a]

    t_end = 15.0 * tau_a
    y_radau, max_diff = _solve_dual_integrators(rhs, (0.0, t_end), [0.0, 0.0], np.array([0.0, t_end]))
    return float(y_radau[0, -1]), float(y_radau[1, -1]), max_diff


def run_model_4_mcg(fast: bool, seed: int) -> Dict[str, Any]:
    n_max = 1.0
    n_crit = 0.35
    l_crit = 0.30
    hill_n = 10
    theta_act = 0.50

    n_grid_sz = 41 if fast else 81
    N_vec = np.linspace(0.0, n_max, n_grid_sz)
    L_vec = np.linspace(0.0, 1.0, n_grid_sz)
    NN, LL = np.meshgrid(N_vec, L_vec, indexing="ij")

    g_def, g_sig = _mcg_channels(NN, LL, n_crit, l_crit, hill_n)
    G_and = g_def * g_sig
    G_or = g_def + g_sig - g_def * g_sig

    # Verify T59 (`inverted_cmin_duality_iso`, MixedConjunctiveGate.lean#L231):
    # Deficit involution: N_tilde = N_max - N, N_tilde_crit = N_max - N_crit
    N_tilde = n_max - NN
    N_tilde_crit = n_max - n_crit
    involution_err = float(np.max(np.abs((n_max - N_tilde) - NN)))

    # Discrete equivalence: (N < N_crit AND L > L_crit) <=> (N_tilde > N_tilde_crit AND L > L_crit)
    # Exclude exact boundary equality to match strict `<` in Lean's mcgDiscreteAnd
    off_boundary = (np.abs(NN - n_crit) > 1e-12) & (np.abs(LL - l_crit) > 1e-12)
    lhs_discrete = (NN < n_crit) & (LL > l_crit)
    rhs_discrete = (N_tilde > N_tilde_crit) & (LL > l_crit)
    t59_exact_match_rate = float(np.mean(lhs_discrete[off_boundary] == rhs_discrete[off_boundary]))

    # Dual deficit channel g_tilde_def(N_tilde) = g_def(N_max - N_tilde) is strictly increasing in N_tilde
    nt_sorted = np.linspace(0.0, n_max, n_grid_sz)
    g_tilde_def, _ = _mcg_channels(n_max - nt_sorted, np.ones_like(nt_sorted), n_crit, l_crit, hill_n)
    dual_monotone_increasing = bool(np.all(np.diff(g_tilde_def) > 0.0))

    # False-alarm gap in healthy guard band (N >= N_crit + 0.15 AND L >= L_crit + 0.15)
    healthy_signal_mask = (NN >= n_crit + 0.15) & (LL >= l_crit + 0.15)
    fpr_and = float(np.mean(G_and[healthy_signal_mask] >= theta_act))
    fpr_or = float(np.mean(G_or[healthy_signal_mask] >= theta_act))

    # True-positive rate in active mixed quadrant guard band (N <= N_crit - 0.10 AND L >= L_crit + 0.15)
    active_quad_mask = (NN <= n_crit - 0.10) & (LL >= l_crit + 0.15)
    tpr_and = float(np.mean(G_and[active_quad_mask] >= theta_act))

    # Dual-integrator ODE verification at 3 canonical operating points:
    # Active (N=0.15 < N_crit, L=0.70 > L_crit), Healthy (N=0.80, L=0.70), Zero-signal (N=0.15, L=0.0)
    pts = {
        "active_mixed": (0.15, 0.70),
        "ablation_healthy": (0.80, 0.70),
        "ablation_zero_signal": (0.15, 0.0),
    }
    ode_checks: Dict[str, Dict[str, float]] = {}
    max_ana_err = 0.0
    max_radau_bdf = 0.0
    for name, (nv, lv) in pts.items():
        gd, gs = _mcg_channels(np.array([nv]), np.array([lv]), n_crit, l_crit, hill_n)
        ga_ex = float(gd[0] * gs[0])
        go_ex = float(gd[0] + gs[0] - gd[0] * gs[0])
        a_and_num, a_or_num, diff_rb = _mcg_integrate_response(ga_ex, go_ex)
        err = max(abs(a_and_num - ga_ex), abs(a_or_num - go_ex))
        max_ana_err = max(max_ana_err, err)
        max_radau_bdf = max(max_radau_bdf, diff_rb)
        ode_checks[name] = {
            "N": nv,
            "L": lv,
            "G_AND_exact": ga_ex,
            "G_AND_ode": a_and_num,
            "G_OR_exact": go_ex,
            "G_OR_ode": a_or_num,
            "abs_err": err,
        }

    # AX:AIC check: active mixed transition (N varies across N_crit, L varies across L_crit)
    # vs healthy tissue (N in [0.75, 0.95] >> N_crit) and zero-signal (L = 0) with 1e-3 obs floor
    n_surr = 50 if fast else 200
    rng = np.random.default_rng(seed + 3)
    n_aic = 140 if fast else 400
    obs_floor = rng.normal(0.0, 1e-3, size=n_aic)

    N_act_s = rng.uniform(0.15, 0.50, size=n_aic)
    L_act_s = rng.uniform(0.15, 0.50, size=n_aic)
    gd_s, gs_s = _mcg_channels(N_act_s, L_act_s, n_crit, l_crit, hill_n)
    E_act_s = gd_s * gs_s + obs_floor
    aic_active = compute_triadic_aic_bits(L_act_s, n_max - N_act_s, E_act_s, n_surrogates=n_surr, seed=seed + 3)

    N_hlth_s = rng.uniform(0.75, 0.95, size=n_aic)
    gd_h, gs_h = _mcg_channels(N_hlth_s, L_act_s, n_crit, l_crit, hill_n)
    E_hlth_s = gd_h * gs_h + rng.normal(0.0, 1e-3, size=n_aic)
    aic_healthy = compute_triadic_aic_bits(L_act_s, n_max - N_hlth_s, E_hlth_s, n_surrogates=n_surr, seed=seed + 3)

    aic_zero_sig = compute_triadic_aic_bits(
        np.zeros(n_aic), n_max - N_act_s, np.zeros(n_aic), n_surrogates=n_surr, seed=seed + 3
    )

    passed = bool(
        involution_err < 1e-15
        and t59_exact_match_rate == 1.0
        and dual_monotone_increasing
        and tpr_and == 1.0
        and fpr_and == 0.0
        and fpr_or == 1.0
        and ode_checks["active_mixed"]["G_AND_exact"] > 0.95
        and ode_checks["ablation_healthy"]["G_AND_exact"] < 1e-3
        and ode_checks["ablation_zero_signal"]["G_AND_exact"] == 0.0
        and max_ana_err < 1e-5
        and max_radau_bdf < 1e-7
        and aic_active["triadic_coupled"]
        and (not aic_healthy["triadic_coupled"])
        and (not aic_zero_sig["triadic_coupled"])
    )

    return {
        "axiom": "AX:MCG",
        "passed": passed,
        "params": {
            "N_max": n_max,
            "N_crit": n_crit,
            "N_tilde_crit": n_max - n_crit,
            "L_crit": l_crit,
            "hill_n": hill_n,
            "theta_act": theta_act,
        },
        "t59_duality_check": {
            "involution_max_err": involution_err,
            "discrete_equivalence_rate": t59_exact_match_rate,
            "dual_channel_monotone_increasing": dual_monotone_increasing,
        },
        "false_alarm_gap": {
            "tpr_and_active_quadrant": tpr_and,
            "fpr_and_healthy_guard_band": fpr_and,
            "fpr_or_healthy_guard_band": fpr_or,
            "delta_fpr_pp": (fpr_or - fpr_and) * 100.0,
        },
        "ode_operating_points": ode_checks,
        "analytical_max_err": max_ana_err,
        "radau_vs_bdf_max_diff": max_radau_bdf,
        "ax_aic": {
            "active": aic_active,
            "ablation_healthy": aic_healthy,
            "ablation_zero_signal": aic_zero_sig,
        },
        "_plot": {
            "N_vec": N_vec,
            "L_vec": L_vec,
            "G_and": G_and,
            "G_or": G_or,
            "n_crit": n_crit,
            "l_crit": l_crit,
        },
    }


# ============================================================================
# 4-Panel Diagnostic Figure (Zero Overlaps)
# ============================================================================

def render_4panel_figure(
    res_nzm: Dict[str, Any],
    res_naf: Dict[str, Any],
    res_fsw: Dict[str, Any],
    res_mcg: Dict[str, Any],
    out_png: Path,
    dpi: int = 150,
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.6), dpi=dpi)
    fig.suptitle(
        "ECIT v4 Secondary Axioms — Minimal Hand-Verifiable Toy Models (exp31 / IDEA-033)",
        fontsize=13.5,
        fontweight="bold",
        y=0.985,
    )

    # Panel A: AX:NZM
    ax = axes[0, 0]
    p1 = res_nzm["_plot"]
    ax.plot(p1["t"], p1["D_act"], color="#1f77b4", lw=2.2, label=f"Active (2g > λ): N_BLP = {res_nzm['active']['n_blp_numerical']:.3f}")
    ax.plot(p1["t"], p1["D_over"], color="#ff7f0e", lw=1.9, ls="--", label="Overdamped K>0: N_BLP = 0.000")
    ax.plot(p1["t"], p1["D_gksl"], color="#7f7f7f", lw=1.7, ls=":", label="GKSL Markovian: N_BLP = 0.000")
    # Shade backflow windows where sigma_act > 0
    ax.fill_between(p1["t"], 0.0, p1["D_act"], where=(p1["sigma_act"] > 0.0), color="#1f77b4", alpha=0.16, label="Backflow (γ_eff < 0)")
    ax.set_title("(A) AX:NZM — 2-Mode Non-Markovian Memory", fontsize=11, fontweight="bold")
    ax.set_xlabel("Time t", fontsize=10)
    ax.set_ylabel("Distinguishability D(t) = |x(t)|", fontsize=10)
    ax.set_ylim(-0.03, 1.08)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=8.3, framealpha=0.92)

    # Panel B: AX:NAF
    ax = axes[0, 1]
    p2 = res_naf["_plot"]
    ax.semilogx(p2["gammas"][1:], p2["eta_sub"][1:], color="#2ca02c", lw=2.3, label=f"Subthreshold (Δ=4): η*={p2['eta_opt']:.3f}")
    ax.semilogx(p2["gammas"][1:], p2["eta_supra"][1:], color="#d62728", lw=1.9, ls="--", label="Suprathreshold (Δ=0): monotone ↓")
    ax.scatter(
        [g for g in p2["probe_gammas"] if g > 0],
        [e for g, e in zip(p2["probe_gammas"], p2["probe_etas"]) if g > 0],
        color="#111111",
        s=34,
        zorder=5,
        label="Lindblad ODE (Radau/BDF)",
    )
    ax.axvline(p2["gamma_star"], color="#2ca02c", ls=":", lw=1.4, alpha=0.8)
    ax.annotate(
        f"γ* = {p2['gamma_star']:.2f}\n(gain {res_naf['active']['gain_ratio_opt_over_zero']:.2f}x)",
        xy=(p2["gamma_star"], p2["eta_opt"]),
        xytext=(p2["gamma_star"] * 3.8, p2["eta_opt"] + 0.22),
        arrowprops=dict(arrowstyle="->", color="#2ca02c", lw=1.2),
        fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#2ca02c", alpha=0.92),
    )
    ax.set_title("(B) AX:NAF — 2-Site Dimer Noise Facilitation", fontsize=11, fontweight="bold")
    ax.set_xlabel("Dephasing noise rate γ (log scale)", fontsize=10)
    ax.set_ylabel("Transfer efficiency η(γ)", fontsize=10)
    ax.set_ylim(-0.02, 0.92)
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="lower left", fontsize=8.3, framealpha=0.92)

    # Panel C: AX:FSW
    ax = axes[1, 0]
    p3 = res_fsw["_plot"]
    ax.plot(p3["u2_grid"], p3["b_ana"], color="#9467bd", lw=2.3, label="ODE steady state B*(u₂) [u₁=0]")
    ax.scatter(p3["probe_u2"], p3["probe_b"], color="#111111", s=34, zorder=5, label="ODE Radau/BDF checks")
    ax.axvspan(p3["u_minus"], p3["u_plus"], color="#9467bd", alpha=0.12, label=f"Habitable window [{p3['u_minus']:.2f}, {p3['u_plus']:.2f}]")
    ax.axhline(0.0, color="#555555", lw=0.9)
    ax.axvline(p3["u_opt"], color="#9467bd", ls=":", lw=1.4)
    ax.annotate(
        f"u_opt = {p3['u_opt']:.2f} (ξ=0.50)\nB* = {p3['b_opt']:.2f}",
        xy=(p3["u_opt"], p3["b_opt"]),
        xytext=(p3["u_opt"], p3["b_opt"] * 0.45),
        ha="center",
        arrowprops=dict(arrowstyle="->", color="#9467bd", lw=1.2),
        fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#9467bd", alpha=0.92),
    )
    ax.text(
        0.04,
        0.93,
        "Ablations (B* = 0):\n• u₁=u₂=0\n• η_acc=0\n• u₂ ≥ u_max=4.0",
        transform=ax.transAxes,
        va="top",
        fontsize=8.2,
        bbox=dict(boxstyle="round,pad=0.28", fc="#f8f8f8", ec="#cccccc"),
    )
    ax.set_title("(C) AX:FSW — Bounded Aphotic Habitable Window", fontsize=11, fontweight="bold")
    ax.set_xlabel("Substitute source flux u₂ (primary u₁ = 0)", fontsize=10)
    ax.set_ylabel("Viability / Biomass B*(u₂)", fontsize=10)
    ax.set_ylim(-0.08, p3["b_opt"] * 1.22)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=8.1, framealpha=0.92)

    # Panel D: AX:MCG
    ax = axes[1, 1]
    p4 = res_mcg["_plot"]
    im = ax.imshow(
        p4["G_and"].T,
        origin="lower",
        extent=[0.0, 1.0, 0.0, 1.0],
        aspect="auto",
        cmap="viridis",
        vmin=0.0,
        vmax=1.0,
    )
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cbar.set_label("G_AND(N, L)", fontsize=9)
    ax.axvline(p4["n_crit"], color="white", ls="--", lw=1.5)
    ax.axhline(p4["l_crit"], color="white", ls="--", lw=1.5)
    ax.text(
        0.175,
        0.72,
        "ACTIVE\nN < N_crit\n& L > L_crit\nTPR=100%",
        color="black",
        ha="center",
        va="center",
        fontsize=8.3,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.25", fc="#fff8cc", ec="#444444", alpha=0.92),
    )
    ax.text(
        0.69,
        0.72,
        "HEALTHY GUARD\nAND FPR = 0%\nOR  FPR = 100%",
        color="white",
        ha="center",
        va="center",
        fontsize=8.3,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.25", fc="#222222", ec="white", alpha=0.82),
    )
    ax.text(
        0.50,
        0.14,
        "ZERO SIGNAL (L ≤ L_crit): G_AND = 0",
        color="white",
        ha="center",
        va="center",
        fontsize=8.2,
        bbox=dict(boxstyle="round,pad=0.22", fc="#222222", ec="none", alpha=0.72),
    )
    ax.set_title("(D) AX:MCG — Mixed Conjunctive Gate & T59 Duality", fontsize=11, fontweight="bold")
    ax.set_xlabel("Integrity N  (dual deficit Ñ = 1 − N)", fontsize=10)
    ax.set_ylabel("Diffusive signal L", fontsize=10)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.955], h_pad=2.2, w_pad=2.0)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)


def _strip_plot_data(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if k != "_plot"}


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT exp31: 4 minimal toy models for v4 secondary axioms.")
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s).")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed.")
    parser.add_argument(
        "--json-out",
        default=str(REPO_ROOT / "outlet" / "exp31_v4_axioms_toy_models.json"),
        help="Output JSON summary path.",
    )
    parser.add_argument(
        "--png-out",
        default=str(REPO_ROOT / "experiments" / "exp31_v4_axioms_toy_models.png"),
        help="Output 4-panel diagnostic PNG path.",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    res_nzm = run_model_1_nzm(fast=args.fast, seed=args.seed)
    res_naf = run_model_2_naf(fast=args.fast, seed=args.seed)
    res_fsw = run_model_3_fsw(fast=args.fast, seed=args.seed)
    res_mcg = run_model_4_mcg(fast=args.fast, seed=args.seed)

    out_png = Path(args.png_out)
    if not args.fast:
        render_4panel_figure(res_nzm, res_naf, res_fsw, res_mcg, out_png, dpi=150)
    elapsed_s = time.perf_counter() - t0

    all_passed = bool(res_nzm["passed"] and res_naf["passed"] and res_fsw["passed"] and res_mcg["passed"])
    payload: Dict[str, Any] = {
        "experiment_id": "exp31_v4_axioms_toy_models",
        "idea_id": "IDEA-033",
        "mode": "fast" if args.fast else "full",
        "seed": args.seed,
        "verdict": "PASS" if all_passed else "FAIL",
        "models": {
            "AX:NZM": _strip_plot_data(res_nzm),
            "AX:NAF": _strip_plot_data(res_naf),
            "AX:FSW": _strip_plot_data(res_fsw),
            "AX:MCG": _strip_plot_data(res_mcg),
        },
    }

    out_json = Path(args.json_out)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=" * 76)
    print(f"ECIT exp31 (IDEA-033) | mode={payload['mode']} | seed={args.seed} | runtime={elapsed_s:.3f}s")
    print("=" * 76)
    print(
        f"[1] AX:NZM | PASS={res_nzm['passed']} | N_BLP(num/ana)={res_nzm['active']['n_blp_numerical']:.6f}/"
        f"{res_nzm['active']['n_blp_analytical']:.6f} | min_gamma_eff={res_nzm['active']['min_gamma_eff']:.3f} | "
        f"GKSL={res_nzm['ablation_gksl']['n_blp']:.1f} | Overdamped(K>0)={res_nzm['ablation_positive_memory']['n_blp']:.1f} | "
        f"AIC(act/abl)={res_nzm['ax_aic']['active']['excess_bits']:.3f}/{res_nzm['ax_aic']['ablation_gksl']['excess_bits']:.3f} bits"
    )
    print(
        f"[2] AX:NAF | PASS={res_naf['passed']} | eta(0)={res_naf['active']['eta_at_gamma_0']:.5f} -> "
        f"eta(gamma*={res_naf['params']['gamma_star_exact']:.2f})={res_naf['active']['eta_at_gamma_star']:.5f} "
        f"({res_naf['active']['gain_ratio_opt_over_zero']:.2f}x) | Zeno(100)={res_naf['ablations']['ablation_zeno_gamma_100_eta']:.5f} | "
        f"Supra(Delta=0) monotone_down={res_naf['ablations']['ablation_suprathreshold_delta_0']['strictly_monotone_decreasing']} | "
        f"AIC={res_naf['ax_aic']['active']['excess_bits']:.3f} bits"
    )
    print(
        f"[3] AX:FSW | PASS={res_fsw['passed']} | Window=[{res_fsw['active_window']['ode_window'][0]:.4f}, "
        f"{res_fsw['active_window']['ode_window'][1]:.4f}] | u_opt={res_fsw['active_window']['u_opt_exact']:.2f} "
        f"(xi={res_fsw['active_window']['xi_opt_exact']:.2f}) | B*={res_fsw['active_window']['b_opt_numerical']:.5f} | "
        f"Abl(u=0/acc=0/ov)={res_fsw['ablations']['ablation_1_zero_sources_b_star']:.2e}/"
        f"{res_fsw['ablations']['ablation_2_zero_acceptor_b_star']:.2e}/"
        f"{res_fsw['ablations']['ablation_3_overload_b_star']:.2e} | "
        f"AIC={res_fsw['ax_aic']['active']['excess_bits']:.3f} bits"
    )
    print(
        f"[4] AX:MCG | PASS={res_mcg['passed']} | T59_match={res_mcg['t59_duality_check']['discrete_equivalence_rate']*100:.1f}% "
        f"(inv_err={res_mcg['t59_duality_check']['involution_max_err']:.1e}) | "
        f"Healthy FPR AND={res_mcg['false_alarm_gap']['fpr_and_healthy_guard_band']*100:.1f}% vs "
        f"OR={res_mcg['false_alarm_gap']['fpr_or_healthy_guard_band']*100:.1f}% | "
        f"Abl(hlth/L=0)={res_mcg['ode_operating_points']['ablation_healthy']['G_AND_exact']:.2e}/"
        f"{res_mcg['ode_operating_points']['ablation_zero_signal']['G_AND_exact']:.1f} | "
        f"AIC(act/hlth/L=0)={res_mcg['ax_aic']['active']['triadic_coupled']}/"
        f"{res_mcg['ax_aic']['ablation_healthy']['triadic_coupled']}/"
        f"{res_mcg['ax_aic']['ablation_zero_signal']['triadic_coupled']}"
    )
    print(f"VERDICT: {payload['verdict']} | JSON: {out_json} | PNG: {out_png}")

    if not all_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
