#!/usr/bin/env python3
"""
ECIT Experiment 13 (IDEA-015): Immuno-Epidemiology Multi-Scale Chain (IMM).

Couples fast within-host viral-immune dynamics (hours timescale, tau_fast ~ 4 h)
to slow population SIRS epidemic waves (months timescale, tau_slow ~ 180 days),
producing a stiff multi-scale system (stiffness_ratio >= 100) that activates the
ECIT relational time lens tau(t) and emergent multi-scale tipping / hysteresis.

System equations (5D ODE with exact population mass conservation S + I + R = 1):
  Fast within-host scale (IMM-N0 / IMM-N1, days^-1):
    dV/dt = r_V * V * (1 - V / K_V) - k_M * M * V / (H_V + V) - c_V * V + u_0 + phi_env * I
    dM/dt = s_M + p_M * (V^2 / (K_M^2 + V^2)) * M * (1 - M / M_max) - d_M * M

  Bottom-up shedding coupling (IMM-N1 -> IMM-N2):
    f(V) = eps_base + (1 - eps_base) * V^n / (V_50^n + V^n)
    beta_eff(V) = beta_0 * f(V)

  Slow population scale (IMM-N2, days^-1):
    dS/dt = -beta_eff(V) * S * I + omega * R
    dI/dt =  beta_eff(V) * S * I - gamma_pop * I
    dR/dt =  gamma_pop * I - omega * R

Non-circularity property:
  - Isolated within-host host (I = 0) clears even high initial viremia (V -> V_low ~ 0.004):
    no standalone within-host bistability.
  - Decoupled population SIRS (constant beta_eff = beta_0 * f_const) has a unique smooth
    transcritical bifurcation with zero hysteresis: no standalone population bistability.
  - Multi-scale tipping & hysteresis emerge ONLY when fast within-host V(t) and slow
    population I(t) are bidirectionally coupled via beta(V) and re-exposure phi_env * I.

Lean 4 anchors verified (read-only):
  - RelationalTime.lean#L42 (timeRate_pos), #L80 (relationalTime_strictMono), #L99 (relationalTime_bounds)
  - SecondaryAxioms.lean#L52 (aas_logistic_equilibria), #L88 (aas_upper_boundary_invariant)
  - ICEChains.lean#L47 (subsumption_chain_preserves_R)

Usage:
  python experiments/exp13_immuno_epidemiology_chain.py --fast
  python experiments/exp13_immuno_epidemiology_chain.py
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.integrate import solve_ivp


# ---------------------------------------------------------------------------
# Physically Grounded Multi-Scale Parameters (time unit = days)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ImmunoEpiParams:
    # Fast within-host scale (hours: tau_fast = 1 / r_V = 1/8 day = 3.0 hours)
    r_V: float = 8.0          # day^-1 viral replication rate (AAS logistic)
    K_V: float = 10.0         # normalized viral carrying capacity
    k_M: float = 10.67        # day^-1 max immune effector killing rate
    H_V: float = 0.8          # half-saturation viral load for immune killing
    c_V: float = 1.33         # day^-1 baseline non-immune viral clearance

    s_M: float = 1.33         # day^-1 homeostatic effector recruitment
    p_M: float = 2.93         # day^-1 antigen-driven effector proliferation (AAS logistic)
    K_M: float = 2.5          # half-saturation viral load for immune activation
    M_max: float = 2.8        # max immune effector capacity
    d_M: float = 1.33         # day^-1 immune effector decay

    # Cross-scale coupling (IMM-N1 <-> IMM-N2)
    u0: float = 0.027         # baseline environmental pathogen exposure
    phi_env: float = 66.7     # top-down population-to-host re-exposure flux
    V50: float = 2.5          # viral load for 50% peak shedding infectivity
    hill_n: int = 3           # Hill cooperativity of viral shedding
    eps_base: float = 0.08    # minimal baseline shedding at low viral load

    # Slow population SIRS scale (months: tau_slow = 1 / omega = 180 days)
    gamma_pop: float = 1.0 / 14.0   # day^-1 recovery rate (14-day infectious period)
    omega: float = 1.0 / 180.0      # day^-1 immunity waning rate (6-month waning)


PARAMS = ImmunoEpiParams()


def shedding_factor(v_val: float, p: ImmunoEpiParams = PARAMS) -> float:
    """Nonlinear within-host viral load to population transmission factor f(V)."""
    v_pos = max(0.0, float(v_val))
    vn = v_pos ** p.hill_n
    return p.eps_base + (1.0 - p.eps_base) * (vn / (p.V50 ** p.hill_n + vn))


def immuno_epi_rhs(
    t: float,
    y: np.ndarray,
    beta0: float,
    p: ImmunoEpiParams = PARAMS,
    coupled: bool = True,
    f_const: float = 0.50,
    pulse_amp: float = 0.0,
    pulse_window: Tuple[float, float] = (5.0, 12.0),
) -> np.ndarray:
    """5D coupled immuno-epidemiology ODE RHS [V, M, S, I, R]."""
    v_val, m_val, s_val, i_val, r_val = y
    v_c = max(0.0, v_val)
    m_c = max(0.0, m_val)
    s_c = max(0.0, s_val)
    i_c = max(0.0, i_val)
    r_c = max(0.0, r_val)

    ext_pulse = pulse_amp if (pulse_window[0] <= t <= pulse_window[1]) else 0.0

    # Fast within-host equations (hours)
    dv = (
        p.r_V * v_c * (1.0 - v_c / p.K_V)
        - p.k_M * m_c * v_c / (p.H_V + v_c)
        - p.c_V * v_c
        + p.u0
        + p.phi_env * i_c
        + ext_pulse
    )
    dm = (
        p.s_M
        + p.p_M * (v_c * v_c / (p.K_M * p.K_M + v_c * v_c)) * m_c * (1.0 - m_c / p.M_max)
        - p.d_M * m_c
    )

    # Bottom-up coupling beta(V) vs. decoupled ablation
    f_v = shedding_factor(v_c, p) if coupled else f_const
    beta_eff = beta0 * f_v

    # Slow population SIRS equations (months; exact d(S+I+R)/dt = 0)
    ds = -beta_eff * s_c * i_c + p.omega * r_c
    di = beta_eff * s_c * i_c - p.gamma_pop * i_c
    dr = p.gamma_pop * i_c - p.omega * r_c

    return np.array([dv, dm, ds, di, dr], dtype=float)


def immuno_epi_jac(
    t: float,
    y: np.ndarray,
    beta0: float,
    p: ImmunoEpiParams = PARAMS,
    coupled: bool = True,
    f_const: float = 0.50,
    pulse_amp: float = 0.0,
    pulse_window: Tuple[float, float] = (5.0, 12.0),
) -> np.ndarray:
    """Exact analytical 5x5 Jacobian for fast Radau/BDF integration."""
    v = max(0.0, float(y[0]))
    m = max(0.0, float(y[1]))
    s = max(0.0, float(y[2]))
    i = max(0.0, float(y[3]))

    hv_v = p.H_V + v
    km2_v2 = p.K_M * p.K_M + v * v
    hill_m = (v * v) / km2_v2
    dhill_m_dv = (2.0 * v * p.K_M * p.K_M) / (km2_v2 * km2_v2)

    if coupled:
        vn = v ** p.hill_n
        v50n = p.V50 ** p.hill_n
        denom = v50n + vn
        f_v = p.eps_base + (1.0 - p.eps_base) * (vn / denom)
        df_dv = (1.0 - p.eps_base) * (p.hill_n * (v ** (p.hill_n - 1)) * v50n) / (denom * denom)
    else:
        f_v = f_const
        df_dv = 0.0

    beta_eff = beta0 * f_v
    dbeta_dv = beta0 * df_dv

    j = np.zeros((5, 5), dtype=float)
    # Row 0: d(dV/dt)/d(V, M, S, I, R)
    j[0, 0] = p.r_V * (1.0 - 2.0 * v / p.K_V) - p.k_M * m * p.H_V / (hv_v * hv_v) - p.c_V
    j[0, 1] = -p.k_M * v / hv_v
    j[0, 3] = p.phi_env

    # Row 1: d(dM/dt)/d(V, M, S, I, R)
    j[1, 0] = p.p_M * dhill_m_dv * m * (1.0 - m / p.M_max)
    j[1, 1] = p.p_M * hill_m * (1.0 - 2.0 * m / p.M_max) - p.d_M

    # Row 2: d(dS/dt)/d(V, M, S, I, R)
    j[2, 0] = -dbeta_dv * s * i
    j[2, 2] = -beta_eff * i
    j[2, 3] = -beta_eff * s
    j[2, 4] = p.omega

    # Row 3: d(dI/dt)/d(V, M, S, I, R)
    j[3, 0] = dbeta_dv * s * i
    j[3, 2] = beta_eff * i
    j[3, 3] = beta_eff * s - p.gamma_pop

    # Row 4: d(dR/dt)/d(V, M, S, I, R)
    j[4, 3] = p.gamma_pop
    j[4, 4] = -p.omega
    return j


def compute_reduced_jacobian_stiffness(
    y_state: np.ndarray,
    beta0: float,
    p: ImmunoEpiParams = PARAMS,
    coupled: bool = True,
    f_const: float = 0.50,
) -> Tuple[float, np.ndarray]:
    """
    Compute finite-difference Jacobian on the 4D mass-conserved manifold
    z = [V, M, I, R] (with S = 1 - I - R) and return (stiffness_ratio, eigvals).
    """
    z0 = np.array([y_state[0], y_state[1], y_state[3], y_state[4]], dtype=float)

    def rhs_4d(z: np.ndarray) -> np.ndarray:
        s_val = max(0.0, 1.0 - z[2] - z[3])
        full = immuno_epi_rhs(0.0, np.array([z[0], z[1], s_val, z[2], z[3]]), beta0, p, coupled, f_const)
        return np.array([full[0], full[1], full[3], full[4]], dtype=float)

    jac = np.zeros((4, 4), dtype=float)
    eps = 1e-6
    for j in range(4):
        dz = np.zeros(4, dtype=float)
        dz[j] = eps
        jac[:, j] = (rhs_4d(z0 + dz) - rhs_4d(z0 - dz)) / (2.0 * eps)

    eigs = np.linalg.eigvals(jac)
    re_abs = np.abs(np.real(eigs))
    nonzero = re_abs[re_abs > 1e-12]
    if len(nonzero) < 2:
        return 1.0, eigs
    return float(np.max(nonzero) / np.min(nonzero)), eigs


def compute_relational_time(
    t_grid: np.ndarray,
    y_traj: np.ndarray,
    beta0: float,
    p: ImmunoEpiParams = PARAMS,
    coupled: bool = True,
    f_const: float = 0.50,
    pulse_amp: float = 0.0,
    pulse_window: Tuple[float, float] = (5.0, 12.0),
) -> Dict[str, np.ndarray]:
    """
    Evaluate ECIT Relational Time tau(t) = int_0^t 1 / sqrt(1 + ||grad_I E(s)||^2) ds
    matching RelationalTime.lean#L24-L29, #L42 (timeRate_pos), #L80 (strictMono), #L99 (bounds).
    """
    n = len(t_grid)
    grad_norm = np.zeros(n, dtype=float)
    time_rate = np.zeros(n, dtype=float)

    # Scale-normalized state velocity ||d(x / x_scale)/dt||_2
    scales = np.array([p.V50, p.M_max, 1.0, 0.05, 1.0], dtype=float)

    for idx in range(n):
        dy = immuno_epi_rhs(
            float(t_grid[idx]),
            y_traj[:, idx],
            beta0=beta0,
            p=p,
            coupled=coupled,
            f_const=f_const,
            pulse_amp=pulse_amp,
            pulse_window=pulse_window,
        )
        g = float(np.linalg.norm(dy / scales))
        grad_norm[idx] = g
        time_rate[idx] = 1.0 / math.sqrt(1.0 + g * g)

    # Trapezoidal cumulative integral for tau(t)
    dt_arr = np.diff(t_grid)
    tau = np.zeros(n, dtype=float)
    tau[1:] = np.cumsum(0.5 * (time_rate[:-1] + time_rate[1:]) * dt_arr)
    return {
        "grad_norm": grad_norm,
        "time_rate": time_rate,
        "tau": tau,
        "clock_lag": t_grid - tau,
    }


def run_hysteresis_sweep(
    betas: np.ndarray,
    coupled: bool,
    f_const: float = 0.50,
    t_settle: float = 900.0,
    p: ImmunoEpiParams = PARAMS,
) -> Dict[str, np.ndarray]:
    """Quasi-static forward (up) and backward (down) sweep of contact rate beta_0."""
    n = len(betas)
    i_up = np.zeros(n, dtype=float)
    v_up = np.zeros(n, dtype=float)
    i_dn = np.zeros(n, dtype=float)
    v_dn = np.zeros(n, dtype=float)
    max_mass_err = 0.0

    if not coupled:
        # Exact 3D SIRS manifold when beta(V) is decoupled from within-host V(t)
        def sirs_rhs(_t: float, z: np.ndarray, b_eff: float) -> np.ndarray:
            s_c, i_c, r_c = max(0.0, z[0]), max(0.0, z[1]), max(0.0, z[2])
            return np.array([
                -b_eff * s_c * i_c + p.omega * r_c,
                b_eff * s_c * i_c - p.gamma_pop * i_c,
                p.gamma_pop * i_c - p.omega * r_c,
            ], dtype=float)

        z = np.array([0.995, 0.005, 0.0], dtype=float)
        for idx, b in enumerate(betas):
            sol = solve_ivp(sirs_rhs, (0.0, t_settle), z, args=(float(b) * f_const,), method="BDF", rtol=1e-7, atol=1e-10)
            z_end = sol.y[:, -1].copy()
            max_mass_err = max(max_mass_err, float(np.max(np.abs(np.sum(sol.y, axis=0) - 1.0))))
            i_up[idx] = max(0.0, z_end[1])
            z = z_end
            if z[1] < 1e-4:
                delta = 1e-4 - z[1]
                z[1] = 1e-4
                z[0] = max(0.0, z[0] - delta)
            z = np.clip(z, 0.0, 1.0)
            z /= np.sum(z)

        for rev_idx, b in enumerate(betas[::-1]):
            idx = n - 1 - rev_idx
            sol = solve_ivp(sirs_rhs, (0.0, t_settle), z, args=(float(b) * f_const,), method="BDF", rtol=1e-7, atol=1e-10)
            z_end = sol.y[:, -1].copy()
            max_mass_err = max(max_mass_err, float(np.max(np.abs(np.sum(sol.y, axis=0) - 1.0))))
            i_dn[idx] = max(0.0, z_end[1])
            z = z_end
            if z[1] < 1e-4:
                delta = 1e-4 - z[1]
                z[1] = 1e-4
                z[0] = max(0.0, z[0] - delta)
            z = np.clip(z, 0.0, 1.0)
            z /= np.sum(z)

        return {
            "betas": betas,
            "I_up": i_up,
            "V_up": v_up,
            "I_dn": i_dn,
            "V_dn": v_dn,
            "max_mass_err": max_mass_err,
        }

    # Forward sweep from disease-free / low-viremia initial condition
    y = np.array([0.01, 1.0, 0.995, 0.005, 0.0], dtype=float)
    for idx, b in enumerate(betas):
        sol = solve_ivp(
            immuno_epi_rhs,
            (0.0, t_settle),
            y,
            args=(float(b), p, coupled, f_const),
            method="BDF",
            jac=immuno_epi_jac,
            rtol=1e-7,
            atol=1e-10,
        )
        y_end = sol.y[:, -1].copy()
        mass_err = float(np.max(np.abs(np.sum(sol.y[2:5, :], axis=0) - 1.0)))
        max_mass_err = max(max_mass_err, mass_err)
        i_up[idx] = max(0.0, y_end[3])
        v_up[idx] = max(0.0, y_end[0])

        # Preserve small seed infection (1e-4) for continuation without violating S+I+R=1
        y = y_end
        if y[3] < 1e-4:
            delta = 1e-4 - y[3]
            y[3] = 1e-4
            y[2] = max(0.0, y[2] - delta)
        y[2:5] = np.clip(y[2:5], 0.0, 1.0)
        y[2:5] /= np.sum(y[2:5])

    # Backward sweep from high-beta endemic attractor
    for rev_idx, b in enumerate(betas[::-1]):
        idx = n - 1 - rev_idx
        sol = solve_ivp(
            immuno_epi_rhs,
            (0.0, t_settle),
            y,
            args=(float(b), p, coupled, f_const),
            method="BDF",
            jac=immuno_epi_jac,
            rtol=1e-7,
            atol=1e-10,
        )
        y_end = sol.y[:, -1].copy()
        mass_err = float(np.max(np.abs(np.sum(sol.y[2:5, :], axis=0) - 1.0)))
        max_mass_err = max(max_mass_err, mass_err)
        i_dn[idx] = max(0.0, y_end[3])
        v_dn[idx] = max(0.0, y_end[0])

        y = y_end
        if y[3] < 1e-4:
            delta = 1e-4 - y[3]
            y[3] = 1e-4
            y[2] = max(0.0, y[2] - delta)
        y[2:5] = np.clip(y[2:5], 0.0, 1.0)
        y[2:5] /= np.sum(y[2:5])

    return {
        "betas": betas,
        "I_up": i_up,
        "V_up": v_up,
        "I_dn": i_dn,
        "V_dn": v_dn,
        "max_mass_err": max_mass_err,
    }


def make_diagnostic_figure(
    out_png: Path,
    t_fast_hr: np.ndarray,
    v_fast_coupled: np.ndarray,
    m_fast_coupled: np.ndarray,
    v_fast_isolated: np.ndarray,
    t_slow_days: np.ndarray,
    y_slow_coupled: np.ndarray,
    y_slow_ablation: np.ndarray,
    sweep_coupled: Dict[str, np.ndarray],
    sweep_ablation: Dict[str, np.ndarray],
    rt_coupled: Dict[str, np.ndarray],
    stiffness_ratio: float,
) -> None:
    """Generate clean 4-panel diagnostic PNG without overlapping text."""
    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.2,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.2), dpi=160)
    fig.suptitle(
        "ECIT Exp 13 (IDEA-015): Immuno-Epidemiology Multi-Scale Chain (IMM)\n"
        f"Fast Within-Host Clearance (hours) <-> Slow Population SIRS Wave (months) | Stiffness Ratio = {stiffness_ratio:.0f}",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Fast within-host scale (hours)
    ax = axes[0, 0]
    ax.plot(t_fast_hr, v_fast_coupled, color="#c0392b", lw=2.2, label="Viral load V(t) [Coupled tipping]")
    ax.plot(t_fast_hr, v_fast_isolated, color="#2980b9", lw=2.0, ls="--", label="Viral load V(t) [Isolated host I=0]")
    ax.axhline(PARAMS.V50, color="#7f8c8d", lw=1.1, ls=":", label=f"Shedding threshold V_50 = {PARAMS.V50}")
    ax.set_title("A. Fast Within-Host Scale (Hours): Viral Escape vs. Clearance")
    ax.set_xlabel("Time (hours)")
    ax.set_ylabel("Viral Load V(t) (a.u.)", color="#c0392b")
    ax.set_ylim(-0.2, 10.6)
    ax.grid(alpha=0.25)

    ax_r = ax.twinx()
    ax_r.plot(t_fast_hr, m_fast_coupled, color="#27ae60", lw=1.8, ls="-.", label="Immune effector M(t) [Coupled]")
    ax_r.set_ylabel("Immune Effector M(t)", color="#27ae60")
    ax_r.set_ylim(0.5, 3.6)

    lines_a, labels_a = ax.get_legend_handles_labels()
    lines_r, labels_r = ax_r.get_legend_handles_labels()
    ax.legend(lines_a + lines_r, labels_a + labels_r, loc="upper right", framealpha=0.92)

    # Panel B: Slow population epidemic wave (months)
    ax = axes[0, 1]
    t_months = t_slow_days / 30.0
    ax.plot(t_months, y_slow_coupled[3] * 100.0, color="#c0392b", lw=2.3, label="Infected I(t) % [Coupled beta(V)]")
    ax.plot(t_months, y_slow_ablation[3] * 100.0, color="#2c3e50", lw=2.0, ls="--", label="Infected I(t) % [Ablation: const beta]")
    ax.plot(t_months, y_slow_coupled[2] * 100.0, color="#3498db", lw=1.4, alpha=0.85, label="Susceptible S(t) % [Coupled]")
    ax.plot(t_months, y_slow_coupled[4] * 100.0, color="#8e44ad", lw=1.4, alpha=0.85, label="Recovered R(t) % [Coupled]")
    ax.axvspan(5.0 / 30.0, 12.0 / 30.0, color="#f39c12", alpha=0.28, label="Brief inoculum pulse (7 d)")
    ax.set_title("B. Slow Population SIRS Wave (Months, beta_0 = 0.70)")
    ax.set_xlabel("Time (months)")
    ax.set_ylabel("Population Fraction (%)")
    ax.set_ylim(-2.0, 105.0)
    ax.grid(alpha=0.25)
    ax.legend(loc="center right", framealpha=0.92)

    # Panel C: Multi-scale hysteresis sweep vs. decoupled ablation
    ax = axes[1, 0]
    b = sweep_coupled["betas"]
    ax.fill_between(
        b,
        sweep_coupled["I_up"] * 100.0,
        sweep_coupled["I_dn"] * 100.0,
        where=(sweep_coupled["I_dn"] > sweep_coupled["I_up"] + 0.005),
        color="#e74c3c",
        alpha=0.16,
        label="Emergent bistable hysteresis window",
    )
    ax.plot(b, sweep_coupled["I_up"] * 100.0, "o-", color="#c0392b", ms=4.0, lw=2.0, label="Coupled beta(V): UP sweep")
    ax.plot(b, sweep_coupled["I_dn"] * 100.0, "s--", color="#922b21", ms=4.0, lw=2.0, label="Coupled beta(V): DOWN sweep")
    ax.plot(b, sweep_ablation["I_up"] * 100.0, "^-", color="#2980b9", ms=3.8, lw=1.8, label="Ablation (const beta): UP")
    ax.plot(b, sweep_ablation["I_dn"] * 100.0, "v:", color="#1f618d", ms=3.8, lw=1.8, label="Ablation (const beta): DOWN")
    ax.set_title("C. Multi-Scale Tipping & Hysteresis vs. Decoupled Ablation")
    ax.set_xlabel("Contact Rate beta_0 (day^-1)")
    ax.set_ylabel("Endemic Infected Fraction I* (%)")
    ax.set_ylim(-0.3, 8.2)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper left", framealpha=0.92)

    # Panel D: Relational time lens tau(t) and instantaneous rate dtau/dt
    ax = axes[1, 1]
    t_zoom_days = t_slow_days
    rate = rt_coupled["time_rate"]
    lag = rt_coupled["clock_lag"]
    ax.plot(t_zoom_days, rate, color="#16a085", lw=2.1, label="Relational time rate d(tau)/dt")
    ax.axhline(1.0, color="#7f8c8d", lw=1.0, ls=":", label="Classical clock limit (d(tau)/dt = 1)")
    ax.set_title("D. Relational Time Lens tau(t) (RelationalTime.lean)")
    ax.set_xlabel("Clock Time t (days)")
    ax.set_ylabel("Instantaneous Rate d(tau)/dt", color="#16a085")
    ax.set_ylim(0.0, 1.12)
    ax.set_xlim(0.0, 120.0)
    ax.grid(alpha=0.25)

    ax_lag = ax.twinx()
    ax_lag.plot(t_zoom_days, lag, color="#d35400", lw=1.8, ls="--", label="Cumulative dilation lag t - tau(t) (days)")
    ax_lag.set_ylabel("Accumulated Clock Lag t - tau(t) (days)", color="#d35400")

    lines_d, labels_d = ax.get_legend_handles_labels()
    lines_l, labels_l = ax_lag.get_legend_handles_labels()
    ax.legend(lines_d + lines_l, labels_d + labels_l, loc="lower right", framealpha=0.92)

    plt.tight_layout(rect=(0.0, 0.0, 1.0, 0.93))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    t0 = time.perf_counter()
    np.random.seed(seed)

    # 1. Verify isolated host (I = 0) clears high viremia (no standalone within-host bistability)
    t_fast_days = np.linspace(0.0, 10.0, 180 if fast else 500)
    sol_isolated = solve_ivp(
        immuno_epi_rhs,
        (0.0, 10.0),
        np.array([6.0, 1.0, 1.0, 0.0, 0.0]),
        args=(0.70, PARAMS, True, 0.50),
        method="Radau",
        jac=immuno_epi_jac,
        t_eval=t_fast_days,
        rtol=1e-8,
        atol=1e-11,
    )
    v_isolated_final = float(sol_isolated.y[0, -1])

    # 2. Coupled vs. Decoupled transient tipping trajectory at beta_0 = 0.70 (bistable window)
    #    Triggered by a brief 7-day pathogen exposure pulse (pulse_amp = 2.7 during t in [5, 12] d)
    beta_mid = 0.70
    t_end_slow = 420.0 if fast else 540.0
    n_slow = 360 if fast else 900
    t_slow = np.linspace(0.0, t_end_slow, n_slow)
    y0_wave = np.array([0.005, 1.0, 0.996, 0.004, 0.0], dtype=float)

    # Reference baseline shedding factor for decoupled ablation (evaluated at pre-tipping baseline V_low ~ 0.005)
    f_ablation_const = shedding_factor(0.005, PARAMS)

    sol_coupled = solve_ivp(
        immuno_epi_rhs,
        (0.0, t_end_slow),
        y0_wave,
        args=(beta_mid, PARAMS, True, f_ablation_const, 2.7, (5.0, 12.0)),
        method="Radau",
        jac=immuno_epi_jac,
        t_eval=t_slow,
        rtol=1e-8,
        atol=1e-11,
    )
    sol_ablation = solve_ivp(
        immuno_epi_rhs,
        (0.0, t_end_slow),
        y0_wave,
        args=(beta_mid, PARAMS, False, f_ablation_const, 2.7, (5.0, 12.0)),
        method="Radau",
        jac=immuno_epi_jac,
        t_eval=t_slow,
        rtol=1e-8,
        atol=1e-11,
    )

    # Cross-integrator convergence check (BDF vs. Radau on coupled trajectory)
    sol_bdf = solve_ivp(
        immuno_epi_rhs,
        (0.0, t_end_slow),
        y0_wave,
        args=(beta_mid, PARAMS, True, f_ablation_const, 2.7, (5.0, 12.0)),
        method="BDF",
        jac=immuno_epi_jac,
        t_eval=t_slow,
        rtol=1e-8,
        atol=1e-11,
    )
    integrator_l_inf_diff = float(np.max(np.abs(sol_coupled.y - sol_bdf.y)))

    # Fast-scale zoom of the coupled tipping burst (days 4.5 to 14.5 -> 0 to 240 hours)
    t_zoom = np.linspace(4.5, 14.5, 180 if fast else 500)
    sol_zoom = solve_ivp(
        immuno_epi_rhs,
        (0.0, 14.5),
        y0_wave,
        args=(beta_mid, PARAMS, True, f_ablation_const, 2.7, (5.0, 12.0)),
        method="Radau",
        jac=immuno_epi_jac,
        t_eval=t_zoom,
        rtol=1e-8,
        atol=1e-11,
    )

    # Exact population mass conservation S + I + R = 1
    mass_err_coupled = float(np.max(np.abs(np.sum(sol_coupled.y[2:5, :], axis=0) - 1.0)))
    mass_err_ablation = float(np.max(np.abs(np.sum(sol_ablation.y[2:5, :], axis=0) - 1.0)))

    # 3. Stiffness ratio: analytic timescale ratio + Jacobian eigenvalue ratio at endemic attractor
    tau_fast_days = 1.0 / PARAMS.r_V       # 0.1667 days (4.0 hours)
    tau_slow_days = 1.0 / PARAMS.omega     # 180.0 days (6.0 months)
    timescale_stiffness = tau_slow_days / tau_fast_days  # 1080.0
    jac_stiffness, eigvals = compute_reduced_jacobian_stiffness(
        sol_coupled.y[:, -1], beta_mid, PARAMS, coupled=True
    )

    # 4. Relational time lens tau(t) verification (RelationalTime.lean#L42, #L80, #L99)
    rt_coupled = compute_relational_time(
        t_slow, sol_coupled.y, beta_mid, PARAMS, coupled=True, pulse_amp=2.7, pulse_window=(5.0, 12.0)
    )
    min_time_rate = float(np.min(rt_coupled["time_rate"]))
    max_time_rate = float(np.max(rt_coupled["time_rate"]))
    tau_strict_mono = bool(np.all(np.diff(rt_coupled["tau"]) > 0.0))
    tau_bounds_ok = bool(
        np.all(rt_coupled["tau"] >= 0.0) and np.all(rt_coupled["tau"] <= t_slow + 1e-12)
    )
    total_clock_lag_days = float(rt_coupled["clock_lag"][-1])

    # 5. Quasi-static hysteresis sweep across beta_0 in [0.05, 1.30]
    n_beta = 11 if fast else 26
    t_settle_coupled = 700.0 if fast else 1100.0
    t_settle_ablation = 1800.0 if fast else 2400.0
    betas = np.linspace(0.05, 1.30, n_beta)

    sweep_coupled = run_hysteresis_sweep(betas, coupled=True, t_settle=t_settle_coupled, p=PARAMS)
    # Decoupled ablation uses a constant mid-level shedding f_const = 0.50 so SIRS crosses
    # its classical transcritical bifurcation inside the exact same beta_0 window, proving
    # zero hysteresis even when the epidemic IS active!
    sweep_ablation = run_hysteresis_sweep(betas, coupled=False, f_const=0.50, t_settle=t_settle_ablation, p=PARAMS)

    max_hyst_I_coupled = float(np.max(np.abs(sweep_coupled["I_dn"] - sweep_coupled["I_up"])))
    max_hyst_V_coupled = float(np.max(np.abs(sweep_coupled["V_dn"] - sweep_coupled["V_up"])))
    max_hyst_I_ablation = float(np.max(np.abs(sweep_ablation["I_dn"] - sweep_ablation["I_up"])))

    max_mass_err = max(
        mass_err_coupled,
        mass_err_ablation,
        float(sweep_coupled["max_mass_err"]),
        float(sweep_ablation["max_mass_err"]),
    )

    # 6. Diagnostic 4-panel PNG
    out_png = Path(__file__).resolve().parent / "exp13_immuno_epidemiology_chain.png"
    make_diagnostic_figure(
        out_png=out_png,
        t_fast_hr=(t_zoom - t_zoom[0]) * 24.0,
        v_fast_coupled=sol_zoom.y[0],
        m_fast_coupled=sol_zoom.y[1],
        v_fast_isolated=sol_isolated.y[0],
        t_slow_days=t_slow,
        y_slow_coupled=sol_coupled.y,
        y_slow_ablation=sol_ablation.y,
        sweep_coupled=sweep_coupled,
        sweep_ablation=sweep_ablation,
        rt_coupled=rt_coupled,
        stiffness_ratio=timescale_stiffness,
    )

    # 7. Quantitative falsification checks (non-circular)
    peak_I_coupled = float(np.max(sol_coupled.y[3]))
    final_I_coupled = float(sol_coupled.y[3, -1])
    final_V_coupled = float(sol_coupled.y[0, -1])
    final_I_ablation = float(sol_ablation.y[3, -1])

    checks = {
        "isolated_host_clears_virus": v_isolated_final < 0.05,
        "stiffness_ratio_ge_100": (timescale_stiffness >= 100.0) and (jac_stiffness >= 100.0),
        "relational_time_axioms_T1_T2": (
            (0.0 < min_time_rate < 0.50)
            and (max_time_rate <= 1.0 + 1e-12)
            and tau_strict_mono
            and tau_bounds_ok
        ),
        "coupled_multiscale_tipping_wave": (peak_I_coupled > 0.10) and (final_I_coupled > 0.04) and (final_V_coupled > 3.5),
        "coupled_hysteresis_present": (max_hyst_I_coupled > 0.04) and (max_hyst_V_coupled > 3.0),
        "ablation_eliminates_tipping_and_hysteresis": (
            (final_I_ablation < 0.005) and (max_hyst_I_ablation < 1e-3)
        ),
        "mass_conservation_and_integrator_convergence": (
            (max_mass_err < 1e-8) and (integrator_l_inf_diff < 1e-3)
        ),
    }
    passed = all(checks.values())
    elapsed = time.perf_counter() - t0

    return {
        "experiment": "exp13_immuno_epidemiology_chain",
        "idea_id": "IDEA-015",
        "chain_id": "IMM",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": round(elapsed, 3),
        "metrics": {
            "tau_fast_hours": round(tau_fast_days * 24.0, 2),
            "tau_slow_days": round(tau_slow_days, 1),
            "timescale_stiffness_ratio": round(timescale_stiffness, 2),
            "jacobian_stiffness_ratio": round(jac_stiffness, 2),
            "isolated_host_final_V": round(v_isolated_final, 5),
            "coupled_wave_peak_I": round(peak_I_coupled, 5),
            "coupled_endemic_I": round(final_I_coupled, 5),
            "coupled_endemic_V": round(final_V_coupled, 4),
            "ablation_transient_final_I": round(final_I_ablation, 6),
            "coupled_max_hysteresis_I": round(max_hyst_I_coupled, 5),
            "coupled_max_hysteresis_V": round(max_hyst_V_coupled, 4),
            "ablation_max_hysteresis_I": round(max_hyst_I_ablation, 6),
            "relational_time_min_rate": round(min_time_rate, 5),
            "relational_time_clock_lag_days": round(total_clock_lag_days, 3),
            "max_mass_conservation_err": float(f"{max_mass_err:.3e}"),
            "radau_vs_bdf_linf_diff": float(f"{integrator_l_inf_diff:.3e}"),
        },
        "checks": checks,
        "figure": str(out_png),
        "status": "PASS" if passed else "FAIL",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 13 (IDEA-015): Immuno-Epidemiology Multi-Scale Chain (IMM).")
    parser.add_argument("--fast", action="store_true", help="Run fast CI validation mode (< 3 s).")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed.")
    args = parser.parse_args()

    result = run_experiment(fast=args.fast, seed=args.seed)
    print(json.dumps(result, indent=2))
    print(
        f"[exp13_immuno_epidemiology_chain] mode={result['mode']} elapsed={result['elapsed_s']:.2f}s "
        f"stiffness={result['metrics']['timescale_stiffness_ratio']:.1f} "
        f"(jac={result['metrics']['jacobian_stiffness_ratio']:.1f}) "
        f"hyst_I_coupled={result['metrics']['coupled_max_hysteresis_I']:.4f} "
        f"hyst_I_ablation={result['metrics']['ablation_max_hysteresis_I']:.6f} "
        f"mass_err={result['metrics']['max_mass_conservation_err']:.2e} "
        f"status={result['status']}"
    )
    if result["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
