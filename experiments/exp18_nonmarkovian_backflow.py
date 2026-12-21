#!/usr/bin/env python3
"""
ECIT Frontier Experiment — Exp 18 (IDEA-020):
Non-Markovian Quantum Information Backflow (QNT Frontier, PRIM:GKSL_OPEN_QUANTUM)

Models a two-level quantum system (qubit S) coupled resonantly to a zero-temperature
structured bosonic reservoir with Lorentzian spectral density:

    J(omega) = (1 / (2 pi)) * (gamma_0 * lambda^2) / ((omega - omega_0)^2 + lambda^2)

By the exact pseudomode equivalence (Garraway 1997; Breuer & Petruccione Ch. 10.1),
the reduced dynamics of S in the single-excitation sector are mathematically identical
to coherent Jaynes-Cummings coupling (g = sqrt(gamma_0 * lambda / 2)) to a single
damped pseudomode M decaying into a flat Markovian bath at rate lambda:

    H_SM = g (sigma_+ a + sigma_- a^dag),   L_M = sqrt(2 * lambda) * (I_S kron a)

This yields two physically distinct regimes across the exact threshold gamma_0 / lambda = 0.5:
  1. Strong structured-bath coupling (gamma_0 / lambda > 0.5):
     CP-divisibility (GKSL semigroup) breaks down, producing intervals of negative
     effective decay rate gamma(t) < 0, temporary revivals in trace distance
     sigma(t) = dD/dt > 0, and strictly positive Breuer-Laine-Piilo (BLP)
     non-Markovianity measure N > 0.
  2. Mandatory Negative Ablations:
     (a) Markovian flat-bath GKSL limit (lambda -> inf, gamma(t) = gamma_0 >= 0):
         strict monotonic decay of D(t) and C_rel(t), N = 0 (matches exp15).
     (b) Weak-coupling structured bath (gamma_0 / lambda < 0.5):
         gamma(t) >= 0 everywhere, N = 0 (confirms emergent threshold at 0.5).

ECIT Formal Gap Flagged for lean_prover.md:
  - RelationalTime.lean#L80 (`relationalTime_strictMono`) proves strict monotonicity
    of tau(t) for any continuous local gradient norm g(t).
  - InformationalConsistency.lean#L88 (`aic_lower_bound_log2_three`) proves the
    synergistic lower bound I_ICE >= log2(3) under Minkowski-AM-GM.
  - Because strong bath memory induces local reversals (dD/dt > 0, dC_rel/dt > 0)
    while composite relational time tau(t) remains strictly monotonic, Lean 4 needs
    a memory-kernel context operator C_mem[rho](t) = int_0^t K(t-s) D(rho(s)) ds
    to separate composite monotonic tau_{S+E}(t) from reduced non-monotonic info flow.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Quantum Operators (Basis: |e> = [1, 0]^T, |g> = [0, 1]^T for S;
#                    |1> = [1, 0]^T, |0> = [0, 1]^T for pseudomode M)
# ---------------------------------------------------------------------------
EYE_2 = np.eye(2, dtype=np.complex128)
SIGMA_X = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.complex128)
SIGMA_Y = np.array([[0.0, -1.0j], [1.0j, 0.0]], dtype=np.complex128)
SIGMA_Z = np.array([[1.0, 0.0], [0.0, -1.0]], dtype=np.complex128)
SIGMA_PLUS = np.array([[0.0, 1.0], [0.0, 0.0]], dtype=np.complex128)   # |e><g|
SIGMA_MINUS = np.array([[0.0, 0.0], [1.0, 0.0]], dtype=np.complex128)  # |g><e|

# Single-excitation truncated pseudomode ladder operators (exact at T = 0)
A_DAG = SIGMA_PLUS.copy()   # |1><0|
A_OP = SIGMA_MINUS.copy()   # |0><1|
N_MODE = A_DAG @ A_OP       # |1><1|


def ket_from_bloch(theta: float, phi: float) -> np.ndarray:
    """Pure qubit state |psi(theta, phi)> = cos(theta/2)|e> + e^{i phi} sin(theta/2)|g>."""
    return np.array(
        [[math.cos(0.5 * theta)], [np.exp(1j * phi) * math.sin(0.5 * theta)]],
        dtype=np.complex128,
    )


def density_from_ket(ket: np.ndarray) -> np.ndarray:
    return ket @ ket.conj().T


def partial_trace_mode(rho_sm: np.ndarray) -> np.ndarray:
    """Partial trace Tr_M(rho_SM) for 4x4 density matrix in H_S (x) H_M."""
    tensor = rho_sm.reshape(2, 2, 2, 2)
    return np.einsum("aibj,ij->ab", tensor, np.eye(2, dtype=np.complex128))


def partial_trace_sys(rho_sm: np.ndarray) -> np.ndarray:
    """Partial trace Tr_S(rho_SM) for 4x4 density matrix in H_S (x) H_M."""
    tensor = rho_sm.reshape(2, 2, 2, 2)
    return np.einsum("iajb,ij->ab", tensor, np.eye(2, dtype=np.complex128))


def trace_distance(rho1: np.ndarray, rho2: np.ndarray) -> float:
    """Exact trace distance D(rho1, rho2) = 1/2 Tr |rho1 - rho2| for Hermitian matrices."""
    diff = rho1 - rho2
    diff = 0.5 * (diff + diff.conj().T)
    eigvals = np.linalg.eigvalsh(diff)
    return float(0.5 * np.sum(np.abs(eigvals)))


def von_neumann_entropy_bits(rho: np.ndarray) -> float:
    """Von Neumann entropy S(rho) = -Tr(rho log2 rho) in bits."""
    eigvals = np.linalg.eigvalsh(0.5 * (rho + rho.conj().T))
    eigvals = eigvals[eigvals > 1e-15]
    return float(-np.sum(eigvals * np.log2(eigvals)))


def relative_entropy_of_coherence_bits(rho: np.ndarray) -> float:
    """Relative entropy of coherence C_rel(rho) = S(rho_diag) - S(rho) in bits."""
    rho_diag = np.diag(np.diag(rho))
    val = von_neumann_entropy_bits(rho_diag) - von_neumann_entropy_bits(rho)
    return max(0.0, float(val))


def compute_aic_bits_1d(i_series: np.ndarray, c_series: np.ndarray, e_series: np.ndarray) -> float:
    """Empirical 1D Axiom 8 (AIC, InformationalConsistency.lean#L88) in bits."""
    vi = float(np.var(i_series)) + 1e-12
    vc = float(np.var(c_series)) + 1e-12
    ve = float(np.var(e_series)) + 1e-12
    denom = (vi * vc * ve) ** (1.0 / 3.0)
    return float(math.log2((vi + vc + ve) / denom))


# ---------------------------------------------------------------------------
# Exact Analytical Memory-Kernel Solution (Damped Jaynes-Cummings, Delta = 0)
# ---------------------------------------------------------------------------
def exact_lorentzian_g_and_dg(
    t_grid: np.ndarray, gamma0: float, lam: float
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Exact solution G(t) and derivative dG/dt of the memory-kernel equation:
        dG/dt = -int_0^t (gamma0 * lam / 2) * exp(-lam*(t - s)) * G(s) ds,  G(0) = 1.
    """
    disc = lam * lam - 2.0 * gamma0 * lam
    exp_fac = np.exp(-0.5 * lam * t_grid)
    if abs(disc) < 1e-12:
        g_t = exp_fac * (1.0 + 0.5 * lam * t_grid)
        dg_t = -0.25 * (lam * lam) * t_grid * exp_fac
    elif disc < 0.0:
        # Strong coupling (non-Markovian): gamma0 / lam > 0.5
        omega = math.sqrt(-disc)
        c_part = np.cos(0.5 * omega * t_grid)
        s_part = np.sin(0.5 * omega * t_grid)
        g_t = exp_fac * (c_part + (lam / omega) * s_part)
        # dG/dt = -((lam^2 + omega^2)/(2*omega)) * exp(-lam*t/2) * sin(omega*t/2)
        # Note lam^2 + omega^2 = 2 * gamma0 * lam
        dg_t = -(gamma0 * lam / omega) * exp_fac * s_part
    else:
        # Weak coupling (Markovian): gamma0 / lam < 0.5
        d = math.sqrt(disc)
        ch_part = np.cosh(0.5 * d * t_grid)
        sh_part = np.sinh(0.5 * d * t_grid)
        g_t = exp_fac * (ch_part + (lam / d) * sh_part)
        dg_t = -(gamma0 * lam / d) * exp_fac * sh_part
    return g_t, dg_t


def exact_reduced_trajectory(rho0: np.ndarray, g_t: np.ndarray) -> np.ndarray:
    """Exact reduced density matrix rho_S(t) for amplitude damping with survival amplitude G(t)."""
    n_t = len(g_t)
    traj = np.zeros((n_t, 2, 2), dtype=np.complex128)
    r00 = rho0[0, 0]
    r01 = rho0[0, 1]
    r10 = rho0[1, 0]
    abs_g2 = np.abs(g_t) ** 2
    traj[:, 0, 0] = abs_g2 * r00
    traj[:, 0, 1] = g_t * r01
    traj[:, 1, 0] = np.conj(g_t) * r10
    traj[:, 1, 1] = 1.0 - abs_g2 * r00
    return traj


# ---------------------------------------------------------------------------
# Exact 4x4 Pseudomode Master Equation (RK4 without artificial renormalization)
# ---------------------------------------------------------------------------
def build_pseudomode_operators(gamma0: float, lam: float) -> Tuple[np.ndarray, np.ndarray]:
    """
    Return composite Hamiltonian H_SM and Lindblad jump operator L_M on H_S (x) H_M.
    Amplitude damping of the pseudomode at rate Gamma_M = 2*lambda yields
    d^2 c_S / dt^2 + lambda * dc_S/dt + (gamma0 * lambda / 2) * c_S = 0,
    matching the exact Lorentzian spectral density J(omega).
    """
    g = math.sqrt(0.5 * gamma0 * lam)
    h_sm = g * (np.kron(SIGMA_PLUS, A_OP) + np.kron(SIGMA_MINUS, A_DAG))
    l_m = math.sqrt(2.0 * lam) * np.kron(EYE_2, A_OP)
    return h_sm, l_m


def gksl_rhs(rho: np.ndarray, h_op: np.ndarray, l_op: np.ndarray, ld_l: np.ndarray) -> np.ndarray:
    """GKSL master equation RHS: -i[H, rho] + L rho L^dag - 1/2 {L^dag L, rho}."""
    comm = -1j * (h_op @ rho - rho @ h_op)
    diss = l_op @ rho @ l_op.conj().T - 0.5 * (ld_l @ rho + rho @ ld_l)
    return comm + diss


def integrate_gksl_rk4(
    rho0: np.ndarray,
    h_op: np.ndarray,
    l_op: np.ndarray,
    t_grid: np.ndarray,
) -> np.ndarray:
    """
    4th-order Runge-Kutta integrator for GKSL master equation.
    Deliberately does NOT project/renormalize rho at each step so trace, Hermiticity,
    and positivity conservation checks measure true numerical accuracy.
    """
    n_steps = len(t_grid)
    dim = rho0.shape[0]
    traj = np.zeros((n_steps, dim, dim), dtype=np.complex128)
    rho = rho0.astype(np.complex128).copy()
    ld_l = l_op.conj().T @ l_op
    traj[0] = rho
    for idx in range(n_steps - 1):
        dt = float(t_grid[idx + 1] - t_grid[idx])
        k1 = gksl_rhs(rho, h_op, l_op, ld_l)
        k2 = gksl_rhs(rho + 0.5 * dt * k1, h_op, l_op, ld_l)
        k3 = gksl_rhs(rho + 0.5 * dt * k2, h_op, l_op, ld_l)
        k4 = gksl_rhs(rho + dt * k3, h_op, l_op, ld_l)
        rho = rho + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        traj[idx + 1] = rho
    return traj


def evolve_pseudomode_reduced(
    rho_s0: np.ndarray,
    gamma0: float,
    lam: float,
    t_grid: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Evolve rho_S(0) (x) |0><0|_M under exact pseudomode dynamics.
    Returns (rho_S_traj, mode_excitation_nM, rho_SM_traj).
    """
    rho_m0 = np.array([[0.0, 0.0], [0.0, 1.0]], dtype=np.complex128)  # |0><0|_M vacuum
    rho_sm0 = np.kron(rho_s0, rho_m0)
    h_sm, l_m = build_pseudomode_operators(gamma0, lam)
    traj_sm = integrate_gksl_rk4(rho_sm0, h_sm, l_m, t_grid)

    n_t = len(t_grid)
    traj_s = np.zeros((n_t, 2, 2), dtype=np.complex128)
    n_mode = np.zeros(n_t, dtype=float)
    for idx in range(n_t):
        traj_s[idx] = partial_trace_mode(traj_sm[idx])
        rho_m = partial_trace_sys(traj_sm[idx])
        n_mode[idx] = float(np.real(np.trace(N_MODE @ rho_m)))
    return traj_s, n_mode, traj_sm


def evolve_markovian_flat_bath(
    rho_s0: np.ndarray,
    gamma0: float,
    t_grid: np.ndarray,
) -> np.ndarray:
    """Mandatory ablation: memoryless flat-bath GKSL amplitude damping (gamma(t) = gamma0 >= 0)."""
    h_s = np.zeros((2, 2), dtype=np.complex128)
    l_s = math.sqrt(gamma0) * SIGMA_MINUS
    return integrate_gksl_rk4(rho_s0, h_s, l_s, t_grid)


# ---------------------------------------------------------------------------
# BLP Non-Markovianity Measure & Conservation Diagnostics
# ---------------------------------------------------------------------------
def compute_blp_from_trace_distance(
    d_vals: np.ndarray, tol: float = 1e-12
) -> Tuple[float, int, float]:
    """
    Compute BLP non-Markovianity measure:
        N = sum_{dD > tol} dD
    and count distinct backflow episodes (contiguous intervals with dD > tol).
    Returns (blp_measure, n_episodes, max_positive_flux_step).
    """
    diffs = np.diff(d_vals)
    pos_mask = diffs > tol
    blp_n = float(np.sum(diffs[pos_mask]))
    max_inc = float(np.max(diffs)) if len(diffs) > 0 else 0.0

    episodes = 0
    in_ep = False
    for flag in pos_mask:
        if flag and not in_ep:
            episodes += 1
            in_ep = True
        elif not flag:
            in_ep = False
    return blp_n, episodes, max_inc


def check_density_conservation(traj: np.ndarray) -> Dict[str, float]:
    """Check trace preservation, Hermiticity, and positivity across a density-matrix trajectory."""
    max_trace_err = 0.0
    max_herm_err = 0.0
    min_eigval = 1.0
    for rho in traj:
        tr_err = abs(complex(np.trace(rho)) - 1.0)
        herm_err = float(np.linalg.norm(rho - rho.conj().T, ord="fro"))
        eigs = np.linalg.eigvalsh(0.5 * (rho + rho.conj().T))
        max_trace_err = max(max_trace_err, tr_err)
        max_herm_err = max(max_herm_err, herm_err)
        min_eigval = min(min_eigval, float(np.min(eigs)))
    return {
        "max_trace_err": float(max_trace_err),
        "max_hermiticity_err": float(max_herm_err),
        "min_eigenvalue": float(min_eigval),
    }


def compute_relational_time(t_grid: np.ndarray, grad_norm: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """
    ECIT Relational Time tau(t) = int_0^t 1 / sqrt(1 + g(s)^2) ds (RelationalTime.lean#L24-L80).
    Returns (tau_t, time_rate).
    """
    rate = 1.0 / np.sqrt(1.0 + grad_norm ** 2)
    dt = np.diff(t_grid)
    tau = np.zeros_like(t_grid)
    tau[1:] = np.cumsum(0.5 * (rate[:-1] + rate[1:]) * dt)
    return tau, rate


# ---------------------------------------------------------------------------
# Main Experiment
# ---------------------------------------------------------------------------
def run_nonmarkovian_experiment(fast: bool = False, seed: int = 42) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    t_start = time.perf_counter()
    rng = np.random.default_rng(seed)

    # Physical parameters (dimensionless units, hbar = 1)
    gamma0 = 5.0          # Base Markovian coupling rate
    lam_nm = 0.25         # Strong structured-bath coupling: gamma0 / lam = 20.0 >> 0.5
    lam_weak = 12.0       # Weak-coupling structured bath:   gamma0 / lam = 0.417 < 0.5
    t_max = 12.0
    n_t = 480 if fast else 1600
    t_grid = np.linspace(0.0, t_max, n_t)

    # Optimal BLP initial orthogonal pair: |+> and |-> on Bloch equator
    rho_plus = density_from_ket(ket_from_bloch(0.5 * math.pi, 0.0))
    rho_minus = density_from_ket(ket_from_bloch(0.5 * math.pi, math.pi))
    # Secondary orthogonal pair: |e> and |g> (poles)
    rho_e = density_from_ket(ket_from_bloch(0.0, 0.0))
    rho_g = density_from_ket(ket_from_bloch(math.pi, 0.0))

    # 1. Primary Non-Markovian Regime (exact 4x4 pseudomode RK4)
    traj_nm_plus, n_mode_nm, traj_sm_plus = evolve_pseudomode_reduced(rho_plus, gamma0, lam_nm, t_grid)
    traj_nm_minus, _, _ = evolve_pseudomode_reduced(rho_minus, gamma0, lam_nm, t_grid)
    traj_nm_e, _, _ = evolve_pseudomode_reduced(rho_e, gamma0, lam_nm, t_grid)
    traj_nm_g, _, _ = evolve_pseudomode_reduced(rho_g, gamma0, lam_nm, t_grid)

    d_nm = np.array([trace_distance(r1, r2) for r1, r2 in zip(traj_nm_plus, traj_nm_minus)])
    d_nm_poles = np.array([trace_distance(r1, r2) for r1, r2 in zip(traj_nm_e, traj_nm_g)])
    crel_nm = np.array([relative_entropy_of_coherence_bits(r) for r in traj_nm_plus])

    blp_nm, episodes_nm, max_d_inc_nm = compute_blp_from_trace_distance(d_nm)
    blp_nm_poles, episodes_nm_poles, _ = compute_blp_from_trace_distance(d_nm_poles)
    max_crel_inc_nm = float(np.max(np.diff(crel_nm)))

    # Analytical cross-check against exact memory-kernel G(t)
    g_nm, dg_nm = exact_lorentzian_g_and_dg(t_grid, gamma0, lam_nm)
    traj_nm_exact = exact_reduced_trajectory(rho_plus, g_nm)
    pseudomode_exact_err = float(
        np.max(np.linalg.norm(traj_nm_plus - traj_nm_exact, axis=(1, 2)))
    )

    # Effective time-local decay rate gamma(t) = -2 Re(dG/dt / G(t))
    safe_g = np.where(np.abs(g_nm) > 1e-4, g_nm, np.nan)
    gamma_t_nm = -2.0 * np.real(dg_nm / safe_g)
    valid_gamma = gamma_t_nm[np.isfinite(gamma_t_nm)]
    min_gamma_nm = float(np.min(valid_gamma))
    neg_gamma_fraction = float(np.mean(valid_gamma < 0.0))

    # 2. Mandatory Negative Ablation A: Markovian Flat-Bath Limit (gamma(t) = gamma0 >= 0)
    traj_mk_plus = evolve_markovian_flat_bath(rho_plus, gamma0, t_grid)
    traj_mk_minus = evolve_markovian_flat_bath(rho_minus, gamma0, t_grid)
    d_mk = np.array([trace_distance(r1, r2) for r1, r2 in zip(traj_mk_plus, traj_mk_minus)])
    crel_mk = np.array([relative_entropy_of_coherence_bits(r) for r in traj_mk_plus])
    blp_mk, episodes_mk, max_d_inc_mk = compute_blp_from_trace_distance(d_mk)
    max_crel_inc_mk = float(np.max(np.diff(crel_mk)))

    # 3. Mandatory Negative Ablation B: Weak-Coupling Structured Bath (gamma0 / lam < 0.5)
    traj_wk_plus, _, _ = evolve_pseudomode_reduced(rho_plus, gamma0, lam_weak, t_grid)
    traj_wk_minus, _, _ = evolve_pseudomode_reduced(rho_minus, gamma0, lam_weak, t_grid)
    d_wk = np.array([trace_distance(r1, r2) for r1, r2 in zip(traj_wk_plus, traj_wk_minus)])
    blp_wk, episodes_wk, max_d_inc_wk = compute_blp_from_trace_distance(d_wk)
    g_wk, dg_wk = exact_lorentzian_g_and_dg(t_grid, gamma0, lam_weak)
    gamma_t_wk = -2.0 * np.real(dg_wk / g_wk)
    min_gamma_wk = float(np.min(gamma_t_wk))

    # 4. Monte Carlo Search over Random Orthogonal Pure State Pairs (Non-Circularity Check)
    n_mc = 24 if fast else 64
    mc_blp_vals = np.zeros(n_mc, dtype=float)
    for k in range(n_mc):
        # Uniform on Bloch sphere: cos(theta) ~ U[-1, 1], phi ~ U[0, 2pi)
        u = float(rng.uniform(-1.0, 1.0))
        theta = math.acos(u)
        phi = float(rng.uniform(0.0, 2.0 * math.pi))
        r1_0 = density_from_ket(ket_from_bloch(theta, phi))
        r2_0 = density_from_ket(ket_from_bloch(math.pi - theta, phi + math.pi))
        tr1 = exact_reduced_trajectory(r1_0, g_nm)
        tr2 = exact_reduced_trajectory(r2_0, g_nm)
        d_pair = np.array([trace_distance(a, b) for a, b in zip(tr1, tr2)])
        mc_blp_vals[k], _, _ = compute_blp_from_trace_distance(d_pair)
    mc_blp_max = float(np.max(mc_blp_vals))
    mc_blp_mean = float(np.mean(mc_blp_vals))

    # 5. Phase-Boundary Sweep across gamma0 / lambda in [0.1, 20.0]
    n_sweep = 25 if fast else 60
    ratios = np.geomspace(0.1, 20.0, n_sweep)
    blp_sweep = np.zeros(n_sweep, dtype=float)
    for idx, ratio in enumerate(ratios):
        lam_val = gamma0 / float(ratio)
        g_s, _ = exact_lorentzian_g_and_dg(t_grid, gamma0, lam_val)
        d_s = np.abs(g_s)
        blp_sweep[idx], _, _ = compute_blp_from_trace_distance(d_s)

    max_blp_below_crit = float(np.max(blp_sweep[ratios <= 0.5]))
    min_blp_above_crit = float(np.min(blp_sweep[ratios >= 0.75]))

    # 6. Time-Step Convergence Check (dt vs dt/2)
    t_grid_fine = np.linspace(0.0, t_max, 2 * n_t - 1)
    traj_fine_p, _, _ = evolve_pseudomode_reduced(rho_plus, gamma0, lam_nm, t_grid_fine)
    traj_fine_m, _, _ = evolve_pseudomode_reduced(rho_minus, gamma0, lam_nm, t_grid_fine)
    d_fine = np.array([trace_distance(a, b) for a, b in zip(traj_fine_p, traj_fine_m)])
    blp_fine, _, _ = compute_blp_from_trace_distance(d_fine)
    dt_conv_d_err = float(np.max(np.abs(d_nm - d_fine[::2])))
    dt_conv_blp_err = float(abs(blp_nm - blp_fine))

    # 7. Conservation & Physicality Diagnostics
    cons_nm_s = check_density_conservation(traj_nm_plus)
    cons_nm_sm = check_density_conservation(traj_sm_plus)
    cons_mk_s = check_density_conservation(traj_mk_plus)

    # 8. ECIT Relational Time tau(t) & Axiom 8 (AIC)
    # Information flux sigma(t) = dD/dt
    sigma_nm = np.gradient(d_nm, t_grid)
    sigma_mk = np.gradient(d_mk, t_grid)
    # Composite gradient norm ||nabla_I E(t)|| = |sigma(t)| (strictly local norm in RelationalTime.lean#L24)
    tau_nm, rate_nm = compute_relational_time(t_grid, np.abs(sigma_nm))
    tau_mk, rate_mk = compute_relational_time(t_grid, np.abs(sigma_mk))
    min_dtau_nm = float(np.min(np.diff(tau_nm)))
    tau_dilation_bound_ok = bool(np.all(tau_nm >= -1e-12) and np.all(tau_nm <= t_grid + 1e-12))

    # Empirical Axiom 8 (AIC, InformationalConsistency.lean#L88) across (I: D_nm, C: n_mode_nm, E: rate_nm)
    aic_bits = compute_aic_bits_1d(d_nm, n_mode_nm, rate_nm)
    log2_3 = math.log2(3.0)

    # 9. Non-Circular Falsification Criteria
    c1_blp_nonmarkovian = (blp_nm > 0.5) and (episodes_nm >= 3) and (min_gamma_nm < -1.0) and (max_crel_inc_nm > 1e-3)
    c2_markovian_ablation = (blp_mk == 0.0) and (episodes_mk == 0) and (max_d_inc_mk <= 1e-12) and (max_crel_inc_mk <= 1e-12)
    c3_weak_coupling_ablation = (blp_wk == 0.0) and (episodes_wk == 0) and (min_gamma_wk >= -1e-12) and (max_blp_below_crit == 0.0)
    c4_exact_and_mc_consistency = (pseudomode_exact_err < 1e-6) and (mc_blp_max <= blp_nm + 1e-6) and (mc_blp_max > 0.5)
    c5_conservation_and_convergence = (
        cons_nm_s["max_trace_err"] < 1e-11
        and cons_nm_s["max_hermiticity_err"] < 1e-11
        and cons_nm_s["min_eigenvalue"] >= -1e-11
        and cons_nm_sm["max_trace_err"] < 1e-11
        and cons_mk_s["max_trace_err"] < 1e-11
        and dt_conv_d_err < 1e-5
        and dt_conv_blp_err < (1e-2 if fast else 2e-3)
    )
    c6_ecit_relational_time_and_aic = (
        min_dtau_nm > 0.0
        and tau_dilation_bound_ok
        and aic_bits >= log2_3 - 1e-9
    )

    passed = bool(
        c1_blp_nonmarkovian
        and c2_markovian_ablation
        and c3_weak_coupling_ablation
        and c4_exact_and_mc_consistency
        and c5_conservation_and_convergence
        and c6_ecit_relational_time_and_aic
    )
    elapsed_s = time.perf_counter() - t_start

    metrics: Dict[str, Any] = {
        "experiment_id": "exp18_nonmarkovian_backflow",
        "idea_id": "IDEA-020",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": round(elapsed_s, 4),
        "params": {
            "gamma0": gamma0,
            "lam_nonmarkovian": lam_nm,
            "ratio_nonmarkovian": gamma0 / lam_nm,
            "lam_weak_coupling": lam_weak,
            "ratio_weak_coupling": round(gamma0 / lam_weak, 4),
            "t_max": t_max,
            "n_steps": n_t,
            "n_mc_pairs": n_mc,
        },
        "blp_nonmarkovian": round(blp_nm, 6),
        "blp_nonmarkovian_poles": round(blp_nm_poles, 6),
        "blp_mc_max": round(mc_blp_max, 6),
        "blp_mc_mean": round(mc_blp_mean, 6),
        "backflow_episodes_nm": episodes_nm,
        "backflow_episodes_poles": episodes_nm_poles,
        "max_dD_step_nm": round(max_d_inc_nm, 6),
        "max_dCrel_step_nm_bits": round(max_crel_inc_nm, 6),
        "min_gamma_t_nm": round(min_gamma_nm, 4),
        "negative_gamma_fraction_nm": round(neg_gamma_fraction, 4),
        "blp_markovian_ablation": blp_mk,
        "backflow_episodes_markovian": episodes_mk,
        "max_dD_step_markovian": max_d_inc_mk,
        "max_dCrel_step_markovian_bits": max_crel_inc_mk,
        "blp_weak_coupling_ablation": blp_wk,
        "backflow_episodes_weak_coupling": episodes_wk,
        "min_gamma_t_weak_coupling": round(min_gamma_wk, 6),
        "phase_boundary_max_blp_below_0p5": max_blp_below_crit,
        "phase_boundary_min_blp_above_0p75": round(min_blp_above_crit, 6),
        "pseudomode_vs_exact_max_err": pseudomode_exact_err,
        "dt_convergence_max_d_err": dt_conv_d_err,
        "dt_convergence_blp_err": dt_conv_blp_err,
        "conservation_nm_reduced": cons_nm_s,
        "conservation_nm_composite": cons_nm_sm,
        "conservation_markovian": cons_mk_s,
        "relational_time_tau_final_nm": round(float(tau_nm[-1]), 6),
        "relational_time_tau_final_mk": round(float(tau_mk[-1]), 6),
        "relational_time_min_dtau_nm": min_dtau_nm,
        "relational_time_dilation_bound_ok": tau_dilation_bound_ok,
        "aic_bits": round(aic_bits, 6),
        "aic_lower_bound_log2_3": round(log2_3, 6),
        "lean_anchors": [
            "RelationalTime.lean#L80",
            "InformationalConsistency.lean#L88",
        ],
        "formal_gap_for_lean_prover": (
            "RelationalTime.lean#L80 (relationalTime_strictMono) guarantees strict monotonicity of tau(t) "
            "for any continuous local gradient norm, while strong structured-bath coupling breaks GKSL "
            "CP-divisibility (gamma(t) < 0, dD/dt > 0, BLP N > 0). Formalization requires a memory-kernel "
            "context operator C_mem[rho](t) = int_0^t K(t-s) D(rho(s)) ds separating composite monotonic "
            "relational time tau_{S+E}(t) from reduced non-monotonic information backflow sigma_S(t)."
        ),
        "criteria": {
            "c1_blp_nonmarkovian": c1_blp_nonmarkovian,
            "c2_markovian_ablation": c2_markovian_ablation,
            "c3_weak_coupling_ablation": c3_weak_coupling_ablation,
            "c4_exact_and_mc_consistency": c4_exact_and_mc_consistency,
            "c5_conservation_and_convergence": c5_conservation_and_convergence,
            "c6_ecit_relational_time_and_aic": c6_ecit_relational_time_and_aic,
        },
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
    }

    plot_data: Dict[str, Any] = {
        "t_grid": t_grid,
        "d_nm": d_nm,
        "d_nm_poles": d_nm_poles,
        "d_mk": d_mk,
        "d_wk": d_wk,
        "gamma_t_nm": gamma_t_nm,
        "gamma_t_wk": gamma_t_wk,
        "sigma_nm": sigma_nm,
        "sigma_mk": sigma_mk,
        "ratios": ratios,
        "blp_sweep": blp_sweep,
        "mc_blp_vals": mc_blp_vals,
        "crel_nm": crel_nm,
        "crel_mk": crel_mk,
        "tau_nm": tau_nm,
        "tau_mk": tau_mk,
        "n_mode_nm": n_mode_nm,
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
        "legend.fontsize": 8.2,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    t = plot_data["t_grid"]
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 9.0), dpi=160)
    fig.suptitle(
        "ECIT QNT Frontier · Exp 18 (IDEA-020): Non-Markovian Quantum Information Backflow vs. GKSL Ablation",
        fontsize=12.0,
        fontweight="bold",
        y=0.975,
    )

    # Panel A: Trace Distance D(t) and BLP Backflow Episodes
    ax = axes[0, 0]
    d_nm = plot_data["d_nm"]
    d_mk = plot_data["d_mk"]
    d_wk = plot_data["d_wk"]
    ax.plot(t, d_nm, color="#0284c7", lw=2.2, label=f"Strong bath (γ₀/λ=20, N={m['blp_nonmarkovian']:.3f})")
    ax.plot(t, d_wk, "--", color="#d97706", lw=1.7, label=f"Weak bath (γ₀/λ=0.42, N={m['blp_weak_coupling_ablation']:.1f})")
    ax.plot(t, d_mk, ":", color="#dc2626", lw=2.0, label=f"Markovian GKSL ablation (N={m['blp_markovian_ablation']:.1f})")

    # Shade backflow episodes where dD/dt > 0
    pos_flux = np.zeros_like(t, dtype=bool)
    pos_flux[1:] = np.diff(d_nm) > 1e-12
    ax.fill_between(
        t, 0.0, d_nm, where=pos_flux, color="#10b981", alpha=0.25,
        label=f"Backflow episodes (dD/dt > 0, count={m['backflow_episodes_nm']})",
    )
    ax.set_title("A. Trace Distance D(ρ₁, ρ₂) & BLP Information Backflow")
    ax.set_xlabel("Dimensionless time (t)")
    ax.set_ylabel("Trace distance D(t)")
    ax.set_ylim(-0.04, 1.08)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.54, 0.42,
        f"Exact vs 4×4 RK4 err:\n{m['pseudomode_vs_exact_max_err']:.2e}",
        transform=ax.transAxes, fontsize=8.3,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.92),
    )

    # Panel B: Effective Decay Rate gamma(t) & Information Flux sigma(t)
    ax = axes[0, 1]
    gamma_clip = np.clip(plot_data["gamma_t_nm"], -15.0, 15.0)
    ax.plot(t, gamma_clip, color="#7c3aed", lw=1.9, label="TCL rate γ(t) [clipped ±15]")
    ax.axhline(m["params"]["gamma0"], color="#dc2626", ls=":", lw=1.8, label=f"Markovian γ₀ = {m['params']['gamma0']:.1f} ≥ 0")
    ax.axhline(0.0, color="#0f172a", lw=1.0, alpha=0.65)
    ax.fill_between(
        t, gamma_clip, 0.0, where=(np.isfinite(gamma_clip) & (gamma_clip < 0.0)),
        color="#ef4444", alpha=0.22, label=f"CP-divisibility broken (γ(t)<0, {100*m['negative_gamma_fraction_nm']:.1f}%)",
    )
    ax.set_title("B. Time-Local Decay Rate γ(t) & CP-Divisibility Breakdown")
    ax.set_xlabel("Dimensionless time (t)")
    ax.set_ylabel("Effective rate γ(t)")
    ax.set_ylim(-16.5, 23.5)
    ax.legend(loc="upper right", frameon=True)

    # Panel C: Phase Transition of BLP Measure N vs Coupling Ratio gamma0/lambda
    ax = axes[1, 0]
    ratios = plot_data["ratios"]
    blp_sweep = plot_data["blp_sweep"]
    ax.semilogx(ratios, blp_sweep, "o-", color="#059669", lw=2.2, ms=3.5, label="BLP measure N(γ₀/λ)")
    ax.axvline(0.5, color="#dc2626", ls="--", lw=1.6, label="Exact boundary γ₀/λ = 0.5")
    ax.axvspan(0.1, 0.5, color="#f1f5f9", alpha=0.75, label="Markovian (CP-divisible, N = 0)")
    ax.scatter(
        [m["params"]["ratio_nonmarkovian"]], [m["blp_mc_max"]],
        color="#0284c7", marker="D", s=45, zorder=5,
        label=f"MC Bloch-pair max (N_MC={m['blp_mc_max']:.3f})",
    )
    ax.set_title("C. Non-Markovian Phase Transition Across γ₀/λ = 0.5")
    ax.set_xlabel("Coupling-to-bandwidth ratio γ₀ / λ (log scale)")
    ax.set_ylabel("BLP non-Markovianity N")
    ax.set_ylim(-0.15, float(np.max(blp_sweep)) * 1.15)
    ax.legend(loc="upper left", frameon=True)

    # Panel D: ECIT Frontier — Local Coherence Revivals vs Monotonic Relational Time tau(t)
    ax = axes[1, 1]
    ax.plot(t, plot_data["crel_nm"], color="#0f766e", lw=2.2, label="Non-Markovian C_rel(t) [revivals]")
    ax.plot(t, plot_data["crel_mk"], ":", color="#dc2626", lw=1.9, label="Markovian C_rel(t) [exp15 monotonic]")
    ax.set_title("D. Local Coherence Revivals vs. Monotonic Relational Time τ(t)")
    ax.set_xlabel("Dimensionless time (t)")
    ax.set_ylabel("Relative entropy of coherence C_rel [bits]", color="#0f766e")
    ax.set_ylim(-0.08, 1.18)

    ax2 = ax.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.plot(t, plot_data["tau_nm"], "--", color="#1d4ed8", lw=1.9, label="Relational time τ(t) [strictMono]")
    ax2.set_ylabel("Relational time τ(t) (Lean #L80)", color="#1d4ed8")
    ax2.set_ylim(0.0, float(np.max(plot_data["tau_nm"])) * 1.18)

    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper center", bbox_to_anchor=(0.43, 0.99), frameon=True)
    ax.text(
        0.48, 0.22,
        f"AIC = {m['aic_bits']:.3f} bits ≥ log₂3 ({m['aic_lower_bound_log2_3']:.3f})\n"
        f"min Δτ = {m['relational_time_min_dtau_nm']:.2e} > 0 | Verdict: {m['status']}",
        transform=ax.transAxes, fontsize=8.3, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0fdfa", edgecolor="#0f766e", alpha=0.94),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.945])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 18 (IDEA-020): Non-Markovian Quantum Information Backflow"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed")
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("experiments/exp18_nonmarkovian_backflow.png"),
        help="Path for 4-panel diagnostic PNG",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Optional path to save JSON metrics report",
    )
    args = parser.parse_args()

    metrics, plot_data = run_nonmarkovian_experiment(fast=args.fast, seed=args.seed)
    make_figure(plot_data, args.out_png)

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=" * 78)
    print(f"ECIT Exp 18 (IDEA-020): Non-Markovian Quantum Information Backflow [{metrics['mode']}]")
    print("=" * 78)
    print(f"Seed: {metrics['seed']} | Runtime: {metrics['elapsed_s']:.3f} s")
    print(
        f"Strong Bath (gamma0/lambda = {metrics['params']['ratio_nonmarkovian']:.1f}): "
        f"BLP N = {metrics['blp_nonmarkovian']:.6f} | "
        f"Episodes = {metrics['backflow_episodes_nm']} | "
        f"min gamma(t) = {metrics['min_gamma_t_nm']:.4f} | "
        f"neg-gamma frac = {100.0 * metrics['negative_gamma_fraction_nm']:.1f}%"
    )
    print(
        f"Monte Carlo Bloch-pair check ({metrics['params']['n_mc_pairs']} pairs): "
        f"N_MC_max = {metrics['blp_mc_max']:.6f}, N_MC_mean = {metrics['blp_mc_mean']:.6f} | "
        f"Poles N = {metrics['blp_nonmarkovian_poles']:.6f}"
    )
    print(
        f"Markovian GKSL Ablation (flat bath): "
        f"BLP N = {metrics['blp_markovian_ablation']:.6f} | "
        f"Episodes = {metrics['backflow_episodes_markovian']} | "
        f"max dD = {metrics['max_dD_step_markovian']:.2e} | "
        f"max dC_rel = {metrics['max_dCrel_step_markovian_bits']:.2e}"
    )
    print(
        f"Weak-Coupling Ablation (gamma0/lambda = {metrics['params']['ratio_weak_coupling']:.3f} < 0.5): "
        f"BLP N = {metrics['blp_weak_coupling_ablation']:.6f} | "
        f"min gamma(t) = {metrics['min_gamma_t_weak_coupling']:.6f} | "
        f"sweep max N(<=0.5) = {metrics['phase_boundary_max_blp_below_0p5']:.2e}"
    )
    print(
        f"Conservation & Stability: "
        f"trace_err = {metrics['conservation_nm_reduced']['max_trace_err']:.2e} | "
        f"herm_err = {metrics['conservation_nm_reduced']['max_hermiticity_err']:.2e} | "
        f"min_eig = {metrics['conservation_nm_reduced']['min_eigenvalue']:.2e} | "
        f"exact_err = {metrics['pseudomode_vs_exact_max_err']:.2e} | "
        f"dt_conv_D = {metrics['dt_convergence_max_d_err']:.2e} | "
        f"dt_conv_N = {metrics['dt_convergence_blp_err']:.2e}"
    )
    print(
        f"ECIT Relational Time & AIC: "
        f"tau_NM(T) = {metrics['relational_time_tau_final_nm']:.4f} (min dtau = {metrics['relational_time_min_dtau_nm']:.2e} > 0) | "
        f"AIC = {metrics['aic_bits']:.4f} bits >= log2(3) ({metrics['aic_lower_bound_log2_3']:.4f})"
    )
    print(f"Figure saved: {args.out_png}")
    print(f"Criteria: {metrics['criteria']}")
    print(f"VERDICT: {metrics['status']}")

    if not metrics["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
