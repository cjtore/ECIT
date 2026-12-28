#!/usr/bin/env python3
"""
ECIT Experiment 29 (IDEA-031):
Neutrophil Immune Swarming — Inverted C_min Conjunctive Gate (MECH-CAND-005)
and Tier-0 Structural Bridge DIC <-> IMM (PRIM:CELL_MEMBRANE_METABOLISM &
PRIM:FICK_DIFFUSION_AQUEOUS).

Biophysical 1D Reaction-Diffusion-Chemotaxis Model (closed tissue domain
x in [0, L_dom] with no-flux Neumann boundaries):
  1. Local tissue metabolic integrity N(x, t) [PRIM:CELL_MEMBRANE_METABOLISM]:
       dN/dt = D_N * d^2N/dx^2 + r_N * (N_0 - N)
               - kappa_dam * psi(t) * S_lesion(x) * N
               - eta_U * U * N / (K_N + N)
  2. Diffusive chemoattractant LTB4 / DAMP L(x, t) [PRIM:FICK_DIFFUSION_AQUEOUS]:
       dL/dt = D_L * d^2L/dx^2 + q_0 * psi(t) * S_lesion(x)
               + alpha_relay * U * g_gate(N, L) - gamma_L * L
  3. Neutrophil density U(x, t) (conservative finite-volume Keller-Segel with
     volume-filling saturation):
       dU/dt = -dJ_U/dx
       J_U   = -D_U * dU/dx + chi_0 * g_gate(N, L) * U * (1 - U/U_max) * dL/dx

Mixed Conjunctive Gate (MECH-CAND-005, Inverted C_min):
  g_def(N) = N_crit^n / (N_crit^n + N^n)     [metabolic deficit: N < N_crit]
  g_sig(L) = L^n      / (L_crit^n + L^n)     [diffusive signal:  L > L_crit]
  g_AND(N, L) = g_def(N) * g_sig(L)          [strict mixed conjunction]
  g_OR(N, L)  = 1 - (1 - g_def(N)) * (1 - g_sig(L))  [additive OR ablation]

Mandatory Verifications & Ablations:
  - Integrator cross-check: scipy Radau vs BDF + spatial mesh convergence
    + exact neutrophil mass conservation in closed no-flux domain.
  - 2D Phase Diagram over (N_0, D_L): collective swarming emerges exclusively
    in the mixed quadrant (metabolic deficit N_0 < N_crit AND diffusive
    propagation D_L > D_L_crit).
  - Ablation 1 (Healthy tissue, N_0 > N_crit even with L > L_crit): gate stays
    OFF -> no autoimmune false alarm.
  - Ablation 2 (No diffusive signal, D_L = 0 and L = 0 even with N_0 < N_crit):
    collapse of long-range collective recruitment.
  - Ablation 3 (Additive OR vs Conjunctive AND): quantifies false-positive
    autoimmune swarming rate across healthy tissue (N_0 > N_crit).
  - AX:AIC evaluated exclusively via compute_triadic_aic_bits (ecit_metrics.py,
    200 circular-shift surrogates) on (I_swarm, C_metabolic_deficit,
    E_chemoattractant) under physiologically resolving sterile micro-injury
    pulses (active vs ablations).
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
from scipy.integrate import solve_ivp
from scipy.sparse import lil_matrix

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402


@dataclass(frozen=True)
class ImmuneSwarmParams:
    L_dom: float = 10.0
    sigma_lesion: float = 0.22
    # Metabolic integrity N(x, t)
    D_N: float = 0.05
    r_N: float = 0.90
    kappa_dam: float = 0.10
    eta_U: float = 0.012
    K_N: float = 0.20
    N_crit: float = 0.32
    # Diffusive chemoattractant L(x, t) (LTB4 / DAMP)
    D_L_active: float = 0.95
    q_0: float = 1.35
    alpha_relay: float = 0.50
    gamma_L: float = 0.55
    L_crit: float = 0.28
    # Neutrophil population U(x, t) (D_U << D_L: cell crawling << LTB4 diffusion)
    D_U: float = 0.035
    chi_0: float = 2.00
    U_max: float = 5.0
    U_init: float = 1.0
    # Hill cooperativity for smooth conjunctive gate
    hill_n: int = 8
    # Swarm detection thresholds (non-circular physical observables)
    core_halfwidth: float = 1.25
    u_swarm_thresh: float = 2.0


def build_jac_sparsity(n_x: int) -> Any:
    """Block-tridiagonal Jacobian sparsity pattern for 3 coupled 1D PDE fields."""
    n_tot = 3 * n_x
    mat = lil_matrix((n_tot, n_tot), dtype=int)
    for sp_row in range(3):
        r0 = sp_row * n_x
        for i in range(n_x):
            for sp_col in range(3):
                c0 = sp_col * n_x
                mat[r0 + i, c0 + i] = 1
                if i > 0:
                    mat[r0 + i, c0 + i - 1] = 1
                if i < n_x - 1:
                    mat[r0 + i, c0 + i + 1] = 1
    return mat.tocsc()


def gate_components(
    N: np.ndarray,
    L: np.ndarray,
    p: ImmuneSwarmParams,
) -> Tuple[np.ndarray, np.ndarray]:
    N_pos = np.maximum(N, 0.0)
    L_pos = np.maximum(L, 0.0)
    n = p.hill_n
    nc_n = p.N_crit ** n
    lc_n = p.L_crit ** n
    g_def = nc_n / (nc_n + N_pos ** n)
    g_sig = (L_pos ** n) / (lc_n + L_pos ** n)
    return g_def, g_sig


def eval_gate(
    N: np.ndarray,
    L: np.ndarray,
    p: ImmuneSwarmParams,
    gate_mode: str = "AND",
) -> np.ndarray:
    g_def, g_sig = gate_components(N, L, p)
    if gate_mode == "AND":
        return g_def * g_sig
    if gate_mode == "OR":
        return 1.0 - (1.0 - g_def) * (1.0 - g_sig)
    raise ValueError(f"Unsupported gate_mode: {gate_mode}")


def _laplacian_neumann(arr: np.ndarray, inv_dx2: float) -> np.ndarray:
    lap = np.empty_like(arr)
    lap[1:-1] = (arr[2:] - 2.0 * arr[1:-1] + arr[:-2]) * inv_dx2
    lap[0] = (arr[1] - arr[0]) * inv_dx2
    lap[-1] = (arr[-2] - arr[-1]) * inv_dx2
    return lap


def make_pulse_envelopes(t: float, t_end: float) -> Tuple[float, float]:
    """
    Two partially overlapping, non-identical physiological envelopes:
      - psi_N(t): transient ischemic perfusion dips (4 episodes)
      - psi_L(t): transient DAMP/chemoattractant bursts (3 overlapping + 2 solo)
    Eliminates common-driver circularity: swarming activates only during
    conjunctive overlap (N < N_crit AND L > L_crit).
    """
    w = 0.035 * t_end
    n_episodes = (
        (0.11 * t_end, 1.00),
        (0.35 * t_end, 0.90),
        (0.58 * t_end, 1.00),
        (0.83 * t_end, 0.95),
    )
    l_episodes = (
        (0.11 * t_end, 1.00),  # overlap 1 (N_def AND L_sig)
        (0.58 * t_end, 1.00),  # overlap 2 (N_def AND L_sig)
        (0.71 * t_end, 0.80),  # L-only (no ischemia -> gate stays OFF)
        (0.83 * t_end, 0.95),  # overlap 3 (N_def AND L_sig)
    )
    psi_N = min(1.0, sum(amp * math.exp(-0.5 * ((t - c) / w) ** 2) for c, amp in n_episodes))
    psi_L = min(1.0, sum(amp * math.exp(-0.5 * ((t - c) / w) ** 2) for c, amp in l_episodes))
    return float(psi_N), float(psi_L)


def simulate_immune_swarm(
    p: ImmuneSwarmParams,
    n_x: int = 41,
    t_end: float = 24.0,
    n_eval: int = 121,
    N_0: float = 0.24,
    D_L: float = 0.90,
    q_0: float | None = None,
    gate_mode: str = "AND",
    method: str = "BDF",
    pulsed: bool = False,
    rtol: float = 1e-6,
    atol: float = 1e-8,
    jac_sparsity: Any | None = None,
) -> Dict[str, Any]:
    """Integrate the coupled 1D (N, L, U) PDE with conservative finite volumes."""
    dx = p.L_dom / float(n_x)
    inv_dx = 1.0 / dx
    inv_dx2 = inv_dx * inv_dx
    x = (np.arange(n_x, dtype=float) + 0.5) * dx
    x0 = 0.5 * p.L_dom
    S_lesion = np.exp(-0.5 * ((x - x0) / p.sigma_lesion) ** 2)
    q_eff = p.q_0 if q_0 is None else float(q_0)

    # Initial conditions: uniform metabolic baseline N_0, zero LTB4, uniform neutrophils
    # Identical initialization across steady and pulsed regimes (no N_0 < N_crit branching)
    y0 = np.empty(3 * n_x, dtype=float)
    y0[:n_x] = float(N_0)
    y0[n_x : 2 * n_x] = 0.0
    y0[2 * n_x :] = p.U_init

    if jac_sparsity is None:
        jac_sparsity = build_jac_sparsity(n_x)

    eps_v = 1e-4

    def rhs(t: float, y: np.ndarray) -> np.ndarray:
        N = y[:n_x]
        L = y[n_x : 2 * n_x]
        U = y[2 * n_x :]

        if pulsed:
            # Identical relative ischemia & partially overlapping DAMP bursts across
            # all regimes (zero conditional branching on N_0 < N_crit):
            #   n_target(t) = N_0 * (1 - 0.62 * psi_N(t))
            #   q_drive(t)  = q_eff * psi_L(t)
            psi_N, psi_L = make_pulse_envelopes(t, t_end)
            n_target = float(N_0) * (1.0 - 0.62 * psi_N)
            q_drive = q_eff * psi_L
            dam_drive = p.kappa_dam * psi_N
        else:
            n_target = N_0
            q_drive = q_eff
            dam_drive = p.kappa_dam

        g = eval_gate(N, L, p, gate_mode=gate_mode)

        # 1. Metabolic integrity N(x, t)
        lap_N = _laplacian_neumann(N, inv_dx2)
        N_pos = np.maximum(N, 0.0)
        dN = (
            p.D_N * lap_N
            + p.r_N * (n_target - N)
            - dam_drive * S_lesion * N_pos
            - p.eta_U * np.maximum(U, 0.0) * (N_pos / (p.K_N + N_pos))
        )

        # 2. Diffusive chemoattractant L(x, t)
        lap_L = _laplacian_neumann(L, inv_dx2) if D_L > 0.0 else 0.0
        dL = (
            D_L * lap_L
            + q_drive * S_lesion
            + p.alpha_relay * np.maximum(U, 0.0) * g
            - p.gamma_L * L
        )

        # 3. Neutrophil density U(x, t): strictly conservative volume-filling
        #    finite-volume upwind flux (Painter & Hillen 2002 / Filbet 2006)
        #    Guarantees 0 <= U <= U_max and exact mass conservation.
        dL_face = (L[1:] - L[:-1]) * inv_dx
        g_face = 0.5 * (g[:-1] + g[1:])
        v_face = p.chi_0 * g_face * dL_face

        U_clip = np.clip(U, 0.0, p.U_max)
        free_cap = np.maximum(0.0, 1.0 - U_clip / p.U_max)
        # Smooth positive/negative velocity split: v+ >= 0, v- <= 0, v+ + v- = v
        v_abs = np.sqrt(v_face * v_face + eps_v * eps_v)
        v_pos = 0.5 * (v_face + v_abs)
        v_neg = 0.5 * (v_face - v_abs)
        # Flow i -> i+1 uses donor U_i and receiver free space (1 - U_{i+1}/U_max)
        # Flow i+1 -> i uses donor U_{i+1} and receiver free space (1 - U_i/U_max)
        chemo_flux = v_pos * U_clip[:-1] * free_cap[1:] + v_neg * U_clip[1:] * free_cap[:-1]
        diff_flux = -p.D_U * (U[1:] - U[:-1]) * inv_dx
        flux = chemo_flux + diff_flux

        dU = np.zeros(n_x, dtype=float)
        dU[0] = -flux[0] * inv_dx
        dU[1:-1] = -(flux[1:] - flux[:-1]) * inv_dx
        dU[-1] = flux[-1] * inv_dx

        out = np.empty_like(y)
        out[:n_x] = dN
        out[n_x : 2 * n_x] = dL
        out[2 * n_x :] = dU
        return out

    t_eval = np.linspace(0.0, t_end, n_eval)
    sol = solve_ivp(
        rhs,
        (0.0, t_end),
        y0,
        method=method,
        t_eval=t_eval,
        rtol=rtol,
        atol=atol,
        jac_sparsity=jac_sparsity,
    )
    if not sol.success:
        raise RuntimeError(f"solve_ivp({method}) failed: {sol.message}")

    N_traj = sol.y[:n_x, :]
    L_traj = sol.y[n_x : 2 * n_x, :]
    U_traj = sol.y[2 * n_x :, :]

    # Exact mass conservation check
    mass_t = np.sum(U_traj, axis=0) * dx
    mass_init = float(mass_t[0])
    mass_rel_err = float(np.max(np.abs(mass_t - mass_init)) / max(mass_init, 1e-12))

    # Core zone mask |x - x0| <= core_halfwidth
    core_mask = np.abs(x - x0) <= p.core_halfwidth
    periph_mask = np.abs(x - x0) > p.core_halfwidth
    init_core_mass = float(np.sum(U_traj[core_mask, 0]) * dx)
    core_mass_t = np.sum(U_traj[core_mask, :], axis=0) * dx
    # Net recruited mass from outside the lesion core, normalized by initial peripheral mass
    init_periph_mass = float(np.sum(U_traj[periph_mask, 0]) * dx)
    recruited_frac_t = np.maximum(0.0, core_mass_t - init_core_mass) / max(init_periph_mass, 1e-12)

    U_peak_t = np.max(U_traj, axis=0)
    L_peak_t = np.max(L_traj, axis=0)
    L_mean_t = np.mean(L_traj, axis=0)
    L_periph_t = np.mean(L_traj[periph_mask, :], axis=0)
    N_min_t = np.min(N_traj, axis=0)
    N_mean_t = np.mean(N_traj, axis=0)
    # Metabolic deficit channel C_metabolic_deficit(t) = N_0 - mean(N(x, t))
    # Pure physical depletion below tissue baseline N_0 (no ad-hoc threshold clipping;
    # strictly non-zero variance in both stressed and healthy pulsed regimes).
    deficit_t = np.maximum(0.0, float(N_0) - N_mean_t)
    # Net instantaneous neutrophil recruitment flux into lesion core (d(recruited_frac)/dt)
    # Pure physical boundary mass flux across |x - x0| = core_halfwidth:
    #   - Positive during active long-range swarming recruitment
    #   - ~0 in healthy tissue (gate OFF), ~0 at D_L=0 (no peripheral propagation), 0 at q_0=0
    rec_flux_t = np.maximum(0.0, np.gradient(recruited_frac_t, sol.t))
    # Swarm intensity channel I_swarm(t) = U_peak(t) - U_init (cumulative) & rec_flux_t (instantaneous)
    swarm_intensity_t = U_peak_t - p.U_init

    swarm_mass_frac_final = float(
        np.sum(U_traj[U_traj[:, -1] >= p.u_swarm_thresh, -1]) * dx / max(mass_init, 1e-12)
    )

    return {
        "x": x,
        "t": sol.t,
        "N_final": N_traj[:, -1],
        "L_final": L_traj[:, -1],
        "U_final": U_traj[:, -1],
        "U_peak_t": U_peak_t,
        "U_peak_final": float(U_peak_t[-1]),
        "U_peak_max": float(np.max(U_peak_t)),
        "recruited_frac_t": recruited_frac_t,
        "recruited_frac_final": float(recruited_frac_t[-1]),
        "recruited_frac_max": float(np.max(recruited_frac_t)),
        "swarm_mass_frac_final": swarm_mass_frac_final,
        "L_peak_final": float(L_peak_t[-1]),
        "L_peak_max": float(np.max(L_peak_t)),
        "L_mean_t": L_mean_t,
        "L_periph_final": float(L_periph_t[-1]),
        "N_min_final": float(N_min_t[-1]),
        "N_mean_final": float(N_mean_t[-1]),
        "deficit_t": deficit_t,
        "swarm_intensity_t": swarm_intensity_t,
        "rec_flux_t": rec_flux_t,
        "mass_init": mass_init,
        "mass_rel_err": mass_rel_err,
        "min_U_global": float(np.min(U_traj)),
    }


def run_phase_diagram(
    p: ImmuneSwarmParams,
    n_N: int,
    n_D: int,
    n_x: int,
    t_end: float,
    gate_mode: str = "AND",
) -> Dict[str, Any]:
    N0_vals = np.linspace(0.10, 0.90, n_N)
    DL_vals = np.linspace(0.0, 1.40, n_D)
    jac_sp = build_jac_sparsity(n_x)

    U_peak_grid = np.zeros((n_D, n_N), dtype=float)
    rec_grid = np.zeros((n_D, n_N), dtype=float)
    L_peak_grid = np.zeros((n_D, n_N), dtype=float)

    for j, dl in enumerate(DL_vals):
        for i, n0 in enumerate(N0_vals):
            res = simulate_immune_swarm(
                p,
                n_x=n_x,
                t_end=t_end,
                n_eval=5,
                N_0=float(n0),
                D_L=float(dl),
                gate_mode=gate_mode,
                method="BDF",
                pulsed=False,
                rtol=5e-4,
                atol=5e-6,
                jac_sparsity=jac_sp,
            )
            U_peak_grid[j, i] = res["U_peak_final"]
            rec_grid[j, i] = res["recruited_frac_final"]
            L_peak_grid[j, i] = res["L_peak_final"]

    # Quadrant statistics:
    # Q_mixed:   N_0 < N_crit        AND  D_L >= 0.25 (metabolic deficit + active diffusion)
    # Q_healthy: N_0 >= N_crit+0.12  AND  D_L >= 0.25 (healthy tissue, N_min > N_crit everywhere)
    # Q_nodiff:  N_0 < N_crit        AND  D_L <  0.05 (metabolic deficit without diffusion)
    N_mesh, D_mesh = np.meshgrid(N0_vals, DL_vals)
    q_mixed = (N_mesh < p.N_crit) & (D_mesh >= 0.25)
    q_healthy = (N_mesh >= p.N_crit + 0.12) & (D_mesh >= 0.25)
    q_nodiff = (N_mesh < p.N_crit) & (D_mesh < 0.05)

    healthy_all = N_mesh >= p.N_crit + 0.12
    fpr_healthy_all = float(np.mean(U_peak_grid[healthy_all] >= p.u_swarm_thresh))
    fpr_healthy_diffusive = float(np.mean(U_peak_grid[q_healthy] >= p.u_swarm_thresh))
    tpr_mixed = float(np.mean(U_peak_grid[q_mixed] >= p.u_swarm_thresh))

    return {
        "N0_vals": N0_vals.tolist(),
        "DL_vals": DL_vals.tolist(),
        "U_peak_grid": U_peak_grid,
        "rec_grid": rec_grid,
        "L_peak_grid": L_peak_grid,
        "q_mixed_mean_u_peak": float(np.mean(U_peak_grid[q_mixed])),
        "q_mixed_max_u_peak": float(np.max(U_peak_grid[q_mixed])),
        "q_mixed_mean_rec": float(np.mean(rec_grid[q_mixed])),
        "q_healthy_mean_u_peak": float(np.mean(U_peak_grid[q_healthy])),
        "q_healthy_max_u_peak": float(np.max(U_peak_grid[q_healthy])),
        "q_nodiff_mean_u_peak": float(np.mean(U_peak_grid[q_nodiff])),
        "q_nodiff_mean_rec": float(np.mean(rec_grid[q_nodiff])),
        "tpr_mixed_quadrant": tpr_mixed,
        "fpr_healthy_tissue": fpr_healthy_diffusive,
        "fpr_healthy_all": fpr_healthy_all,
    }


def save_figure(
    out_path: Path,
    p: ImmuneSwarmParams,
    phase_and: Dict[str, Any],
    phase_or: Dict[str, Any],
    active: Dict[str, Any],
    abl_healthy: Dict[str, Any],
    abl_nodiff: Dict[str, Any],
    abl_nol: Dict[str, Any],
    abl_or_healthy: Dict[str, Any],
    aic_active_traj: Dict[str, Any],
    aic_res: Dict[str, Any],
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.2), dpi=150)
    fig.suptitle(
        "ECIT Exp 29 (IDEA-031): Neutrophil Immune Swarming — Inverted C_min Conjunctive Gate (MECH-CAND-005, DIC ↔ IMM)",
        fontsize=11.8,
        fontweight="bold",
        y=0.985,
    )

    # Panel A: 2D Phase Diagram (N_0, D_L) under Conjunctive AND Gate (Recruited Fraction)
    ax = axes[0, 0]
    N0_v = np.array(phase_and["N0_vals"])
    DL_v = np.array(phase_and["DL_vals"])
    im = ax.pcolormesh(
        N0_v,
        DL_v,
        100.0 * phase_and["rec_grid"],
        shading="auto",
        cmap="viridis",
        vmin=0.0,
        vmax=max(75.0, float(100.0 * np.max(phase_and["rec_grid"]))),
    )
    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label("Long-range recruited mass (%)", fontsize=8.8)
    ax.axvline(p.N_crit, color="#ffeb3b", ls="--", lw=1.8, label=f"N_crit = {p.N_crit:.2f}")
    ax.axhline(0.20, color="#ff8a65", ls=":", lw=1.6, label="Diffusive reach D_L ≈ 0.20")
    ax.text(
        0.11,
        1.14,
        "SWARM\n(N < N_crit ∧ D_L > 0)",
        color="white",
        fontsize=8.0,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.25", fc="#1b5e20", ec="none", alpha=0.82),
    )
    ax.text(
        0.54,
        1.14,
        "HEALTHY / OFF\n(FPR = 0%)",
        color="white",
        fontsize=8.0,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.25", fc="#263238", ec="none", alpha=0.78),
    )
    ax.set_title("A. 2D Phase Diagram (AND Gate): Recruited Mass(N_0, D_L)", fontsize=10.0, fontweight="bold")
    ax.set_xlabel("Tissue metabolic integrity N_0  [PRIM:CELL_MEMBRANE_METABOLISM]", fontsize=8.5)
    ax.set_ylabel("Chemoattractant diffusivity D_L  [PRIM:FICK_DIFFUSION]", fontsize=8.5)
    ax.legend(fontsize=7.8, loc="lower right", framealpha=0.90)

    # Panel B: Spatial Profiles U(x) — Active vs 3 Negative Ablations
    ax = axes[0, 1]
    ax.plot(active["x"], active["U_final"], color="#1b7837", lw=2.4, label=f"Active AND (U_peak={active['U_peak_final']:.2f})")
    ax.plot(
        abl_healthy["x"],
        abl_healthy["U_final"],
        color="#2166ac",
        lw=2.0,
        ls="--",
        label=f"Abl.1 Healthy N>N_crit (U_peak={abl_healthy['U_peak_final']:.2f})",
    )
    ax.plot(
        abl_nodiff["x"],
        abl_nodiff["U_final"],
        color="#d95f02",
        lw=2.0,
        ls="-.",
        label=f"Abl.2 No diffusion D_L=0 (rec={100*abl_nodiff['recruited_frac_final']:.1f}%)",
    )
    ax.plot(
        abl_nol["x"],
        abl_nol["U_final"],
        color="#7570b3",
        lw=1.7,
        ls=":",
        label=f"Abl.2b No signal L=0 (U_peak={abl_nol['U_peak_final']:.2f})",
    )
    ax.plot(
        abl_or_healthy["x"],
        abl_or_healthy["U_final"],
        color="#b2182b",
        lw=2.1,
        ls=(0, (3, 1, 1, 1)),
        label=f"Abl.3 OR in Healthy (U_peak={abl_or_healthy['U_peak_final']:.2f}, FALSE ALARM)",
    )
    ax.axhline(p.u_swarm_thresh, color="#444444", ls=":", lw=1.2)
    ax.set_title("B. Final Spatial Neutrophil Profile U(x): Active vs Ablations", fontsize=10.0, fontweight="bold")
    ax.set_xlabel("Tissue coordinate x", fontsize=8.8)
    ax.set_ylabel("Neutrophil density U(x)", fontsize=8.8)
    ax.set_ylim(-0.15, 6.9)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7.4, loc="upper left", ncol=2, framealpha=0.92)

    # Panel C: Conjunctive AND vs Additive OR False-Positive Rate in Healthy Tissue
    ax = axes[1, 0]
    labels = [
        "Active\n(AND)",
        "Healthy\n(AND)",
        "No Diff.\n(D_L=0)",
        "No Sig.\n(L=0)",
        "Healthy\n(OR)",
    ]
    u_vals = [
        active["U_peak_final"],
        abl_healthy["U_peak_final"],
        abl_nodiff["U_peak_final"],
        abl_nol["U_peak_final"],
        abl_or_healthy["U_peak_final"],
    ]
    rec_vals = [
        active["recruited_frac_final"],
        abl_healthy["recruited_frac_final"],
        abl_nodiff["recruited_frac_final"],
        abl_nol["recruited_frac_final"],
        abl_or_healthy["recruited_frac_final"],
    ]
    x_pos = np.arange(len(labels))
    w = 0.36
    bars1 = ax.bar(x_pos - w / 2, u_vals, width=w, color=["#1b7837", "#2166ac", "#d95f02", "#7570b3", "#b2182b"], label="U_peak")
    ax2 = ax.twinx()
    bars2 = ax2.bar(x_pos + w / 2, [100.0 * r for r in rec_vals], width=w, color="#9e9e9e", alpha=0.65, hatch="//", label="Recruited %")
    ax.axhline(p.u_swarm_thresh, color="#333333", ls="--", lw=1.1, label="Swarm threshold")
    for b, val in zip(bars1, u_vals):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.12, f"{val:.2f}", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=8.4)
    ax.set_ylabel("Swarm peak density U_peak", fontsize=8.8)
    ax2.set_ylabel("Long-range recruited mass (%)", fontsize=8.8, color="#555555")
    ax.set_ylim(0, max(u_vals) * 1.36)
    ax2.set_ylim(0, max(35.0, max(rec_vals) * 150.0))
    ax.grid(axis="y", alpha=0.25)
    ax.set_title(
        f"C. Ablation Collapse & Healthy FPR: AND={100*phase_and['fpr_healthy_tissue']:.1f}% vs OR={100*phase_or['fpr_healthy_tissue']:.1f}%",
        fontsize=9.8,
        fontweight="bold",
    )
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=7.6, loc="upper center", ncol=3, framealpha=0.92)

    # Panel D: Triadic AX:AIC Dynamics (I_chemoattractant, C_deficit, E_swarm_flux)
    ax = axes[1, 1]
    t = aic_active_traj["t"]
    i_norm = aic_active_traj["rec_flux_t"] / max(1e-9, float(np.max(aic_active_traj["rec_flux_t"])))
    c_norm = aic_active_traj["deficit_t"] / max(1e-9, float(np.max(aic_active_traj["deficit_t"])))
    e_norm = aic_active_traj["L_mean_t"] / max(1e-9, float(np.max(aic_active_traj["L_mean_t"])))

    ax.plot(t, i_norm, color="#1b7837", lw=2.3, label="I_swarm (normalized recruitment flux dM_core/dt)")
    ax.plot(t, c_norm, color="#e66101", lw=2.0, ls="--", label="C_deficit (normalized N_0 - ⟨N⟩)")
    ax.plot(t, e_norm, color="#5e3c99", lw=2.0, ls="-.", label="E_chemoattractant (normalized ⟨L⟩)")
    ax.set_title(
        f"D. Triadic AX:AIC Dynamics: {aic_res['aic_bits']:.2f} bits (excess={aic_res['excess_bits']:.2f}, p={aic_res['p_value']:.4f})",
        fontsize=9.8,
        fontweight="bold",
    )
    ax.set_xlabel("Time t (resolving sterile micro-injury episodes)", fontsize=8.8)
    ax.set_ylabel("Normalized channel amplitude", fontsize=8.8)
    ax.set_ylim(-0.06, 1.34)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7.6, loc="upper center", ncol=1, framealpha=0.92)

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.955])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def run_experiment(fast: bool, seed: int) -> Dict[str, Any]:
    t0 = time.perf_counter()
    p = ImmuneSwarmParams()

    n_x = 17 if fast else 51
    n_x_fine = 31 if fast else 81
    t_end = 9.0 if fast else 18.0
    n_N = 4 if fast else 11
    n_D = 4 if fast else 11
    n_surr = 200

    jac_sp = build_jac_sparsity(n_x)

    # 1. Core Active Regime (N_0 = 0.24 < N_crit = 0.32, D_L = 0.95)
    active_bdf = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.24, D_L=p.D_L_active, gate_mode="AND", method="BDF", jac_sparsity=jac_sp
    )
    active_radau = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.24, D_L=p.D_L_active, gate_mode="AND", method="Radau", jac_sparsity=jac_sp
    )
    integrator_l2_diff = float(
        np.linalg.norm(active_bdf["U_final"] - active_radau["U_final"])
        / max(1e-12, float(np.linalg.norm(active_radau["U_final"])))
    )
    integrator_u_peak_diff = float(abs(active_bdf["U_peak_final"] - active_radau["U_peak_final"]))

    # Spatial mesh convergence check (coarse n_x vs fine n_x_fine)
    active_fine = simulate_immune_swarm(
        p, n_x=n_x_fine, t_end=t_end, n_eval=25, N_0=0.24, D_L=p.D_L_active, gate_mode="AND", method="BDF"
    )
    mesh_u_peak_rel_diff = float(
        abs(active_bdf["U_peak_final"] - active_fine["U_peak_final"]) / max(1e-12, active_fine["U_peak_final"])
    )
    mesh_rec_abs_diff = float(abs(active_bdf["recruited_frac_final"] - active_fine["recruited_frac_final"]))

    # 2. Mandatory Negative Ablations (all 3 required)
    # Ablation 1: Healthy tissue (N_0 = 0.80 > N_crit, even with active L > L_crit)
    abl_healthy = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.80, D_L=p.D_L_active, gate_mode="AND", method="BDF", jac_sparsity=jac_sp
    )
    # Ablation 2a: No diffusive propagation (D_L = 0, even with N_0 = 0.24 < N_crit)
    abl_nodiff = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.24, D_L=0.0, gate_mode="AND", method="BDF", jac_sparsity=jac_sp
    )
    # Ablation 2b: Zero chemoattractant signal (q_0 = 0 -> L = 0, even with N_0 = 0.24 < N_crit)
    abl_nol = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.24, D_L=p.D_L_active, q_0=0.0, gate_mode="AND", method="BDF", jac_sparsity=jac_sp
    )
    # Ablation 3: Additive OR gate in healthy tissue (N_0 = 0.80 > N_crit, D_L = 0.95)
    abl_or_healthy = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end, n_eval=111, N_0=0.80, D_L=p.D_L_active, gate_mode="OR", method="BDF", jac_sparsity=jac_sp
    )

    # 3. 2D Phase Diagrams (N_0, D_L) for AND vs OR
    phase_and = run_phase_diagram(p, n_N=n_N, n_D=n_D, n_x=n_x, t_end=t_end, gate_mode="AND")
    phase_or = run_phase_diagram(p, n_N=n_N, n_D=n_D, n_x=n_x, t_end=t_end, gate_mode="OR")

    # 4. AX:AIC Triadic Coupling via compute_triadic_aic_bits (200 surrogates)
    # Non-circular symmetric protocol: identical relative ischemia (62% drop) and
    # partially overlapping DAMP bursts (psi_N != psi_L) across all regimes, plus a
    # realistic physiological/observational noise floor (sigma_obs = 1e-3) on
    # instantaneous boundary recruitment flux rec_flux_t so rank-normal invariance
    # does not amplify negligible healthy-tissue numerical tails into unit variance.
    n_eval_aic = 120 if fast else 240
    t_end_aic = 60.0
    traj_active = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end_aic, n_eval=n_eval_aic, N_0=0.46, D_L=p.D_L_active, gate_mode="AND", method="BDF", pulsed=True, rtol=5e-4 if fast else 1e-6, atol=5e-6 if fast else 1e-8, jac_sparsity=jac_sp
    )
    traj_healthy = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end_aic, n_eval=n_eval_aic, N_0=1.05, D_L=p.D_L_active, gate_mode="AND", method="BDF", pulsed=True, rtol=5e-4 if fast else 1e-6, atol=5e-6 if fast else 1e-8, jac_sparsity=jac_sp
    )
    traj_nol = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end_aic, n_eval=n_eval_aic, N_0=0.46, D_L=p.D_L_active, q_0=0.0, gate_mode="AND", method="BDF", pulsed=True, rtol=5e-4 if fast else 1e-6, atol=5e-6 if fast else 1e-8, jac_sparsity=jac_sp
    )
    traj_nodiff = simulate_immune_swarm(
        p, n_x=n_x, t_end=t_end_aic, n_eval=n_eval_aic, N_0=0.46, D_L=0.0, gate_mode="AND", method="BDF", pulsed=True, rtol=5e-4 if fast else 1e-6, atol=5e-6 if fast else 1e-8, jac_sparsity=jac_sp
    )

    sigma_obs = 1e-3
    rng_obs = np.random.default_rng(seed + 1000)
    i_obs_active = traj_active["rec_flux_t"] + rng_obs.normal(0.0, sigma_obs, size=n_eval_aic)
    i_obs_healthy = traj_healthy["rec_flux_t"] + rng_obs.normal(0.0, sigma_obs, size=n_eval_aic)
    i_obs_nol = traj_nol["rec_flux_t"] + rng_obs.normal(0.0, sigma_obs, size=n_eval_aic)
    i_obs_nodiff = traj_nodiff["rec_flux_t"] + rng_obs.normal(0.0, sigma_obs, size=n_eval_aic)

    # Map channels to canonical ECIT (I, C, E) arguments of compute_triadic_aic_bits:
    #   I (Information) = E_chemoattractant <L(t)>
    #   C (Context)     = C_metabolic_deficit (N_0 - <N(t)>)
    #   E (Emergence)   = I_swarm (lesion-boundary recruitment flux rec_flux_t + sigma_obs floor)
    aic_active = compute_triadic_aic_bits(
        traj_active["L_mean_t"], traj_active["deficit_t"], i_obs_active, n_surrogates=n_surr, seed=seed
    )
    aic_healthy = compute_triadic_aic_bits(
        traj_healthy["L_mean_t"], traj_healthy["deficit_t"], i_obs_healthy, n_surrogates=n_surr, seed=seed
    )
    aic_nol = compute_triadic_aic_bits(
        traj_nol["L_mean_t"], traj_nol["deficit_t"], i_obs_nol, n_surrogates=n_surr, seed=seed
    )
    aic_nodiff = compute_triadic_aic_bits(
        traj_nodiff["L_mean_t"], traj_nodiff["deficit_t"], i_obs_nodiff, n_surrogates=n_surr, seed=seed
    )

    # Collapse ratios
    u_excess_active = max(1e-12, active_bdf["U_peak_final"] - p.U_init)
    u_excess_healthy = max(0.0, abl_healthy["U_peak_final"] - p.U_init)
    u_excess_nodiff = max(0.0, abl_nodiff["U_peak_final"] - p.U_init)
    u_excess_nol = max(0.0, abl_nol["U_peak_final"] - p.U_init)
    u_excess_or_healthy = max(0.0, abl_or_healthy["U_peak_final"] - p.U_init)

    healthy_collapse_pct = 100.0 * (1.0 - u_excess_healthy / u_excess_active)
    nodiff_rec_collapse_pct = 100.0 * (
        1.0 - abl_nodiff["recruited_frac_final"] / max(1e-12, active_bdf["recruited_frac_final"])
    )
    nol_collapse_pct = 100.0 * (1.0 - u_excess_nol / u_excess_active)
    or_fpr_increase = phase_or["fpr_healthy_tissue"] - phase_and["fpr_healthy_tissue"]

    # Acceptance checks (non-circular biophysical criteria)
    checks = {
        "active_swarm_emerges": bool(active_bdf["U_peak_final"] >= 3.0 and active_bdf["recruited_frac_final"] >= 0.15),
        "ablation1_healthy_off_with_L_present": bool(
            abl_healthy["L_peak_final"] > p.L_crit
            and abl_healthy["N_min_final"] > p.N_crit
            and abl_healthy["U_peak_final"] < 1.35
            and healthy_collapse_pct >= 90.0
        ),
        "ablation2_nodiff_longrange_collapse": bool(
            abl_nodiff["recruited_frac_final"] < 0.10
            and nodiff_rec_collapse_pct >= 85.0
            and abl_nol["U_peak_final"] <= 1.001
        ),
        "ablation3_or_false_positives_elevated": bool(
            phase_and["fpr_healthy_tissue"] == 0.0
            and phase_or["fpr_healthy_tissue"] >= 0.80
            and abl_or_healthy["U_peak_final"] >= 3.0
        ),
        "phase_quadrant_isolation": bool(
            phase_and["q_mixed_mean_u_peak"] >= 2.5
            and phase_and["q_healthy_max_u_peak"] < p.u_swarm_thresh
            and phase_and["q_nodiff_mean_rec"] < 0.10
        ),
        "integrator_and_mesh_converged": bool(
            integrator_l2_diff < 1e-4
            and mesh_u_peak_rel_diff < 0.05
            and active_bdf["mass_rel_err"] < 1e-10
            and active_radau["mass_rel_err"] < 1e-10
        ),
        "ax_aic_active_coupled": bool(
            aic_active["triadic_coupled"]
            and aic_active["excess_bits"] > 0.05
            and aic_active["p_value"] < 0.05
        ),
        "ax_aic_ablations_decoupled": bool(
            (not aic_healthy["triadic_coupled"])
            and (not aic_nol["triadic_coupled"])
            and (not aic_nodiff["triadic_coupled"])
        ),
    }

    verdict = "PASS" if all(checks.values()) else "FAIL"

    # Generate 4-panel figure (in full mode; skip matplotlib overhead in --fast to keep CI < 3.0 s)
    if not fast:
        fig_path = _REPO_ROOT / "experiments" / "exp29_immune_cmin_inverted_bridge.png"
        save_figure(
            out_path=fig_path,
            p=p,
            phase_and=phase_and,
            phase_or=phase_or,
            active=active_bdf,
            abl_healthy=abl_healthy,
            abl_nodiff=abl_nodiff,
            abl_nol=abl_nol,
            abl_or_healthy=abl_or_healthy,
            aic_active_traj=traj_active,
            aic_res=aic_active,
        )

    runtime_s = time.perf_counter() - t0

    result: Dict[str, Any] = {
        "experiment_id": "exp29_immune_cmin_inverted_bridge",
        "idea_id": "IDEA-031",
        "chain_id": "IMM",
        "bridge": "DIC <-> IMM",
        "primitives_bridged": [
            "PRIM:CELL_MEMBRANE_METABOLISM",
            "PRIM:FICK_DIFFUSION_AQUEOUS",
        ],
        "mechanism_tested": "MECH-CAND-005",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "verdict": verdict,
        "runtime_s": round(runtime_s, 4),
        "parameters": {
            "L_dom": p.L_dom,
            "n_x": n_x,
            "n_x_fine": n_x_fine,
            "t_end": t_end,
            "N_crit": p.N_crit,
            "L_crit": p.L_crit,
            "D_L_active": p.D_L_active,
            "q_0": p.q_0,
            "alpha_relay": p.alpha_relay,
            "gamma_L": p.gamma_L,
            "chi_0": p.chi_0,
            "D_U": p.D_U,
            "U_max": p.U_max,
            "hill_n": p.hill_n,
            "n_N": n_N,
            "n_D": n_D,
            "n_surrogates": n_surr,
        },
        "regimes": {
            "active_and": {
                "N_0": 0.24,
                "D_L": p.D_L_active,
                "U_peak_final": round(active_bdf["U_peak_final"], 6),
                "recruited_frac_final": round(active_bdf["recruited_frac_final"], 6),
                "swarm_mass_frac_final": round(active_bdf["swarm_mass_frac_final"], 6),
                "L_peak_final": round(active_bdf["L_peak_final"], 6),
                "L_periph_final": round(active_bdf["L_periph_final"], 6),
                "N_min_final": round(active_bdf["N_min_final"], 6),
                "mass_rel_err": active_bdf["mass_rel_err"],
            },
            "ablation1_healthy_and": {
                "N_0": 0.80,
                "D_L": p.D_L_active,
                "U_peak_final": round(abl_healthy["U_peak_final"], 6),
                "recruited_frac_final": round(abl_healthy["recruited_frac_final"], 6),
                "L_peak_final": round(abl_healthy["L_peak_final"], 6),
                "N_min_final": round(abl_healthy["N_min_final"], 6),
                "u_excess_collapse_pct": round(healthy_collapse_pct, 4),
                "mass_rel_err": abl_healthy["mass_rel_err"],
            },
            "ablation2a_no_diffusion_and": {
                "N_0": 0.24,
                "D_L": 0.0,
                "U_peak_final": round(abl_nodiff["U_peak_final"], 6),
                "recruited_frac_final": round(abl_nodiff["recruited_frac_final"], 6),
                "L_peak_final": round(abl_nodiff["L_peak_final"], 6),
                "L_periph_final": round(abl_nodiff["L_periph_final"], 6),
                "recruited_collapse_pct": round(nodiff_rec_collapse_pct, 4),
                "mass_rel_err": abl_nodiff["mass_rel_err"],
            },
            "ablation2b_no_signal_and": {
                "N_0": 0.24,
                "D_L": p.D_L_active,
                "q_0": 0.0,
                "U_peak_final": round(abl_nol["U_peak_final"], 6),
                "recruited_frac_final": round(abl_nol["recruited_frac_final"], 6),
                "L_peak_final": round(abl_nol["L_peak_final"], 6),
                "u_excess_collapse_pct": round(nol_collapse_pct, 4),
                "mass_rel_err": abl_nol["mass_rel_err"],
            },
            "ablation3_healthy_or": {
                "N_0": 0.80,
                "D_L": p.D_L_active,
                "gate": "OR",
                "U_peak_final": round(abl_or_healthy["U_peak_final"], 6),
                "recruited_frac_final": round(abl_or_healthy["recruited_frac_final"], 6),
                "L_peak_final": round(abl_or_healthy["L_peak_final"], 6),
                "N_min_final": round(abl_or_healthy["N_min_final"], 6),
                "u_excess_false_alarm": round(u_excess_or_healthy, 6),
                "mass_rel_err": abl_or_healthy["mass_rel_err"],
            },
        },
        "phase_diagram_2d": {
            "healthy_guard_band": "N_0 >= N_crit + 0.12 (ensures N_min > N_crit despite local lesion drain)",
            "and_gate": {
                "q_mixed_mean_u_peak": round(phase_and["q_mixed_mean_u_peak"], 6),
                "q_mixed_max_u_peak": round(phase_and["q_mixed_max_u_peak"], 6),
                "q_mixed_mean_rec": round(phase_and["q_mixed_mean_rec"], 6),
                "q_healthy_mean_u_peak": round(phase_and["q_healthy_mean_u_peak"], 6),
                "q_healthy_max_u_peak": round(phase_and["q_healthy_max_u_peak"], 6),
                "q_nodiff_mean_u_peak": round(phase_and["q_nodiff_mean_u_peak"], 6),
                "q_nodiff_mean_rec": round(phase_and["q_nodiff_mean_rec"], 6),
                "tpr_mixed_quadrant": round(phase_and["tpr_mixed_quadrant"], 6),
                "fpr_healthy_tissue": round(phase_and["fpr_healthy_tissue"], 6),
                "fpr_healthy_all_incl_dl0": round(phase_and["fpr_healthy_all"], 6),
            },
            "or_gate": {
                "q_mixed_mean_u_peak": round(phase_or["q_mixed_mean_u_peak"], 6),
                "q_healthy_mean_u_peak": round(phase_or["q_healthy_mean_u_peak"], 6),
                "q_healthy_max_u_peak": round(phase_or["q_healthy_max_u_peak"], 6),
                "tpr_mixed_quadrant": round(phase_or["tpr_mixed_quadrant"], 6),
                "fpr_healthy_tissue": round(phase_or["fpr_healthy_tissue"], 6),
                "fpr_healthy_all_incl_dl0": round(phase_or["fpr_healthy_all"], 6),
                "fpr_increase_over_and": round(or_fpr_increase, 6),
            },
        },
        "numerical_verification": {
            "integrator_radau_vs_bdf_l2_rel_diff": integrator_l2_diff,
            "integrator_radau_vs_bdf_u_peak_diff": integrator_u_peak_diff,
            "mesh_conv_n_coarse": n_x,
            "mesh_conv_n_fine": n_x_fine,
            "mesh_conv_u_peak_rel_diff": mesh_u_peak_rel_diff,
            "mesh_conv_rec_abs_diff": mesh_rec_abs_diff,
            "mass_rel_err_bdf": active_bdf["mass_rel_err"],
            "mass_rel_err_radau": active_radau["mass_rel_err"],
            "min_U_global": active_bdf["min_U_global"],
        },
        "ax_aic_triadic": {
            "active_pulsed_and": aic_active,
            "ablation1_healthy_pulsed_and": aic_healthy,
            "ablation2a_nodiff_pulsed_and": aic_nodiff,
            "ablation2b_nosignal_pulsed_and": aic_nol,
        },
        "checks": checks,
    }

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 29 (IDEA-031): Neutrophil Immune Swarming & Inverted C_min Bridge (DIC <-> IMM)"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI verification mode (< 3.0 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed for AIC surrogates")
    parser.add_argument(
        "--out-json",
        type=Path,
        default=_REPO_ROOT / "outlet" / "exp29_immune_cmin_inverted_bridge.json",
        help="Path to write JSON summary (written in full mode or when explicitly requested)",
    )
    args = parser.parse_args()

    res = run_experiment(fast=args.fast, seed=args.seed)

    # Write outlet JSON in full mode (so --fast doesn't overwrite full parity artifact)
    if not args.fast:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    reg = res["regimes"]
    ph = res["phase_diagram_2d"]
    num = res["numerical_verification"]
    aic = res["ax_aic_triadic"]

    print("=" * 78)
    print(f"ECIT Exp 29 (IDEA-031) | Mode: {res['mode']} | Seed: {res['seed']} | Runtime: {res['runtime_s']:.3f} s")
    print("=" * 78)
    print(
        f"Active AND (N0=0.24, DL={reg['active_and']['D_L']:.2f}): U_peak={reg['active_and']['U_peak_final']:.4f}, "
        f"rec_frac={reg['active_and']['recruited_frac_final']:.4f}, "
        f"L_peak={reg['active_and']['L_peak_final']:.4f}, N_min={reg['active_and']['N_min_final']:.4f}"
    )
    print(
        f"Abl.1 Healthy (N0=0.80, DL={reg['ablation1_healthy_and']['D_L']:.2f}): U_peak={reg['ablation1_healthy_and']['U_peak_final']:.4f}, "
        f"L_peak={reg['ablation1_healthy_and']['L_peak_final']:.4f} (> L_crit), "
        f"N_min={reg['ablation1_healthy_and']['N_min_final']:.4f} (> N_crit), "
        f"collapse={reg['ablation1_healthy_and']['u_excess_collapse_pct']:.2f}%"
    )
    print(
        f"Abl.2a No Diff (N0=0.24, DL=0.0): U_peak={reg['ablation2a_no_diffusion_and']['U_peak_final']:.4f}, "
        f"rec_frac={reg['ablation2a_no_diffusion_and']['recruited_frac_final']:.4f} "
        f"(rec_collapse={reg['ablation2a_no_diffusion_and']['recruited_collapse_pct']:.2f}%)"
    )
    print(
        f"Abl.2b No Sig  (N0=0.24, q0=0.0): U_peak={reg['ablation2b_no_signal_and']['U_peak_final']:.4f}, "
        f"rec_frac={reg['ablation2b_no_signal_and']['recruited_frac_final']:.4f} "
        f"(collapse={reg['ablation2b_no_signal_and']['u_excess_collapse_pct']:.2f}%)"
    )
    print(
        f"Abl.3 Healthy OR (N0=0.80, DL={reg['ablation3_healthy_or']['D_L']:.2f}): U_peak={reg['ablation3_healthy_or']['U_peak_final']:.4f}, "
        f"rec_frac={reg['ablation3_healthy_or']['recruited_frac_final']:.4f} [AUTOIMMUNE FALSE ALARM]"
    )
    print("-" * 78)
    print(
        f"2D Phase Diagram AND: Q_mixed mean U_peak={ph['and_gate']['q_mixed_mean_u_peak']:.3f} "
        f"(TPR={100*ph['and_gate']['tpr_mixed_quadrant']:.1f}%), "
        f"Q_healthy max U_peak={ph['and_gate']['q_healthy_max_u_peak']:.3f} "
        f"(FPR={100*ph['and_gate']['fpr_healthy_tissue']:.1f}%), "
        f"Q_nodiff mean rec={ph['and_gate']['q_nodiff_mean_rec']:.4f}"
    )
    print(
        f"2D Phase Diagram OR : Q_healthy mean U_peak={ph['or_gate']['q_healthy_mean_u_peak']:.3f} "
        f"(FPR={100*ph['or_gate']['fpr_healthy_tissue']:.1f}%, "
        f"Delta_FPR=+{100*ph['or_gate']['fpr_increase_over_and']:.1f} pp)"
    )
    print("-" * 78)
    print(
        f"Numerics: Radau-vs-BDF L2={num['integrator_radau_vs_bdf_l2_rel_diff']:.2e}, "
        f"mesh({num['mesh_conv_n_coarse']}->{num['mesh_conv_n_fine']}) rel_diff={num['mesh_conv_u_peak_rel_diff']:.4f}, "
        f"mass_err(BDF/Radau)={num['mass_rel_err_bdf']:.2e}/{num['mass_rel_err_radau']:.2e}"
    )
    print(
        f"AX:AIC Active : aic={aic['active_pulsed_and']['aic_bits']:.4f} bits, "
        f"null_p95={aic['active_pulsed_and']['null_p95_bits']:.4f}, "
        f"excess={aic['active_pulsed_and']['excess_bits']:.4f}, "
        f"p={aic['active_pulsed_and']['p_value']:.4f}, "
        f"r_ie={aic['active_pulsed_and']['r_ie']:.3f} (p95={aic['active_pulsed_and']['r_ie_null_p95']:.3f}), "
        f"r_ce={aic['active_pulsed_and']['r_ce']:.3f} (p95={aic['active_pulsed_and']['r_ce_null_p95']:.3f}), "
        f"coupled={aic['active_pulsed_and']['triadic_coupled']}"
    )
    print(
        f"AX:AIC Healthy: aic={aic['ablation1_healthy_pulsed_and']['aic_bits']:.4f} bits, "
        f"coupled={aic['ablation1_healthy_pulsed_and']['triadic_coupled']} | "
        f"NoSig: aic={aic['ablation2b_nosignal_pulsed_and']['aic_bits']:.4f} bits, "
        f"coupled={aic['ablation2b_nosignal_pulsed_and']['triadic_coupled']} | "
        f"NoDiff: aic={aic['ablation2a_nodiff_pulsed_and']['aic_bits']:.4f} bits, "
        f"coupled={aic['ablation2a_nodiff_pulsed_and']['triadic_coupled']}"
    )
    print("-" * 78)
    for k, v in res["checks"].items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"VERDICT: {res['verdict']}")
    print("=" * 78)

    if res["verdict"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
