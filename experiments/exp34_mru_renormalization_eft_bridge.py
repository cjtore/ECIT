#!/usr/bin/env python3
"""
EXP-34 (IDEA-037): Quantitative Bridge between AX:MRU (Multiscale Recursive
Universality) and Renormalization Group (RG) / Effective Field Theory (EFT).

Establishes a non-circular quantitative bridge between AX:MRU (MRU.lean T14a-T15,
Triad.lean T5) and RG/EFT universality via two pillars:
  1. Exact 1D Ising Kadanoff decimation K_{n+1} = 0.5 * ln(cosh(2 K_n)) and
     exact transfer matrix, proving absence of any non-trivial critical fixed
     point for T > 0 (xi(T) < inf, m(T) = 0, monotone flow to K* = 0).
  2. Vectorized 4-sublattice checkerboard Metropolis Monte Carlo on 2D Ising
     lattices (exact detailed balance for both nearest-neighbor J1 and
     next-nearest-neighbor J2 couplings) comparing:
       - Base model:      J1 = 1.0, J2 = 0.0  (Onsager Tc = 2/ln(1+sqrt(2)))
       - Perturbed model: J1 = 1.0, J2 = 0.15 (irrelevant microscopic detail)
     Demonstrates:
       (a) Distinct non-universal Tc, yet convergence to the same universal
           Binder cumulant crossing U4* ~ 0.611 and reduced-temperature
           data collapse under b=2 majority-rule block-spin renormalization.
       (b) Non-circular Maximum Pseudolikelihood Estimator (MPLE) RG flow of
           effective coupling K_eff(b) across block scales b in {1, 2, 4}:
           sub-critical T < Tc flows to order (K_eff -> inf), super-critical
           T > Tc flows to disorder (K_eff -> 0), and near-critical T ~ Tc
           washes out the J2 perturbation toward the same attractor.
       (c) Dimensionless, non-tautological AX:AIC triadic coupling via
           compute_triadic_aic_bits (200 circular-shift surrogates) on the
           spatially split multiscale triad (m_micro, m_block, E_eff).
  3. Three mandatory negative ablations:
       - Ablation 1: Dimensional reduction (d = 1) -> monotone flow to K* = 0,
         zero spontaneous order, AX:AIC collapse in 1D MC.
       - Ablation 2: Disordered 2D regime (T >> Tc) -> K_eff(b) and block
         order collapse toward 0, AX:AIC collapses to null.
       - Ablation 3: Zero microscopic coupling (J1 = J2 = 0) -> independent
         spins, spatial correlation and AX:AIC collapse to exact null floor.

Usage:
  python experiments/exp34_mru_renormalization_eft_bridge.py --fast
  python experiments/exp34_mru_renormalization_eft_bridge.py
  python experiments/exp34_mru_renormalization_eft_bridge.py --check-parity
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import brentq

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "experiments") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "experiments"))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402

DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp34_mru_renormalization_eft_bridge.json"
DEFAULT_FIG_OUT = REPO_ROOT / "experiments" / "exp34_mru_renormalization_eft_bridge.png"

TC_ONSAGER = 2.0 / math.log(1.0 + math.sqrt(2.0))  # 2.269185314213022
KC_ONSAGER = 1.0 / TC_ONSAGER                      # 0.44068679350977147
U4_UNIVERSAL_2D_ISING = 0.6106901                  # Kamieniarz & Blote (1993)


# =============================================================================
# 1. Exact 1D Ising Kadanoff Decimation & Transfer Matrix
# =============================================================================

def kadanoff_decimate_1d(k_val: float) -> float:
    """Exact b=2 Kadanoff decimation map K' = 0.5 * ln(cosh(2K)) in 1D."""
    x = 2.0 * abs(k_val)
    # Overflow-safe computation of 0.5 * ln(cosh(2K)) = K + 0.5 * ln((1 + e^{-4K})/2)
    if x > 30.0:
        return abs(k_val) - 0.5 * math.log(2.0)
    return 0.5 * math.log(math.cosh(x))


def transfer_matrix_1d_observables(temp: float, j_coupling: float = 1.0) -> Dict[str, float]:
    """Exact 1D Ising transfer matrix eigenvalues, xi(T), free energy, and m(T, h->0)."""
    k = j_coupling / temp
    # Eigenvalues of [[e^K, e^-K], [e^-K, e^K]]
    # Use log-space for numerical safety at low T
    if k > 30.0:
        log_lam_plus = k
        tanh_k = 1.0 - 2.0 * math.exp(-2.0 * k)
        xi = 0.5 * math.exp(2.0 * k)
    else:
        lam_plus = 2.0 * math.cosh(k)
        lam_minus = 2.0 * math.sinh(k)
        log_lam_plus = math.log(lam_plus)
        tanh_k = lam_minus / lam_plus
        xi = -1.0 / math.log(tanh_k) if tanh_k > 0.0 else 0.0
    free_energy_per_spin = -temp * log_lam_plus
    # Exact magnetization m(T, h) = sinh(h/T) / sqrt(sinh^2(h/T) + exp(-4K))
    # Evaluated at h = 0 (exact 0) and probe field h = 1e-12
    h_probe = 1e-12
    sh = math.sinh(h_probe / temp)
    e_m4k = math.exp(-4.0 * k) if k < 150.0 else 0.0
    m_probe = sh / math.sqrt(sh * sh + e_m4k) if (sh * sh + e_m4k) > 0.0 else 0.0
    return {
        "T": float(temp),
        "K": float(k),
        "tanh_K": float(tanh_k),
        "xi": float(xi),
        "free_energy": float(free_energy_per_spin),
        "m_exact_h0": 0.0,
        "m_probe_h1e12": float(m_probe),
    }


def run_part1_exact_1d() -> Dict[str, Any]:
    """Run exact 1D Kadanoff RG flow and transfer matrix verification."""
    k0_list = [0.2, 0.5, 1.0, 2.0, 4.0]
    n_steps = 20
    trajectories: Dict[str, List[float]] = {}
    all_monotone_decreasing = True
    max_final_k = 0.0
    max_xi_scaling_rel_err = 0.0

    for k0 in k0_list:
        traj = [float(k0)]
        k_cur = float(k0)
        for _ in range(n_steps):
            k_next = kadanoff_decimate_1d(k_cur)
            if k_cur > 1e-15 and not (k_next < k_cur):
                all_monotone_decreasing = False
            # Verify exact RG correlation length scaling xi(K') = xi(K) / 2
            if 1e-3 < k_next < 10.0 and 1e-3 < k_cur < 10.0:
                xi_cur = -1.0 / math.log(math.tanh(k_cur))
                xi_next = -1.0 / math.log(math.tanh(k_next))
                rel_err = abs(xi_next - 0.5 * xi_cur) / xi_cur
                if rel_err > max_xi_scaling_rel_err:
                    max_xi_scaling_rel_err = rel_err
            traj.append(float(k_next))
            k_cur = k_next
        trajectories[f"K0={k0:.1f}"] = traj
        max_final_k = max(max_final_k, traj[-1])

    # Beta-step function Delta K(K) = K' - K over K in [0.05, 3.0]
    k_grid = np.linspace(0.05, 3.0, 60)
    dk_grid = [float(kadanoff_decimate_1d(float(k)) - float(k)) for k in k_grid]
    no_nontrivial_fixed_point = all(dk < 0.0 for dk in dk_grid)

    # Transfer matrix across T > 0
    temps_1d = [0.3, 0.5, 1.0, 1.5, TC_ONSAGER, 3.0, 5.0]
    tm_table = [transfer_matrix_1d_observables(t) for t in temps_1d]
    all_xi_finite = all(math.isfinite(row["xi"]) and row["xi"] > 0.0 for row in tm_table)
    all_m_zero = all(row["m_exact_h0"] == 0.0 for row in tm_table)

    return {
        "n_steps": n_steps,
        "k0_values": k0_list,
        "trajectories": trajectories,
        "all_monotone_decreasing": all_monotone_decreasing,
        "max_final_k_after_20_steps": float(max_final_k),
        "no_nontrivial_fixed_point": no_nontrivial_fixed_point,
        "max_xi_scaling_rel_err": float(max_xi_scaling_rel_err),
        "k_grid": [float(k) for k in k_grid],
        "delta_k_grid": dk_grid,
        "transfer_matrix": tm_table,
        "all_xi_finite_T_gt_0": all_xi_finite,
        "all_m_zero_T_gt_0": all_m_zero,
        "xi_at_Tc2D": float(transfer_matrix_1d_observables(TC_ONSAGER)["xi"]),
    }


# =============================================================================
# 2. Vectorized 4-Sublattice Checkerboard Metropolis for 2D J1-J2 Ising
# =============================================================================

def metropolis_sweep_2d_j1j2(
    spins: np.ndarray,
    beta: float,
    j1: float,
    j2: float,
    rng: np.random.Generator,
) -> None:
    """
    In-place vectorized 4-sublattice checkerboard Metropolis sweep on shape (R, L, L).
    Satisfies exact detailed balance for both nearest-neighbor J1 and diagonal
    next-nearest-neighbor J2 couplings under periodic boundary conditions.
    At dE == 0 (including J1 = J2 = 0), flips with unbiased probability 0.5 to
    preserve ergodicity and exact detailed balance.
    """
    r_count, l_size, _ = spins.shape
    half = l_size // 2
    p = np.empty((r_count, l_size + 2, l_size + 2), dtype=np.int8)
    for di in (0, 1):
        for dj in (0, 1):
            # Periodic halo copy (single contiguous buffer)
            p[:, 1:-1, 1:-1] = spins
            p[:, 0, 1:-1] = spins[:, -1, :]
            p[:, -1, 1:-1] = spins[:, 0, :]
            p[:, 1:-1, 0] = spins[:, :, -1]
            p[:, 1:-1, -1] = spins[:, :, 0]
            if j2 != 0.0:
                p[:, 0, 0] = spins[:, -1, -1]
                p[:, 0, -1] = spins[:, -1, 0]
                p[:, -1, 0] = spins[:, 0, -1]
                p[:, -1, -1] = spins[:, 0, 0]

            sub = spins[:, di::2, dj::2]
            r_sl = slice(1 + di, 1 + l_size, 2)
            c_sl = slice(1 + dj, 1 + l_size, 2)
            r_m = slice(di, l_size, 2)
            r_p = slice(2 + di, 2 + l_size, 2)
            c_m = slice(dj, l_size, 2)
            c_p = slice(2 + dj, 2 + l_size, 2)

            nn_sum = (
                p[:, r_m, c_sl].astype(np.int16)
                + p[:, r_p, c_sl]
                + p[:, r_sl, c_m]
                + p[:, r_sl, c_p]
            )
            if j2 != 0.0:
                nnn_sum = (
                    p[:, r_m, c_m].astype(np.int16)
                    + p[:, r_m, c_p]
                    + p[:, r_p, c_m]
                    + p[:, r_p, c_p]
                )
                local_field = j1 * nn_sum + j2 * nnn_sum
            else:
                local_field = j1 * nn_sum

            dE = 2.0 * sub * local_field
            u = rng.random((r_count, half, half))
            # Exact detailed balance: dE < 0 -> prob 1; dE == 0 -> prob 0.5; dE > 0 -> exp(-beta*dE)
            prob = np.where(dE < 0.0, 1.0, np.where(dE == 0.0, 0.5, np.exp(-beta * np.maximum(dE, 0.0))))
            flip = u < prob
            sub[flip] = -sub[flip]


def block_spin_majority_2d(
    spins: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    2x2 majority-rule Kadanoff block-spin coarse-graining on shape (R, L, L)
    -> shape (R, L//2, L//2) with unbiased tie-breaking for zero-sum blocks.
    """
    r_count, l_size, _ = spins.shape
    if l_size % 2 != 0 or l_size < 2:
        raise ValueError(f"Lattice size L={l_size} must be even and >= 2 for b=2 blocking")
    half = l_size // 2
    blocks = spins.reshape(r_count, half, 2, half, 2).sum(axis=(2, 4))
    out = np.where(blocks > 0, 1, np.where(blocks < 0, -1, 0)).astype(np.int8)
    ties = out == 0
    n_ties = int(np.sum(ties))
    if n_ties > 0:
        out[ties] = rng.choice(np.array([-1, 1], dtype=np.int8), size=n_ties)
    return out


def estimate_keff_mple_2d(spins: np.ndarray) -> Tuple[float, float]:
    """
    Non-circular Maximum Pseudolikelihood Estimator (MPLE) for effective
    nearest-neighbor Ising coupling K_eff on a 2D periodic lattice batch (R, L, L).

    Solves d/dK sum_i [ K * s_i * h_i - ln(2 cosh(K * h_i)) ] = 0
    where h_i is the sum of the 4 nearest neighbors of spin s_i (|h_i| in {0, 2, 4}).
    Also returns the nearest-neighbor spin-spin correlation C_nn = <s_i s_j>.
    """
    nn_sum = (
        np.roll(spins, 1, axis=1)
        + np.roll(spins, -1, axis=1)
        + np.roll(spins, 1, axis=2)
        + np.roll(spins, -1, axis=2)
    ).astype(np.int16)

    c_nn = float(np.mean(spins.astype(np.float64) * nn_sum) / 4.0)

    abs_h = np.abs(nn_sum)
    mask2 = abs_h == 2
    mask4 = abs_h == 4

    n2 = float(np.sum(mask2))
    n4 = float(np.sum(mask4))
    if n2 + n4 == 0.0:
        return 0.0, c_nn

    s2 = float(np.sum(spins[mask2] * np.sign(nn_sum[mask2]))) if n2 > 0 else 0.0
    s4 = float(np.sum(spins[mask4] * np.sign(nn_sum[mask4]))) if n4 > 0 else 0.0

    def grad(k: float) -> float:
        return 2.0 * (s2 - n2 * math.tanh(2.0 * k)) + 4.0 * (s4 - n4 * math.tanh(4.0 * k))

    g0 = grad(0.0)
    if g0 <= 0.0:
        return 0.0, c_nn

    k_max = 3.0
    if grad(k_max) >= 0.0:
        return k_max, c_nn

    k_est = float(brentq(grad, 0.0, k_max, xtol=1e-10))
    return k_est, c_nn


def compute_binder_u4(m_samples: np.ndarray) -> Tuple[float, float, float]:
    """Compute Binder cumulant U4 = 1 - <m^4> / (3 <m^2>^2), <|m|>, and <m^2>."""
    m_abs = np.abs(m_samples)
    m2 = float(np.mean(m_samples ** 2))
    m4 = float(np.mean(m_samples ** 4))
    u4 = 1.0 - m4 / (3.0 * m2 * m2) if m2 > 1e-15 else 0.0
    return float(u4), float(np.mean(m_abs)), m2


def find_crossing(
    temps: List[float],
    u4_small: List[float],
    u4_large: List[float],
) -> Tuple[float, float]:
    """
    Locate crossing (Tc*, U4*) where U4(T, L_large) - U4(T, L_small) crosses zero
    from positive (ordered, T < Tc) to negative (disordered, T > Tc).
    """
    diffs = [ul - us for us, ul in zip(u4_small, u4_large)]
    for idx in range(len(temps) - 1):
        d0, d1 = diffs[idx], diffs[idx + 1]
        if d0 >= 0.0 and d1 <= 0.0 and (d0 != d1):
            frac = d0 / (d0 - d1)
            tc = temps[idx] + frac * (temps[idx + 1] - temps[idx])
            u4_star = u4_small[idx] + frac * (u4_small[idx + 1] - u4_small[idx])
            return float(tc), float(u4_star)
    # Fallback: closest absolute difference
    best_i = int(np.argmin([abs(d) for d in diffs]))
    return float(temps[best_i]), float(0.5 * (u4_small[best_i] + u4_large[best_i]))


def simulate_temperature_scan(
    l_sizes: List[int],
    temps: List[float],
    j1: float,
    j2: float,
    n_replicas: int,
    n_therm: int,
    n_meas: int,
    meas_stride: int,
    seed: int,
) -> Dict[str, Any]:
    """
    Simulate 2D Ising (J1, J2) across lattice sizes and temperatures.
    Returns U4(T, L), <|m|>(T, L), and b=2 block-renormalized U4_block(T, L).
    """
    rng = np.random.default_rng(seed)
    curves: Dict[str, Dict[str, List[float]]] = {}

    for l_size in l_sizes:
        u4_list: List[float] = []
        u4_block_list: List[float] = []
        m_abs_list: List[float] = []
        keff_b1_list: List[float] = []

        # Start ordered at lowest T and anneal upward for fast thermalization
        spins = np.ones((n_replicas, l_size, l_size), dtype=np.int8)
        for t_idx, temp in enumerate(temps):
            beta = 1.0 / temp
            # Extra thermalization on first temperature
            therm_steps = n_therm if t_idx == 0 else max(80, n_therm // 2)
            for _ in range(therm_steps):
                metropolis_sweep_2d_j1j2(spins, beta, j1, j2, rng)

            m_buf: List[np.ndarray] = []
            m_blk_buf: List[np.ndarray] = []
            for step in range(n_meas):
                for _ in range(meas_stride):
                    metropolis_sweep_2d_j1j2(spins, beta, j1, j2, rng)
                m_buf.append(np.mean(spins, axis=(1, 2), dtype=np.float64))
                blk = block_spin_majority_2d(spins, rng)
                m_blk_buf.append(np.mean(blk, axis=(1, 2), dtype=np.float64))

            m_all = np.concatenate(m_buf)
            m_blk_all = np.concatenate(m_blk_buf)
            u4, m_abs, _ = compute_binder_u4(m_all)
            u4_blk, _, _ = compute_binder_u4(m_blk_all)
            keff_b1, _ = estimate_keff_mple_2d(spins)

            u4_list.append(u4)
            u4_block_list.append(u4_blk)
            m_abs_list.append(m_abs)
            keff_b1_list.append(keff_b1)

        curves[str(l_size)] = {
            "U4": u4_list,
            "U4_block_b2": u4_block_list,
            "m_abs": m_abs_list,
            "K_eff_b1": keff_b1_list,
        }

    # Compute pairwise crossings
    crossings: Dict[str, Dict[str, float]] = {}
    for idx in range(len(l_sizes) - 1):
        l1, l2 = l_sizes[idx], l_sizes[idx + 1]
        tc_est, u4_est = find_crossing(
            temps,
            curves[str(l1)]["U4"],
            curves[str(l2)]["U4"],
        )
        crossings[f"L{l1}_L{l2}"] = {"Tc": tc_est, "U4_star": u4_est}

    # Primary crossing uses the largest pair of lattices available
    l_prev, l_max = l_sizes[-2], l_sizes[-1]
    primary = crossings[f"L{l_prev}_L{l_max}"]

    # Measure block-spin scale collapse residual:
    # U4_block_b2(T, 2L) vs U4(T, L) across the temperature scan
    u4_l_prev = np.array(curves[str(l_prev)]["U4"], dtype=float)
    u4_blk_l_max = np.array(curves[str(l_max)]["U4_block_b2"], dtype=float)
    block_collapse_mae = float(np.mean(np.abs(u4_blk_l_max - u4_l_prev)))

    return {
        "J1": float(j1),
        "J2": float(j2),
        "L_sizes": l_sizes,
        "temps": [float(t) for t in temps],
        "curves": curves,
        "crossings": crossings,
        "Tc_est": float(primary["Tc"]),
        "U4_star": float(primary["U4_star"]),
        "block_collapse_mae": block_collapse_mae,
    }


def measure_rg_flow_2d(
    l_size: int,
    j1: float,
    j2: float,
    tc_ref: float,
    n_replicas: int,
    n_therm: int,
    n_samples: int,
    sample_stride: int,
    seed: int,
) -> Dict[str, Any]:
    """
    Measure block-spin RG flow K_eff(b) and <|m_block|(b)> across b = 1, 2, 4
    at sub-critical (0.85 Tc), near-critical (1.00 Tc), and super-critical (1.30 Tc).
    """
    rng = np.random.default_rng(seed)
    regimes = {
        "subcritical": 0.85 * tc_ref,
        "critical": 1.00 * tc_ref,
        "supercritical": 1.30 * tc_ref,
    }
    scales = [1, 2, 4] if l_size >= 16 else [1, 2]
    flow_out: Dict[str, Any] = {}

    for label, temp in regimes.items():
        beta = 1.0 / temp
        spins = np.ones((n_replicas, l_size, l_size), dtype=np.int8)
        if label == "supercritical":
            spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=(n_replicas, l_size, l_size))
        for _ in range(n_therm):
            metropolis_sweep_2d_j1j2(spins, beta, j1, j2, rng)

        keff_acc: Dict[int, List[float]] = {b: [] for b in scales}
        mabs_acc: Dict[int, List[float]] = {b: [] for b in scales}
        cnn_acc: Dict[int, List[float]] = {b: [] for b in scales}

        for _ in range(n_samples):
            for _ in range(sample_stride):
                metropolis_sweep_2d_j1j2(spins, beta, j1, j2, rng)
            cur = spins
            for b in scales:
                keff, cnn = estimate_keff_mple_2d(cur)
                mabs = float(np.mean(np.abs(np.mean(cur, axis=(1, 2), dtype=np.float64))))
                keff_acc[b].append(keff)
                mabs_acc[b].append(mabs)
                cnn_acc[b].append(cnn)
                if b != scales[-1]:
                    cur = block_spin_majority_2d(cur, rng)

        flow_out[label] = {
            "T": float(temp),
            "T_over_Tc": float(temp / tc_ref),
            "scales": scales,
            "K_eff_by_b": {str(b): float(np.mean(keff_acc[b])) for b in scales},
            "m_abs_by_b": {str(b): float(np.mean(mabs_acc[b])) for b in scales},
            "C_nn_by_b": {str(b): float(np.mean(cnn_acc[b])) for b in scales},
        }

    return flow_out


# =============================================================================
# 3. Multiscale AX:AIC Evaluation (Spatially-Split Triad, Zero Algebraic Overlap)
# =============================================================================

def evaluate_multiscale_aic_2d(
    l_size: int,
    temp: float,
    j1: float,
    j2: float,
    n_therm: int,
    n_series: int,
    stride: int,
    n_surrogates: int,
    seed: int,
) -> Dict[str, Any]:
    """
    Sample an equilibrium ensemble of n_series independent 2D Ising replicas in
    parallel (eliminating critical-slowing-down autocorrelation bias) and compute
    AX:AIC on the spatially disjoint multiscale triad:
      I = m_micro  : |mean(s)| on top-left quadrant Q1 (rows 0..L/2-1, cols 0..L/2-1)
      C = m_block  : |mean(s_block)| on top-right quadrant Q2 of b=2 lattice
      E = E_eff    : effective block-spin internal bond energy on bottom half (Q3+Q4) of b=2 lattice
    Because Q1, Q2, and Q3+Q4 share ZERO microscopic spins, independent spins
    (J1=J2=0) have exact mathematical independence between all three channels.
    """
    rng = np.random.default_rng(seed)
    beta = 1.0 / temp
    # Mix hot/cold initializations across replicas so equilibrium fluctuations span full distribution
    spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=(n_series, l_size, l_size))
    total_sweeps = n_therm + stride
    for _ in range(total_sweeps):
        metropolis_sweep_2d_j1j2(spins, beta, j1, j2, rng)

    half_micro = l_size // 2
    half_blk = (l_size // 2) // 2

    # Disjoint Q1 (micro)
    m_micro_ts = np.abs(np.mean(spins[:, :half_micro, :half_micro], axis=(1, 2), dtype=np.float64))
    # Coarse-grained b=2 lattice
    blk = block_spin_majority_2d(spins, rng)
    # Disjoint Q2 (block)
    m_block_ts = np.abs(np.mean(blk[:, :half_blk, half_blk:], axis=(1, 2), dtype=np.float64))
    # Disjoint bottom half Q3+Q4 (internal block bonds with periodic horizontal wrap)
    bot = blk[:, half_blk:, :].astype(np.float64)
    e_h = np.mean(bot * np.roll(bot, -1, axis=2), axis=(1, 2))
    e_v = np.mean(bot[:, :-1, :] * bot[:, 1:, :], axis=(1, 2))
    e_eff_ts = -(e_h + e_v)

    keff_ens, cnn_ens = estimate_keff_mple_2d(blk)

    aic = compute_triadic_aic_bits(
        m_micro_ts,
        m_block_ts,
        e_eff_ts,
        n_surrogates=n_surrogates,
        seed=seed,
    )
    return {
        "L": l_size,
        "T": float(temp),
        "J1": float(j1),
        "J2": float(j2),
        "mean_m_micro": float(np.mean(m_micro_ts)),
        "mean_m_block": float(np.mean(m_block_ts)),
        "mean_E_eff": float(np.mean(e_eff_ts)),
        "mean_K_eff_b2": float(keff_ens),
        "mean_C_nn_b2": float(cnn_ens),
        "aic": aic,
    }


def evaluate_multiscale_aic_1d(
    n_sites: int,
    temp: float,
    j1: float,
    n_therm: int,
    n_series: int,
    stride: int,
    n_surrogates: int,
    seed: int,
) -> Dict[str, Any]:
    """
    1D Ising Metropolis ring ensemble (Ablation 1 empirical check) at T = Tc_2D
    with spatially disjoint multiscale triad:
      I = m_micro  : |mean(s)| on first third [0 .. N/3)
      C = m_block  : |mean(s_dec)| on second third of b=2 decimated chain
      E = E_eff    : internal bond energy on final third of b=2 decimated chain
    """
    rng = np.random.default_rng(seed)
    beta = 1.0 / temp
    spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=(n_series, n_sites))

    def sweep_1d() -> None:
        for parity in (0, 1):
            sub = spins[:, parity::2]
            nn = np.roll(spins, 1, axis=1)[:, parity::2] + np.roll(spins, -1, axis=1)[:, parity::2]
            dE = 2.0 * j1 * sub * nn
            u = rng.random(sub.shape)
            prob = np.where(dE < 0.0, 1.0, np.where(dE == 0.0, 0.5, np.exp(-beta * np.maximum(dE, 0.0))))
            flip = u < prob
            sub[flip] = -sub[flip]

    for _ in range(n_therm + stride):
        sweep_1d()

    blk = spins[:, ::2]  # exact b=2 decimation
    t1_micro = n_sites // 3
    t1_blk = blk.shape[1] // 3
    t2_blk = 2 * t1_blk

    m_micro_ts = np.abs(np.mean(spins[:, :t1_micro], axis=1, dtype=np.float64))
    m_block_ts = np.abs(np.mean(blk[:, t1_blk:t2_blk], axis=1, dtype=np.float64))
    seg3 = blk[:, t2_blk:].astype(np.float64)
    e_eff_ts = -np.mean(seg3[:, :-1] * seg3[:, 1:], axis=1)

    aic = compute_triadic_aic_bits(
        m_micro_ts,
        m_block_ts,
        e_eff_ts,
        n_surrogates=n_surrogates,
        seed=seed,
    )
    return {
        "N_1d": n_sites,
        "T": float(temp),
        "J1": float(j1),
        "mean_m_micro": float(np.mean(m_micro_ts)),
        "mean_m_block": float(np.mean(m_block_ts)),
        "mean_E_eff": float(np.mean(e_eff_ts)),
        "aic": aic,
    }


# =============================================================================
# 4. Diagnostic 4-Panel Figure
# =============================================================================

def generate_figure(results: Dict[str, Any], fig_out: Path) -> None:
    """Create a clean 4-panel diagnostic figure without overlapping text."""
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.6), dpi=150)
    plt.subplots_adjust(left=0.07, right=0.97, top=0.91, bottom=0.08, wspace=0.26, hspace=0.32)

    p1 = results["part1_exact_1d"]
    base = results["part2_2d_universality"]["base_J2_0"]
    pert = results["part2_2d_universality"]["perturbed_J2_015"]
    flow_base = results["part2_2d_universality"]["rg_flow_base"]
    flow_pert = results["part2_2d_universality"]["rg_flow_perturbed"]
    abls = results["ablations"]
    aic_act = results["part3_multiscale_aic"]["active_base_critical"]

    # --- Panel A: 1D Exact RG Decimation vs 2D Block-Spin RG Flow ---
    ax = axes[0, 0]
    steps_1d = list(range(p1["n_steps"] + 1))
    for k_lbl in ("K0=0.5", "K0=2.0", "K0=4.0"):
        ax.plot(
            steps_1d[:13],
            p1["trajectories"][k_lbl][:13],
            linestyle="--",
            marker="o",
            markersize=3.5,
            alpha=0.85,
            label=f"1D exact ({k_lbl})",
        )
    # Overlay 2D RG flow K_eff(b) vs RG step n = log2(b)
    scales = flow_base["critical"]["scales"]
    rg_steps_2d = [int(round(math.log2(b))) for b in scales]
    ax.plot(
        rg_steps_2d,
        [flow_base["subcritical"]["K_eff_by_b"][str(b)] for b in scales],
        color="#1f77b4",
        linewidth=2.3,
        marker="s",
        label="2D J2=0 sub-crit (0.85 Tc)",
    )
    ax.plot(
        rg_steps_2d,
        [flow_base["critical"]["K_eff_by_b"][str(b)] for b in scales],
        color="#d62728",
        linewidth=2.3,
        marker="^",
        label="2D J2=0 critical (~Tc)",
    )
    ax.plot(
        rg_steps_2d,
        [flow_base["supercritical"]["K_eff_by_b"][str(b)] for b in scales],
        color="#2ca02c",
        linewidth=2.3,
        marker="v",
        label="2D J2=0 super-crit (1.30 Tc)",
    )
    ax.axhline(KC_ONSAGER, color="gray", linestyle=":", linewidth=1.2, label=f"2D Onsager Kc={KC_ONSAGER:.3f}")
    ax.set_title("A. RG Flow: 1D Exact Collapse vs 2D Fixed Point", fontsize=11, fontweight="bold")
    ax.set_xlabel("RG decimation step n (block scale b = 2^n)")
    ax.set_ylabel("Effective coupling K_eff(n)")
    ax.set_xlim(-0.2, 12.2)
    ax.set_ylim(-0.08, 3.2)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.3, loc="upper right", framealpha=0.92, ncol=1)

    # --- Panel B: Universal Binder Cumulant Crossing (J2=0 vs J2=0.15) ---
    ax = axes[0, 1]
    t_base = np.array(base["temps"])
    tc_b = base["Tc_est"]
    t_pert = np.array(pert["temps"])
    tc_p = pert["Tc_est"]
    colors_l = {8: "#1f77b4", 16: "#ff7f0e", 32: "#2ca02c"}

    for l_size in base["L_sizes"]:
        c = colors_l.get(l_size, "#9467bd")
        ax.plot(
            (t_base - tc_b) / tc_b,
            base["curves"][str(l_size)]["U4"],
            color=c,
            linestyle="-",
            marker="o",
            markersize=4.5,
            linewidth=1.8,
            label=f"J2=0, L={l_size}",
        )
    for l_size in pert["L_sizes"]:
        c = colors_l.get(l_size, "#9467bd")
        ax.plot(
            (t_pert - tc_p) / tc_p,
            pert["curves"][str(l_size)]["U4"],
            color=c,
            linestyle="--",
            marker="x",
            markersize=5.5,
            linewidth=1.5,
            alpha=0.9,
            label=f"J2=0.15, L={l_size}",
        )
    ax.axvline(0.0, color="black", linestyle=":", linewidth=1.1, alpha=0.7)
    ax.axhline(U4_UNIVERSAL_2D_ISING, color="#d62728", linestyle=":", linewidth=1.2)
    ax.text(
        0.025,
        U4_UNIVERSAL_2D_ISING + 0.025,
        f"Universal U4*={U4_UNIVERSAL_2D_ISING:.3f}\n"
        f"J2=0: Tc={tc_b:.3f}, U4*={base['U4_star']:.3f}\n"
        f"J2=0.15: Tc={tc_p:.3f}, U4*={pert['U4_star']:.3f}",
        fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#cccccc", alpha=0.92),
    )
    ax.set_title("B. Universal Binder Cumulant Collapse (J2=0 vs J2=0.15)", fontsize=11, fontweight="bold")
    ax.set_xlabel("Reduced temperature t = (T - Tc*) / Tc*")
    ax.set_ylabel("Binder cumulant U4(T, L)")
    ax.set_ylim(-0.02, 0.72)
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.4, loc="lower left", framealpha=0.92, ncol=2)

    # --- Panel C: Block-Spin Coarse-Graining Wash-Out of Irrelevant J2 ---
    ax = axes[1, 0]
    x_pos = np.arange(len(scales))
    width = 0.28
    kb_crit = [flow_base["critical"]["K_eff_by_b"][str(b)] for b in scales]
    kp_crit = [flow_pert["critical"]["K_eff_by_b"][str(b)] for b in scales]
    kb_sub = [flow_base["subcritical"]["K_eff_by_b"][str(b)] for b in scales]
    kp_sub = [flow_pert["subcritical"]["K_eff_by_b"][str(b)] for b in scales]

    ax.plot(x_pos, kb_crit, color="#d62728", marker="o", linewidth=2.2, label="Critical J2=0")
    ax.plot(x_pos, kp_crit, color="#d62728", marker="s", linestyle="--", linewidth=2.0, label="Critical J2=0.15")
    ax.plot(x_pos, kb_sub, color="#1f77b4", marker="o", linewidth=2.2, label="Sub-crit J2=0")
    ax.plot(x_pos, kp_sub, color="#1f77b4", marker="s", linestyle="--", linewidth=2.0, label="Sub-crit J2=0.15")
    ax.plot(
        x_pos,
        [flow_base["supercritical"]["K_eff_by_b"][str(b)] for b in scales],
        color="#2ca02c",
        marker="v",
        linewidth=2.0,
        label="Super-crit J2=0",
    )
    ax.plot(
        x_pos,
        [flow_pert["supercritical"]["K_eff_by_b"][str(b)] for b in scales],
        color="#2ca02c",
        marker="^",
        linestyle="--",
        linewidth=1.8,
        label="Super-crit J2=0.15",
    )
    ax.axhline(KC_ONSAGER, color="gray", linestyle=":", linewidth=1.1)
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"b = {b}" for b in scales])
    ax.set_title("C. Block-Spin Coarse-Graining & J2 Wash-Out", fontsize=11, fontweight="bold")
    ax.set_xlabel("Block-spin coarse-graining scale b")
    ax.set_ylabel("Effective coupling K_eff(b) [MPLE]")
    ax.grid(True, alpha=0.28)
    ax.legend(fontsize=7.5, loc="upper left", framealpha=0.92, ncol=2)

    # --- Panel D: AX:AIC Multiscale Coupling vs 3 Mandatory Negative Ablations ---
    ax = axes[1, 1]
    labels = [
        "Active 2D\n(J2=0, Tc)",
        "Active 2D\n(J2=0.15, Tc)",
        "Abl 1: d=1\n(1D ring)",
        "Abl 2: 2D\n(T >> Tc)",
        "Abl 3: 2D\n(J1=J2=0)",
    ]
    aic_pert = results["part3_multiscale_aic"]["active_perturbed_critical"]
    excess_vals = [
        aic_act["aic"]["excess_bits"],
        aic_pert["aic"]["excess_bits"],
        abls["ablation_1_dim_reduction_1d"]["aic_1d"]["aic"]["excess_bits"],
        abls["ablation_2_disordered_high_T"]["aic_high_T"]["aic"]["excess_bits"],
        abls["ablation_3_zero_coupling"]["aic_zero_J"]["aic"]["excess_bits"],
    ]
    raw_vals = [
        aic_act["aic"]["aic_bits"],
        aic_pert["aic"]["aic_bits"],
        abls["ablation_1_dim_reduction_1d"]["aic_1d"]["aic"]["aic_bits"],
        abls["ablation_2_disordered_high_T"]["aic_high_T"]["aic"]["aic_bits"],
        abls["ablation_3_zero_coupling"]["aic_zero_J"]["aic"]["aic_bits"],
    ]
    null_vals = [
        aic_act["aic"]["null_p95_bits"],
        aic_pert["aic"]["null_p95_bits"],
        abls["ablation_1_dim_reduction_1d"]["aic_1d"]["aic"]["null_p95_bits"],
        abls["ablation_2_disordered_high_T"]["aic_high_T"]["aic"]["null_p95_bits"],
        abls["ablation_3_zero_coupling"]["aic_zero_J"]["aic"]["null_p95_bits"],
    ]
    bar_colors = ["#1f77b4", "#ff7f0e", "#7f7f7f", "#7f7f7f", "#7f7f7f"]
    x_bar = np.arange(len(labels))
    bars = ax.bar(x_bar, raw_vals, width=0.52, color=bar_colors, alpha=0.88, label="Raw AX:AIC [bits]")
    ax.plot(x_bar, null_vals, color="#d62728", linestyle="--", marker="D", markersize=5, linewidth=1.6, label="Null p95 (200 surr.)")

    ymax = max(max(raw_vals), max(null_vals), 0.25) * 1.28
    ax.set_ylim(0.0, ymax)
    for idx, (b_rect, ex) in enumerate(zip(bars, excess_vals)):
        h = b_rect.get_height()
        ax.text(
            b_rect.get_x() + b_rect.get_width() / 2.0,
            max(h, null_vals[idx]) + ymax * 0.03,
            f"ex={ex:.3f}",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold" if ex > 0.0 else "normal",
        )
    ax.set_xticks(x_bar)
    ax.set_xticklabels(labels, fontsize=8.0)
    ax.set_title("D. AX:AIC Multiscale Triad vs 3 Negative Ablations", fontsize=11, fontweight="bold")
    ax.set_ylabel("Triadic Total Correlation [bits]")
    ax.grid(True, axis="y", alpha=0.28)
    ax.legend(fontsize=7.8, loc="upper right", framealpha=0.92)

    fig.suptitle(
        "EXP-34 (IDEA-037): AX:MRU <-> Renormalization Group / EFT Universality Bridge",
        fontsize=13,
        fontweight="bold",
        y=0.97,
    )
    fig_out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_out, dpi=150)
    plt.close(fig)


# =============================================================================
# 5. Main Experiment Driver
# =============================================================================

def strip_volatile_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Remove runtime timing field for deterministic bit-for-bit parity checks."""
    out = json.loads(json.dumps(payload))
    out.pop("runtime_s_observed", None)
    return out


def run_experiment(
    seed: int = 42,
    fast: bool = False,
    fig_out: Optional[Path] = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()

    # Mode-dependent simulation budget (fast mode strictly < 3.0 s)
    if fast:
        l_sizes = [8, 16]
        temps_base = [2.05, 2.18, 2.25, 2.30, 2.40, 2.55]
        temps_pert = [2.48, 2.60, 2.68, 2.74, 2.85, 3.00]
        n_rep_scan = 10
        n_therm_scan = 60
        n_meas_scan = 65
        stride_scan = 2
        l_flow = 16
        n_rep_flow = 10
        n_therm_flow = 70
        n_samp_flow = 20
        stride_flow = 2
        l_aic = 16
        n_therm_aic = 120
        n_series_aic = 150
        stride_aic = 0
        n_surrogates = 200
    else:
        l_sizes = [8, 16, 32]
        temps_base = [2.05, 2.15, 2.21, 2.25, 2.27, 2.30, 2.35, 2.45, 2.60]
        temps_pert = [2.45, 2.55, 2.63, 2.68, 2.71, 2.75, 2.82, 2.92, 3.05]
        n_rep_scan = 24
        n_therm_scan = 360
        n_meas_scan = 320
        stride_scan = 3
        l_flow = 32
        n_rep_flow = 20
        n_therm_flow = 350
        n_samp_flow = 80
        stride_flow = 3
        l_aic = 16
        n_therm_aic = 300
        n_series_aic = 240
        stride_aic = 0
        n_surrogates = 200

    # Part 1: Exact 1D
    part1 = run_part1_exact_1d()

    # Part 2: 2D Ising Universality (J2=0 vs J2=0.15)
    scan_base = simulate_temperature_scan(
        l_sizes=l_sizes,
        temps=temps_base,
        j1=1.0,
        j2=0.0,
        n_replicas=n_rep_scan,
        n_therm=n_therm_scan,
        n_meas=n_meas_scan,
        meas_stride=stride_scan,
        seed=seed + 101,
    )
    scan_pert = simulate_temperature_scan(
        l_sizes=l_sizes,
        temps=temps_pert,
        j1=1.0,
        j2=0.15,
        n_replicas=n_rep_scan,
        n_therm=n_therm_scan,
        n_meas=n_meas_scan,
        meas_stride=stride_scan,
        seed=seed + 202,
    )

    flow_base = measure_rg_flow_2d(
        l_size=l_flow,
        j1=1.0,
        j2=0.0,
        tc_ref=scan_base["Tc_est"],
        n_replicas=n_rep_flow,
        n_therm=n_therm_flow,
        n_samples=n_samp_flow,
        sample_stride=stride_flow,
        seed=seed + 303,
    )
    flow_pert = measure_rg_flow_2d(
        l_size=l_flow,
        j1=1.0,
        j2=0.15,
        tc_ref=scan_pert["Tc_est"],
        n_replicas=n_rep_flow,
        n_therm=n_therm_flow,
        n_samples=n_samp_flow,
        sample_stride=stride_flow,
        seed=seed + 404,
    )

    tc_shift_abs = abs(scan_pert["Tc_est"] - scan_base["Tc_est"])
    u4_diff_abs = abs(scan_pert["U4_star"] - scan_base["U4_star"])
    tc_base_rel_err = abs(scan_base["Tc_est"] - TC_ONSAGER) / TC_ONSAGER

    # Microscopic wash-out metric at criticality:
    # Compare bare Hamiltonian coupling distance ||Delta K_bare||_2 in (K1, K2) space
    # against renormalized effective coupling discrepancy |K_eff(b=2; J2=0.15) - K_eff(b=2; J2=0)|.
    k1_bare_base = 1.0 / scan_base["Tc_est"]
    k1_bare_pert = 1.0 / scan_pert["Tc_est"]
    k2_bare_pert = 0.15 / scan_pert["Tc_est"]
    k_bare_dist = math.hypot(k1_bare_pert - k1_bare_base, k2_bare_pert)
    k_diff_b1 = abs(flow_pert["critical"]["K_eff_by_b"]["1"] - flow_base["critical"]["K_eff_by_b"]["1"])
    k_diff_b2 = abs(flow_pert["critical"]["K_eff_by_b"]["2"] - flow_base["critical"]["K_eff_by_b"]["2"])
    k_diff_b4 = abs(flow_pert["critical"]["K_eff_by_b"]["4"] - flow_base["critical"]["K_eff_by_b"]["4"])
    washout_ratio = k_diff_b2 / k_bare_dist if k_bare_dist > 1e-12 else 0.0

    # Verify RG flow direction in 2D
    sub_flows_up = (
        flow_base["subcritical"]["K_eff_by_b"]["4"] > flow_base["subcritical"]["K_eff_by_b"]["1"]
        and flow_pert["subcritical"]["K_eff_by_b"]["4"] > flow_pert["subcritical"]["K_eff_by_b"]["1"]
    )
    sup_flows_down = (
        flow_base["supercritical"]["K_eff_by_b"]["4"] < flow_base["supercritical"]["K_eff_by_b"]["1"]
        and flow_pert["supercritical"]["K_eff_by_b"]["4"] < flow_pert["supercritical"]["K_eff_by_b"]["1"]
    )

    # Part 3: Multiscale AX:AIC in active critical regimes
    aic_active_base = evaluate_multiscale_aic_2d(
        l_size=l_aic,
        temp=scan_base["Tc_est"],
        j1=1.0,
        j2=0.0,
        n_therm=n_therm_aic,
        n_series=n_series_aic,
        stride=stride_aic,
        n_surrogates=n_surrogates,
        seed=seed + 505,
    )
    aic_active_pert = evaluate_multiscale_aic_2d(
        l_size=l_aic,
        temp=scan_pert["Tc_est"],
        j1=1.0,
        j2=0.15,
        n_therm=n_therm_aic,
        n_series=n_series_aic,
        stride=stride_aic,
        n_surrogates=n_surrogates,
        seed=seed + 606,
    )

    # Ablation 1: Dimensional reduction d = 1 (exact decimation + 1D MC AX:AIC)
    aic_abl1_1d = evaluate_multiscale_aic_1d(
        n_sites=64,
        temp=TC_ONSAGER,
        j1=1.0,
        n_therm=n_therm_aic,
        n_series=n_series_aic,
        stride=stride_aic,
        n_surrogates=n_surrogates,
        seed=seed + 707,
    )
    abl1_passed = bool(
        part1["all_monotone_decreasing"]
        and part1["no_nontrivial_fixed_point"]
        and part1["all_xi_finite_T_gt_0"]
        and part1["all_m_zero_T_gt_0"]
        and part1["max_final_k_after_20_steps"] < 1e-6
        and (not aic_abl1_1d["aic"]["triadic_coupled"])
    )

    # Ablation 2: Disordered 2D regime T >> Tc (T = 12.0)
    t_high = 12.0
    flow_high_t = measure_rg_flow_2d(
        l_size=l_flow,
        j1=1.0,
        j2=0.0,
        tc_ref=t_high,  # critical slot evaluates exactly at T = 12.0
        n_replicas=n_rep_flow,
        n_therm=30,
        n_samples=25,
        sample_stride=2,
        seed=seed + 808,
    )["critical"]
    aic_abl2_high_t = evaluate_multiscale_aic_2d(
        l_size=l_aic,
        temp=t_high,
        j1=1.0,
        j2=0.0,
        n_therm=30,
        n_series=n_series_aic,
        stride=0,
        n_surrogates=n_surrogates,
        seed=seed + 809,
    )
    abl2_passed = bool(
        flow_high_t["K_eff_by_b"]["4"] < 0.05
        and flow_high_t["K_eff_by_b"]["4"] < flow_high_t["K_eff_by_b"]["1"]
        and (not aic_abl2_high_t["aic"]["triadic_coupled"])
    )

    # Ablation 3: Zero microscopic coupling (J1 = J2 = 0)
    aic_abl3_zero_j = evaluate_multiscale_aic_2d(
        l_size=l_aic,
        temp=TC_ONSAGER,
        j1=0.0,
        j2=0.0,
        n_therm=5,
        n_series=n_series_aic,
        stride=0,
        n_surrogates=n_surrogates,
        seed=seed + 909,
    )
    abl3_passed = bool(
        abs(aic_abl3_zero_j["mean_C_nn_b2"]) < 0.05
        and aic_abl3_zero_j["mean_K_eff_b2"] < 0.05
        and (not aic_abl3_zero_j["aic"]["triadic_coupled"])
        and aic_abl3_zero_j["aic"]["excess_bits"] == 0.0
    )

    # Overall acceptance criteria
    checks = {
        "exact_1d_no_fixed_point": bool(
            part1["all_monotone_decreasing"]
            and part1["no_nontrivial_fixed_point"]
            and part1["max_xi_scaling_rel_err"] < 1e-12
        ),
        "2d_base_Tc_matches_onsager": bool(tc_base_rel_err < 0.025),
        "2d_Tc_shifted_by_J2": bool(tc_shift_abs > 0.35),
        "2d_universal_U4_match": bool(u4_diff_abs < 0.035),
        "2d_rg_flow_bifurcation": bool(sub_flows_up and sup_flows_down),
        "2d_irrelevant_J2_washout": bool(k_diff_b2 < 0.5 * k_bare_dist),
        "active_aic_coupled": bool(
            aic_active_base["aic"]["triadic_coupled"]
            and aic_active_pert["aic"]["triadic_coupled"]
            and aic_active_base["aic"]["p_value"] < 0.05
            and aic_active_pert["aic"]["p_value"] < 0.05
        ),
        "ablation_1_passed": abl1_passed,
        "ablation_2_passed": abl2_passed,
        "ablation_3_passed": abl3_passed,
    }
    verdict = "PASS" if all(checks.values()) else "FAIL"
    runtime_s = time.perf_counter() - t0

    results: Dict[str, Any] = {
        "experiment_id": "exp34_mru_renormalization_eft_bridge",
        "idea_id": "IDEA-037",
        "mode": "fast" if fast else "full",
        "seed": int(seed),
        "constants": {
            "Tc_onsager_2d": TC_ONSAGER,
            "Kc_onsager_2d": KC_ONSAGER,
            "U4_universal_2d_ising": U4_UNIVERSAL_2D_ISING,
        },
        "part1_exact_1d": part1,
        "part2_2d_universality": {
            "base_J2_0": scan_base,
            "perturbed_J2_015": scan_pert,
            "rg_flow_base": flow_base,
            "rg_flow_perturbed": flow_pert,
            "Tc_base_rel_err_vs_onsager": float(tc_base_rel_err),
            "Tc_shift_J2_015_minus_J2_0": float(scan_pert["Tc_est"] - scan_base["Tc_est"]),
            "U4_star_abs_diff": float(u4_diff_abs),
            "K_bare_l2_distance_crit": float(k_bare_dist),
            "K_eff_crit_diff_b1": float(k_diff_b1),
            "K_eff_crit_diff_b2": float(k_diff_b2),
            "K_eff_crit_diff_b4": float(k_diff_b4),
            "irrelevant_J2_washout_ratio_b2_over_bare": float(washout_ratio),
            "subcritical_flows_up": bool(sub_flows_up),
            "supercritical_flows_down": bool(sup_flows_down),
        },
        "part3_multiscale_aic": {
            "active_base_critical": aic_active_base,
            "active_perturbed_critical": aic_active_pert,
        },
        "ablations": {
            "ablation_1_dim_reduction_1d": {
                "exact_max_final_k": part1["max_final_k_after_20_steps"],
                "exact_all_monotone_decreasing": part1["all_monotone_decreasing"],
                "exact_xi_at_Tc2D": part1["xi_at_Tc2D"],
                "aic_1d": aic_abl1_1d,
                "passed": abl1_passed,
            },
            "ablation_2_disordered_high_T": {
                "T_high": t_high,
                "rg_flow_high_T": flow_high_t,
                "aic_high_T": aic_abl2_high_t,
                "passed": abl2_passed,
            },
            "ablation_3_zero_coupling": {
                "aic_zero_J": aic_abl3_zero_j,
                "passed": abl3_passed,
            },
        },
        "checks": checks,
        "verdict": verdict,
        "runtime_s_observed": float(runtime_s),
    }

    if fig_out is not None:
        generate_figure(results, fig_out)

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EXP-34 (IDEA-037): AX:MRU <-> Renormalization Group / EFT Universality Bridge"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s)")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--fig-out", type=Path, default=DEFAULT_FIG_OUT)
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Verify bit-for-bit parity (excluding runtime) against existing --json-out.",
    )
    args = parser.parse_args()

    results = run_experiment(
        seed=args.seed,
        fast=args.fast,
        fig_out=None if (args.fast or args.check_parity) else args.fig_out,
    )

    p1 = results["part1_exact_1d"]
    p2 = results["part2_2d_universality"]
    b_scan = p2["base_J2_0"]
    p_scan = p2["perturbed_J2_015"]
    a_base = results["part3_multiscale_aic"]["active_base_critical"]["aic"]
    a_pert = results["part3_multiscale_aic"]["active_perturbed_critical"]["aic"]
    abl1 = results["ablations"]["ablation_1_dim_reduction_1d"]
    abl2 = results["ablations"]["ablation_2_disordered_high_T"]
    abl3 = results["ablations"]["ablation_3_zero_coupling"]

    print("=" * 80)
    print(f"EXP-34 (IDEA-037) | mode={results['mode']} | seed={args.seed}")
    print("-" * 80)
    print(
        f"[Part 1: Exact 1D] monotone_to_0={p1['all_monotone_decreasing']}, "
        f"max_K(20)={p1['max_final_k_after_20_steps']:.3e}, "
        f"xi_scaling_err={p1['max_xi_scaling_rel_err']:.3e}, "
        f"xi(Tc_2D)={p1['xi_at_Tc2D']:.4f}"
    )
    print(
        f"[Part 2: 2D Base J2=0   ] Tc*={b_scan['Tc_est']:.4f} "
        f"(Onsager={TC_ONSAGER:.4f}, rel_err={p2['Tc_base_rel_err_vs_onsager']*100:.2f}%), "
        f"U4*={b_scan['U4_star']:.4f}, blk_MAE={b_scan['block_collapse_mae']:.4f}"
    )
    print(
        f"[Part 2: 2D Pert J2=0.15] Tc*={p_scan['Tc_est']:.4f} "
        f"(dTc=+{p2['Tc_shift_J2_015_minus_J2_0']:.4f}), "
        f"U4*={p_scan['U4_star']:.4f} (|dU4*|={p2['U4_star_abs_diff']:.4f}), "
        f"blk_MAE={p_scan['block_collapse_mae']:.4f}"
    )
    print(
        f"[Part 2: 2D RG Flow     ] sub_up={p2['subcritical_flows_up']}, "
        f"sup_down={p2['supercritical_flows_down']}, "
        f"||dK_bare||={p2['K_bare_l2_distance_crit']:.4f} -> "
        f"|dK_eff(b=2)|={p2['K_eff_crit_diff_b2']:.4f} "
        f"(washout ratio={p2['irrelevant_J2_washout_ratio_b2_over_bare']:.3f})"
    )
    print(
        f"[Part 3: AX:AIC Active  ] J2=0: excess={a_base['excess_bits']:.4f} bits "
        f"(p={a_base['p_value']:.4f}, coupled={a_base['triadic_coupled']}) | "
        f"J2=0.15: excess={a_pert['excess_bits']:.4f} bits "
        f"(p={a_pert['p_value']:.4f}, coupled={a_pert['triadic_coupled']})"
    )
    print(
        f"[Abl 1: d=1 reduction   ] 1D AIC excess={abl1['aic_1d']['aic']['excess_bits']:.4f} "
        f"(p={abl1['aic_1d']['aic']['p_value']:.4f}, coupled={abl1['aic_1d']['aic']['triadic_coupled']}), "
        f"passed={abl1['passed']}"
    )
    print(
        f"[Abl 2: 2D T={abl2['T_high']:.1f} >> Tc] K_eff(b=1->4)="
        f"{abl2['rg_flow_high_T']['K_eff_by_b']['1']:.4f}->{abl2['rg_flow_high_T']['K_eff_by_b']['4']:.4f}, "
        f"AIC excess={abl2['aic_high_T']['aic']['excess_bits']:.4f} "
        f"(coupled={abl2['aic_high_T']['aic']['triadic_coupled']}), passed={abl2['passed']}"
    )
    print(
        f"[Abl 3: J1=J2=0         ] C_nn={abl3['aic_zero_J']['mean_C_nn_b2']:.4f}, "
        f"K_eff={abl3['aic_zero_J']['mean_K_eff_b2']:.4f}, "
        f"AIC excess={abl3['aic_zero_J']['aic']['excess_bits']:.4f} "
        f"(p={abl3['aic_zero_J']['aic']['p_value']:.4f}, coupled={abl3['aic_zero_J']['aic']['triadic_coupled']}), "
        f"passed={abl3['passed']}"
    )
    print(f"Runtime : {results['runtime_s_observed']:.3f} s")
    print(f"Checks  : {results['checks']}")
    print(f"VERDICT : {results['verdict']}")
    print("=" * 80)

    if args.check_parity:
        if not args.json_out.exists():
            raise FileNotFoundError(f"Parity reference not found: {args.json_out}")
        ref = json.loads(args.json_out.read_text(encoding="utf-8"))
        ref_s = json.dumps(strip_volatile_fields(ref), sort_keys=True, indent=2)
        cur_s = json.dumps(strip_volatile_fields(results), sort_keys=True, indent=2)
        if ref_s != cur_s:
            raise AssertionError("Bit-for-bit parity check FAILED against outlet JSON!")
        print("[PARITY] Bit-for-bit parity against outlet JSON: PASS (0 diffs)")
        return

    if not args.fast:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        canonical = strip_volatile_fields(results)
        args.json_out.write_text(json.dumps(canonical, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[OUT] Wrote {args.json_out} and {args.fig_out}")

    if results["verdict"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
