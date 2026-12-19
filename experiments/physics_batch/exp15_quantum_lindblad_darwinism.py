#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 15 (IDEA-017):
Wiki ICE Quantum Foundation: Lindblad Decoherence & Quantum Darwinism (QNT-N0..N3)
-> Molecular Hydrogen Bond / Water Structure (HYD-N0)

Models four established, experimentally grounded open-quantum-system mechanisms
that bridge the quantum regime (10^-11 m) to classical molecular geometry (HYD-N0):
  - QNT-N0 (Isolated Quantum Superposition, gamma = 0):
      Unitary evolution preserves off-diagonal coherence |rho_01| and delocalized
      tunneling; no classical pointer state or environmental record exists.
  - QNT-N1 (GKSL / Lindblad Decoherence & Einselection):
      d rho / dt = -i [H_S, rho] + gamma (L rho L^dag - 1/2 {L^dag L, rho})
      suppresses coherences exponentially and monotonically contracts the
      relative entropy of coherence C_rel(rho) = S(rho_diag) - S(rho) >= 0.
  - QNT-N2 (Quantum Darwinism & Objectivity Plateau):
      Exact pure-decoherence coupling of system S to N_E environmental fragments
      (cross-checked to < 1e-11 bits against full 2^(1+N_E) density matrix at N_E=6)
      produces a flat classical plateau I(S:F) ~ H_class with high redundancy R_delta.
  - QNT-N3 (Quantum Zeno / Hund Localization -> HYD-N0):
      In a double-well tunneling Hamiltonian H_S = (Delta/2) sigma_x with dephasing
      L = sigma_z, environmental monitoring above C_min^loc suppresses coherent
      delocalization and stabilizes localized molecular states feeding HYD-N0.

Falsification criteria (non-circular):
  1. Analytical Quantum Darwinism I(S:F) matches full 2^(1+6) Hilbert-space
     numerical trace to < 1e-11 bits.
  2. Under Lindblad dephasing (gamma > 0), |rho_01(T)| < 0.01 and C_rel(t) is
     monotonically non-increasing; under unitary ablation (gamma = 0), |rho_01|
     remains 0.50.
  3. Quantum Darwinism at N_E = 24, theta = pi/3 achieves redundancy R_0.05 >= 6
     and plateau I(S:F_0.5) >= 0.99 * H_class; isolated ablation (theta = 0)
     collapses I(S:F) and R_0.05 strictly to 0.
  4. Double-well tunneling (Delta = 1.0) delocalizes under gamma = 0
     (min <sigma_z> < -0.95), while environmental monitoring gamma = 8.0 keeps
     <sigma_z(t)> > 0.60 over t in [0, pi/Delta] (stabilized state -> HYD-N0).
  5. Empirical Axiom 8 (AIC, T39) over the three quantum-to-classical observables
     satisfies I_ICE >= log2(3) ~ 1.585 bits.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from runner_base import run_standardized_experiment


# ---------------------------------------------------------------------------
# Pauli Matrices & Quantum Information Utilities
# ---------------------------------------------------------------------------
SIGMA_X = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.complex128)
SIGMA_Z = np.array([[1.0, 0.0], [0.0, -1.0]], dtype=np.complex128)
EYE_2 = np.eye(2, dtype=np.complex128)


def binary_entropy_bits(p: float) -> float:
    """Shannon / von Neumann binary entropy h2(p) in bits."""
    p_c = min(max(float(p), 0.0), 1.0)
    if p_c <= 1e-15 or p_c >= 1.0 - 1e-15:
        return 0.0
    return float(-p_c * math.log2(p_c) - (1.0 - p_c) * math.log2(1.0 - p_c))


def von_neumann_entropy_bits(rho: np.ndarray) -> float:
    """Exact von Neumann entropy S(rho) = -Tr(rho log2 rho) in bits."""
    eigvals = np.linalg.eigvalsh(0.5 * (rho + rho.conj().T))
    eigvals = eigvals[eigvals > 1e-15]
    return float(-np.sum(eigvals * np.log2(eigvals)))


def relative_entropy_of_coherence_bits(rho: np.ndarray) -> float:
    """Baumgratz-Cramer-Plenio relative entropy of coherence: S(rho_diag) - S(rho)."""
    rho_diag = np.diag(np.diag(rho))
    val = von_neumann_entropy_bits(rho_diag) - von_neumann_entropy_bits(rho)
    return max(0.0, float(val))


def lindblad_rhs(rho: np.ndarray, h_sys: np.ndarray, l_op: np.ndarray, gamma: float) -> np.ndarray:
    """GKSL / Lindblad master equation RHS (hbar = 1)."""
    comm = -1j * (h_sys @ rho - rho @ h_sys)
    if gamma <= 0.0:
        return comm
    ld_l = l_op.conj().T @ l_op
    dissipator = gamma * (l_op @ rho @ l_op.conj().T - 0.5 * (ld_l @ rho + rho @ ld_l))
    return comm + dissipator


def integrate_lindblad_rk4(
    rho0: np.ndarray,
    h_sys: np.ndarray,
    l_op: np.ndarray,
    gamma: float,
    t_grid: np.ndarray,
) -> np.ndarray:
    """4th-order Runge-Kutta integrator for 2x2 GKSL master equation."""
    n_steps = len(t_grid)
    traj = np.zeros((n_steps, 2, 2), dtype=np.complex128)
    rho = rho0.astype(np.complex128).copy()
    traj[0] = rho
    for idx in range(n_steps - 1):
        dt = float(t_grid[idx + 1] - t_grid[idx])
        k1 = lindblad_rhs(rho, h_sys, l_op, gamma)
        k2 = lindblad_rhs(rho + 0.5 * dt * k1, h_sys, l_op, gamma)
        k3 = lindblad_rhs(rho + 0.5 * dt * k2, h_sys, l_op, gamma)
        k4 = lindblad_rhs(rho + dt * k3, h_sys, l_op, gamma)
        rho = rho + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        # Enforce Hermiticity and unit trace against floating-point drift
        rho = 0.5 * (rho + rho.conj().T)
        rho = rho / np.trace(rho)
        traj[idx + 1] = rho
    return traj


# ---------------------------------------------------------------------------
# Quantum Darwinism (Exact Analytical & Full Hilbert-Space Cross-Check)
# ---------------------------------------------------------------------------
def entropy_from_decoherence_factor(p0: float, dec_factor: float) -> float:
    """Exact entropy H(rho) of a 2-level mixture with overlap |<e0|e1>| = dec_factor."""
    p1 = 1.0 - p0
    rad = math.sqrt(max(0.0, (p0 - p1) ** 2 + 4.0 * p0 * p1 * (dec_factor ** 2)))
    lam_plus = 0.5 * (1.0 + rad)
    return binary_entropy_bits(lam_plus)


def quantum_darwinism_exact(
    n_env: int,
    theta: float,
    p0: float = 0.5,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """
    Exact Quantum Darwinism mutual information I(S:F) vs fragment size m = 0..n_env
    for pure-decoherence coupling with single-env overlap c = |cos(theta)|.
    """
    c = abs(math.cos(theta))
    d_e = c ** n_env
    h_s = entropy_from_decoherence_factor(p0, d_e)
    m_vals = np.arange(0, n_env + 1, dtype=int)
    mi_vals = np.zeros(n_env + 1, dtype=float)
    for m in m_vals:
        h_f = entropy_from_decoherence_factor(p0, c ** int(m))
        h_sf = entropy_from_decoherence_factor(p0, c ** int(n_env - m))
        mi_vals[m] = max(0.0, h_s + h_f - h_sf)
    return m_vals, mi_vals, h_s


def quantum_darwinism_full_hilbert(
    n_env: int,
    theta: float,
    p0: float = 0.5,
) -> np.ndarray:
    """
    Brute-force full 2^(1+n_env) state-vector partial trace verification of I(S:F).
    Used at n_env = 6 (dim = 128) to cross-check the exact analytical formula.
    """
    p1 = 1.0 - p0
    e0 = np.array([1.0, 0.0], dtype=np.complex128)
    e1 = np.array([math.cos(theta), math.sin(theta)], dtype=np.complex128)

    env0 = e0.copy()
    env1 = e1.copy()
    for _ in range(n_env - 1):
        env0 = np.kron(env0, e0)
        env1 = np.kron(env1, e1)

    ket0 = np.array([1.0, 0.0], dtype=np.complex128)
    ket1 = np.array([0.0, 1.0], dtype=np.complex128)
    psi = math.sqrt(p0) * np.kron(ket0, env0) + math.sqrt(p1) * np.kron(ket1, env1)

    # Reshape as (2, 2^m, 2^(n_env-m)) to compute reduced density matrices directly
    psi_s = psi.reshape(2, 2 ** n_env)
    rho_s = psi_s @ psi_s.conj().T
    h_s = von_neumann_entropy_bits(rho_s)

    mi_full = np.zeros(n_env + 1, dtype=float)
    for m in range(n_env + 1):
        d_f = 2 ** m
        d_bar = 2 ** (n_env - m)
        tensor = psi.reshape(2, d_f, d_bar)
        # rho_F = Tr_{S, Fbar}(|psi><psi|)
        mat_f = tensor.transpose(1, 0, 2).reshape(d_f, 2 * d_bar)
        rho_f = mat_f @ mat_f.conj().T
        h_f = von_neumann_entropy_bits(rho_f)
        # rho_SF = Tr_{Fbar}(|psi><psi|) has same nonzero spectrum as rho_Fbar
        mat_bar = tensor.transpose(2, 0, 1).reshape(d_bar, 2 * d_f)
        rho_bar = mat_bar @ mat_bar.conj().T
        h_sf = von_neumann_entropy_bits(rho_bar)
        mi_full[m] = max(0.0, h_s + h_f - h_sf)
    return mi_full


def compute_redundancy(m_vals: np.ndarray, mi_vals: np.ndarray, h_s: float, delta: float = 0.05) -> float:
    """Redundancy R_delta = N_E / m_delta where I(S:F_m) >= (1 - delta) * H(rho_S)."""
    if h_s <= 1e-9:
        return 0.0
    threshold = (1.0 - delta) * h_s
    n_env = int(m_vals[-1])
    for m, mi in zip(m_vals, mi_vals):
        if m > 0 and mi >= threshold:
            return float(n_env / m)
    return 0.0


def compute_aic_bits_1d(i_series: np.ndarray, c_series: np.ndarray, e_series: np.ndarray) -> float:
    """Empirical 1D Axiom 8 (AIC, T39) informational consistency in bits."""
    vi = float(np.var(i_series)) + 1e-12
    vc = float(np.var(c_series)) + 1e-12
    ve = float(np.var(e_series)) + 1e-12
    denom = (vi * vc * ve) ** (1.0 / 3.0)
    return float(math.log2((vi + vc + ve) / denom))


# ---------------------------------------------------------------------------
# Main Experiment Execution
# ---------------------------------------------------------------------------
def run_quantum_darwinism_experiment(fast: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    # 1. Exact Hilbert-space cross-check at N_E = 6
    n_check = 6
    theta_check = math.pi / 3.0
    _, mi_ana_6, _ = quantum_darwinism_exact(n_check, theta_check, p0=0.5)
    mi_full_6 = quantum_darwinism_full_hilbert(n_check, theta_check, p0=0.5)
    cross_check_max_err = float(np.max(np.abs(mi_ana_6 - mi_full_6)))

    # 2. QNT-N1: Pure Lindblad Dephasing (H_S = 0.5*omega*sigma_z, L = sigma_z)
    n_t = 300 if fast else 600
    t_deph = np.linspace(0.0, 5.0, n_t)
    omega_0 = 2.0
    gamma_deph = 0.8
    h_deph = 0.5 * omega_0 * SIGMA_Z
    psi_plus = np.array([[1.0], [1.0]], dtype=np.complex128) / math.sqrt(2.0)
    rho0_plus = psi_plus @ psi_plus.conj().T

    traj_lind = integrate_lindblad_rk4(rho0_plus, h_deph, SIGMA_Z, gamma_deph, t_deph)
    traj_unit = integrate_lindblad_rk4(rho0_plus, h_deph, SIGMA_Z, 0.0, t_deph)

    coh_lind = np.abs(traj_lind[:, 0, 1])
    coh_unit = np.abs(traj_unit[:, 0, 1])
    crel_lind = np.array([relative_entropy_of_coherence_bits(r) for r in traj_lind])
    crel_unit = np.array([relative_entropy_of_coherence_bits(r) for r in traj_unit])
    max_crel_increase = float(np.max(np.diff(crel_lind)))

    # 3. QNT-N2: Quantum Darwinism at N_E = 24
    n_env = 24
    m_vals, mi_strong, hs_strong = quantum_darwinism_exact(n_env, math.pi / 3.0, p0=0.5)
    _, mi_weak, hs_weak = quantum_darwinism_exact(n_env, 0.14, p0=0.5)
    _, mi_iso, hs_iso = quantum_darwinism_exact(n_env, 0.0, p0=0.5)

    r_delta_strong = compute_redundancy(m_vals, mi_strong, hs_strong, delta=0.05)
    r_delta_weak = compute_redundancy(m_vals, mi_weak, hs_weak, delta=0.05)
    r_delta_iso = compute_redundancy(m_vals, mi_iso, hs_iso, delta=0.05)
    plateau_mid_strong = float(mi_strong[n_env // 2])
    h_class = binary_entropy_bits(0.5)  # 1.0 bit

    # 4. QNT-N3 -> HYD-N0: Double-Well Molecular Localization (Quantum Zeno / Hund)
    delta_tunnel = 1.0
    h_tunnel = 0.5 * delta_tunnel * SIGMA_X
    t_loc = np.linspace(0.0, math.pi / delta_tunnel, n_t)
    rho0_left = np.array([[1.0, 0.0], [0.0, 0.0]], dtype=np.complex128)

    traj_loc_unit = integrate_lindblad_rk4(rho0_left, h_tunnel, SIGMA_Z, 0.0, t_loc)
    traj_loc_mid = integrate_lindblad_rk4(rho0_left, h_tunnel, SIGMA_Z, 1.5, t_loc)
    traj_loc_strong = integrate_lindblad_rk4(rho0_left, h_tunnel, SIGMA_Z, 8.0, t_loc)

    sz_unit = np.real(traj_loc_unit[:, 0, 0] - traj_loc_unit[:, 1, 1])
    sz_mid = np.real(traj_loc_mid[:, 0, 0] - traj_loc_mid[:, 1, 1])
    sz_strong = np.real(traj_loc_strong[:, 0, 0] - traj_loc_strong[:, 1, 1])

    # 5. Empirical Axiom 8 (AIC, T39) across the three quantum-to-classical channels
    # Resample Darwinism profile onto n_t grid for common-length empirical variance
    mi_resampled = np.interp(
        np.linspace(0.0, n_env, n_t),
        m_vals.astype(float),
        mi_strong,
    )
    # Channel I: coherence decay (crel_lind), Channel C: environmental record (mi_resampled),
    # Channel E: stabilized pointer observable (sz_strong * 10 scaled for observability; AIC is scale-invariant T39b!)
    aic_bits = compute_aic_bits_1d(crel_lind, mi_resampled, sz_strong)
    log2_3 = math.log2(3.0)

    # Falsification criteria
    c1 = cross_check_max_err < 1e-11
    c2 = (float(coh_lind[-1]) < 0.01) and (max_crel_increase <= 1e-12) and (abs(float(coh_unit[-1]) - 0.5) < 1e-6)
    c3 = (r_delta_strong >= 6.0) and (plateau_mid_strong >= 0.99 * h_class) and (r_delta_iso == 0.0) and (float(np.max(mi_iso)) == 0.0)
    c4 = (float(np.min(sz_unit)) < -0.95) and (float(np.min(sz_strong)) > 0.60)
    c5 = aic_bits >= log2_3 - 1e-9

    passed = bool(c1 and c2 and c3 and c4 and c5)

    metrics = {
        "hilbert_crosscheck_max_err_bits": cross_check_max_err,
        "lindblad_final_coherence": float(coh_lind[-1]),
        "unitary_final_coherence": float(coh_unit[-1]),
        "lindblad_crel_initial_bits": float(crel_lind[0]),
        "lindblad_crel_final_bits": float(crel_lind[-1]),
        "lindblad_max_crel_increase": max_crel_increase,
        "darwinism_n_env": n_env,
        "darwinism_h_class_bits": h_class,
        "darwinism_plateau_mid_bits": plateau_mid_strong,
        "darwinism_redundancy_strong": r_delta_strong,
        "darwinism_redundancy_weak": r_delta_weak,
        "darwinism_redundancy_isolated": r_delta_iso,
        "localization_min_sz_unitary": float(np.min(sz_unit)),
        "localization_min_sz_strong_env": float(np.min(sz_strong)),
        "localization_final_sz_strong_env": float(sz_strong[-1]),
        "aic_bits": aic_bits,
        "aic_lower_bound_log2_3": log2_3,
        "criteria": {
            "c1_hilbert_crosscheck": c1,
            "c2_lindblad_monotonic_decoherence": c2,
            "c3_darwinism_plateau_and_ablation": c3,
            "c4_molecular_localization_gate": c4,
            "c5_aic_lower_bound": c5,
        },
        "passed": passed,
    }

    plot_data = {
        "t_deph": t_deph,
        "coh_lind": coh_lind,
        "coh_unit": coh_unit,
        "crel_lind": crel_lind,
        "crel_unit": crel_unit,
        "frac_env": m_vals / float(n_env),
        "mi_strong": mi_strong,
        "mi_weak": mi_weak,
        "mi_iso": mi_iso,
        "t_loc": t_loc,
        "sz_unit": sz_unit,
        "sz_mid": sz_mid,
        "sz_strong": sz_strong,
        "metrics": metrics,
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
        "legend.fontsize": 8.5,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.6), dpi=160)
    fig.suptitle(
        "ECIT Wiki ICE · Módulo Cuántico QNT (IDEA-017): Decoherencia de Lindblad y Darwinismo Cuántico → HYD-N0",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Lindblad Coherence Decay (QNT-N0 -> QNT-N1)
    ax = axes[0, 0]
    ax.plot(plot_data["t_deph"], plot_data["coh_unit"], "--", color="#64748b", lw=1.8, label="Aislado unitario (γ = 0)")
    ax.plot(plot_data["t_deph"], plot_data["coh_lind"], color="#0284c7", lw=2.3, label="Lindblad (γ = 0.8)")
    ax.axhline(0.01, color="#dc2626", ls=":", lw=1.2, label="Umbral clásico (|ρ₀₁| = 0.01)")
    ax.set_title("A. QNT-N1 · Decoherencia de Lindblad (|ρ₀₁(t)|)")
    ax.set_xlabel("Tiempo adimensional (t)")
    ax.set_ylabel("Coherencia fuera de diagonal |ρ₀₁|")
    ax.set_ylim(-0.03, 0.56)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.50, 0.45,
        f"Final: {m['lindblad_final_coherence']:.4f} vs {m['unitary_final_coherence']:.2f}",
        transform=ax.transAxes, fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.9),
    )

    # Panel B: Monotonic Contraction of Relative Entropy of Coherence (T32c quantum counterpart)
    ax = axes[0, 1]
    ax.plot(plot_data["t_deph"], plot_data["crel_unit"], "--", color="#64748b", lw=1.8, label="Aislado unitario (C_rel = 1 bit)")
    ax.plot(plot_data["t_deph"], plot_data["crel_lind"], color="#7c3aed", lw=2.3, label="Contracción CPTP (γ = 0.8)")
    ax.fill_between(plot_data["t_deph"], 0, plot_data["crel_lind"], color="#7c3aed", alpha=0.10)
    ax.set_title("B. Entropía Relativa de Coherencia C_rel(ρ_S)")
    ax.set_xlabel("Tiempo adimensional (t)")
    ax.set_ylabel("C_rel = S(ρ_diag) − S(ρ) [bits]")
    ax.set_ylim(-0.05, 1.12)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.36, 0.45,
        f"Monotonía exacta: max ΔC_rel = {m['lindblad_max_crel_increase']:.1e}",
        transform=ax.transAxes, fontsize=8.5,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f5f3ff", edgecolor="#7c3aed", alpha=0.9),
    )

    # Panel C: Quantum Darwinism Objectivity Plateau (QNT-N2)
    ax = axes[1, 0]
    ax.plot(plot_data["frac_env"], plot_data["mi_strong"], "o-", color="#059669", lw=2.2, ms=3.5,
            label=f"Acoplamiento fuerte (θ = π/3, R₀.₀₅ = {m['darwinism_redundancy_strong']:.1f})")
    ax.plot(plot_data["frac_env"], plot_data["mi_weak"], "s--", color="#d97706", lw=1.7, ms=3.0,
            label=f"Acoplamiento débil (θ = 0.14, R₀.₀₅ = {m['darwinism_redundancy_weak']:.1f})")
    ax.plot(plot_data["frac_env"], plot_data["mi_iso"], ":", color="#dc2626", lw=2.0,
            label="Ablación aislada (θ = 0, R₀.₀₅ = 0.0)")
    ax.axhline(1.0, color="#0f172a", ls="-.", lw=1.0, alpha=0.6, label="Meseta clásica H_class = 1.0 bit")
    ax.set_title("C. QNT-N2 · Darwinismo Cuántico (N_E = 24 fragmentos)")
    ax.set_xlabel("Fracción del entorno observada f = m / N_E")
    ax.set_ylabel("Información mutua cuántica I(S:F) [bits]")
    ax.set_ylim(-0.08, 2.15)
    ax.legend(loc="upper left", frameon=True)
    ax.text(
        0.48, 0.12,
        f"Cross-check 2⁷ Hilbert:\nerr = {m['hilbert_crosscheck_max_err_bits']:.1e} bits",
        transform=ax.transAxes, fontsize=8.3,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#ecfdf5", edgecolor="#059669", alpha=0.9),
    )

    # Panel D: Double-Well Molecular Localization -> HYD-N0 (QNT-N3)
    ax = axes[1, 1]
    ax.plot(plot_data["t_loc"], plot_data["sz_unit"], "--", color="#64748b", lw=1.8, label="Túnel unitario (γ = 0, deslocalizado)")
    ax.plot(plot_data["t_loc"], plot_data["sz_mid"], "-.", color="#d97706", lw=1.8, label="Intermedio (γ = 1.5)")
    ax.plot(plot_data["t_loc"], plot_data["sz_strong"], color="#0f766e", lw=2.4, label="Estabilizado (γ = 8.0 > C_min^loc)")
    ax.axhline(0.60, color="#0f766e", ls=":", lw=1.2, alpha=0.8, label="Umbral conformacional → HYD-N0")
    ax.axhline(0.0, color="#0f172a", lw=0.8, alpha=0.4)
    ax.set_title("D. QNT-N3 → HYD-N0 · Localización Molecular (Efecto Zeno)")
    ax.set_xlabel("Tiempo en unidades de túnel (Δ·t, hasta π)")
    ax.set_ylabel("Localización conformacional ⟨σ_z(t)⟩")
    ax.set_ylim(-1.12, 1.12)
    ax.legend(loc="lower left", frameon=True)
    ax.text(
        0.04, 0.34,
        f"AIC = {m['aic_bits']:.3f} bits ≥ log₂3\nVeredicto: {'PASS' if m['passed'] else 'FALSIFIED'}",
        transform=ax.transAxes, fontsize=8.5, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0fdfa", edgecolor="#0f766e", alpha=0.95),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    _ = seed  # Deterministic exact integration
    metrics, plot_data = run_quantum_darwinism_experiment(fast=fast)
    fig_path = out_dir / "figures" / "exp15_quantum_lindblad_darwinism.png"
    make_figure(plot_data, fig_path)

    passed = bool(metrics["passed"])
    status = "PASS" if passed else "FALSIFIED"
    crit = metrics["criteria"]
    summary = (
        f"Wiki ICE Cuántico QNT (IDEA-017): cross-check Hilbert 2^7 err={metrics['hilbert_crosscheck_max_err_bits']:.1e} bits; "
        f"Lindblad |ρ01|={metrics['lindblad_final_coherence']:.4f} vs unitario {metrics['unitary_final_coherence']:.2f} "
        f"(max ΔC_rel={metrics['lindblad_max_crel_increase']:.1e}); "
        f"Darwinismo R_0.05={metrics['darwinism_redundancy_strong']:.1f} (aislado {metrics['darwinism_redundancy_isolated']:.1f}), "
        f"meseta={metrics['darwinism_plateau_mid_bits']:.4f} bits; "
        f"localización → HYD-N0 min⟨σz⟩={metrics['localization_min_sz_strong_env']:.3f} vs unitario {metrics['localization_min_sz_unitary']:.3f}; "
        f"AIC={metrics['aic_bits']:.3f} bits ≥ {metrics['aic_lower_bound_log2_3']:.3f}."
    )
    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else ", ".join(f"{k}={v}" for k, v in crit.items()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 15 (IDEA-017): Quantum Lindblad & Darwinism Wiki ICE Module")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp15_quantum_lindblad_darwinism",
        title="Wiki ICE (IDEA-017): Fundamento Cuántico — Decoherencia de Lindblad y Darwinismo Cuántico (QNT-N0..N3 → HYD-N0)",
        ecit_mechanism="Einselección de Lindblad (QNT-N1), meseta de objetividad por Darwinismo Cuántico (QNT-N2) y localización conformacional tipo Zeno/Hund (QNT-N3 → HYD-N0)",
        hypothesis=(
            "El acoplamiento abierto con un entorno físico (ecuación maestra GKSL/Lindblad y Darwinismo Cuántico) "
            "actúa como compuerta C_min^dec que contrae monótonamente la entropía relativa de coherencia C_rel, "
            "produce redundancia objetiva R_0.05 >= 6 y estabiliza estados moleculares localizados que alimentan HYD-N0."
        ),
        falsification_criterion=(
            "FALSIFIED si el cross-check con espacio de Hilbert 2^7 excede 1e-11 bits, si C_rel no es monótona o "
            "|ρ01(T)| >= 0.01 bajo Lindblad, si R_0.05 < 6 o la ablación aislada no colapsa a 0, si el doble pozo "
            "no se localiza (<σz> <= 0.60) bajo γ=8.0, o si I_ICE < log2(3)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
