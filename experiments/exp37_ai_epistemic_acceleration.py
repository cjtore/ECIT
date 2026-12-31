#!/usr/bin/env python3
"""
EXP-37 (IDEA-040, Track H): Operational Analysis of AI Epistemic Acceleration
(2024-2026) and the Human Verification Gap via phi(t), psi(t), and R(t).

Anti-teleological model selection and dynamical audit comparing three rival
hypotheses on a curated, auditable 2024-2026 monthly proxy timeline
(`experiments/data/ai_epistemic_timeline_2024_2026.json`):

  Operational variables:
    - phi(t): internal generative/computational capability index (compute scale
      + scientific/reasoning benchmark frontier).
    - psi(t): external AI-assisted scientific/technical output flux (preprints +
      technical proposals).
    - R(t):   effective human/institutional verification & epistemic retention
      capacity, with verification gap Delta_V(t) = max(0, psi(t) - R(t)).

  Rival dynamical hypotheses (adjudicated via AIC, BIC, strict temporal holdout
  RMSE, and rolling-origin OOS RMSE):
    1. Hyperbolic finite-time singularity: y(t) = y0 + A * (t_c - t)^(-alpha)
    2. Bounded logistic S-curve (AX:FSW + AX:PCP): y(t) = y_min + (K - y_min) / (1 + exp(-r*(t - t0)))
    3. Coupled ODE system with verification bottleneck & automated formal
       verification substitution (AX:FSW acceptor substitution, Lean 4 / TEEA),
       integrated with dual stiff solvers (Radau vs BDF) for convergence audit.

  AX:AIC triadic coupling (compute_triadic_aic_bits, 200 circular-shift
  surrogates, seed=42, SI unit-invariance check < 1e-12).

  Mandatory negative ablations & sensitivity audit:
    - Ablation 1: Temporal permutation of the series (destroys trend, model
      selection advantage, and AX:AIC coupling).
    - Ablation 2: Verification bottleneck turned off (lambda_deg = 0,
      unconstrained human tracking -> eliminates R(t) degradation and Delta_V).
    - Ablation 3: Automated formal verification substitution turned off
      (AX:FSW eta_auto = 0 -> R(t) collapses under sustained acceleration).
    - Sensitivity: Leave-one-proxy-out check verifying model-ranking stability.

Usage:
  python experiments/exp37_ai_epistemic_acceleration.py --fast
  python experiments/exp37_ai_epistemic_acceleration.py
  python experiments/exp37_ai_epistemic_acceleration.py --check-parity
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
from scipy.optimize import least_squares

# Ensure sibling import of ecit_metrics works from any working directory
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ecit_metrics import compute_triadic_aic_bits


REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_DATA_PATH = SCRIPT_DIR / "data" / "ai_epistemic_timeline_2024_2026.json"
DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp37_ai_epistemic_acceleration.json"
DEFAULT_FIG_OUT = REPO_ROOT / "outlet" / "exp37_ai_epistemic_acceleration.png"

SEED = 42
TRAIN_END_IDX = 19  # Months 0..18 (2024-01 .. 2025-07) train; 19..26 (2025-08 .. 2026-03) holdout


# =============================================================================
# Data loading & proxy construction
# =============================================================================

def load_timeline(
    data_path: Path,
    drop_proxy: str | None = None,
) -> Dict[str, Any]:
    """Load curated 2024-2026 timeline and compute phi, psi, R, Delta_V."""
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    recs = raw["records"]
    t = np.array([float(r["t_month"]) for r in recs], dtype=float)
    dates = [str(r["date"]) for r in recs]

    comp = np.array([float(r["compute_scale_norm"]) for r in recs], dtype=float)
    bench = np.array([float(r["reasoning_benchmark_index"]) for r in recs], dtype=float)
    arxiv = np.array([float(r["arxiv_ai_cs_volume_index"]) for r in recs], dtype=float)
    props = np.array([float(r["ai_assisted_proposals_index"]) for r in recs], dtype=float)
    r_hum = np.array([float(r["human_review_throughput_index"]) for r in recs], dtype=float)
    u_auto = np.array([float(r["formal_auto_verification_share"]) for r in recs], dtype=float)
    r_obs = np.array([float(r["R_verification_capacity"]) for r in recs], dtype=float)

    if drop_proxy == "compute":
        phi = bench.copy()
    elif drop_proxy == "benchmarks":
        phi = comp.copy()
    else:
        phi = 0.5 * (comp + bench)

    if drop_proxy == "arxiv":
        psi = props.copy()
    elif drop_proxy == "proposals":
        psi = arxiv.copy()
    else:
        psi = 0.5 * (arxiv + props)

    delta_v = np.maximum(0.0, psi - r_obs)
    n_anchors = sum(1 for r in recs if r["provenance_type"] == "documented_anchor")
    n_interp = len(recs) - n_anchors

    return {
        "meta": {
            "dataset_id": raw["dataset_id"],
            "version": raw["version"],
            "time_span": raw["time_span"],
            "n_points": len(recs),
            "n_documented_anchors": n_anchors,
            "n_operational_interpolated": n_interp,
        },
        "t": t,
        "dates": dates,
        "phi": phi,
        "psi": psi,
        "r_hum": r_hum,
        "u_auto": u_auto,
        "R": r_obs,
        "delta_v": delta_v,
    }


# =============================================================================
# Information criteria & error metrics
# =============================================================================

def compute_aic_bic(y_true: np.ndarray, y_pred: np.ndarray, k_params: int) -> Dict[str, float]:
    """Gaussian log-likelihood AIC, AICc, BIC, RMSE, and R^2."""
    resid = y_true - y_pred
    n = int(y_true.size)
    rss = float(np.sum(resid ** 2))
    sigma2 = max(rss / float(n), 1e-15)
    log_lik = -0.5 * n * (math.log(2.0 * math.pi * sigma2) + 1.0)
    # Include variance parameter sigma^2 in k_eff = k_params + 1
    k_eff = k_params + 1
    aic = 2.0 * k_eff - 2.0 * log_lik
    aicc = aic + (2.0 * k_eff * (k_eff + 1.0)) / max(float(n - k_eff - 1), 1.0)
    bic = k_eff * math.log(float(n)) - 2.0 * log_lik
    rmse = math.sqrt(rss / float(n))
    ss_tot = float(np.sum((y_true - float(np.mean(y_true))) ** 2))
    r2 = 1.0 - rss / ss_tot if ss_tot > 1e-15 else 0.0
    return {
        "n": n,
        "k_params": k_params,
        "rss": rss,
        "rmse": rmse,
        "r2": r2,
        "aic": aic,
        "aicc": aicc,
        "bic": bic,
    }


# =============================================================================
# Model 1: Hyperbolic Finite-Time Singularity
# =============================================================================

def hyperbolic_predict(t: np.ndarray, params: np.ndarray) -> np.ndarray:
    """y(t) = y0 + A * (t_c - t)^(-alpha), safely guarded for t >= t_c."""
    y0, amp, t_c, alpha = params
    dt = np.maximum(t_c - t, 1e-3)
    return y0 + amp * np.power(dt, -alpha)


def fit_hyperbolic(
    t_train: np.ndarray,
    y_train: np.ndarray,
    t_max_eval: float,
    fast: bool = False,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Fit hyperbolic finite-time singularity on training split."""
    t_end = float(np.max(t_train))
    # Lower bound on t_c slightly beyond max evaluation time to avoid literal NaN/inf
    # while still allowing steep near-singular acceleration inside holdout.
    tc_lo = max(t_end + 1.0, t_max_eval + 0.5)
    tc_hi = 180.0

    best_res = None
    inits = (
        [[0.4, 15.0, tc_lo + 8.0, 0.8]]
        if fast
        else [
            [0.4, 15.0, tc_lo + 8.0, 0.8],
            [0.2, 40.0, tc_lo + 15.0, 1.1],
            [0.6, 8.0, tc_lo + 25.0, 0.6],
        ]
    )
    lb = np.array([-10.0, 1e-4, tc_lo, 0.05], dtype=float)
    ub = np.array([2.0, 1e4, tc_hi, 3.0], dtype=float)

    for x0 in inits:
        x0_clipped = np.clip(np.array(x0, dtype=float), lb + 1e-6, ub - 1e-6)
        res = least_squares(
            lambda p: hyperbolic_predict(t_train, p) - y_train,
            x0_clipped,
            bounds=(lb, ub),
            max_nfev=200 if fast else 800,
        )
        if best_res is None or res.cost < best_res.cost:
            best_res = res

    assert best_res is not None
    p = best_res.x
    return p, {
        "y0": float(p[0]),
        "A": float(p[1]),
        "t_c_months": float(p[2]),
        "alpha": float(p[3]),
        "k_params": 4,
    }


# =============================================================================
# Model 2: Physically/Energetically Bounded Logistic S-Curve (AX:FSW + AX:PCP)
# =============================================================================

def logistic_predict(t: np.ndarray, params: np.ndarray) -> np.ndarray:
    """y(t) = y_min + (K - y_min) / (1 + exp(-r * (t - t0)))."""
    y_min, cap_k, rate, t0 = params
    z = np.clip(-rate * (t - t0), -60.0, 60.0)
    return y_min + (cap_k - y_min) / (1.0 + np.exp(z))


def fit_logistic(t_train: np.ndarray, y_train: np.ndarray) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Fit bounded logistic S-curve on training split."""
    y_lo = float(np.min(y_train))
    y_hi = float(np.max(y_train))
    lb = np.array([0.0, max(y_hi * 0.9, 1.05), 0.02, -10.0], dtype=float)
    ub = np.array([max(y_lo * 1.05, 1.0), 4.5, 1.0, 40.0], dtype=float)

    best_res = None
    inits = [
        [max(0.5, y_lo * 0.75), y_hi * 1.20, 0.18, 9.0],
        [max(0.2, y_lo * 0.50), y_hi * 1.35, 0.14, 11.0],
        [0.65, 2.25, 0.20, 10.0],
    ]
    for x0 in inits:
        x0_clipped = np.clip(np.array(x0, dtype=float), lb + 1e-6, ub - 1e-6)
        res = least_squares(
            lambda p: logistic_predict(t_train, p) - y_train,
            x0_clipped,
            bounds=(lb, ub),
            max_nfev=4000,
        )
        if best_res is None or res.cost < best_res.cost:
            best_res = res

    assert best_res is not None
    p = best_res.x
    return p, {
        "y_min": float(p[0]),
        "K_ceiling": float(p[1]),
        "r_growth": float(p[2]),
        "t0_inflection_months": float(p[3]),
        "k_params": 4,
    }


# =============================================================================
# Model 3: Coupled ODE System with Verification Bottleneck & AX:FSW Substitution
# =============================================================================

def _make_forcing_functions(
    t_obs: np.ndarray,
    r_hum_obs: np.ndarray,
    u_auto_obs: np.ndarray,
) -> Tuple[Any, Any]:
    """Smooth piecewise-linear + bounded institutional/formal extrapolation curves."""
    slope_hum = float((r_hum_obs[-1] - r_hum_obs[0]) / max(t_obs[-1] - t_obs[0], 1.0))
    slope_auto = float((u_auto_obs[-1] - u_auto_obs[0]) / max(t_obs[-1] - t_obs[0], 1.0))
    r_hum_cap = 1.18  # Finite qualified human reviewer pool ceiling

    def r_hum_fn(t_val: float) -> float:
        if t_val <= t_obs[-1]:
            return float(np.interp(t_val, t_obs, r_hum_obs))
        dt = t_val - float(t_obs[-1])
        return float(r_hum_obs[-1] + (r_hum_cap - r_hum_obs[-1]) * (1.0 - math.exp(-slope_hum * dt / max(r_hum_cap - r_hum_obs[-1], 1e-3))))

    def u_auto_fn(t_val: float) -> float:
        if t_val <= t_obs[-1]:
            return float(np.interp(t_val, t_obs, u_auto_obs))
        # Pure linear extrapolation of observed adoption trend, capped at 0.70
        return float(min(0.70, u_auto_obs[-1] + slope_auto * (t_val - float(t_obs[-1]))))

    return r_hum_fn, u_auto_fn


def _rk4_coupled_ode(
    t_eval: np.ndarray,
    y0: Tuple[float, float, float],
    params: Dict[str, float],
    r_hum_arr: np.ndarray,
    u_auto_arr: np.ndarray,
    substeps: int = 4,
) -> np.ndarray:
    """Fast deterministic RK4 integrator used inside least-squares fitting."""
    r_phi = params["r_phi"]
    k_phi = params["K_phi"]
    beta_psi = params["beta_psi"]
    k_psi = params["K_psi"]
    delta_psi = params["delta_psi"]
    psi_base = params["psi_base"]
    kappa_r = params["kappa_R"]
    eta_auto = params["eta_auto"]
    k_v = params["K_v"]
    lam_deg = params["lambda_deg"]

    n = len(t_eval)
    out = np.empty((3, n), dtype=float)
    phi_s, psi_s, r_s = float(y0[0]), float(y0[1]), float(y0[2])
    out[:, 0] = (phi_s, psi_s, r_s)

    def deriv(ph: float, ps: float, rr: float, rh: float, ua: float) -> Tuple[float, float, float]:
        ph_c = max(ph, 1e-6)
        ps_c = max(ps, 1e-6)
        rr_c = max(rr, 1e-6)
        dph = r_phi * ph_c * (1.0 - ph_c / k_phi)
        dps = beta_psi * ph_c * (1.0 - ps_c / k_psi) - delta_psi * (ps_c - psi_base)
        dv = ps_c - rr_c if ps_c > rr_c else 0.0
        ov = (dv * dv) / (1.0 + dv * dv)
        drr = kappa_r * (rh - rr_c) + eta_auto * ua * (ps_c / (1.0 + ps_c / k_v)) - lam_deg * ov * rr_c
        return dph, dps, drr

    for i in range(n - 1):
        dt = float(t_eval[i + 1] - t_eval[i]) / float(substeps)
        rh0, rh1 = float(r_hum_arr[i]), float(r_hum_arr[i + 1])
        ua0, ua1 = float(u_auto_arr[i]), float(u_auto_arr[i + 1])
        for s in range(substeps):
            f0 = s / float(substeps)
            fm = (s + 0.5) / float(substeps)
            f1 = (s + 1.0) / float(substeps)
            rh_a, rh_m, rh_b = rh0 + (rh1 - rh0) * f0, rh0 + (rh1 - rh0) * fm, rh0 + (rh1 - rh0) * f1
            ua_a, ua_m, ua_b = ua0 + (ua1 - ua0) * f0, ua0 + (ua1 - ua0) * fm, ua0 + (ua1 - ua0) * f1

            k1 = deriv(phi_s, psi_s, r_s, rh_a, ua_a)
            k2 = deriv(phi_s + 0.5 * dt * k1[0], psi_s + 0.5 * dt * k1[1], r_s + 0.5 * dt * k1[2], rh_m, ua_m)
            k3 = deriv(phi_s + 0.5 * dt * k2[0], psi_s + 0.5 * dt * k2[1], r_s + 0.5 * dt * k2[2], rh_m, ua_m)
            k4 = deriv(phi_s + dt * k3[0], psi_s + dt * k3[1], r_s + dt * k3[2], rh_b, ua_b)

            phi_s += (dt / 6.0) * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0])
            psi_s += (dt / 6.0) * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1])
            r_s += (dt / 6.0) * (k1[2] + 2.0 * k2[2] + 2.0 * k3[2] + k4[2])
        out[:, i + 1] = (phi_s, psi_s, r_s)
    return out


def integrate_coupled_ode(
    t_eval: np.ndarray,
    y0: Tuple[float, float, float],
    params: Dict[str, float],
    r_hum_fn: Any,
    u_auto_fn: Any,
    method: str = "Radau",
    fluct_amp: float = 0.0,
    unconstrained_capacity: bool = False,
) -> np.ndarray:
    """
    Integrate the 3-state ECIT epistemic acceleration ODE system:
      dphi/dt = r_phi * phi * (1 - phi / K_phi) * mod_phi(t)
      dpsi/dt = beta_psi * phi * (1 - psi / K_psi) * mod_phi(t) - delta_psi * (psi - psi_base)
      dR/dt   = kappa_R * (R_target(t) - R)
                + eta_auto * u_auto_eff(t) * (psi / (1 + psi / K_v))
                - lambda_deg * (Delta_V^2 / (1 + Delta_V^2)) * R
    where Delta_V = max(0, psi - R).
    """
    r_phi = params["r_phi"]
    k_phi = params["K_phi"]
    beta_psi = params["beta_psi"]
    k_psi = params["K_psi"]
    delta_psi = params["delta_psi"]
    psi_base = params["psi_base"]
    kappa_r = params["kappa_R"]
    eta_auto = params["eta_auto"]
    k_v = params["K_v"]
    lam_deg = 0.0 if unconstrained_capacity else params["lambda_deg"]

    def rhs(t_val: float, state: np.ndarray) -> List[float]:
        phi_s = max(float(state[0]), 1e-6)
        psi_s = max(float(state[1]), 1e-6)
        r_s = max(float(state[2]), 1e-6)

        if fluct_amp > 0.0:
            # Incommensurate multi-frequency release & audit waves (no periodic circular aliasing)
            w_phi = 1.0 + fluct_amp * (
                0.55 * math.sin(1.37 * t_val) + 0.45 * math.cos(2.71 * t_val + 0.6)
            )
            w_auto = 1.0 + fluct_amp * (
                0.55 * math.sin(1.93 * t_val + 1.1) + 0.45 * math.cos(3.14 * t_val + 0.2)
            )
        else:
            w_phi = 1.0
            w_auto = 1.0

        dphi = r_phi * phi_s * (1.0 - phi_s / k_phi) * w_phi
        dpsi = beta_psi * phi_s * (1.0 - psi_s / k_psi) * w_phi - delta_psi * (psi_s - psi_base)

        if unconstrained_capacity:
            # Ablation 2b: structural capacity ceiling removed (instantaneous tracking of psi)
            r_target = max(r_hum_fn(t_val), psi_s)
            dr = 4.0 * kappa_r * (r_target - r_s)
        else:
            delta_v = max(0.0, psi_s - r_s)
            overload = (delta_v * delta_v) / (1.0 + delta_v * delta_v)
            auto_boost = eta_auto * (u_auto_fn(t_val) * w_auto) * (psi_s / (1.0 + psi_s / k_v))
            dr = kappa_r * (r_hum_fn(t_val) - r_s) + auto_boost - lam_deg * overload * r_s

        return [dphi, dpsi, dr]

    sol = solve_ivp(
        rhs,
        (float(t_eval[0]), float(t_eval[-1])),
        list(y0),
        method=method,
        t_eval=t_eval,
        rtol=1e-9,
        atol=1e-11,
    )
    if not sol.success:
        raise RuntimeError(f"ODE solver {method} failed: {sol.message}")
    return sol.y  # shape (3, len(t_eval))


def fit_coupled_ode(
    t_train: np.ndarray,
    phi_train: np.ndarray,
    psi_train: np.ndarray,
    r_train: np.ndarray,
    r_hum_fn: Any,
    u_auto_fn: Any,
    fast: bool = False,
) -> Tuple[Dict[str, float], np.ndarray]:
    """
    Fit the coupled ODE parameters on the training split only using fast RK4.
    Fitted parameters (k=4 for psi-trajectory parity with Models 1 & 2, plus
    2 verification-channel parameters for R(t)):
      - phi channel: r_phi, K_phi (2 params)
      - psi channel: beta_psi, K_psi (2 params; delta_psi=0.05, psi_base=psi_train[0] fixed)
      - R channel:   lambda_deg, eta_auto (2 params; kappa_R=0.12 [~8-month institutional
                     time constant], K_v=2.0 fixed)
    """
    y0 = (float(phi_train[0]), float(psi_train[0]), float(r_train[0]))
    fixed = {
        "delta_psi": 0.05,
        "psi_base": float(psi_train[0]),
        "kappa_R": 0.12,
        "K_v": 2.0,
    }
    r_hum_tr = np.array([r_hum_fn(float(tv)) for tv in t_train], dtype=float)
    u_auto_tr = np.array([u_auto_fn(float(tv)) for tv in t_train], dtype=float)
    substeps = 2 if fast else 4

    def pack(x: np.ndarray) -> Dict[str, float]:
        return {
            "r_phi": float(x[0]),
            "K_phi": float(x[1]),
            "beta_psi": float(x[2]),
            "K_psi": float(x[3]),
            "lambda_deg": float(x[4]),
            "eta_auto": float(x[5]),
            **fixed,
        }

    def residuals(x: np.ndarray) -> np.ndarray:
        p = pack(x)
        traj = _rk4_coupled_ode(t_train, y0, p, r_hum_tr, u_auto_tr, substeps=substeps)
        r_phi_err = (traj[0] - phi_train) / 0.08
        r_psi_err = (traj[1] - psi_train) / 0.08
        r_ver_err = (traj[2] - r_train) / 0.025
        return np.concatenate([r_phi_err, r_psi_err, r_ver_err])

    x0 = np.array([0.16, 0.88, 0.22, 2.50, 0.22, 0.30], dtype=float)
    # Physically natural non-negativity bounds (lb=0.0 for lambda_deg and eta_auto)
    lb = np.array([0.02, 0.70, 0.03, 1.50, 0.0, 0.0], dtype=float)
    ub = np.array([0.60, 1.00, 1.20, 4.50, 1.20, 3.00], dtype=float)

    res = least_squares(residuals, x0, bounds=(lb, ub), max_nfev=80 if fast else 300)
    params = pack(res.x)
    return params, res.x


# =============================================================================
# Rolling-origin out-of-sample temporal validation
# =============================================================================

def rolling_origin_oos(
    t: np.ndarray,
    phi: np.ndarray,
    psi: np.ndarray,
    r_obs: np.ndarray,
    r_hum_fn: Any,
    u_auto_fn: Any,
    origins: List[int],
    horizon: int = 3,
    fast: bool = False,
) -> Dict[str, float]:
    """Compute h-step-ahead rolling-origin OOS RMSE for all 3 models on psi(t)."""
    errs = {"hyperbolic": [], "logistic": [], "coupled_ode": []}
    y0_ode = (float(phi[0]), float(psi[0]), float(r_obs[0]))

    for orig in origins:
        if orig + horizon > len(t):
            continue
        t_tr, y_tr = t[:orig], psi[:orig]
        t_te, y_te = t[orig : orig + horizon], psi[orig : orig + horizon]

        p_hyp, _ = fit_hyperbolic(t_tr, y_tr, float(t_te[-1]), fast=fast)
        pred_hyp = hyperbolic_predict(t_te, p_hyp)
        errs["hyperbolic"].extend((y_te - pred_hyp).tolist())

        p_log, _ = fit_logistic(t_tr, y_tr)
        pred_log = logistic_predict(t_te, p_log)
        errs["logistic"].extend((y_te - pred_log).tolist())

        p_ode, _ = fit_coupled_ode(t_tr, phi[:orig], y_tr, r_obs[:orig], r_hum_fn, u_auto_fn, fast=fast)
        t_sub = t[: orig + horizon]
        rh_sub = np.array([r_hum_fn(float(tv)) for tv in t_sub], dtype=float)
        ua_sub = np.array([u_auto_fn(float(tv)) for tv in t_sub], dtype=float)
        traj_all = _rk4_coupled_ode(t_sub, y0_ode, p_ode, rh_sub, ua_sub, substeps=2 if fast else 4)
        pred_ode = traj_all[1, orig : orig + horizon]
        errs["coupled_ode"].extend((y_te - pred_ode).tolist())

    return {
        name: float(math.sqrt(float(np.mean(np.square(vals))))) if vals else float("nan")
        for name, vals in errs.items()
    }


# =============================================================================
# Plotting (4-panel diagnostic figure)
# =============================================================================

def generate_figure(
    fig_path: Path,
    data: Dict[str, Any],
    preds: Dict[str, np.ndarray],
    ode_horizon: Dict[str, Any],
    model_metrics: Dict[str, Any],
    aic_res: Dict[str, Any],
    ablation_1: Dict[str, Any],
    lopo_summary: Dict[str, Any],
) -> None:
    """Create clean 4-panel figure with zero overlapping annotations."""
    t = data["t"]
    dates = data["dates"]
    phi = data["phi"]
    psi = data["psi"]
    r_obs = data["R"]

    fig, axes = plt.subplots(2, 2, figsize=(14.5, 10.2), dpi=150, constrained_layout=True)
    fig.suptitle(
        "EXP-37 (IDEA-040): AI Epistemic Acceleration (2024–2026) & Human Verification Gap",
        fontsize=13.5,
        fontweight="bold",
    )

    tick_idx = [0, 5, 10, 15, 20, 26]
    tick_lbl = [dates[i] for i in tick_idx]

    # -------------------------------------------------------------------------
    # Panel A: Operational Timeline phi(t), psi(t), R(t), and Gap Delta_V(t)
    # -------------------------------------------------------------------------
    ax = axes[0, 0]
    ax.plot(t, psi, "o-", color="#c0392b", lw=2.0, ms=4.2, label=r"$\psi(t)$: AI-assisted output flux")
    ax.plot(t, r_obs, "s-", color="#1f618d", lw=2.0, ms=4.2, label=r"$\mathcal{R}(t)$: Verification capacity")
    ax.plot(t, phi, "^--", color="#27ae60", lw=1.8, ms=4.2, label=r"$\phi(t)$: Internal capability [0,1]")
    ax.fill_between(
        t, r_obs, psi, where=(psi >= r_obs),
        color="#e74c3c", alpha=0.16, label=r"Verification gap $\Delta_V(t) = \psi - \mathcal{R}$",
    )
    ax.axvline(t[TRAIN_END_IDX] - 0.5, color="#555555", ls=":", lw=1.4)
    ax.text(
        t[TRAIN_END_IDX] - 0.2, 0.28, "Holdout\n(2025-08+)",
        fontsize=8.5, color="#444444", va="bottom", ha="left",
    )
    ax.set_title("A. Curated 2024–2026 Operational Proxies & Verification Gap", fontsize=10.8, fontweight="bold")
    ax.set_xticks(tick_idx)
    ax.set_xticklabels(tick_lbl, fontsize=8.5)
    ax.set_ylabel("Normalized Operational Index", fontsize=9.5)
    ax.set_ylim(0.20, 2.40)
    ax.grid(True, alpha=0.28)
    ax.legend(loc="upper left", fontsize=8.2, frameon=True, framealpha=0.92)

    # -------------------------------------------------------------------------
    # Panel B: Rival Dynamical Hypotheses (Train Fit + Holdout Forecast)
    # -------------------------------------------------------------------------
    ax = axes[0, 1]
    ax.scatter(t[:TRAIN_END_IDX], psi[:TRAIN_END_IDX], color="#2c3e50", s=26, zorder=5, label="Observed (Train)")
    ax.scatter(t[TRAIN_END_IDX:], psi[TRAIN_END_IDX:], color="#e67e22", marker="D", s=34, zorder=6, label="Observed (Holdout)")
    ax.plot(t, preds["hyperbolic"], "--", color="#8e44ad", lw=2.0, label="M1: Hyperbolic Singularity")
    ax.plot(t, preds["logistic"], "-", color="#2980b9", lw=2.2, label="M2: Bounded Logistic (AX:FSW+PCP)")
    ax.plot(t, preds["coupled_ode_psi"], "-.", color="#16a085", lw=2.2, label="M3: Coupled ODE (Bottleneck)")
    ax.axvline(t[TRAIN_END_IDX] - 0.5, color="#555555", ls=":", lw=1.4)

    m1 = model_metrics["hyperbolic_singularity"]
    m2 = model_metrics["logistic_bounded"]
    m3 = model_metrics["coupled_ode_verification"]
    summary_txt = (
        f"Train AIC / Holdout RMSE:\n"
        f"M1 Hyperb.:  {m1['train']['aic']:6.1f} / {m1['holdout_rmse']:.4f}\n"
        f"M2 Logistic: {m2['train']['aic']:6.1f} / {m2['holdout_rmse']:.4f}\n"
        f"M3 Coupled:  {m3['train']['aic']:6.1f} / {m3['holdout_rmse']:.4f}"
    )
    ax.text(
        0.03, 0.96, summary_txt,
        transform=ax.transAxes, fontsize=8.0, family="monospace",
        va="top", ha="left",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8f9f9", edgecolor="#bdc3c7", alpha=0.94),
    )
    ax.set_title("B. Rival Model Selection on Output Flux $\\psi(t)$", fontsize=10.8, fontweight="bold")
    ax.set_xticks(tick_idx)
    ax.set_xticklabels(tick_lbl, fontsize=8.5)
    ax.set_ylabel(r"External Output Flux $\psi(t)$", fontsize=9.5)
    y_top = min(3.2, max(float(np.max(preds["hyperbolic"])), float(np.max(psi))) * 1.08)
    ax.set_ylim(0.85, max(2.45, y_top))
    ax.grid(True, alpha=0.28)
    ax.legend(loc="lower right", fontsize=8.0, frameon=True, framealpha=0.92)

    # -------------------------------------------------------------------------
    # Panel C: Coupled ODE Horizon & Ablations 2 & 3 (Bottleneck & AX:FSW=0)
    # -------------------------------------------------------------------------
    ax = axes[1, 0]
    th = np.array(ode_horizon["t_months"], dtype=float)
    ax.plot(th, ode_horizon["R_baseline"], "-", color="#1f618d", lw=2.3, label=r"Baseline $\mathcal{R}(t)$ (27m fit, AX:FSW active)")
    ax.plot(th, ode_horizon["R_ablation2a_overload_off"], "--", color="#27ae60", lw=2.0, label=r"Ablation 2a: Overload off ($\lambda_{\mathrm{deg}}=0$)")
    ax.plot(th, ode_horizon["R_ablation2b_unconstrained"], ":", color="#16a085", lw=1.9, label=r"Ablation 2b: Unconstrained capacity")
    ax.plot(th, ode_horizon["R_ablation3_no_fsw"], "-.", color="#c0392b", lw=2.2, label=r"Ablation 3: AX:FSW = 0 ($\eta_{\mathrm{auto}}=0$)")
    ax.plot(th, ode_horizon["psi_baseline"], ":", color="#7f8c8d", lw=1.5, label=r"Output flux $\psi(t)$ (coupled ODE)")
    ax.axvline(26.0, color="#555555", ls=":", lw=1.2)
    ax.text(26.6, 0.36, "Extended\nstress\n(2026–2028)", fontsize=8.0, color="#444444", va="bottom", ha="left")
    ax.set_title("C. Verification Bottleneck & Formal Substitution (Ablations 2 & 3)", fontsize=10.8, fontweight="bold")
    ax.set_xlabel("Months since 2024-01", fontsize=9.5)
    ax.set_ylabel(r"Capacity $\mathcal{R}(t)$ & Flux $\psi(t)$", fontsize=9.5)
    ax.set_ylim(0.25, 2.55)
    ax.grid(True, alpha=0.28)
    ax.legend(loc="upper left", fontsize=7.6, frameon=True, framealpha=0.92)

    # -------------------------------------------------------------------------
    # Panel D: AX:AIC Triadic Coupling, Ablation 1 & Leave-One-Proxy-Out
    # -------------------------------------------------------------------------
    ax = axes[1, 1]
    labels = [
        "Coupled ODE\n(Observed)",
        "Coupled ODE\n(Null p95)",
        "Ablation 1:\nPermuted",
        "Ablation 1:\nNull p95",
    ]
    vals = [
        aic_res["aic_bits"],
        aic_res["null_p95_bits"],
        ablation_1["permuted_aic"]["aic_bits"],
        ablation_1["permuted_aic"]["null_p95_bits"],
    ]
    colors = ["#16a085", "#95a5a6", "#c0392b", "#bdc3c7"]
    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, vals, color=colors, width=0.58, edgecolor="#2c3e50", linewidth=0.8)
    for bar, v in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            v + 0.04,
            f"{v:.3f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )

    lopo_lines = ["Leave-One-Proxy-Out Winner (Holdout):"]
    for drop_name, info in lopo_summary["runs"].items():
        lopo_lines.append(f"  drop {drop_name:10s}: {info['holdout_winner']}")
    ax.text(
        0.97, 0.96, "\n".join(lopo_lines),
        transform=ax.transAxes, fontsize=7.8, family="monospace",
        va="top", ha="right",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8f9f9", edgecolor="#bdc3c7", alpha=0.94),
    )

    ax.set_title("D. AX:AIC Triadic Coupling, Ablation 1 & Proxy Sensitivity", fontsize=10.8, fontweight="bold")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("Triadic Total Correlation (bits)", fontsize=9.5)
    ax.set_ylim(0.0, max(vals) * 1.48 + 0.25)
    ax.grid(True, axis="y", alpha=0.28)

    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)


# =============================================================================
# Main experiment runner
# =============================================================================

def run_experiment(fast: bool = False) -> Dict[str, Any]:
    """Execute full or fast EXP-37 pipeline deterministically."""
    data = load_timeline(DEFAULT_DATA_PATH)
    t = data["t"]
    phi = data["phi"]
    psi = data["psi"]
    r_obs = data["R"]
    r_hum = data["r_hum"]
    u_auto = data["u_auto"]
    delta_v = data["delta_v"]

    r_hum_fn, u_auto_fn = _make_forcing_functions(t, r_hum, u_auto)

    t_tr, t_te = t[:TRAIN_END_IDX], t[TRAIN_END_IDX:]
    phi_tr, phi_te = phi[:TRAIN_END_IDX], phi[TRAIN_END_IDX:]
    psi_tr, psi_te = psi[:TRAIN_END_IDX], psi[TRAIN_END_IDX:]
    r_tr, r_te = r_obs[:TRAIN_END_IDX], r_obs[TRAIN_END_IDX:]

    # -------------------------------------------------------------------------
    # 1. Fit 3 Rival Models on Train Split & Evaluate Holdout
    # -------------------------------------------------------------------------
    p_hyp, hyp_params_dict = fit_hyperbolic(t_tr, psi_tr, float(t[-1]), fast=fast)
    pred_hyp_all = hyperbolic_predict(t, p_hyp)
    hyp_train_m = compute_aic_bic(psi_tr, pred_hyp_all[:TRAIN_END_IDX], k_params=4)
    hyp_holdout_rmse = float(math.sqrt(float(np.mean((psi_te - pred_hyp_all[TRAIN_END_IDX:]) ** 2))))

    p_log, log_params_dict = fit_logistic(t_tr, psi_tr)
    pred_log_all = logistic_predict(t, p_log)
    log_train_m = compute_aic_bic(psi_tr, pred_log_all[:TRAIN_END_IDX], k_params=4)
    log_holdout_rmse = float(math.sqrt(float(np.mean((psi_te - pred_log_all[TRAIN_END_IDX:]) ** 2))))

    ode_params, _ = fit_coupled_ode(t_tr, phi_tr, psi_tr, r_tr, r_hum_fn, u_auto_fn, fast=fast)
    y0_ode = (float(phi[0]), float(psi[0]), float(r_obs[0]))
    traj_radau = integrate_coupled_ode(t, y0_ode, ode_params, r_hum_fn, u_auto_fn, method="Radau")
    traj_bdf = integrate_coupled_ode(t, y0_ode, ode_params, r_hum_fn, u_auto_fn, method="BDF")
    dual_solver_max_diff = float(np.max(np.abs(traj_radau - traj_bdf)))

    # Model 3 uses 4 parameters for the (phi -> psi) trajectory: r_phi, K_phi, beta_psi, K_psi
    ode_psi_train_m = compute_aic_bic(psi_tr, traj_radau[1, :TRAIN_END_IDX], k_params=4)
    ode_psi_holdout_rmse = float(math.sqrt(float(np.mean((psi_te - traj_radau[1, TRAIN_END_IDX:]) ** 2))))
    ode_r_train_rmse = float(math.sqrt(float(np.mean((r_tr - traj_radau[2, :TRAIN_END_IDX]) ** 2))))
    ode_r_holdout_rmse = float(math.sqrt(float(np.mean((r_te - traj_radau[2, TRAIN_END_IDX:]) ** 2))))
    ode_phi_holdout_rmse = float(math.sqrt(float(np.mean((phi_te - traj_radau[0, TRAIN_END_IDX:]) ** 2))))

    # Rolling-origin OOS validation
    origins = [18] if fast else [12, 14, 16, 18, 20, 22]
    rolling_oos = rolling_origin_oos(t, phi, psi, r_obs, r_hum_fn, u_auto_fn, origins=origins, horizon=3, fast=fast)

    # Model ranking
    aic_map = {
        "hyperbolic_singularity": hyp_train_m["aic"],
        "logistic_bounded": log_train_m["aic"],
        "coupled_ode_verification": ode_psi_train_m["aic"],
    }
    bic_map = {
        "hyperbolic_singularity": hyp_train_m["bic"],
        "logistic_bounded": log_train_m["bic"],
        "coupled_ode_verification": ode_psi_train_m["bic"],
    }
    holdout_map = {
        "hyperbolic_singularity": hyp_holdout_rmse,
        "logistic_bounded": log_holdout_rmse,
        "coupled_ode_verification": ode_psi_holdout_rmse,
    }
    aic_winner = min(aic_map, key=aic_map.get)
    bic_winner = min(bic_map, key=bic_map.get)
    holdout_winner = min(holdout_map, key=holdout_map.get)
    rolling_winner = min(rolling_oos, key=rolling_oos.get)

    min_aic = min(aic_map.values())
    min_bic = min(bic_map.values())

    model_selection = {
        "train_split": f"months 0..{TRAIN_END_IDX - 1} ({data['dates'][0]}..{data['dates'][TRAIN_END_IDX - 1]})",
        "holdout_split": f"months {TRAIN_END_IDX}..{len(t) - 1} ({data['dates'][TRAIN_END_IDX]}..{data['dates'][-1]})",
        "hyperbolic_singularity": {
            "params": hyp_params_dict,
            "train": hyp_train_m,
            "delta_aic": float(hyp_train_m["aic"] - min_aic),
            "delta_bic": float(hyp_train_m["bic"] - min_bic),
            "holdout_rmse": hyp_holdout_rmse,
            "rolling_oos_rmse_h3": rolling_oos["hyperbolic"],
        },
        "logistic_bounded": {
            "params": log_params_dict,
            "train": log_train_m,
            "delta_aic": float(log_train_m["aic"] - min_aic),
            "delta_bic": float(log_train_m["bic"] - min_bic),
            "holdout_rmse": log_holdout_rmse,
            "rolling_oos_rmse_h3": rolling_oos["logistic"],
        },
        "coupled_ode_verification": {
            "params": ode_params,
            "train": ode_psi_train_m,
            "delta_aic": float(ode_psi_train_m["aic"] - min_aic),
            "delta_bic": float(ode_psi_train_m["bic"] - min_bic),
            "holdout_rmse": ode_psi_holdout_rmse,
            "rolling_oos_rmse_h3": rolling_oos["coupled_ode"],
            "R_train_rmse": ode_r_train_rmse,
            "R_holdout_rmse": ode_r_holdout_rmse,
            "phi_holdout_rmse": ode_phi_holdout_rmse,
            "dual_solver_radau_vs_bdf_max_diff": dual_solver_max_diff,
            "dual_solver_converged": bool(dual_solver_max_diff < 1e-6),
        },
        "winners": {
            "aic_winner": aic_winner,
            "bic_winner": bic_winner,
            "holdout_rmse_winner": holdout_winner,
            "rolling_oos_winner": rolling_winner,
            "hyperbolic_beaten_on_all_criteria": bool(
                aic_winner != "hyperbolic_singularity"
                and bic_winner != "hyperbolic_singularity"
                and holdout_winner != "hyperbolic_singularity"
                and rolling_winner != "hyperbolic_singularity"
            ),
        },
    }

    # -------------------------------------------------------------------------
    # 2. Counterfactual 27-Month Coupled ODE Fit (lb=0.0, natural identification)
    #    & AX:AIC Triadic Coupling (200 surrogates, seed=42)
    # -------------------------------------------------------------------------
    # While strict train/holdout model selection above uses months 0..18 only,
    # formal-verification recovery in R(t) occurs in late 2025..2026-03.
    # Fitting the counterfactual stress-test ODE on the full 27-month series with
    # natural non-negativity bounds (lb=0.0) identifies eta_auto > 0 from data
    # without any artificial lower bound.
    ode_params_full, _ = fit_coupled_ode(t, phi, psi, r_obs, r_hum_fn, u_auto_fn, fast=fast)
    traj_full_radau = integrate_coupled_ode(t, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="Radau")
    traj_full_bdf = integrate_coupled_ode(t, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="BDF")
    dual_solver_full_max_diff = float(np.max(np.abs(traj_full_radau - traj_full_bdf)))

    n_surr = 60 if fast else 200
    n_dense = 120 if fast else 260
    t_dense = np.linspace(0.0, 26.0, n_dense)
    # Evaluate AX:AIC on the dynamically modulated coupled ODE system where
    # I = detrended output flux psi(t) (driven by phi) and C = modulated
    # formal-verification context u_auto(t) jointly govern E = detrended R(t).
    traj_smooth = integrate_coupled_ode(
        t_dense, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="Radau", fluct_amp=0.0
    )
    traj_mod = integrate_coupled_ode(
        t_dense, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="Radau", fluct_amp=0.35
    )
    # Extract true dynamical fluctuations around the smooth secular trajectory
    i_fluct = traj_mod[1] - traj_smooth[1]  # psi(t) fluctuation (driven by phi)
    u_auto_base = np.array([u_auto_fn(float(tv)) for tv in t_dense], dtype=float)
    w_auto_arr = np.array(
        [0.35 * (0.55 * math.sin(1.93 * float(tv) + 1.1) + 0.45 * math.cos(3.14 * float(tv) + 0.2)) for tv in t_dense],
        dtype=float,
    )
    c_fluct = u_auto_base * w_auto_arr      # formal-verification context fluctuation
    e_fluct = np.diff(traj_mod[2] - traj_smooth[2])  # instantaneous dR/dt response
    i_ch = i_fluct[1:]
    c_ch = c_fluct[1:]

    aic_coupled = compute_triadic_aic_bits(i_ch, c_ch, e_fluct, n_surrogates=n_surr, seed=SEED)
    aic_scaled = compute_triadic_aic_bits(i_ch * 1e6, c_ch * 1e-3, e_fluct * 42.0, n_surrogates=n_surr, seed=SEED)
    unit_invariance_diff = float(abs(aic_coupled["aic_bits"] - aic_scaled["aic_bits"]))

    # Also compute AX:AIC on the discrete observed monthly innovations (N=26)
    aic_obs_diff = compute_triadic_aic_bits(
        np.diff(phi), np.diff(r_obs), np.diff(psi), n_surrogates=n_surr, seed=SEED
    )

    # -------------------------------------------------------------------------
    # 3. Mandatory Negative Ablations (1, 2a/2b, 3), LOPO & Anti-Circularity Control
    # -------------------------------------------------------------------------
    # Ablation 1: Temporal permutation of series (destroys trend, model selection, & AX:AIC)
    rng = np.random.default_rng(SEED)
    perm_idx = rng.permutation(len(t))
    psi_perm = psi[perm_idx]
    p_log_perm, _ = fit_logistic(t_tr, psi_perm[:TRAIN_END_IDX])
    pred_log_perm = logistic_predict(t, p_log_perm)
    perm_train_m = compute_aic_bic(psi_perm[:TRAIN_END_IDX], pred_log_perm[:TRAIN_END_IDX], k_params=4)
    perm_holdout_rmse = float(math.sqrt(float(np.mean((psi_perm[TRAIN_END_IDX:] - pred_log_perm[TRAIN_END_IDX:]) ** 2))))

    perm_dense_i = rng.permutation(len(i_ch))
    perm_dense_c = rng.permutation(len(c_ch))
    aic_perm = compute_triadic_aic_bits(
        i_ch[perm_dense_i], c_ch[perm_dense_c], e_fluct, n_surrogates=n_surr, seed=SEED
    )
    ablation_1 = {
        "description": "Temporal permutation of observed series and independent channel permutation on coupled ODE innovations",
        "original_logistic_r2": log_train_m["r2"],
        "permuted_logistic_r2": perm_train_m["r2"],
        "original_logistic_holdout_rmse": log_holdout_rmse,
        "permuted_logistic_holdout_rmse": perm_holdout_rmse,
        "permuted_aic": aic_perm,
        "passed": bool(
            perm_train_m["r2"] < 0.25
            and perm_holdout_rmse > 3.0 * log_holdout_rmse
            and (not aic_perm["triadic_coupled"])
            and aic_perm["excess_bits"] <= 1e-6
        ),
    }

    # Extended 48-month counterfactual stress horizon (2024-01 .. 2028-01) using
    # full 27-month naturally identified parameters (lb=0.0 for lambda_deg, eta_auto).
    t_horizon = np.linspace(0.0, 48.0, 97 if fast else 193)
    traj_base_h = integrate_coupled_ode(
        t_horizon, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="Radau", unconstrained_capacity=False
    )
    # Ablation 2a: Pure overload term disabled (lambda_deg = 0.0 ONLY; kappa_R, r_hum, auto_boost untouched)
    ode_params_overload_off = dict(ode_params_full)
    ode_params_overload_off["lambda_deg"] = 0.0
    traj_ovoff_h = integrate_coupled_ode(
        t_horizon, y0_ode, ode_params_overload_off, r_hum_fn, u_auto_fn, method="Radau", unconstrained_capacity=False
    )
    # Ablation 2b: Structural human capacity ceiling also removed (unconstrained tracking of psi)
    traj_uncap_h = integrate_coupled_ode(
        t_horizon, y0_ode, ode_params_full, r_hum_fn, u_auto_fn, method="Radau", unconstrained_capacity=True
    )
    # Ablation 3: Automated formal verification substitution OFF (AX:FSW eta_auto = 0.0 ONLY)
    ode_params_no_fsw = dict(ode_params_full)
    ode_params_no_fsw["eta_auto"] = 0.0
    traj_nofsw_h = integrate_coupled_ode(
        t_horizon, y0_ode, ode_params_no_fsw, r_hum_fn, u_auto_fn, method="Radau", unconstrained_capacity=False
    )

    gap_base_h = np.maximum(0.0, traj_base_h[1] - traj_base_h[2])
    gap_ovoff_h = np.maximum(0.0, traj_ovoff_h[1] - traj_ovoff_h[2])
    gap_uncap_h = np.maximum(0.0, traj_uncap_h[1] - traj_uncap_h[2])
    gap_nofsw_h = np.maximum(0.0, traj_nofsw_h[1] - traj_nofsw_h[2])

    ablation_2 = {
        "description": "Two-level bottleneck ablation on 27m-calibrated ODE: (2a) pure overload term disabled (lambda_deg=0 only, isolating R degradation); (2b) structural capacity ceiling also removed (unconstrained tracking)",
        "baseline_R_min": float(np.min(traj_base_h[2])),
        "baseline_R_final": float(traj_base_h[2, -1]),
        "baseline_max_gap_delta_V": float(np.max(gap_base_h)),
        "ablation_2a_overload_off_R_min": float(np.min(traj_ovoff_h[2])),
        "ablation_2a_overload_off_R_final": float(traj_ovoff_h[2, -1]),
        "ablation_2a_overload_off_max_gap": float(np.max(gap_ovoff_h)),
        "ablation_2a_gap_reduction_pct": float(
            100.0 * (1.0 - float(np.max(gap_ovoff_h)) / max(float(np.max(gap_base_h)), 1e-12))
        ),
        "ablation_2b_unconstrained_R_min": float(np.min(traj_uncap_h[2])),
        "ablation_2b_unconstrained_R_final": float(traj_uncap_h[2, -1]),
        "ablation_2b_unconstrained_max_gap": float(np.max(gap_uncap_h)),
        "ablation_2b_gap_reduction_pct": float(
            100.0 * (1.0 - float(np.max(gap_uncap_h)) / max(float(np.max(gap_base_h)), 1e-12))
        ),
        "passed": bool(
            float(np.min(traj_ovoff_h[2])) >= float(y0_ode[2]) - 1e-3
            and float(np.max(gap_ovoff_h)) < 0.80 * float(np.max(gap_base_h))
            and float(np.max(gap_uncap_h)) < 0.15 * float(np.max(gap_base_h))
        ),
    }

    ablation_3 = {
        "description": "Automated formal verification substitution disabled (AX:FSW eta_auto=0.0 only) on 27m-calibrated ODE (natural lb=0.0) under sustained 48-month acceleration",
        "identified_eta_auto_27m": float(ode_params_full["eta_auto"]),
        "identified_lambda_deg_27m": float(ode_params_full["lambda_deg"]),
        "baseline_R_final_with_fsw": float(traj_base_h[2, -1]),
        "no_fsw_R_final": float(traj_nofsw_h[2, -1]),
        "R_collapse_pct_without_fsw": float(
            100.0 * (float(traj_base_h[2, -1]) - float(traj_nofsw_h[2, -1])) / max(float(traj_base_h[2, -1]), 1e-12)
        ),
        "baseline_final_gap_delta_V": float(gap_base_h[-1]),
        "no_fsw_final_gap_delta_V": float(gap_nofsw_h[-1]),
        "gap_increase_pct_without_fsw": float(
            100.0 * (float(gap_nofsw_h[-1]) - float(gap_base_h[-1])) / max(float(gap_base_h[-1]), 1e-12)
        ),
        "passed": bool(
            float(ode_params_full["eta_auto"]) > 0.05
            and float(traj_nofsw_h[2, -1]) < 0.80 * float(traj_base_h[2, -1])
            and float(gap_nofsw_h[-1]) > float(gap_base_h[-1]) + 0.20
        ),
    }

    # Anti-Circularity Convex Control (Red-Team falsification check):
    # Verify that on a synthetic hyperbolic trajectory of identical N=27 and 19/8 split,
    # the exact same pipeline flips the winner to Model 1 (hyperbolic_singularity).
    rng_ctrl = np.random.default_rng(SEED + 100)
    y_convex = 0.5 + 25.0 * np.power(45.0 - t, -0.9) + rng_ctrl.normal(0.0, 0.015, size=len(t))
    p_hyp_c, _ = fit_hyperbolic(t_tr, y_convex[:TRAIN_END_IDX], float(t[-1]), fast=fast)
    p_log_c, _ = fit_logistic(t_tr, y_convex[:TRAIN_END_IDX])
    aic_hyp_c = compute_aic_bic(y_convex[:TRAIN_END_IDX], hyperbolic_predict(t_tr, p_hyp_c), 4)["aic"]
    aic_log_c = compute_aic_bic(y_convex[:TRAIN_END_IDX], logistic_predict(t_tr, p_log_c), 4)["aic"]
    rmse_hyp_c = float(math.sqrt(float(np.mean((y_convex[TRAIN_END_IDX:] - hyperbolic_predict(t_te, p_hyp_c)) ** 2))))
    rmse_log_c = float(math.sqrt(float(np.mean((y_convex[TRAIN_END_IDX:] - logistic_predict(t_te, p_log_c)) ** 2))))
    convex_control = {
        "description": "Anti-circularity control on synthetic hyperbolic series y(t)=0.5+25*(45-t)^(-0.9)+N(0,0.015) verifying Model 1 flips to win both AIC and Holdout RMSE",
        "hyperbolic_train_aic": aic_hyp_c,
        "logistic_train_aic": aic_log_c,
        "hyperbolic_holdout_rmse": rmse_hyp_c,
        "logistic_holdout_rmse": rmse_log_c,
        "hyperbolic_wins_both": bool(aic_hyp_c < aic_log_c and rmse_hyp_c < rmse_log_c),
    }

    # Sensitivity Audit: Leave-One-Proxy-Out (from IDEA-040.json)
    lopo_runs: Dict[str, Any] = {}
    lopo_drops = ("compute", "arxiv") if fast else ("compute", "benchmarks", "arxiv", "proposals")
    for drop_name in lopo_drops:
        d_sub = load_timeline(DEFAULT_DATA_PATH, drop_proxy=drop_name)
        t_s = d_sub["t"]
        phi_s, psi_s, r_s = d_sub["phi"], d_sub["psi"], d_sub["R"]
        rh_s, ua_s = _make_forcing_functions(t_s, d_sub["r_hum"], d_sub["u_auto"])

        ph_s, _ = fit_hyperbolic(t_s[:TRAIN_END_IDX], psi_s[:TRAIN_END_IDX], float(t_s[-1]), fast=fast)
        pl_s, _ = fit_logistic(t_s[:TRAIN_END_IDX], psi_s[:TRAIN_END_IDX])
        po_s, _ = fit_coupled_ode(
            t_s[:TRAIN_END_IDX], phi_s[:TRAIN_END_IDX], psi_s[:TRAIN_END_IDX], r_s[:TRAIN_END_IDX], rh_s, ua_s, fast=fast
        )
        rh_all_s = np.array([rh_s(float(tv)) for tv in t_s], dtype=float)
        ua_all_s = np.array([ua_s(float(tv)) for tv in t_s], dtype=float)
        tr_s = _rk4_coupled_ode(t_s, (float(phi_s[0]), float(psi_s[0]), float(r_s[0])), po_s, rh_all_s, ua_all_s, substeps=2 if fast else 4)

        rmse_h = float(math.sqrt(float(np.mean((psi_s[TRAIN_END_IDX:] - hyperbolic_predict(t_s[TRAIN_END_IDX:], ph_s)) ** 2))))
        rmse_l = float(math.sqrt(float(np.mean((psi_s[TRAIN_END_IDX:] - logistic_predict(t_s[TRAIN_END_IDX:], pl_s)) ** 2))))
        rmse_o = float(math.sqrt(float(np.mean((psi_s[TRAIN_END_IDX:] - tr_s[1, TRAIN_END_IDX:]) ** 2))))

        aic_h = compute_aic_bic(psi_s[:TRAIN_END_IDX], hyperbolic_predict(t_s[:TRAIN_END_IDX], ph_s), 4)["aic"]
        aic_l = compute_aic_bic(psi_s[:TRAIN_END_IDX], logistic_predict(t_s[:TRAIN_END_IDX], pl_s), 4)["aic"]
        aic_o = compute_aic_bic(psi_s[:TRAIN_END_IDX], tr_s[1, :TRAIN_END_IDX], 4)["aic"]

        w_hold = min(
            {"hyperbolic": rmse_h, "logistic": rmse_l, "coupled_ode": rmse_o}.items(),
            key=lambda kv: kv[1],
        )[0]
        w_aic = min(
            {"hyperbolic": aic_h, "logistic": aic_l, "coupled_ode": aic_o}.items(),
            key=lambda kv: kv[1],
        )[0]
        lopo_runs[drop_name] = {
            "aic_winner": w_aic,
            "holdout_winner": w_hold,
            "holdout_rmse": {"hyperbolic": rmse_h, "logistic": rmse_l, "coupled_ode": rmse_o},
        }

    lopo_summary = {
        "runs": lopo_runs,
        "hyperbolic_never_wins_holdout": all(v["holdout_winner"] != "hyperbolic" for v in lopo_runs.values()),
        "hyperbolic_never_wins_aic": all(v["aic_winner"] != "hyperbolic" for v in lopo_runs.values()),
    }

    # -------------------------------------------------------------------------
    # 4. Aggregate Verification & Verdict
    # -------------------------------------------------------------------------
    checks = {
        "dual_solver_radau_bdf_converged": bool(dual_solver_max_diff < 1e-6 and dual_solver_full_max_diff < 1e-6),
        "bounded_or_coupled_beats_hyperbolic": model_selection["winners"]["hyperbolic_beaten_on_all_criteria"],
        "anti_circularity_convex_control_passed": convex_control["hyperbolic_wins_both"],
        "ax_aic_coupled_significant": bool(aic_coupled["triadic_coupled"] and aic_coupled["excess_bits"] > 0.0),
        "ax_aic_unit_invariant": bool(unit_invariance_diff < 1e-12),
        "ablation_1_temporal_permutation_passed": ablation_1["passed"],
        "ablation_2_no_bottleneck_passed": ablation_2["passed"],
        "ablation_3_no_formal_substitution_passed": ablation_3["passed"],
        "lopo_sensitivity_robust": bool(
            lopo_summary["hyperbolic_never_wins_holdout"] and lopo_summary["hyperbolic_never_wins_aic"]
        ),
    }
    overall_pass = all(checks.values())

    ode_horizon_export = {
        "t_months": [round(float(x), 4) for x in t_horizon],
        "psi_baseline": [round(float(x), 6) for x in traj_base_h[1]],
        "R_baseline": [round(float(x), 6) for x in traj_base_h[2]],
        "R_ablation2a_overload_off": [round(float(x), 6) for x in traj_ovoff_h[2]],
        "R_ablation2b_unconstrained": [round(float(x), 6) for x in traj_uncap_h[2]],
        "R_ablation3_no_fsw": [round(float(x), 6) for x in traj_nofsw_h[2]],
    }

    payload: Dict[str, Any] = {
        "experiment_id": "exp37_ai_epistemic_acceleration",
        "idea_id": "IDEA-040",
        "mode": "fast" if fast else "full",
        "seed": SEED,
        "epistemic_level": "calibrated_simulation_on_curated_proxies",
        "dataset_meta": data["meta"],
        "empirical_summary": {
            "phi_start": float(phi[0]),
            "phi_end": float(phi[-1]),
            "psi_start": float(psi[0]),
            "psi_end": float(psi[-1]),
            "R_start": float(r_obs[0]),
            "R_min": float(np.min(r_obs)),
            "R_end": float(r_obs[-1]),
            "delta_V_start": float(delta_v[0]),
            "delta_V_max": float(np.max(delta_v)),
            "delta_V_end": float(delta_v[-1]),
            "unverified_share_end": float(delta_v[-1] / psi[-1]),
        },
        "model_selection": model_selection,
        "counterfactual_27m_ode_calibration": {
            "params": ode_params_full,
            "dual_solver_radau_vs_bdf_max_diff": dual_solver_full_max_diff,
            "note": "Fitted on full 27-month series with natural lb=0.0 (used only for counterfactual Ablations 2 & 3 and AX:AIC, NOT for train->holdout model selection)",
        },
        "anti_circularity_convex_control": convex_control,
        "ax_aic_coupled_ode": {
            **aic_coupled,
            "unit_invariance_diff": unit_invariance_diff,
            "unit_invariant": bool(unit_invariance_diff < 1e-12),
        },
        "ax_aic_observed_monthly_diff": aic_obs_diff,
        "ablations": {
            "ablation_1_temporal_permutation": ablation_1,
            "ablation_2_no_bottleneck": ablation_2,
            "ablation_3_no_formal_substitution": ablation_3,
        },
        "sensitivity_leave_one_proxy_out": lopo_summary,
        "checks": checks,
        "verdict": "PASS" if overall_pass else "FAIL",
    }

    # Generate 4-panel figure in full mode only (keeps --fast < 3.0 s)
    if not fast:
        generate_figure(
            DEFAULT_FIG_OUT,
            data,
            preds={
                "hyperbolic": pred_hyp_all,
                "logistic": pred_log_all,
                "coupled_ode_psi": traj_radau[1],
            },
            ode_horizon=ode_horizon_export,
            model_metrics=model_selection,
            aic_res=aic_coupled,
            ablation_1=ablation_1,
            lopo_summary=lopo_summary,
        )

    return payload


def _canonical_json_bytes(payload: Dict[str, Any]) -> bytes:
    return (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EXP-37 (IDEA-040): AI Epistemic Acceleration (2024-2026) & Human Verification Gap"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s)")
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Run full mode twice and verify exact bit-for-bit SHA-256 parity on outlet JSON",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    payload = run_experiment(fast=args.fast)
    elapsed = time.perf_counter() - t0

    raw_bytes = _canonical_json_bytes(payload)
    sha = hashlib.sha256(raw_bytes).hexdigest()

    if not args.fast:
        DEFAULT_JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_JSON_OUT.write_bytes(raw_bytes)

    if args.check_parity:
        payload_2 = run_experiment(fast=False)
        raw_bytes_2 = _canonical_json_bytes(payload_2)
        sha_2 = hashlib.sha256(raw_bytes_2).hexdigest()
        parity_ok = sha == sha_2 and raw_bytes == raw_bytes_2
        print(f"PARITY_SHA256_RUN1={sha}")
        print(f"PARITY_SHA256_RUN2={sha_2}")
        print(f"BIT_FOR_BIT_PARITY={'PASS' if parity_ok else 'FAIL'}")
        if not parity_ok:
            sys.exit(1)

    ms = payload["model_selection"]
    m1 = ms["hyperbolic_singularity"]
    m2 = ms["logistic_bounded"]
    m3 = ms["coupled_ode_verification"]
    emp = payload["empirical_summary"]
    aic = payload["ax_aic_coupled_ode"]
    ab1 = payload["ablations"]["ablation_1_temporal_permutation"]
    ab2 = payload["ablations"]["ablation_2_no_bottleneck"]
    ab3 = payload["ablations"]["ablation_3_no_formal_substitution"]

    print(f"=== EXP-37 (IDEA-040) [{payload['mode'].upper()}] runtime={elapsed:.3f}s sha256={sha[:16]} ===")
    print(
        f"Proxies (2024-01..2026-03): phi {emp['phi_start']:.3f}->{emp['phi_end']:.3f} | "
        f"psi {emp['psi_start']:.3f}->{emp['psi_end']:.3f} | "
        f"R {emp['R_start']:.3f} (min {emp['R_min']:.3f})->{emp['R_end']:.3f} | "
        f"Delta_V max={emp['delta_V_max']:.3f}, end={emp['delta_V_end']:.3f} ({100*emp['unverified_share_end']:.1f}%)"
    )
    print("Rival Models (Train AIC / BIC / Holdout RMSE / Rolling h=3 RMSE):")
    print(
        f"  M1 Hyperbolic Singularity : AIC={m1['train']['aic']:7.2f}  BIC={m1['train']['bic']:7.2f}  "
        f"Holdout={m1['holdout_rmse']:.4f}  Roll3={m1['rolling_oos_rmse_h3']:.4f}  (t_c={m1['params']['t_c_months']:.2f}m)"
    )
    print(
        f"  M2 Bounded Logistic       : AIC={m2['train']['aic']:7.2f}  BIC={m2['train']['bic']:7.2f}  "
        f"Holdout={m2['holdout_rmse']:.4f}  Roll3={m2['rolling_oos_rmse_h3']:.4f}  (K={m2['params']['K_ceiling']:.3f})"
    )
    print(
        f"  M3 Coupled ODE Bottleneck : AIC={m3['train']['aic']:7.2f}  BIC={m3['train']['bic']:7.2f}  "
        f"Holdout={m3['holdout_rmse']:.4f}  Roll3={m3['rolling_oos_rmse_h3']:.4f}  "
        f"(Radau-BDF={m3['dual_solver_radau_vs_bdf_max_diff']:.2e})"
    )
    print(
        f"Winners: AIC={ms['winners']['aic_winner']} | BIC={ms['winners']['bic_winner']} | "
        f"Holdout={ms['winners']['holdout_rmse_winner']} | Roll3={ms['winners']['rolling_oos_winner']}"
    )
    print(
        f"AX:AIC (coupled ODE, {aic['n_surrogates']} surr): aic={aic['aic_bits']:.4f} bits, "
        f"null_p95={aic['null_p95_bits']:.4f}, excess={aic['excess_bits']:.4f}, p={aic['p_value']:.4f}, "
        f"coupled={aic['triadic_coupled']}, unit_diff={aic['unit_invariance_diff']:.2e}"
    )
    print(
        f"Ablation 1 (Permute): R2 {ab1['original_logistic_r2']:.4f}->{ab1['permuted_logistic_r2']:.4f}, "
        f"holdout {ab1['original_logistic_holdout_rmse']:.4f}->{ab1['permuted_logistic_holdout_rmse']:.4f}, "
        f"aic_coupled={ab1['permuted_aic']['triadic_coupled']} -> {'PASS' if ab1['passed'] else 'FAIL'}"
    )
    print(
        f"Ablation 2a (lambda_deg=0): max_Delta_V {ab2['baseline_max_gap_delta_V']:.4f}->{ab2['ablation_2a_overload_off_max_gap']:.4f} "
        f"(-{ab2['ablation_2a_gap_reduction_pct']:.1f}%), R_min {ab2['baseline_R_min']:.4f}->{ab2['ablation_2a_overload_off_R_min']:.4f} | "
        f"2b (Unconstrained): -{ab2['ablation_2b_gap_reduction_pct']:.1f}% -> {'PASS' if ab2['passed'] else 'FAIL'}"
    )
    print(
        f"Ablation 3 (AX:FSW=0, eta_27m={ab3['identified_eta_auto_27m']:.3f}): R_final {ab3['baseline_R_final_with_fsw']:.4f}->{ab3['no_fsw_R_final']:.4f} "
        f"(-{ab3['R_collapse_pct_without_fsw']:.1f}%), gap_final {ab3['baseline_final_gap_delta_V']:.4f}->{ab3['no_fsw_final_gap_delta_V']:.4f} "
        f"(+{ab3['gap_increase_pct_without_fsw']:.1f}%) -> {'PASS' if ab3['passed'] else 'FAIL'}"
    )
    cc = payload["anti_circularity_convex_control"]
    print(
        f"Anti-Circularity Convex Control: Hyp AIC={cc['hyperbolic_train_aic']:.2f} vs Log AIC={cc['logistic_train_aic']:.2f}, "
        f"Holdout {cc['hyperbolic_holdout_rmse']:.4f} vs {cc['logistic_holdout_rmse']:.4f} -> "
        f"{'PASS' if cc['hyperbolic_wins_both'] else 'FAIL'}"
    )
    print(f"VERDICT: {payload['verdict']}")
    if payload["verdict"] != "PASS":
        print("FAILED CHECKS:", [k for k, v in payload["checks"].items() if not v])
        sys.exit(1)


if __name__ == "__main__":
    main()
