#!/usr/bin/env python3
"""
Experimento 05 (Antigravity Sweep 01): Escalamiento de Tamaño Finito (FSS) en Ising 2D
Extensión de IDEA-005 (`experiments/ising_pcp/ising_pcp.py`).

Evalúa si los estimadores ECIT de transición de fase:
  - T̂_c(PCP) = argmin_T [-(dℛ/dT)²] = argmin_T [dτ/dT]
  - T̂_c(Fisher) = argmax_T sqrt(det g_ab)
convergen hacia la temperatura crítica exacta de Onsager T_c = 2/ln(1+√2) ≈ 2.2691853
al escalar el tamaño de red L ∈ {32, 64, 128} (y L=256 opcional) con ≥5 semillas independientes,
mediante dinámica exacta de clústeres Swendsen-Wang (sin critical slowing down) combinada con
medición de retención contextual de 1 paso Metropolis.

Contrasta el ajuste de ley de potencias |T̂_c(L) - T_c^Onsager| ∝ L^{-1/ν} contra ν = 1 exacto
y contra el estimador físico estándar de susceptibilidad χ.
"""

from __future__ import annotations

import argparse
import math
import platform
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from runner_base import run_standardized_experiment

ONSAGER_TC: float = 2.0 / math.log(1.0 + math.sqrt(2.0))
ONSAGER_NU: float = 1.0

# ---------------------------------------------------------------------------
# Umbrales pre-registrados (anti-sesgo: fijados e impresos ANTES del barrido)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "max_abs_err_pcp_Lmax": 0.06,          # |T̂_c(PCP, L_max) - T_c^Onsager| <= 0.06
    "max_gap_pcp_vs_chi_Lmax": 0.05,       # |T̂_c(PCP, L_max) - T̂_c(χ, L_max)| <= 0.05
    "sign_tolerance": 0.03,                # si ambos errores <= 0.03, signo indiferente por resolución de grilla
    "require_error_shrink": True,          # err_pcp(L_max) < err_pcp(L_min)
    "require_time_rate_deepening": True,   # min(dτ/dT)(L_max) < min(dτ/dT)(L_min)
}


def compute_relational_time_rate(grad_r: np.ndarray) -> np.ndarray:
    """T1–T2 / T23: dτ/dT = 1 / sqrt(1 + (ℛ')²) ∈ (0, 1]."""
    return 1.0 / np.sqrt(1.0 + np.square(grad_r))


def compute_pcp_dissipation(grad_r: np.ndarray) -> np.ndarray:
    """T12: tasa de disipación PCP -(ℛ')² ≤ 0."""
    return -np.square(grad_r)


def _lattice_energy(spins: np.ndarray) -> float:
    right = np.roll(spins, -1, axis=1)
    down = np.roll(spins, -1, axis=0)
    return float(-np.sum(spins * (right + down)))


def _one_metropolis_checkerboard_overlap(
    spins: np.ndarray,
    beta: float,
    even_mask: np.ndarray,
    odd_mask: np.ndarray,
    rng: np.random.Generator,
) -> float:
    """Aplica 1 barrido Metropolis checkerboard sobre una copia y retorna ⟨s(t) s(t+1)⟩."""
    s = spins.copy()
    p4 = math.exp(-4.0 * beta)
    p8 = math.exp(-8.0 * beta)
    for mask in (even_mask, odd_mask):
        nb = (
            np.roll(s, 1, axis=0)
            + np.roll(s, -1, axis=0)
            + np.roll(s, 1, axis=1)
            + np.roll(s, -1, axis=1)
        )
        dE = 2 * s * nb
        u = rng.random(s.shape)
        accept = (dE <= 0) | ((dE == 4) & (u < p4)) | ((dE == 8) & (u < p8))
        flip = mask & accept
        s[flip] = -s[flip]
    return float(np.mean(spins * s))


def _swendsen_wang_step(
    spins: np.ndarray,
    p_bond: float,
    src_h: np.ndarray,
    dst_h: np.ndarray,
    src_v: np.ndarray,
    dst_v: np.ndarray,
    rng: np.random.Generator,
) -> np.ndarray:
    """Un paso exacto de clústeres Swendsen-Wang usando csgraph.connected_components en C."""
    L = spins.shape[0]
    N = L * L
    same_h = (spins == np.roll(spins, -1, axis=1)).ravel()
    same_v = (spins == np.roll(spins, -1, axis=0)).ravel()

    act_h = same_h & (rng.random(N) < p_bond)
    act_v = same_v & (rng.random(N) < p_bond)

    rows = np.concatenate((src_h[act_h], src_v[act_v]))
    cols = np.concatenate((dst_h[act_h], dst_v[act_v]))
    data = np.ones(rows.size, dtype=np.int8)
    adj = coo_matrix((data, (rows, cols)), shape=(N, N))
    n_comp, labels = connected_components(adj, directed=False)
    cluster_spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=n_comp)
    return cluster_spins[labels].reshape(L, L)


def _build_edge_indices(L: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    grid = np.arange(L * L, dtype=np.int32).reshape(L, L)
    src_h = grid.ravel()
    dst_h = np.roll(grid, -1, axis=1).ravel()
    src_v = grid.ravel()
    dst_v = np.roll(grid, -1, axis=0).ravel()
    return src_h, dst_h, src_v, dst_v


def temperature_grid(fast: bool = False) -> np.ndarray:
    """Grilla densa alrededor de T_c^Onsager ≈ 2.2692."""
    if fast:
        low = np.linspace(2.05, 2.20, 4, endpoint=False)
        mid = np.linspace(2.20, 2.42, 10, endpoint=False)
        high = np.linspace(2.42, 2.60, 4)
    else:
        low = np.linspace(2.05, 2.20, 4, endpoint=False)
        mid = np.linspace(2.20, 2.42, 16, endpoint=False)
        high = np.linspace(2.42, 2.60, 5)
    return np.round(np.concatenate([low, mid, high]), 5)


def simulate_single_seed(
    L: int,
    temps: np.ndarray,
    n_therm: int,
    n_meas: int,
    seed: int,
) -> Dict[str, np.ndarray]:
    """Ejecuta un barrido en temperatura para una red L×L y una semilla dada."""
    rng = np.random.default_rng(seed)
    N = L * L
    idx = np.indices((L, L))
    even_mask = ((idx[0] + idx[1]) % 2) == 0
    odd_mask = ~even_mask
    src_h, dst_h, src_v, dst_v = _build_edge_indices(L)

    spins = np.ones((L, L), dtype=np.int8)
    nT = len(temps)
    abs_mag = np.empty(nT, dtype=np.float64)
    pc_overlap = np.empty(nT, dtype=np.float64)
    pc_inv = np.empty(nT, dtype=np.float64)
    r_pot = np.empty(nT, dtype=np.float64)
    chi = np.empty(nT, dtype=np.float64)
    c_v = np.empty(nT, dtype=np.float64)
    fisher_vol = np.empty(nT, dtype=np.float64)

    for i, T in enumerate(temps):
        beta = 1.0 / float(T)
        p_bond = 1.0 - math.exp(-2.0 * beta)

        for _ in range(n_therm):
            spins = _swendsen_wang_step(spins, p_bond, src_h, dst_h, src_v, dst_v, rng)

        energies = np.empty(n_meas, dtype=np.float64)
        mags = np.empty(n_meas, dtype=np.float64)
        ovls = np.empty(n_meas, dtype=np.float64)

        for k in range(n_meas):
            spins = _swendsen_wang_step(spins, p_bond, src_h, dst_h, src_v, dst_v, rng)
            ovls[k] = _one_metropolis_checkerboard_overlap(spins, beta, even_mask, odd_mask, rng)
            energies[k] = _lattice_energy(spins)
            mags[k] = abs(float(np.sum(spins)))

        m_mean = float(np.mean(mags)) / N
        var_E = float(np.var(energies, ddof=1)) / N
        var_M = float(np.var(mags, ddof=1)) / N
        cov_EM = float(np.cov(energies, mags, ddof=1)[0, 1]) / N

        c_v[i] = (beta ** 2) * var_E
        chi[i] = beta * var_M
        fisher_det = max(0.0, var_E * var_M - cov_EM ** 2)
        fisher_vol[i] = math.sqrt(fisher_det)

        ov_mean = float(np.clip(np.mean(ovls), 0.0, 1.0))
        pc_overlap[i] = ov_mean
        abs_mag[i] = m_mean
        pc_inv[i] = float(np.clip(m_mean * ov_mean, 0.0, 1.0))
        r_pot[i] = 1.0 - pc_inv[i]

    return {
        "abs_mag": abs_mag,
        "pc_overlap": pc_overlap,
        "pc_invariant": pc_inv,
        "r_potential": r_pot,
        "chi": chi,
        "c_v": c_v,
        "fisher_volume": fisher_vol,
    }


def _refined_peak_T(temps: np.ndarray, y: np.ndarray, find_min: bool = False) -> Tuple[float, float]:
    """Localiza el extremo discreto y un refinamiento parabólico de 3 puntos si no está en el borde."""
    idx = int(np.argmin(y) if find_min else np.argmax(y))
    t_disc = float(temps[idx])
    if 0 < idx < len(temps) - 1:
        x0, x1, x2 = float(temps[idx - 1]), float(temps[idx]), float(temps[idx + 1])
        y0, y1, y2 = float(y[idx - 1]), float(y[idx]), float(y[idx + 1])
        # Ajuste cuadrático exacto en 3 puntos (posiblemente no equiespaciados)
        denom = (x0 - x1) * (x0 - x2) * (x1 - x2)
        if abs(denom) > 1e-15:
            a = (x2 * (y1 - y0) + x1 * (y0 - y2) + x0 * (y2 - y1)) / denom
            b = (x2 * x2 * (y0 - y1) + x1 * x1 * (y2 - y0) + x0 * x0 * (y1 - y2)) / denom
            if (find_min and a > 1e-12) or ((not find_min) and a < -1e-12):
                t_vert = -b / (2.0 * a)
                if x0 <= t_vert <= x2:
                    return t_disc, float(t_vert)
    return t_disc, t_disc


def _fit_fss_power_law(sizes: Sequence[int], tc_estimates: Sequence[float]) -> Dict[str, Any]:
    """Ajuste log-log |T̂_c(L) - T_c^Onsager| = A * L^{-1/ν}."""
    L_arr = np.array(sizes, dtype=np.float64)
    diffs = np.abs(np.array(tc_estimates, dtype=np.float64) - ONSAGER_TC)
    # Evitar log(0) si coincide exactamente
    diffs_safe = np.maximum(diffs, 1e-6)
    log_L = np.log(L_arr)
    log_d = np.log(diffs_safe)
    slope, intercept = np.polyfit(log_L, log_d, 1)
    # slope = -1/nu => nu = -1/slope
    inv_nu = float(-slope)
    nu_hat = float(1.0 / inv_nu) if inv_nu > 1e-6 else float("nan")
    pred = slope * log_L + intercept
    ss_res = float(np.sum((log_d - pred) ** 2))
    ss_tot = float(np.sum((log_d - np.mean(log_d)) ** 2)) + 1e-15
    r2 = float(1.0 - ss_res / ss_tot)
    return {
        "inv_nu_hat": round(inv_nu, 4),
        "nu_hat": round(nu_hat, 4) if math.isfinite(nu_hat) else None,
        "amplitude_A": round(float(math.exp(intercept)), 4),
        "r2_loglog": round(r2, 4),
        "abs_errors": [round(float(d), 5) for d in diffs],
    }


def plot_fss_results(
    temps: np.ndarray,
    curves_by_L: Dict[int, Dict[str, np.ndarray]],
    summaries_by_L: Dict[int, Dict[str, Any]],
    out_png: Path,
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "figure.facecolor": "white",
        "axes.facecolor": "#fafafa",
        "axes.grid": True,
        "grid.alpha": 0.35,
    })

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.8), dpi=150)
    colors = ["#2563eb", "#059669", "#dc2626", "#7c3aed"]
    sizes = sorted(curves_by_L.keys())

    # Panel A: dτ/dT vs T por tamaño L
    ax = axes[0, 0]
    for ci, L in enumerate(sizes):
        c = curves_by_L[L]
        ax.plot(temps, c["time_rate"], "-o", ms=3.2, lw=1.8, color=colors[ci % len(colors)], label=f"L={L}")
    ax.axvline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"T_c Onsager={ONSAGER_TC:.4f}")
    ax.set_title("A. Tasa de Tiempo Relacional dτ/dT vs. T")
    ax.set_xlabel("Temperatura T")
    ax.set_ylabel("dτ/dT ∈ (0, 1]")
    ax.set_ylim(0.0, 1.05)
    ax.legend(loc="lower left")

    # Panel B: Susceptibilidad χ y Volumen Fisher √det(g_ab) normalizados
    ax = axes[0, 1]
    for ci, L in enumerate(sizes):
        c = curves_by_L[L]
        ax.plot(temps, c["chi"] / np.max(c["chi"]), "-", lw=1.8, color=colors[ci % len(colors)], label=f"χ/χ_max (L={L})")
        ax.plot(temps, c["fisher_volume"] / np.max(c["fisher_volume"]), "--", lw=1.2, alpha=0.75, color=colors[ci % len(colors)], label=f"√det g (L={L})")
    ax.axvline(ONSAGER_TC, color="#111827", ls=":", lw=1.6)
    ax.set_title("B. Picos Normalizados: Susceptibilidad χ vs. Fisher √det(g)")
    ax.set_xlabel("Temperatura T")
    ax.set_ylabel("Amplitud normalizada")
    ax.legend(ncol=2, loc="upper right")

    # Panel C: Convergencia T̂_c(L) vs 1/L
    ax = axes[1, 0]
    inv_L = [1.0 / L for L in sizes]
    ax.errorbar(
        inv_L,
        [summaries_by_L[L]["Tc_hat_pcp_interp"] for L in sizes],
        yerr=[summaries_by_L[L]["Tc_hat_pcp_seed_std"] for L in sizes],
        fmt="-s", ms=6, lw=2.0, capsize=3, color="#dc2626", label=r"$\hat{T}_c$ (PCP / $d\tau/dT$)",
    )
    ax.errorbar(
        inv_L,
        [summaries_by_L[L]["Tc_hat_fisher_interp"] for L in sizes],
        yerr=[summaries_by_L[L]["Tc_hat_fisher_seed_std"] for L in sizes],
        fmt="-o", ms=6, lw=1.8, capsize=3, color="#059669", label=r"$\hat{T}_c$ (Fisher $\sqrt{\det g}$)",
    )
    ax.errorbar(
        inv_L,
        [summaries_by_L[L]["Tc_hat_chi_interp"] for L in sizes],
        yerr=[summaries_by_L[L]["Tc_hat_chi_seed_std"] for L in sizes],
        fmt="--^", ms=6, lw=1.8, capsize=3, color="#2563eb", label=r"$\hat{T}_c$ ($\chi$)",
    )
    ax.axhline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"Onsager {ONSAGER_TC:.4f}")
    ax.set_title("C. Finite-Size Scaling: T̂_c(L) vs. 1/L")
    ax.set_xlabel("1 / L")
    ax.set_ylabel(r"$\hat{T}_c(L)$")
    ax.set_xlim(0.0, max(inv_L) * 1.15)
    ax.legend(loc="best")

    # Panel D: Log-log |T̂_c(L) - T_c| vs L y min(dτ/dT) vs L
    ax = axes[1, 1]
    err_pcp = [max(1e-5, abs(summaries_by_L[L]["Tc_hat_pcp_interp"] - ONSAGER_TC)) for L in sizes]
    err_chi = [max(1e-5, abs(summaries_by_L[L]["Tc_hat_chi_interp"] - ONSAGER_TC)) for L in sizes]
    ax.loglog(sizes, err_pcp, "-s", ms=6, lw=2.0, color="#dc2626", label=r"$|\hat{T}_c(\mathrm{PCP}) - T_c|$")
    ax.loglog(sizes, err_chi, "--^", ms=6, lw=1.8, color="#2563eb", label=r"$|\hat{T}_c(\chi) - T_c|$")
    # Línea de referencia pendiente -1 (ν = 1 Onsager)
    ref_x = np.array(sizes, dtype=np.float64)
    ref_y = err_chi[0] * (ref_x / ref_x[0]) ** (-1.0)
    ax.loglog(ref_x, ref_y, ":", lw=1.6, color="#111827", label=r"Referencia $L^{-1/\nu}$ ($\nu=1$)")
    ax.set_title("D. Ley de Potencias FSS vs. ν = 1 de Onsager")
    ax.set_xlabel("Tamaño de red L")
    ax.set_ylabel(r"$|\hat{T}_c(L) - T_c^{\mathrm{Onsager}}|$")
    ax.legend(loc="best")

    fig.suptitle(
        f"ECIT Exp 05 — Ising 2D Finite-Size Scaling (L={sizes}, Swendsen-Wang + PCP)",
        fontsize=12, fontweight="bold", y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def run_experiment(
    fast: bool = False,
    seed: int = 42,
    include_256: bool = False,
    out_dir: Path = Path("outlet/physics_batch"),
) -> Dict[str, Any]:
    print("=== [exp05_ising_fss] UMBRALES PRE-REGISTRADOS (ANTES DE EJECUTAR) ===")
    for k, v in THRESHOLDS.items():
        print(f"  {k}: {v}")
    print(f"  Onsager T_c = {ONSAGER_TC:.7f}, exact nu = {ONSAGER_NU}")

    sizes = [16, 24, 32] if fast else ([32, 64, 128, 256] if include_256 else [32, 64, 128])
    n_seeds = 3 if fast else 5
    n_therm = 25 if fast else 80
    n_meas = 40 if fast else 160
    temps = temperature_grid(fast=fast)

    curves_by_L: Dict[int, Dict[str, np.ndarray]] = {}
    summaries_by_L: Dict[int, Dict[str, Any]] = {}
    timing_by_L: Dict[str, float] = {}

    for idx_L, L in enumerate(sizes):
        tL0 = time.perf_counter()
        seed_runs: List[Dict[str, np.ndarray]] = []
        tc_pcp_seeds: List[float] = []
        tc_fisher_seeds: List[float] = []
        tc_chi_seeds: List[float] = []

        for s in range(n_seeds):
            run_seed = seed + idx_L * 1000 + s * 37
            res = simulate_single_seed(L=L, temps=temps, n_therm=n_therm, n_meas=n_meas, seed=run_seed)
            seed_runs.append(res)

            dR_s = np.gradient(res["r_potential"], temps)
            diss_s = compute_pcp_dissipation(dR_s)
            _, tp = _refined_peak_T(temps, diss_s, find_min=True)
            _, tf = _refined_peak_T(temps, res["fisher_volume"], find_min=False)
            _, tc = _refined_peak_T(temps, res["chi"], find_min=False)
            tc_pcp_seeds.append(tp)
            tc_fisher_seeds.append(tf)
            tc_chi_seeds.append(tc)

        # Curvas promediadas sobre las semillas independientes
        mean_R = np.mean([r["r_potential"] for r in seed_runs], axis=0)
        mean_pc = np.mean([r["pc_invariant"] for r in seed_runs], axis=0)
        mean_mag = np.mean([r["abs_mag"] for r in seed_runs], axis=0)
        mean_chi = np.mean([r["chi"] for r in seed_runs], axis=0)
        mean_fisher = np.mean([r["fisher_volume"] for r in seed_runs], axis=0)

        dR_dT = np.gradient(mean_R, temps)
        pcp_diss = compute_pcp_dissipation(dR_dT)
        time_rate = compute_relational_time_rate(dR_dT)

        tc_pcp_disc, tc_pcp_interp = _refined_peak_T(temps, pcp_diss, find_min=True)
        tc_fisher_disc, tc_fisher_interp = _refined_peak_T(temps, mean_fisher, find_min=False)
        tc_chi_disc, tc_chi_interp = _refined_peak_T(temps, mean_chi, find_min=False)
        min_tau_rate = float(np.min(time_rate))

        curves_by_L[L] = {
            "r_potential": mean_R,
            "pc_invariant": mean_pc,
            "abs_mag": mean_mag,
            "chi": mean_chi,
            "fisher_volume": mean_fisher,
            "pcp_dissipation": pcp_diss,
            "time_rate": time_rate,
        }
        dt_L = round(time.perf_counter() - tL0, 3)
        timing_by_L[str(L)] = dt_L

        summaries_by_L[L] = {
            "L": L,
            "n_seeds": n_seeds,
            "elapsed_seconds": dt_L,
            "Tc_hat_pcp_disc": round(tc_pcp_disc, 5),
            "Tc_hat_pcp_interp": round(tc_pcp_interp, 5),
            "Tc_hat_pcp_seed_mean": round(float(np.mean(tc_pcp_seeds)), 5),
            "Tc_hat_pcp_seed_std": round(float(np.std(tc_pcp_seeds, ddof=1)), 5),
            "Tc_hat_fisher_disc": round(tc_fisher_disc, 5),
            "Tc_hat_fisher_interp": round(tc_fisher_interp, 5),
            "Tc_hat_fisher_seed_std": round(float(np.std(tc_fisher_seeds, ddof=1)), 5),
            "Tc_hat_chi_disc": round(tc_chi_disc, 5),
            "Tc_hat_chi_interp": round(tc_chi_interp, 5),
            "Tc_hat_chi_seed_std": round(float(np.std(tc_chi_seeds, ddof=1)), 5),
            "shift_pcp": round(tc_pcp_interp - ONSAGER_TC, 5),
            "shift_chi": round(tc_chi_interp - ONSAGER_TC, 5),
            "abs_err_pcp": round(abs(tc_pcp_interp - ONSAGER_TC), 5),
            "abs_err_fisher": round(abs(tc_fisher_interp - ONSAGER_TC), 5),
            "abs_err_chi": round(abs(tc_chi_interp - ONSAGER_TC), 5),
            "min_time_rate": round(min_tau_rate, 5),
            "min_pcp_dissipation": round(float(np.min(pcp_diss)), 5),
        }
        print(
            f"  [L={L:>3d}, {dt_L:>5.2f}s] T̂c(PCP)={tc_pcp_interp:.4f}±{summaries_by_L[L]['Tc_hat_pcp_seed_std']:.4f} | "
            f"T̂c(Fisher)={tc_fisher_interp:.4f} | T̂c(χ)={tc_chi_interp:.4f} | min(dτ/dT)={min_tau_rate:.4f}"
        )

    # Ajustes de ley de potencias FSS
    fss_pcp = _fit_fss_power_law(sizes, [summaries_by_L[L]["Tc_hat_pcp_interp"] for L in sizes])
    fss_fisher = _fit_fss_power_law(sizes, [summaries_by_L[L]["Tc_hat_fisher_interp"] for L in sizes])
    fss_chi = _fit_fss_power_law(sizes, [summaries_by_L[L]["Tc_hat_chi_interp"] for L in sizes])

    # Evaluación estricta de criterios pre-registrados
    invariants_ok = all(
        bool(np.all((c["time_rate"] > 0.0) & (c["time_rate"] <= 1.0 + 1e-12)))
        and bool(np.all(c["pcp_dissipation"] <= 1e-12))
        for c in curves_by_L.values()
    )
    L_min, L_max = sizes[0], sizes[-1]
    err_min = summaries_by_L[L_min]["abs_err_pcp"]
    err_max = summaries_by_L[L_max]["abs_err_pcp"]
    pcp_converges = (err_max < err_min) and (err_max <= THRESHOLDS["max_abs_err_pcp_Lmax"])

    shift_pcp_max = summaries_by_L[L_max]["shift_pcp"]
    shift_chi_max = summaries_by_L[L_max]["shift_chi"]
    same_sign_or_close = (
        (shift_pcp_max * shift_chi_max >= 0.0)
        or (abs(shift_pcp_max) <= THRESHOLDS["sign_tolerance"] and abs(shift_chi_max) <= THRESHOLDS["sign_tolerance"])
    )
    gap_pcp_chi = abs(summaries_by_L[L_max]["Tc_hat_pcp_interp"] - summaries_by_L[L_max]["Tc_hat_chi_interp"])
    pcp_tracks_chi = same_sign_or_close and (gap_pcp_chi <= THRESHOLDS["max_gap_pcp_vs_chi_Lmax"])

    tau_deepens = summaries_by_L[L_max]["min_time_rate"] < summaries_by_L[L_min]["min_time_rate"]

    passed = invariants_ok and pcp_converges and pcp_tracks_chi and tau_deepens
    status = "PASS" if passed else "FALSIFIED"

    fig_path = out_dir / "figures" / "exp05_ising_fss.png"
    plot_fss_results(temps, curves_by_L, summaries_by_L, fig_path)

    return {
        "status": status,
        "summary": (
            f"Ising 2D FSS L={sizes} ({n_seeds} seeds): T̂c(PCP, L={L_max})={summaries_by_L[L_max]['Tc_hat_pcp_interp']:.4f} "
            f"(err={err_max:.4f} < {err_min:.4f}), T̂c(χ)={summaries_by_L[L_max]['Tc_hat_chi_interp']:.4f}, "
            f"ν̂(PCP)={fss_pcp['nu_hat']} vs ν=1; min(dτ/dT): {summaries_by_L[L_min]['min_time_rate']:.3f}→{summaries_by_L[L_max]['min_time_rate']:.3f}."
        ),
        "failure_mode": "" if passed else (
            f"Fallo FSS: invariants={invariants_ok}, pcp_converges={pcp_converges} "
            f"(err {err_min:.4f}->{err_max:.4f}), pcp_tracks_chi={pcp_tracks_chi} (gap={gap_pcp_chi:.4f}), "
            f"tau_deepens={tau_deepens}."
        ),
        "metrics": {
            "mode": "fast" if fast else "full",
            "hardware": {"processor": platform.processor(), "python": platform.python_version()},
            "onsager_Tc": round(ONSAGER_TC, 7),
            "onsager_nu": ONSAGER_NU,
            "sizes": sizes,
            "n_seeds": n_seeds,
            "n_therm_sw": n_therm,
            "n_meas_sw": n_meas,
            "thresholds": THRESHOLDS,
            "by_L": {str(L): summaries_by_L[L] for L in sizes},
            "fss_power_law": {
                "pcp": fss_pcp,
                "fisher": fss_fisher,
                "chi": fss_chi,
            },
            "checks": {
                "T1_T2_T12_invariants": invariants_ok,
                "pcp_converges_to_onsager": pcp_converges,
                "pcp_tracks_chi": pcp_tracks_chi,
                "time_rate_deepens": tau_deepens,
            },
            "figure": str(fig_path.as_posix()),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 05: Ising 2D Finite-Size Scaling")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI (< 15s)")
    parser.add_argument("--include-256", action="store_true", help="Incluir L=256 en modo completo")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp05_ising_fss",
        title="Escalamiento de Tamaño Finito (FSS) en Ising 2D con PCP, Fisher y dτ/dT",
        ecit_mechanism="PCP (-(ℛ')²) + Tiempo Relacional (dτ/dT) + Métrica Fisher g_ab",
        hypothesis=(
            "Al escalar L ∈ {32, 64, 128} con ≥5 semillas independientes, T̂_c(PCP) converge hacia "
            "T_c^Onsager = 2.2691853 con el mismo signo/escala que χ (|T̂_c(L) - T_c| ∝ L^{-1/ν}, ν=1) "
            "y el mínimo de dτ/dT se profundiza con L."
        ),
        falsification_criterion=(
            "FALSIFIED si T̂_c(PCP) diverge de T_c^Onsager al crecer L, si |T̂_c(PCP,L_max) - T_c| > 0.06, "
            "si no converge con el mismo signo/escala que χ (brecha > 0.05), o si min(dτ/dT) no se profundiza."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, include_256=args.include_256, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source="antigravity",
    )


if __name__ == "__main__":
    main()
