#!/usr/bin/env python3
"""
ECIT Experiment 23 (IDEA-025):
Reversible Brusselator — Entropy Production, Hopf Bifurcation & AX:PCP Order Creation

Physical Model (Wegscheider-consistent 3-reaction reversible Brusselator):
  Two internal dynamical species (X, Y) coupled to two chemostatted reservoirs (A, B):
    (R1)  A       <-> X         (k1_f, k1_r)   J1+ = k1_f * A,      J1- = k1_r * X
    (R2)  B + X   <-> Y + A     (k2_f, k2_r)   J2+ = k2_f * B * X,  J2- = k2_r * A * Y
    (R3)  2X + Y  <-> 3X        (k3_f, k3_r)   J3+ = k3_f * X^2 * Y, J3- = k3_r * X^3

  Net cycle stoichiometry (R2 + R3):  B <-> A.
  Exact dimensionless chemical affinity (units of k_B T = 1):
    Delta_mu = ln((k2_f * k3_f * B) / (k2_r * k3_r * A))

  Detailed Balance (Mandatory Negative Ablation, Delta_mu = 0):
    When B = B_eq = (k2_r * k3_r / (k2_f * k3_f)) * A:
      X_eq = (k1_f / k1_r) * A,   Y_eq = (k3_r / k3_f) * X_eq
      J1+ = J1-,  J2+ = J2-,  J3+ = J3-  identically -> Sigma_dot = 0 and E_osc = 0.

  Exact Instantaneous Entropy Production Rate (Schnakenberg / Esposito):
    Sigma_dot(t) = sum_{r=1}^3 (J_r+(t) - J_r-(t)) * ln(J_r+(t) / J_r-(t)) >= 0

  Exact Analytical Hopf Bifurcation (for A=1, k1_f=k1_r=k2_f=k3_f=1, k2_r=k3_r=eps):
    B_c = (2 + 4*eps + 4*eps^2) / (1 - eps)
    Delta_mu_c = ln(B_c / eps^2)

ECIT Mechanisms Tested:
  - AX:PCP (SecondaryAxioms.lean#L111 `eta_pcp_order_creation_bound`):
      Order creation requires entropy export (Sigma_dot > 0), and specifically
      exceeding the Hopf dissipation threshold Sigma_dot_c > 0.
  - AX:ETA (SecondaryAxioms.lean#L102, #L123):
      Extended entropic balance & classical equilibrium limit (Delta_mu = 0 -> Sigma_dot = 0).
  - CH:CYCLICITY:
      Closed autocatalytic feedback loop (2X + Y <-> 3X) regenerating phase-coherent
      oscillations with nonzero phase-space circulation Omega_cyc.
  - AX:AIC (evaluated exclusively via `compute_triadic_aic_bits` from ecit_metrics.py):
      Non-tautological rank-normal triadic coupling among I(t)=X(t), C(t)=Sigma_dot(t),
      and E(t)=radial oscillatory order, calibrated against circular-shift surrogates.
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

import numpy as np

# Ensure sibling imports work regardless of CWD
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402


@dataclass(frozen=True)
class BrusselatorParams:
    A: float = 1.0
    k1_f: float = 1.0
    k1_r: float = 1.0
    k2_f: float = 1.0
    k2_r: float = 0.10
    k3_f: float = 1.0
    k3_r: float = 0.10

    def B_from_delta_mu(self, delta_mu: float) -> float:
        """Exact chemostat concentration B corresponding to chemical affinity Delta_mu."""
        b_eq = (self.k2_r * self.k3_r / (self.k2_f * self.k3_f)) * self.A
        return float(b_eq * math.exp(delta_mu))

    def delta_mu_from_B(self, B: float) -> float:
        """Exact dimensionless chemical affinity Delta_mu = ln((k2_f*k3_f*B)/(k2_r*k3_r*A))."""
        return float(math.log((self.k2_f * self.k3_f * B) / (self.k2_r * self.k3_r * self.A)))

    def steady_state(self, B: float) -> Tuple[float, float]:
        """Exact analytical fixed point (X*, Y*)."""
        x_star = (self.k1_f * self.A) / self.k1_r
        num = self.k2_f * B + self.k3_r * (x_star ** 2)
        den = self.k2_r * self.A + self.k3_f * (x_star ** 2)
        y_star = x_star * (num / den)
        return float(x_star), float(y_star)

    def hopf_threshold(self) -> Dict[str, float]:
        """Exact analytical Hopf bifurcation (Tr(J) = 0, det(J) > 0)."""
        x_star = (self.k1_f * self.A) / self.k1_r
        den = self.k2_r * self.A + self.k3_f * (x_star ** 2)
        # Tr(J) = -k1_r - k2_f*B + 2*k3_f*x_star*Y*(B) - 3*k3_r*x_star^2 - den = 0
        # Y*(B) = x_star * (k2_f*B + k3_r*x_star^2) / den
        coeff_B = self.k2_f * ((2.0 * self.k3_f * (x_star ** 2)) / den - 1.0)
        const_term = (
            self.k1_r
            + den
            + 3.0 * self.k3_r * (x_star ** 2)
            - (2.0 * self.k3_f * self.k3_r * (x_star ** 4)) / den
        )
        b_c = const_term / coeff_B
        dmu_c = self.delta_mu_from_B(b_c)
        det_j = self.k1_r * den
        omega_c = math.sqrt(det_j)
        x_c, y_c = self.steady_state(b_c)
        sigma_c = float(entropy_production_rate(x_c, y_c, b_c, self))
        return {
            "B_c": float(b_c),
            "delta_mu_c": float(dmu_c),
            "omega_c": float(omega_c),
            "period_c": float(2.0 * math.pi / omega_c),
            "sigma_dot_c": float(sigma_c),
            "det_J": float(det_j),
        }


def reaction_fluxes(
    x: np.ndarray | float, y: np.ndarray | float, B: float, p: BrusselatorParams
) -> Tuple[Any, Any, Any, Any, Any, Any]:
    """Return forward and reverse elementary fluxes (J1+, J1-, J2+, J2-, J3+, J3-)."""
    j1_p = p.k1_f * p.A
    j1_m = p.k1_r * x
    j2_p = p.k2_f * B * x
    j2_m = p.k2_r * p.A * y
    j3_p = p.k3_f * (x ** 2) * y
    j3_m = p.k3_r * (x ** 3)
    return j1_p, j1_m, j2_p, j2_m, j3_p, j3_m


def rhs(x: float, y: float, B: float, p: BrusselatorParams) -> Tuple[float, float]:
    """Deterministic mass-action ODEs for the reversible Brusselator."""
    j1_p, j1_m, j2_p, j2_m, j3_p, j3_m = reaction_fluxes(x, y, B, p)
    j1 = j1_p - j1_m
    j2 = j2_p - j2_m
    j3 = j3_p - j3_m
    dx = j1 - j2 + j3
    dy = j2 - j3
    return float(dx), float(dy)


def entropy_production_rate(
    x: np.ndarray | float, y: np.ndarray | float, B: float, p: BrusselatorParams
) -> np.ndarray | float:
    """Exact Schnakenberg entropy production rate Sigma_dot = sum_r (J_r+ - J_r-) ln(J_r+/J_r-)."""
    j1_p, j1_m, j2_p, j2_m, j3_p, j3_m = reaction_fluxes(x, y, B, p)
    eps_floor = 1e-300
    s1 = (j1_p - j1_m) * np.log(np.maximum(j1_p, eps_floor) / np.maximum(j1_m, eps_floor))
    s2 = (j2_p - j2_m) * np.log(np.maximum(j2_p, eps_floor) / np.maximum(j2_m, eps_floor))
    s3 = (j3_p - j3_m) * np.log(np.maximum(j3_p, eps_floor) / np.maximum(j3_m, eps_floor))
    return s1 + s2 + s3


def integrate_rk4(
    x0: float,
    y0: float,
    B: float,
    p: BrusselatorParams,
    dt: float,
    n_steps: int,
    B_series: np.ndarray | None = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fixed-step RK4 integrator returning (t, X, Y)."""
    t = np.arange(n_steps + 1, dtype=float) * dt
    x = np.empty(n_steps + 1, dtype=float)
    y = np.empty(n_steps + 1, dtype=float)
    x[0] = x0
    y[0] = y0

    cx = x0
    cy = y0
    for i in range(n_steps):
        if B_series is None:
            b0 = b_mid = b1 = B
        else:
            b0 = float(B_series[i])
            b1 = float(B_series[i + 1])
            b_mid = 0.5 * (b0 + b1)

        k1x, k1y = rhs(cx, cy, b0, p)
        k2x, k2y = rhs(cx + 0.5 * dt * k1x, cy + 0.5 * dt * k1y, b_mid, p)
        k3x, k3y = rhs(cx + 0.5 * dt * k2x, cy + 0.5 * dt * k2y, b_mid, p)
        k4x, k4y = rhs(cx + dt * k3x, cy + dt * k3y, b1, p)

        cx = cx + (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        cy = cy + (dt / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y)
        x[i + 1] = cx
        y[i + 1] = cy

    return t, x, y


def measure_regime(
    delta_mu: float,
    p: BrusselatorParams,
    dt: float,
    t_transient: float,
    t_measure: float,
    perturb: float = 0.15,
) -> Dict[str, Any]:
    """Integrate at fixed chemical affinity Delta_mu and compute steady/limit-cycle diagnostics."""
    B = p.B_from_delta_mu(delta_mu)
    x_star, y_star = p.steady_state(B)
    x0 = max(1e-4, x_star + perturb)
    y0 = max(1e-4, y_star + 0.5 * perturb)

    n_trans = int(round(t_transient / dt))
    n_meas = int(round(t_measure / dt))
    t_all, x_all, y_all = integrate_rk4(x0, y0, B, p, dt, n_trans + n_meas)

    t = t_all[n_trans:]
    x = x_all[n_trans:]
    y = y_all[n_trans:]

    sigma = np.asarray(entropy_production_rate(x, y, B, p), dtype=float)
    j1_p, j1_m, j2_p, j2_m, j3_p, j3_m = reaction_fluxes(x, y, B, p)
    j1 = j1_p - j1_m
    j2 = j2_p - j2_m
    j3 = j3_p - j3_m
    dx = j1 - j2 + j3
    dy = j2 - j3

    amp_x = 0.5 * float(np.max(x) - np.min(x))
    amp_y = 0.5 * float(np.max(y) - np.min(y))
    r_sq = (x - x_star) ** 2 + (y - y_star) ** 2
    e_osc = 0.5 * float(np.mean(r_sq))
    r_rms = math.sqrt(float(np.mean(r_sq)))
    omega_cyc = float(np.mean((x - x_star) * dy - (y - y_star) * dx))

    # Spectral phase coherence Q_coh (fraction of AC power in dominant peak + harmonics)
    xc = x - float(np.mean(x))
    if float(np.var(xc)) < 1e-18:
        q_coh = 0.0
        dom_freq = 0.0
    else:
        spec = np.abs(np.fft.rfft(xc)) ** 2
        spec[0] = 0.0
        total_pow = float(np.sum(spec))
        if total_pow <= 0.0:
            q_coh = 0.0
            dom_freq = 0.0
        else:
            k_dom = int(np.argmax(spec))
            freqs = np.fft.rfftfreq(xc.shape[0], d=dt)
            dom_freq = float(freqs[k_dom])
            # Sum power within +/- 2 bins of fundamental and first 3 harmonics
            mask = np.zeros_like(spec, dtype=bool)
            for h in range(1, 5):
                kh = h * k_dom
                if kh < spec.shape[0]:
                    lo = max(1, kh - 2)
                    hi = min(spec.shape[0], kh + 3)
                    mask[lo:hi] = True
            q_coh = float(np.sum(spec[mask]) / total_pow)

    sigma_mean = float(np.mean(sigma))
    sigma_min = float(np.min(sigma))
    sigma_fp = float(entropy_production_rate(x_star, y_star, B, p))
    j_cycle_mean = float(np.mean(j2))
    # Cycle-affinity identity check: <Sigma_dot> == <J_cycle> * Delta_mu
    cycle_power = j_cycle_mean * delta_mu
    cycle_identity_rel_err = (
        abs(sigma_mean - cycle_power) / max(abs(sigma_mean), 1e-12)
        if sigma_mean > 1e-10
        else abs(sigma_mean - cycle_power)
    )

    return {
        "delta_mu": float(delta_mu),
        "B": float(B),
        "x_star": float(x_star),
        "y_star": float(y_star),
        "amp_x": amp_x,
        "amp_y": amp_y,
        "e_osc": e_osc,
        "r_rms": r_rms,
        "omega_cyc": omega_cyc,
        "q_coh": q_coh,
        "dom_freq": dom_freq,
        "sigma_mean": sigma_mean,
        "sigma_min": sigma_min,
        "sigma_fp": sigma_fp,
        "j_cycle_mean": j_cycle_mean,
        "cycle_identity_rel_err": float(cycle_identity_rel_err),
        "min_x": float(np.min(x_all)),
        "min_y": float(np.min(y_all)),
        "t": t,
        "x": x,
        "y": y,
        "sigma": sigma,
    }


def evaluate_aic_regime(
    run: Dict[str, Any],
    n_surrogates: int,
    seed: int,
    subsample: int = 20,
) -> Dict[str, Any]:
    """
    Evaluate AX:AIC via compute_triadic_aic_bits on canonical (I, C, E) channels:
      I(t) = X(t)                                         (autocatalytic invariant)
      C(t) = Sigma_dot(t)                                 (entropy export to chemostats)
      E(t) = sqrt((X(t) - X*)^2 + (Y(t) - Y*)^2)          (emergent limit-cycle order)
    """
    x = run["x"][::subsample]
    y = run["y"][::subsample]
    s = run["sigma"][::subsample]
    e = np.sqrt((x - run["x_star"]) ** 2 + (y - run["y_star"]) ** 2)
    return compute_triadic_aic_bits(x, s, e, n_surrogates=n_surrogates, seed=seed)


def make_diagnostic_figure(
    out_png: Path,
    sweep: List[Dict[str, Any]],
    hopf: Dict[str, float],
    eq_run: Dict[str, Any],
    sub_run: Dict[str, Any],
    osc_run: Dict[str, Any],
    aic_osc: Dict[str, Any],
    aic_sub: Dict[str, Any],
    aic_eq: Dict[str, Any],
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.2,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(12.6, 8.8), dpi=150)
    fig.suptitle(
        "ECIT Exp 23 (IDEA-025): Reversible Brusselator — Entropy Export, Hopf Onset & AX:PCP",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )

    dmus = np.array([r["delta_mu"] for r in sweep])
    amps = np.array([r["amp_x"] for r in sweep])
    sigmas = np.array([r["sigma_mean"] for r in sweep])
    e_oscs = np.array([r["e_osc"] for r in sweep])
    dmu_c = hopf["delta_mu_c"]
    sigma_c = hopf["sigma_dot_c"]

    # Panel A: Bifurcation & Entropy Production vs Chemical Affinity
    ax_a = axes[0, 0]
    ax_a2 = ax_a.twinx()
    l1 = ax_a.plot(dmus, amps, "o-", color="#1f77b4", lw=2.0, ms=4, label="Oscillation amp $A_X$")
    l2 = ax_a2.plot(dmus, sigmas, "s--", color="#d62728", lw=1.8, ms=3.5, label=r"Entropy prod. $\langle\dot{\Sigma}\rangle$")
    lv = ax_a.axvline(dmu_c, color="#2ca02c", ls=":", lw=1.8, label=rf"Hopf $\Delta\mu_c={dmu_c:.2f}$")
    ax_a.scatter([0.0], [0.0], color="black", s=45, zorder=6, label=r"Eq. ablation ($\Delta\mu=0$)")
    ax_a.set_xlabel(r"Chemical Affinity $\Delta\mu$ [$k_B T$]")
    ax_a.set_ylabel(r"Limit-Cycle Amplitude $A_X$", color="#1f77b4")
    ax_a2.set_ylabel(r"Mean Entropy Production $\langle\dot{\Sigma}\rangle$", color="#d62728")
    ax_a.set_title("A. Hopf Onset & Entropy Production vs Affinity")
    ax_a.grid(True, alpha=0.25)
    lines = l1 + l2 + [lv]
    labels = [l.get_label() for l in lines]
    ax_a.legend(lines, labels, loc="upper left", framealpha=0.92)

    # Panel B: Phase-Space Limit Cycle (CH:CYCLICITY)
    ax_b = axes[0, 1]
    ax_b.plot(osc_run["x"], osc_run["y"], color="#1f77b4", lw=1.8, label=rf"Oscillatory ($\Delta\mu={osc_run['delta_mu']:.2f}$)")
    ax_b.scatter([osc_run["x_star"]], [osc_run["y_star"]], color="#1f77b4", marker="x", s=55, zorder=5, label="Unstable FP")
    ax_b.scatter([sub_run["x_star"]], [sub_run["y_star"]], color="#ff7f0e", s=55, zorder=6, label=rf"Sub-Hopf NESS ($\Delta\mu={sub_run['delta_mu']:.1f}$)")
    ax_b.scatter([eq_run["x_star"]], [eq_run["y_star"]], color="black", marker="D", s=55, zorder=7, label=r"Equilibrium ($\Delta\mu=0$)")
    # Add direction arrow on limit cycle
    idx_arr = len(osc_run["x"]) // 4
    ax_b.annotate(
        "",
        xy=(osc_run["x"][idx_arr + 8], osc_run["y"][idx_arr + 8]),
        xytext=(osc_run["x"][idx_arr], osc_run["y"][idx_arr]),
        arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=2.0),
    )
    ax_b.set_xlabel("Concentration $X(t)$")
    ax_b.set_ylabel("Concentration $Y(t)$")
    ax_b.set_title(r"B. Phase Space & CH:CYCLICITY ($\Omega_{\mathrm{cyc}}$=" + f"{osc_run['omega_cyc']:.2f})")
    ax_b.grid(True, alpha=0.25)
    ax_b.legend(loc="upper right", framealpha=0.92)

    # Panel C: Instantaneous Dynamics & Entropy Export
    ax_c = axes[1, 0]
    t0 = osc_run["t"] - osc_run["t"][0]
    mask_t = t0 <= 25.0
    ax_c.plot(t0[mask_t], osc_run["x"][mask_t], color="#1f77b4", lw=1.6, label="$X(t)$ (oscillatory)")
    ax_c.plot(t0[mask_t], osc_run["y"][mask_t], color="#9467bd", lw=1.5, ls="--", label="$Y(t)$ (oscillatory)")
    ax_c2 = ax_c.twinx()
    ax_c2.plot(t0[mask_t], osc_run["sigma"][mask_t], color="#d62728", lw=1.4, alpha=0.85, label=r"$\dot{\Sigma}(t)$ (osc.)")
    ax_c2.axhline(0.0, color="black", ls=":", lw=1.2, label=r"$\dot{\Sigma}=0$ (Eq. ablation)")
    ax_c.set_ylim(0.0, float(np.max(osc_run["y"])) * 1.28)
    ax_c2.set_ylim(-5.0, float(np.max(osc_run["sigma"])) * 1.28)
    ax_c.set_xlabel("Time $t$ (post-transient)")
    ax_c.set_ylabel("Concentrations $X, Y$", color="#1f77b4")
    ax_c2.set_ylabel(r"Entropy Production $\dot{\Sigma}(t)$", color="#d62728")
    ax_c.set_title("C. Instantaneous Limit Cycle & Positive Entropy Export")
    ax_c.grid(True, alpha=0.25)
    l_c1, lab_c1 = ax_c.get_legend_handles_labels()
    l_c2, lab_c2 = ax_c2.get_legend_handles_labels()
    ax_c.legend(l_c1 + l_c2, lab_c1 + lab_c2, loc="upper center", framealpha=0.94, ncol=2)

    # Panel D: PCP Order-Dissipation Scaling & AX:AIC Summary
    ax_d = axes[1, 1]
    ax_d.plot(sigmas, e_oscs, "o-", color="#2ca02c", lw=2.0, ms=4.5, label=r"$E_{\mathrm{osc}}$ vs $\langle\dot{\Sigma}\rangle$")
    ax_d.axvline(sigma_c, color="#d62728", ls="--", lw=1.5, label=rf"Hopf cost $\dot{{\Sigma}}_c={sigma_c:.2f}$")
    ax_d.axvspan(0.0, sigma_c, color="#ff9896", alpha=0.18, label="Sub-Hopf NESS (dissipation, $E_{\\mathrm{osc}}=0$)")
    ax_d.set_xlabel(r"Mean Entropy Production Rate $\langle\dot{\Sigma}\rangle$")
    ax_d.set_ylabel(r"Oscillation Energy $E_{\mathrm{osc}}$")
    ax_d.set_title("D. AX:PCP Order-Dissipation Cost & AX:AIC Coupling")
    ax_d.grid(True, alpha=0.25)
    ax_d.legend(loc="upper left", framealpha=0.92)

    # Compact AX:AIC readout box (clean open space in sub-Hopf left region, zero curve overlap)
    aic_txt = (
        "AX:AIC (compute_triadic_aic_bits)\n"
        f"Osc: {aic_osc['aic_bits']:.2f} b (p95={aic_osc['null_p95_bits']:.2f}, p={aic_osc['p_value']:.3f})\n"
        f"  excess={aic_osc['excess_bits']:.2f} b, coupled={aic_osc['triadic_coupled']}\n"
        f"Sub-Hopf: {aic_sub['aic_bits']:.2f} b, coupled={aic_sub['triadic_coupled']}\n"
        f"Eq (dmu=0): {aic_eq['aic_bits']:.2f} b, coupled={aic_eq['triadic_coupled']}"
    )
    ax_d.text(
        0.025,
        0.48,
        aic_txt,
        transform=ax_d.transAxes,
        ha="left",
        va="center",
        fontsize=7.6,
        family="monospace",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f8f9fa", edgecolor="#adb5bd", alpha=0.94),
    )

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150)
    plt.close(fig)


def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    t_start = time.perf_counter()
    p = BrusselatorParams()
    hopf = p.hopf_threshold()
    dmu_c = hopf["delta_mu_c"]

    if fast:
        dt = 0.01
        t_trans = 60.0
        t_meas = 60.0
        n_surr = 100
        dmu_grid = np.concatenate(
            [
                np.array([0.0, 2.0, 4.0, 5.2, 5.5]),
                np.linspace(dmu_c + 0.05, 6.20, 7),
            ]
        )
        t_meas_aic = 120.0
        subsample_aic = 20
    else:
        dt = 0.005
        t_trans = 120.0
        t_meas = 120.0
        n_surr = 250
        dmu_grid = np.concatenate(
            [
                np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 5.4, 5.55]),
                np.linspace(dmu_c + 0.02, 6.25, 14),
            ]
        )
        t_meas_aic = 300.0
        subsample_aic = 40

    # 1. Sweep across chemical affinity Delta_mu
    sweep: List[Dict[str, Any]] = []
    for dmu in dmu_grid:
        res = measure_regime(float(dmu), p, dt=dt, t_transient=t_trans, t_measure=t_meas)
        sweep.append(res)

    # 2. Key canonical regimes
    eq_run = sweep[0]  # Delta_mu = 0.0 (exact detailed balance ablation)
    sub_dmu = 3.0
    sub_run = measure_regime(sub_dmu, p, dt=dt, t_transient=t_trans, t_measure=t_meas)
    osc_dmu = 6.05
    osc_run = measure_regime(osc_dmu, p, dt=dt, t_transient=t_trans, t_measure=t_meas)

    # 3. Exact dt-convergence verification on the oscillatory regime (dt vs dt/2)
    t_conv = 40.0
    B_osc = p.B_from_delta_mu(osc_dmu)
    x_s, y_s = p.steady_state(B_osc)
    _, x_c1, y_c1 = integrate_rk4(x_s + 0.15, y_s + 0.08, B_osc, p, dt, int(round(t_conv / dt)))
    _, x_c2, y_c2 = integrate_rk4(
        x_s + 0.15, y_s + 0.08, B_osc, p, dt * 0.5, int(round(t_conv / (dt * 0.5)))
    )
    dt_conv_max_err = float(
        max(np.max(np.abs(x_c1 - x_c2[::2])), np.max(np.abs(y_c1 - y_c2[::2])))
    )

    # 4. Supercritical Hopf square-root scaling fit: A_X^2 ~ c * (Delta_mu - Delta_mu_c)
    near_hopf = [r for r in sweep if dmu_c + 0.01 < r["delta_mu"] <= dmu_c + 0.45]
    if len(near_hopf) >= 3:
        dx_fit = np.array([r["delta_mu"] - dmu_c for r in near_hopf])
        y_fit = np.array([r["amp_x"] ** 2 for r in near_hopf])
        corr_hopf_sqrt = float(np.corrcoef(dx_fit, y_fit)[0, 1])
    else:
        corr_hopf_sqrt = 0.0

    # 5. AX:PCP Lean bound check (`SecondaryAxioms.lean#L111`: etaEntropyBalance <= 0)
    # With T = 1, dN = 0, delta_R = -Sigma_dot <= 0, order_work = theta * dLambda >= 0:
    # eta = delta_R / T - order_work <= 0 everywhere.
    max_eta_pcp = max(
        float(-r["sigma_mean"] - max(0.0, r["e_osc"])) for r in sweep
    )
    min_sigma_global = min(float(r["sigma_min"]) for r in sweep)
    min_x_global = min(float(r["min_x"]) for r in sweep)
    min_y_global = min(float(r["min_y"]) for r in sweep)

    # 6. AX:AIC via compute_triadic_aic_bits (EXCLUSIVELY)
    aic_osc = evaluate_aic_regime(osc_run, n_surrogates=n_surr, seed=seed, subsample=subsample_aic)
    aic_sub = evaluate_aic_regime(sub_run, n_surrogates=n_surr, seed=seed, subsample=subsample_aic)
    aic_eq = evaluate_aic_regime(eq_run, n_surrogates=n_surr, seed=seed, subsample=subsample_aic)

    # 7. Quantitative Acceptance Checks
    checks = {
        "entropy_nonnegative": bool(min_sigma_global >= -1e-15),
        "positivity_preserved": bool(min_x_global > 0.0 and min_y_global > 0.0),
        "dt_convergence_ok": bool(dt_conv_max_err < 1e-5),
        "cycle_identity_ok": bool(osc_run["cycle_identity_rel_err"] < 0.03),
        "ablation_eq_sigma_zero": bool(eq_run["sigma_mean"] < 1e-12),
        "ablation_eq_order_zero": bool(eq_run["e_osc"] < 1e-12 and eq_run["amp_x"] < 1e-6),
        "sub_hopf_order_zero": bool(sub_run["e_osc"] < 1e-10 and sub_run["sigma_mean"] > 0.1),
        "super_hopf_order_emerges": bool(osc_run["e_osc"] > 0.1 and osc_run["amp_x"] > 0.5),
        "cyclicity_nonzero": bool(abs(osc_run["omega_cyc"]) > 0.2 and osc_run["q_coh"] > 0.9),
        "pcp_bound_satisfied": bool(max_eta_pcp <= 1e-12 and osc_run["sigma_mean"] > hopf["sigma_dot_c"]),
        "aic_osc_coupled": bool(aic_osc["triadic_coupled"] and aic_osc["excess_bits"] > 0.5),
        "aic_sub_uncoupled": bool(not aic_sub["triadic_coupled"]),
        "aic_eq_uncoupled": bool(not aic_eq["triadic_coupled"]),
    }
    verdict = "PASS" if all(checks.values()) else "FAIL"

    # 8. Generate 4-panel diagnostic PNG
    out_png = _THIS_DIR / "exp23_brusselator_entropy_pcp.png"
    make_diagnostic_figure(out_png, sweep, hopf, eq_run, sub_run, osc_run, aic_osc, aic_sub, aic_eq)

    runtime_s = time.perf_counter() - t_start

    # Strip large arrays for JSON serialization
    sweep_compact = [
        {k: v for k, v in r.items() if k not in ("t", "x", "y", "sigma")}
        for r in sweep
    ]

    summary: Dict[str, Any] = {
        "experiment_id": "exp23_brusselator_entropy_pcp",
        "idea_id": "IDEA-025",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "verdict": verdict,
        "runtime_s": round(runtime_s, 3),
        "parameters": {
            "A": p.A,
            "k1_f": p.k1_f,
            "k1_r": p.k1_r,
            "k2_f": p.k2_f,
            "k2_r": p.k2_r,
            "k3_f": p.k3_f,
            "k3_r": p.k3_r,
            "dt": dt,
            "t_transient": t_trans,
            "t_measure": t_meas,
            "n_surrogates": n_surr,
        },
        "hopf_analytical": hopf,
        "regimes": {
            "equilibrium_ablation": {
                k: v for k, v in eq_run.items() if k not in ("t", "x", "y", "sigma")
            },
            "sub_hopf_ness": {
                k: v for k, v in sub_run.items() if k not in ("t", "x", "y", "sigma")
            },
            "oscillatory_noneq": {
                k: v for k, v in osc_run.items() if k not in ("t", "x", "y", "sigma")
            },
        },
        "pcp_diagnostics": {
            "min_sigma_global": min_sigma_global,
            "max_eta_pcp_bound": max_eta_pcp,
            "hopf_sqrt_amp_sq_r": corr_hopf_sqrt,
            "sub_hopf_dissipation_gap": float(hopf["sigma_dot_c"]),
            "osc_sigma_excess_over_fp": float(osc_run["sigma_mean"] - osc_run["sigma_fp"]),
        },
        "numerical_verification": {
            "dt_conv_max_err": dt_conv_max_err,
            "min_x_global": min_x_global,
            "min_y_global": min_y_global,
            "osc_cycle_identity_rel_err": float(osc_run["cycle_identity_rel_err"]),
        },
        "ax_aic_triadic": {
            "oscillatory_noneq": aic_osc,
            "sub_hopf_ness": aic_sub,
            "equilibrium_ablation": aic_eq,
        },
        "checks": checks,
        "sweep": sweep_compact,
        "artifacts": {
            "figure": "experiments/exp23_brusselator_entropy_pcp.png",
            "summary_json": "outlet/exp23_brusselator_entropy_pcp.json",
        },
    }

    out_json = _REPO_ROOT / "outlet" / "exp23_brusselator_entropy_pcp.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 23 (IDEA-025): Reversible Brusselator Entropy Production & AX:PCP"
    )
    parser.add_argument("--fast", action="store_true", help="Run fast CI mode (< 3 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed")
    args = parser.parse_args()

    res = run_experiment(fast=args.fast, seed=args.seed)
    hopf = res["hopf_analytical"]
    eq = res["regimes"]["equilibrium_ablation"]
    sub = res["regimes"]["sub_hopf_ness"]
    osc = res["regimes"]["oscillatory_noneq"]
    aic_osc = res["ax_aic_triadic"]["oscillatory_noneq"]
    aic_sub = res["ax_aic_triadic"]["sub_hopf_ness"]
    aic_eq = res["ax_aic_triadic"]["equilibrium_ablation"]
    num = res["numerical_verification"]

    print("=" * 76)
    print(f"ECIT Exp 23 (IDEA-025) — Reversible Brusselator & AX:PCP [{res['mode'].upper()}]")
    print("=" * 76)
    print(
        f"Hopf analytical : B_c = {hopf['B_c']:.6f}, Delta_mu_c = {hopf['delta_mu_c']:.6f} kBT, "
        f"Sigma_dot_c = {hopf['sigma_dot_c']:.6f}, omega_c = {hopf['omega_c']:.6f}"
    )
    print(
        f"Eq. ablation    : Delta_mu = {eq['delta_mu']:.2f}, Sigma_dot = {eq['sigma_mean']:.3e}, "
        f"E_osc = {eq['e_osc']:.3e}, A_X = {eq['amp_x']:.3e}"
    )
    print(
        f"Sub-Hopf NESS   : Delta_mu = {sub['delta_mu']:.2f}, Sigma_dot = {sub['sigma_mean']:.6f}, "
        f"E_osc = {sub['e_osc']:.3e}, A_X = {sub['amp_x']:.3e}"
    )
    print(
        f"Oscillatory     : Delta_mu = {osc['delta_mu']:.2f}, Sigma_dot = {osc['sigma_mean']:.6f} "
        f"(FP={osc['sigma_fp']:.6f}), E_osc = {osc['e_osc']:.6f}, A_X = {osc['amp_x']:.6f}, "
        f"Omega_cyc = {osc['omega_cyc']:.6f}, Q_coh = {osc['q_coh']:.4f}"
    )
    print(
        f"Numerical       : dt_err = {num['dt_conv_max_err']:.3e}, min_X = {num['min_x_global']:.4f}, "
        f"min_Y = {num['min_y_global']:.4f}, cycle_id_err = {num['osc_cycle_identity_rel_err']:.3e}"
    )
    print(
        f"AX:AIC (osc)    : aic={aic_osc['aic_bits']:.4f} b, null_p95={aic_osc['null_p95_bits']:.4f} b, "
        f"excess={aic_osc['excess_bits']:.4f} b, p={aic_osc['p_value']:.4f}, coupled={aic_osc['triadic_coupled']}"
    )
    print(
        f"AX:AIC (sub)    : aic={aic_sub['aic_bits']:.4f} b, null_p95={aic_sub['null_p95_bits']:.4f} b, "
        f"excess={aic_sub['excess_bits']:.4f} b, p={aic_sub['p_value']:.4f}, coupled={aic_sub['triadic_coupled']}"
    )
    print(
        f"AX:AIC (eq abl) : aic={aic_eq['aic_bits']:.4f} b, null_p95={aic_eq['null_p95_bits']:.4f} b, "
        f"excess={aic_eq['excess_bits']:.4f} b, p={aic_eq['p_value']:.4f}, coupled={aic_eq['triadic_coupled']}"
    )
    print(f"Checks          : {res['checks']}")
    print(f"Runtime         : {res['runtime_s']:.3f} s")
    print(f"FINAL VERDICT   : {res['verdict']}")
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
