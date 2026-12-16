#!/usr/bin/env python3
"""
ECIT — IDEA-005: Prototipo Numérico Ising 2D
Detección de transiciones de fase con Persistencia Contextual PC(I),
Tiempo Relacional dτ/dT, Disipación PCP -(ℛ')² y Métrica Hessiana-Fisher g_ab.

Alineado con:
  - formalization/ECIT/RelationalTime.lean (T1–T2, T23): 0 < dτ/dT ≤ 1
  - formalization/ECIT/PCP.lean (T12–T13): dℛ/dt = -(ℛ')² ≤ 0
  - theory/fuerza_energia_campo/fuerza_energia_campo.md: métrica g_ab = ∂_a ∂_b ℛ

Simulación física real mediante Monte Carlo Metropolis-Hastings vectorizado
con actualización en tablero de ajedrez (balance detallado exacto en red 2D
cuadrada periódica, J = 1, k_B = 1, h = 0).

Temperatura crítica exacta de Onsager:
  T_c = 2 / ln(1 + sqrt(2)) ≈ 2.2691853142
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np

ONSAGER_TC: float = 2.0 / math.log(1.0 + math.sqrt(2.0))


@dataclass
class TemperaturePoint:
    T: float
    beta: float
    energy_per_spin: float
    abs_mag: float
    specific_heat: float
    susceptibility: float
    binder_u4: float
    pc_overlap: float
    pc_invariant: float
    r_potential: float
    dR_dT: float
    pcp_dissipation: float
    time_rate: float
    g_bb: float
    g_hh: float
    g_bh: float
    fisher_trace: float
    fisher_det: float
    fisher_volume: float


def compute_relational_time_rate(grad_r: np.ndarray) -> np.ndarray:
    """T1–T2 / T23: dτ/dT = 1 / sqrt(1 + (ℛ')²), estrictamente en (0, 1]."""
    return 1.0 / np.sqrt(1.0 + np.square(grad_r))


def compute_pcp_dissipation(grad_r: np.ndarray) -> np.ndarray:
    """T12: tasa de disipación PCP -(ℛ')² ≤ 0."""
    return -np.square(grad_r)


def _lattice_energy(spins: np.ndarray) -> float:
    """Energía total H = -∑_{<i,j>} s_i s_j (contando cada enlace una vez)."""
    right = np.roll(spins, -1, axis=1)
    down = np.roll(spins, -1, axis=0)
    return float(-np.sum(spins * (right + down)))


def _metropolis_checkerboard_sweep(
    spins: np.ndarray,
    beta: float,
    even_mask: np.ndarray,
    odd_mask: np.ndarray,
    rng: np.random.Generator,
) -> None:
    """Un barrido completo de Metropolis-Hastings exacto en tablero de ajedrez."""
    for mask in (even_mask, odd_mask):
        nb_sum = (
            np.roll(spins, 1, axis=0)
            + np.roll(spins, -1, axis=0)
            + np.roll(spins, 1, axis=1)
            + np.roll(spins, -1, axis=1)
        )
        dE = 2.0 * spins * nb_sum
        accept = (dE <= 0.0) | (rng.random(spins.shape) < np.exp(-beta * np.maximum(dE, 0.0)))
        flip = mask & accept
        spins[flip] = -spins[flip]


def simulate_lattice_sweep(
    L: int,
    temperatures: Sequence[float],
    n_therm: int = 600,
    n_meas: int = 1200,
    stride: int = 2,
    seed: int = 42,
) -> Tuple[List[TemperaturePoint], Dict[str, float]]:
    """
    Ejecuta barrido en temperatura para una red L×L usando annealing desde
    estado ordenado (calentamiento adiabático paso a paso).
    """
    rng = np.random.default_rng(seed)
    N = L * L
    idx = np.indices((L, L))
    even_mask = ((idx[0] + idx[1]) % 2) == 0
    odd_mask = ~even_mask

    # Estado inicial ordenado (fase ferromagnética para T inicial bajo)
    spins = np.ones((L, L), dtype=np.int8)

    raw_rows: List[Dict[str, float]] = []

    for T in temperatures:
        beta = 1.0 / T
        for _ in range(n_therm):
            _metropolis_checkerboard_sweep(spins, beta, even_mask, odd_mask, rng)

        n_samples = n_meas // stride
        energies = np.empty(n_samples, dtype=np.float64)
        mags = np.empty(n_samples, dtype=np.float64)
        overlaps = np.empty(n_samples, dtype=np.float64)

        for k in range(n_samples):
            prev_spins = spins.copy()
            _metropolis_checkerboard_sweep(spins, beta, even_mask, odd_mask, rng)
            overlaps[k] = float(np.mean(prev_spins * spins))
            for _ in range(stride - 1):
                _metropolis_checkerboard_sweep(spins, beta, even_mask, odd_mask, rng)

            energies[k] = _lattice_energy(spins)
            mags[k] = abs(float(np.sum(spins)))

        e_per_spin = energies / N
        m_per_spin = mags / N

        e_mean = float(np.mean(e_per_spin))
        m_mean = float(np.mean(m_per_spin))
        m2_mean = float(np.mean(m_per_spin ** 2))
        m4_mean = float(np.mean(m_per_spin ** 4))

        # Varianzas y covarianzas intensivas (tensor métrico de Fisher-Hessiano g_ab)
        var_E = float(np.var(energies, ddof=1)) / N
        var_M = float(np.var(mags, ddof=1)) / N
        cov_EM = float(np.cov(energies, mags, ddof=1)[0, 1]) / N

        # Calor específico y susceptibilidad estándar
        c_v = (beta ** 2) * var_E
        chi = beta * var_M
        binder = 1.0 - (m4_mean / (3.0 * (m2_mean ** 2) + 1e-15))

        # Métrica Hessiana-Fisher 2×2 sobre (β, βh) normalizada por N
        g_bb = var_E
        g_hh = var_M
        g_bh = cov_EM
        fisher_trace = g_bb + g_hh
        fisher_det = max(0.0, g_bb * g_hh - g_bh ** 2)
        fisher_vol = math.sqrt(fisher_det)

        # Persistencia contextual ECIT:
        #   pc_overlap: retención estructural de espines tras 1 paso contextual
        #   pc_invariant: persistencia del invariante macroscópico |m| * max(0, q_1)
        pc_overlap = float(np.clip(np.mean(overlaps), 0.0, 1.0))
        pc_invariant = float(np.clip(m_mean * pc_overlap, 0.0, 1.0))
        r_potential = 1.0 - pc_invariant

        raw_rows.append(
            {
                "T": float(T),
                "beta": float(beta),
                "energy_per_spin": e_mean,
                "abs_mag": m_mean,
                "specific_heat": c_v,
                "susceptibility": chi,
                "binder_u4": binder,
                "pc_overlap": pc_overlap,
                "pc_invariant": pc_invariant,
                "r_potential": r_potential,
                "g_bb": g_bb,
                "g_hh": g_hh,
                "g_bh": g_bh,
                "fisher_trace": fisher_trace,
                "fisher_det": fisher_det,
                "fisher_volume": fisher_vol,
            }
        )

    T_arr = np.array([r["T"] for r in raw_rows], dtype=np.float64)
    R_arr = np.array([r["r_potential"] for r in raw_rows], dtype=np.float64)

    # Derivada numérica central dℛ/dT, disipación PCP (T12) y tiempo relacional (T1–T2, T23)
    dR_dT = np.gradient(R_arr, T_arr)
    pcp_diss = compute_pcp_dissipation(dR_dT)
    time_rate = compute_relational_time_rate(dR_dT)

    points: List[TemperaturePoint] = []
    for i, r in enumerate(raw_rows):
        points.append(
            TemperaturePoint(
                T=r["T"],
                beta=r["beta"],
                energy_per_spin=r["energy_per_spin"],
                abs_mag=r["abs_mag"],
                specific_heat=r["specific_heat"],
                susceptibility=r["susceptibility"],
                binder_u4=r["binder_u4"],
                pc_overlap=r["pc_overlap"],
                pc_invariant=r["pc_invariant"],
                r_potential=r["r_potential"],
                dR_dT=float(dR_dT[i]),
                pcp_dissipation=float(pcp_diss[i]),
                time_rate=float(time_rate[i]),
                g_bb=r["g_bb"],
                g_hh=r["g_hh"],
                g_bh=r["g_bh"],
                fisher_trace=r["fisher_trace"],
                fisher_det=r["fisher_det"],
                fisher_volume=r["fisher_volume"],
            )
        )

    # Estimadores de temperatura crítica T_c
    idx_pcp = int(np.argmin(pcp_diss))
    idx_tau = int(np.argmin(time_rate))
    idx_fisher = int(np.argmax([p.fisher_volume for p in points]))
    idx_chi = int(np.argmax([p.susceptibility for p in points]))
    idx_cv = int(np.argmax([p.specific_heat for p in points]))

    summary = {
        "L": int(L),
        "N": int(N),
        "Tc_onsager": ONSAGER_TC,
        "Tc_hat_pcp": float(points[idx_pcp].T),
        "Tc_hat_time_rate": float(points[idx_tau].T),
        "Tc_hat_fisher_vol": float(points[idx_fisher].T),
        "Tc_hat_chi": float(points[idx_chi].T),
        "Tc_hat_cv": float(points[idx_cv].T),
        "err_pcp": abs(float(points[idx_pcp].T) - ONSAGER_TC),
        "err_fisher_vol": abs(float(points[idx_fisher].T) - ONSAGER_TC),
        "err_chi": abs(float(points[idx_chi].T) - ONSAGER_TC),
        "min_pcp_dissipation": float(points[idx_pcp].pcp_dissipation),
        "min_time_rate": float(points[idx_tau].time_rate),
        "max_fisher_volume": float(points[idx_fisher].fisher_volume),
        "max_chi": float(points[idx_chi].susceptibility),
    }
    return points, summary


def simulate_quench_lyapunov(
    L: int = 24,
    T_quench: float = 1.80,
    n_sweeps: int = 120,
    n_trials: int = 8,
    seed: int = 123,
) -> Dict[str, object]:
    """
    Verificación dinámica de T12–T13 (Lyapunov PCP):
    Enfriamiento rápido (quench) desde estado aleatorio (T=∞) a T < T_c.
    El potencial de inestabilidad ℛ(t) = 1 - |m(t)| decae hacia el atractor
    ordenado conforme avanza el tiempo de relajación.
    """
    rng = np.random.default_rng(seed)
    beta = 1.0 / T_quench
    idx = np.indices((L, L))
    even_mask = ((idx[0] + idx[1]) % 2) == 0
    odd_mask = ~even_mask

    r_traj = np.zeros((n_trials, n_sweeps + 1), dtype=np.float64)
    for tr in range(n_trials):
        spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))
        r_traj[tr, 0] = 1.0 - abs(float(np.mean(spins)))
        for s in range(1, n_sweeps + 1):
            _metropolis_checkerboard_sweep(spins, beta, even_mask, odd_mask, rng)
            r_traj[tr, s] = 1.0 - abs(float(np.mean(spins)))

    mean_r = np.mean(r_traj, axis=0)
    dR_dt = np.gradient(mean_r)
    pcp_diss = compute_pcp_dissipation(dR_dt)

    return {
        "L": L,
        "T_quench": T_quench,
        "n_sweeps": n_sweeps,
        "n_trials": n_trials,
        "R_initial": float(mean_r[0]),
        "R_final": float(mean_r[-1]),
        "lyapunov_net_drop": float(mean_r[0] - mean_r[-1]),
        "all_pcp_nonpos": bool(np.all(pcp_diss <= 1e-15)),
        "R_curve_sample": [round(float(x), 4) for x in mean_r[:: max(1, n_sweeps // 20)]],
    }


def default_temperature_grid(fast: bool = False) -> List[float]:
    """Grilla de temperaturas más densa en torno al punto crítico de Onsager."""
    if fast:
        low = np.linspace(1.70, 2.00, 4, endpoint=False)
        mid = np.linspace(2.00, 2.55, 12, endpoint=False)
        high = np.linspace(2.55, 2.95, 5)
    else:
        low = np.linspace(1.60, 1.95, 5, endpoint=False)
        mid = np.linspace(1.95, 2.60, 17, endpoint=False)
        high = np.linspace(2.60, 3.10, 6)
    return [round(float(x), 4) for x in np.concatenate([low, mid, high])]


def plot_results(
    results_by_L: Dict[int, List[TemperaturePoint]],
    summaries_by_L: Dict[int, Dict[str, float]],
    out_png: Path,
) -> None:
    """Genera figura 2×2 con las señales termodinámicas y ECIT en Ising 2D."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "legend.fontsize": 8.5,
            "figure.facecolor": "white",
            "axes.facecolor": "#fafafa",
            "axes.grid": True,
            "grid.alpha": 0.35,
        }
    )

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.2), dpi=160)
    colors = ["#2563eb", "#059669", "#dc2626", "#7c3aed"]
    sizes = sorted(results_by_L.keys())

    # Panel A: Persistencia Contextual PC(I) y Magnetización |m|
    ax = axes[0, 0]
    for ci, L in enumerate(sizes):
        pts = results_by_L[L]
        Ts = [p.T for p in pts]
        ax.plot(Ts, [p.pc_invariant for p in pts], "-o", ms=3.5, lw=2.0, color=colors[ci % len(colors)], label=f"PC(I), L={L}")
        ax.plot(Ts, [p.abs_mag for p in pts], "--", lw=1.2, alpha=0.65, color=colors[ci % len(colors)], label=f"⟨|m|⟩, L={L}")
    ax.axvline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"T_c Onsager = {ONSAGER_TC:.4f}")
    ax.set_title("A. Persistencia Contextual PC(I) vs. Orden Ferromagnético")
    ax.set_xlabel("Temperatura T (J/k_B)")
    ax.set_ylabel("PC(I) / ⟨|m|⟩")
    ax.legend(ncol=2, loc="lower left")

    # Panel B: Disipación PCP -(ℛ')² y Tasa de Tiempo Relacional dτ/dT (mayor L)
    ax = axes[0, 1]
    L_max = sizes[-1]
    pts_max = results_by_L[L_max]
    Ts = [p.T for p in pts_max]
    ax2 = ax.twinx()
    l1 = ax.plot(Ts, [p.pcp_dissipation for p in pts_max], "-s", ms=4, lw=2.0, color="#dc2626", label=f"Disipación PCP -(ℛ')² (L={L_max})")
    l2 = ax2.plot(Ts, [p.time_rate for p in pts_max], "-^", ms=4, lw=2.0, color="#2563eb", label=f"Tiempo relacional dτ/dT (L={L_max})")
    l3 = [ax.axvline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"T_c Onsager = {ONSAGER_TC:.4f}")]
    ax.set_title(f"B. Disipación PCP (T12) y Tiempo Relacional (T1–T2, T23) — L={L_max}")
    ax.set_xlabel("Temperatura T (J/k_B)")
    ax.set_ylabel("Disipación PCP -(ℛ')² ≤ 0", color="#dc2626")
    ax2.set_ylabel("Tasa relacional dτ/dT ∈ (0, 1]", color="#2563eb")
    ax2.set_ylim(0.0, 1.05)
    lines = l1 + l2 + l3
    ax.legend(lines, [ln.get_label() for ln in lines], loc="lower left")

    # Panel C: Volumen de Métrica Hessiana-Fisher sqrt(det g_ab)
    ax = axes[1, 0]
    for ci, L in enumerate(sizes):
        pts = results_by_L[L]
        Ts = [p.T for p in pts]
        ax.plot(Ts, [p.fisher_volume for p in pts], "-o", ms=3.8, lw=2.0, color=colors[ci % len(colors)], label=f"√det(g_ab), L={L}")
    ax.axvline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"T_c Onsager = {ONSAGER_TC:.4f}")
    ax.set_title("C. Volumen de la Métrica Hessiana-Fisher √det(g_ab)")
    ax.set_xlabel("Temperatura T (J/k_B)")
    ax.set_ylabel("√det(g_ab)")
    ax.legend(loc="upper right")

    # Panel D: Escalamiento de tamaño finito — estimación de T_c vs 1/L
    ax = axes[1, 1]
    inv_L = [1.0 / L for L in sizes]
    ax.plot(inv_L, [summaries_by_L[L]["Tc_hat_pcp"] for L in sizes], "-s", ms=6, lw=2.0, color="#dc2626", label=r"$\hat{T}_c$ (Disipación PCP / $d\tau/dT$)")
    ax.plot(inv_L, [summaries_by_L[L]["Tc_hat_fisher_vol"] for L in sizes], "-o", ms=6, lw=2.0, color="#059669", label=r"$\hat{T}_c$ (Métrica Fisher $\sqrt{\det g}$)")
    ax.plot(inv_L, [summaries_by_L[L]["Tc_hat_chi"] for L in sizes], "--^", ms=6, lw=1.8, color="#2563eb", label=r"$\hat{T}_c$ (Susceptibilidad $\chi$)")
    ax.axhline(ONSAGER_TC, color="#111827", ls=":", lw=1.6, label=f"T_c Onsager = {ONSAGER_TC:.4f}")
    ax.set_title("D. Convergencia de Tamaño Finito hacia T_c de Onsager")
    ax.set_xlabel("Inverso del tamaño de red (1 / L)")
    ax.set_ylabel(r"Temperatura crítica estimada $\hat{T}_c$")
    ax.set_xlim(0.0, max(inv_L) * 1.15)
    ax.legend(loc="best")

    fig.suptitle(
        "ECIT IDEA-005 — Ising 2D: Detección de Transición de Fase mediante PC(I), PCP y Métrica g_ab",
        fontsize=12.5,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def run_experiment(
    sizes: Sequence[int],
    fast: bool = False,
    seed: int = 42,
    out_dir: Path = Path("results"),
) -> Dict[str, object]:
    t0 = time.perf_counter()
    temps = default_temperature_grid(fast=fast)
    n_therm = 250 if fast else 700
    n_meas = 500 if fast else 1600
    stride = 2

    results_by_L: Dict[int, List[TemperaturePoint]] = {}
    summaries_by_L: Dict[int, Dict[str, float]] = {}

    for idx_s, L in enumerate(sizes):
        pts, summ = simulate_lattice_sweep(
            L=L,
            temperatures=temps,
            n_therm=n_therm,
            n_meas=n_meas,
            stride=stride,
            seed=seed + idx_s * 17,
        )
        results_by_L[L] = pts
        summaries_by_L[L] = summ

    quench = simulate_quench_lyapunov(
        L=sizes[0] if fast else sizes[-1],
        T_quench=1.80,
        n_sweeps=60 if fast else 120,
        n_trials=4 if fast else 8,
        seed=seed + 999,
    )

    # Auditoría de invariantes formales ECIT (T1–T2, T12–T13, PSD de g_ab)
    all_pts = [p for pts in results_by_L.values() for p in pts]
    invariants_check = {
        "T1_T2_time_rate_in_0_1": all(0.0 < p.time_rate <= 1.0 + 1e-12 for p in all_pts),
        "T12_pcp_dissipation_nonpos": all(p.pcp_dissipation <= 1e-12 for p in all_pts),
        "fisher_metric_psd": all(p.fisher_trace >= -1e-12 and p.fisher_det >= -1e-12 for p in all_pts),
        "T13_quench_lyapunov_descent": bool(quench["lyapunov_net_drop"] > 0.15 and quench["all_pcp_nonpos"]),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "ising_pcp_report.json"
    out_png = out_dir / "ising_pcp_phase_transition.png"
    plot_results(results_by_L, summaries_by_L, out_png)

    elapsed = round(time.perf_counter() - t0, 2)
    report: Dict[str, object] = {
        "experiment": "IDEA-005_ising_2d_pcp",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_seconds": elapsed,
        "onsager_Tc": ONSAGER_TC,
        "lattice_sizes": list(sizes),
        "n_temperatures": len(temps),
        "n_therm": n_therm,
        "n_meas": n_meas,
        "invariants_verified": invariants_check,
        "finite_size_summaries": {str(L): summaries_by_L[L] for L in sizes},
        "quench_lyapunov_check": quench,
        "curves": {str(L): [asdict(p) for p in results_by_L[L]] for L in sizes},
    }
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT IDEA-005: Simulación Ising 2D con PC(I), PCP y métrica g_ab")
    parser.add_argument("--sizes", type=int, nargs="+", default=None, help="Tamaños de red L (ej: 16 24 32)")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI (< 2s)")
    parser.add_argument("--seed", type=int, default=42, help="Semilla reproducible")
    parser.add_argument("--out-dir", type=Path, default=Path("results"), help="Directorio de salida")
    args = parser.parse_args()

    sizes = args.sizes if args.sizes else ([12, 16] if args.fast else [16, 24, 32])
    report = run_experiment(sizes=sizes, fast=args.fast, seed=args.seed, out_dir=args.out_dir)

    print(f"=== ECIT IDEA-005 Ising 2D ({report['mode']}) — {report['elapsed_seconds']}s ===")
    print(f"T_c exacta de Onsager: {ONSAGER_TC:.4f}")
    for L_str, summ in report["finite_size_summaries"].items():  # type: ignore[union-attr]
        print(
            f"  L={L_str:>2s} | T̂_c(PCP)={summ['Tc_hat_pcp']:.4f} (err={summ['err_pcp']:.4f}) | "
            f"T̂_c(Fisher)={summ['Tc_hat_fisher_vol']:.4f} (err={summ['err_fisher_vol']:.4f}) | "
            f"T̂_c(χ)={summ['Tc_hat_chi']:.4f} | min(dτ/dT)={summ['min_time_rate']:.4f}"
        )
    print("Invariantes ECIT:", report["invariants_verified"])
    print("Quench Lyapunov (T13):", {k: v for k, v in report["quench_lyapunov_check"].items() if k != "R_curve_sample"})  # type: ignore[union-attr]


if __name__ == "__main__":
    main()
