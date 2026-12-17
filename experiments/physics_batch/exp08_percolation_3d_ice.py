#!/usr/bin/env python3
"""
Experimento 08 (Antigravity Sweep 01): Percolación de Sitios 3D y Cadenas ICE (T29–T31)
Extensión tridimensional de `exp04_context_order_increment.py` (L=32, p_c ≈ 0.311608).

Verifica empíricamente en red cúbica 3D:
  1. Umbral de contexto mínimo C_min: emergencia nítida de conectividad percolante E(p)
     cruzando p_c^3D ≈ 0.311608.
  2. Parámetro de orden estructural Ω(p) = 1 - S(clústeres)/ln(N_occ) ∈ [0, 1] (T31a):
     salto agudo al cruzar p_c y localización de p_c mediante el pico de dΩ/dp.
  3. Invariancia de subsunción en cadenas ICE de longitud k = 2, 3, 4 bajo coarse-graining
     por bloques 2×2×2 (regla de percolación de pilares de Reynolds–Stanley–Klein) y cota
     de finitud estructural T29 (k ≤ log_8(L³)).
"""

from __future__ import annotations

import argparse
import math
import platform
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.ndimage import generate_binary_structure, label

from runner_base import run_standardized_experiment

PERCOLATION_PC_3D = 0.311608
STRUCT_3D_6CONN = generate_binary_structure(3, 1)

# ---------------------------------------------------------------------------
# Umbrales pre-registrados (anti-sesgo: fijados e impresos ANTES de ejecutar)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "max_pc_localization_err": 0.05,       # |p̂(max dΩ/dp) - p_c^3D| <= 0.05
    "min_omega_jump": 0.45,                # Ω(p_high) - Ω(p_low) >= 0.45
    "max_subcritical_E": 0.05,             # E(p=0.20) < 0.05
    "min_supercritical_E": 0.95,           # E(p=0.45) > 0.95
    "min_ice_phase_gap_k234": 0.70,        # p^(k)(super) - p^(k)(sub) >= 0.70 para k=2,3,4
    "min_ice_omega_super_k234": 0.80,      # Ω^(k)(super) >= 0.80 para k=2,3,4 (subsunción preservada)
}


def _analyze_3d_percolation(grid: np.ndarray) -> Tuple[bool, float, float]:
    """
    Analiza una muestra 3D booleana (L×L×L) con conectividad 6-vecinos en C (scipy.ndimage.label).
    Retorna (percolates_z, giant_cluster_frac, omega_order_param).
    """
    labeled, n_comp = label(grid, structure=STRUCT_3D_6CONN)
    if n_comp == 0:
        return False, 0.0, 1.0

    counts = np.bincount(labeled.ravel())[1:]  # excluir fondo 0
    total_occ = int(np.sum(counts))
    if total_occ <= 1:
        return False, 0.0, 1.0

    # Verificar si algún clúster toca simultáneamente z=0 y z=L-1
    top_labels = set(np.unique(labeled[0, :, :])) - {0}
    bot_labels = set(np.unique(labeled[-1, :, :])) - {0}
    percolates = len(top_labels & bot_labels) > 0

    probs = counts.astype(np.float64) / float(total_occ)
    entropy = float(-np.sum(probs * np.log(probs)))
    s_max = math.log(float(total_occ))
    omega = float(np.clip(1.0 - entropy / s_max, 0.0, 1.0))
    giant_frac = float(np.max(counts)) / float(total_occ)
    return percolates, giant_frac, omega


def _block_coarse_grain_2x2x2(grid: np.ndarray) -> np.ndarray:
    """
    Operador Φ de coarse-graining 2×2×2 (Reynolds–Stanley–Klein):
    un bloque 2×2×2 está ocupado si al menos uno de sus 4 pilares verticales (eje z)
    conecta z=0 con z=1 dentro del bloque.
    """
    L = grid.shape[0]
    h = L // 2
    blocks = grid.reshape(h, 2, h, 2, h, 2)
    # Pilares verticales: ambos sitios en el eje z dentro del bloque (dimensión 1) ocupados
    pillars = blocks[:, 0, :, :, :, :] & blocks[:, 1, :, :, :, :]  # shape (h, h, 2, h, 2)
    return np.any(pillars, axis=(2, 4))


def _evaluate_ice_chains(L: int, n_trials: int, rng: np.random.Generator) -> Dict[str, Any]:
    """
    Evalúa cadenas ICE de longitud k = 2, 3, 4 bajo composición Φ^k (bloques 2×2×2)
    en régimen subcrítico (p=0.15) y supercrítico (p=0.50), verificando T29 y T30.
    """
    p_sub = 0.15
    p_super = 0.50
    max_k = int(round(math.log2(L))) - 1  # para L=32 -> max_k=4 (32->16->8->4->2)
    ks = [k for k in (2, 3, 4) if k <= max_k]

    stats: Dict[str, Dict[str, float]] = {}
    for k in ks:
        sub_occ, super_occ = [], []
        sub_perc, super_perc = [], []
        super_omega = []
        for _ in range(n_trials):
            g_sub = rng.random((L, L, L)) < p_sub
            g_sup = rng.random((L, L, L)) < p_super
            for _step in range(k):
                g_sub = _block_coarse_grain_2x2x2(g_sub)
                g_sup = _block_coarse_grain_2x2x2(g_sup)
            sub_occ.append(float(np.mean(g_sub)))
            super_occ.append(float(np.mean(g_sup)))
            p_s, _, _ = _analyze_3d_percolation(g_sub)
            p_u, _, om_u = _analyze_3d_percolation(g_sup)
            sub_perc.append(float(p_s))
            super_perc.append(float(p_u))
            super_omega.append(om_u)

        mean_sub_occ = float(np.mean(sub_occ))
        mean_sup_occ = float(np.mean(super_occ))
        stats[f"k={k}"] = {
            "k": k,
            "coarse_L": L // (2 ** k),
            "compression_factor_8_pow_k": 8 ** k,
            "subcritical_occ_mean": round(mean_sub_occ, 4),
            "supercritical_occ_mean": round(mean_sup_occ, 4),
            "phase_occ_gap": round(mean_sup_occ - mean_sub_occ, 4),
            "subcritical_perc_prob": round(float(np.mean(sub_perc)), 4),
            "supercritical_perc_prob": round(float(np.mean(super_perc)), 4),
            "supercritical_Omega_mean": round(float(np.mean(super_omega)), 4),
        }

    # Cota T29: con factor de escala volumétrico κ = 8, N_max <= log(L^3) / log(8) = log2(L)
    t29_max_bound = math.log(float(L ** 3)) / math.log(8.0)
    return {
        "L_base": L,
        "p_subcritical": p_sub,
        "p_supercritical": p_super,
        "T29_structural_length_bound": round(t29_max_bound, 4),
        "chains": stats,
    }


def plot_3d_percolation(
    curve: List[Dict[str, float]],
    dOm_dp: np.ndarray,
    ice_res: Dict[str, Any],
    L: int,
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

    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.6), dpi=150)
    ps = [c["p"] for c in curve]

    # Panel A: E(p), Ω(p) y fracción clúster gigante
    ax = axes[0]
    ax.plot(ps, [c["E_percolation_prob"] for c in curve], "-o", ms=4.5, lw=2.0, color="#2563eb", label="Emergencia E(p)")
    ax.plot(ps, [c["Omega_mean"] for c in curve], "-s", ms=4.5, lw=2.0, color="#dc2626", label="Orden Ω(p) = 1 - S/S_max")
    ax.plot(ps, [c["giant_cluster_frac"] for c in curve], "--^", ms=4.0, lw=1.6, color="#059669", label="Fracción clúster gigante")
    ax.axvline(PERCOLATION_PC_3D, color="#111827", ls=":", lw=1.6, label=f"p_c 3D = {PERCOLATION_PC_3D:.4f}")
    ax.set_title(f"A. Transición 3D (L={L}): E(p) y Ω(p)")
    ax.set_xlabel("Densidad contextual p")
    ax.set_ylabel("Observable ∈ [0, 1]")
    ax.legend(loc="lower right")

    # Panel B: Gradiente dΩ/dp localizando p_c
    ax = axes[1]
    ax.plot(ps, dOm_dp, "-s", ms=4.5, lw=2.0, color="#7c3aed", label="dΩ/dp")
    ax.axvline(PERCOLATION_PC_3D, color="#111827", ls=":", lw=1.6, label=f"p_c 3D = {PERCOLATION_PC_3D:.4f}")
    ax.set_title("B. Sensibilidad dΩ/dp vs. Umbral Crítico p_c")
    ax.set_xlabel("Densidad contextual p")
    ax.set_ylabel("dΩ/dp")
    ax.legend(loc="upper right")

    # Panel C: Cadenas ICE k=2,3,4 bajo bloques 2×2×2
    ax = axes[2]
    chains = ice_res["chains"]
    ks = [v["k"] for v in chains.values()]
    ax.plot(ks, [v["supercritical_occ_mean"] for v in chains.values()], "-s", ms=6, lw=2.0, color="#059669", label="p^(k) supercrítico (p0=0.50)")
    ax.plot(ks, [v["supercritical_Omega_mean"] for v in chains.values()], "--o", ms=5.5, lw=1.8, color="#dc2626", label="Ω^(k) supercrítico")
    ax.plot(ks, [v["subcritical_occ_mean"] for v in chains.values()], "-^", ms=6, lw=2.0, color="#2563eb", label="p^(k) subcrítico (p0=0.15)")
    ax.set_xticks(ks)
    ax.set_ylim(-0.05, 1.08)
    ax.set_title("C. Subsunción en Cadenas ICE (2×2×2, T29–T30)")
    ax.set_xlabel("Longitud de cadena ICE k")
    ax.set_ylabel("Densidad p^(k) / Orden Ω^(k)")
    ax.legend(loc="center right")

    fig.suptitle(
        f"ECIT Exp 08 — Percolación de Sitios 3D (L={L}) y Cadenas ICE (k=2,3,4)",
        fontsize=12, fontweight="bold", y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def run_experiment(
    fast: bool = False,
    seed: int = 42,
    out_dir: Path = Path("outlet/physics_batch"),
) -> Dict[str, Any]:
    print("=== [exp08_percolation_3d_ice] UMBRALES PRE-REGISTRADOS (ANTES DE EJECUTAR) ===")
    for k, v in THRESHOLDS.items():
        print(f"  {k}: {v}")
    print(f"  p_c_exact_3d = {PERCOLATION_PC_3D}")

    rng = np.random.default_rng(seed)
    L = 16 if fast else 32
    n_trials = 8 if fast else 24
    ps = [0.15, 0.20, 0.25, 0.28, 0.30, 0.312, 0.325, 0.34, 0.37, 0.41, 0.45, 0.55, 0.65]

    t0 = time.perf_counter()
    curve: List[Dict[str, float]] = []
    for p in ps:
        perc_hits = 0
        omegas = []
        giants = []
        for _ in range(n_trials):
            grid = rng.random((L, L, L)) < p
            perc, gfrac, om = _analyze_3d_percolation(grid)
            perc_hits += int(perc)
            omegas.append(om)
            giants.append(gfrac)
        curve.append({
            "p": p,
            "E_percolation_prob": round(perc_hits / n_trials, 4),
            "Omega_mean": round(float(np.mean(omegas)), 4),
            "Omega_std": round(float(np.std(omegas, ddof=1)), 4),
            "giant_cluster_frac": round(float(np.mean(giants)), 4),
        })

    p_arr = np.array([c["p"] for c in curve], dtype=np.float64)
    om_arr = np.array([c["Omega_mean"] for c in curve], dtype=np.float64)
    dOm_dp = np.gradient(om_arr, p_arr)
    idx_peak = int(np.argmax(dOm_dp))
    p_hat_omega = float(p_arr[idx_peak])

    ice_res = _evaluate_ice_chains(L=L, n_trials=n_trials, rng=rng)
    dt = round(time.perf_counter() - t0, 2)
    print(f"  [L={L}, trials={n_trials}, {dt}s] p̂(max dΩ/dp)={p_hat_omega:.3f} (err={abs(p_hat_omega - PERCOLATION_PC_3D):.4f})")
    for k_lbl, ch in ice_res["chains"].items():
        print(
            f"    ICE {k_lbl} (L_c={ch['coarse_L']}): p_sub={ch['subcritical_occ_mean']:.4f}, "
            f"p_sup={ch['supercritical_occ_mean']:.4f} (gap={ch['phase_occ_gap']:.4f}), Ω_sup={ch['supercritical_Omega_mean']:.4f}"
        )

    # Evaluación estricta de criterios pre-registrados
    omega_in_bounds = bool(np.all((om_arr >= 0.0) & (om_arr <= 1.0)))
    idx_sub = ps.index(0.20)
    idx_sup = ps.index(0.45)
    sharp_emergence = (
        curve[idx_sub]["E_percolation_prob"] < THRESHOLDS["max_subcritical_E"]
        and curve[idx_sup]["E_percolation_prob"] > THRESHOLDS["min_supercritical_E"]
    )
    omega_jump = float(curve[-1]["Omega_mean"] - curve[idx_sub]["Omega_mean"])
    omega_tracks_pc = (
        omega_jump >= THRESHOLDS["min_omega_jump"]
        and abs(p_hat_omega - PERCOLATION_PC_3D) <= THRESHOLDS["max_pc_localization_err"]
    )
    ice_subsumption_ok = all(
        (ch["phase_occ_gap"] >= THRESHOLDS["min_ice_phase_gap_k234"])
        and (ch["supercritical_Omega_mean"] >= THRESHOLDS["min_ice_omega_super_k234"])
        and (ch["k"] <= ice_res["T29_structural_length_bound"])
        for ch in ice_res["chains"].values()
    )

    passed = omega_in_bounds and sharp_emergence and omega_tracks_pc and ice_subsumption_ok
    status = "PASS" if passed else "FALSIFIED"

    fig_path = out_dir / "figures" / "exp08_percolation_3d_ice.png"
    plot_3d_percolation(curve, dOm_dp, ice_res, L=L, out_png=fig_path)

    return {
        "status": status,
        "summary": (
            f"Percolación 3D (L={L}, p_c={PERCOLATION_PC_3D:.4f}): E(0.20)={curve[idx_sub]['E_percolation_prob']:.2f} → "
            f"E(0.45)={curve[idx_sup]['E_percolation_prob']:.2f}; Ω salta +{omega_jump:.3f} con pico dΩ/dp en p̂={p_hat_omega:.3f}; "
            f"subsunción ICE k={list(ice_res['chains'].keys())} verificada (gap≥{min(c['phase_occ_gap'] for c in ice_res['chains'].values()):.3f})."
        ),
        "failure_mode": "" if passed else (
            f"Fallo Percolación 3D/ICE: omega_in_bounds={omega_in_bounds}, sharp_emergence={sharp_emergence}, "
            f"omega_tracks_pc={omega_tracks_pc} (p̂={p_hat_omega:.3f}, jump={omega_jump:.3f}), "
            f"ice_subsumption_ok={ice_subsumption_ok}."
        ),
        "metrics": {
            "mode": "fast" if fast else "full",
            "hardware": {"processor": platform.processor(), "python": platform.python_version()},
            "L": L,
            "n_trials": n_trials,
            "p_c_exact_3d": PERCOLATION_PC_3D,
            "p_hat_max_dOmega_dp": p_hat_omega,
            "pc_localization_abs_err": round(abs(p_hat_omega - PERCOLATION_PC_3D), 5),
            "omega_jump_020_to_065": round(omega_jump, 4),
            "thresholds": THRESHOLDS,
            "ice_chains": ice_res,
            "checks": {
                "T31a_omega_in_0_1": omega_in_bounds,
                "C_min_sharp_emergence_3d": sharp_emergence,
                "omega_tracks_pc_3d": omega_tracks_pc,
                "T29_T30_ice_subsumption_k234": ice_subsumption_ok,
            },
            "curve": curve,
            "figure": str(fig_path.as_posix()),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 08: Percolación 3D y Cadenas ICE (T29–T31)")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI (< 5s)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp08_percolation_3d_ice",
        title="Percolación de Sitios 3D: Parámetro de Orden Ω(p) y Cadenas ICE (k=2,3,4, T29–T31)",
        ecit_mechanism="Incremento Contextual (Ω, T31a) + Cadenas ICE / Subsunción 2×2×2 (T29–T30)",
        hypothesis=(
            "En percolación 3D (L=32, p_c≈0.3116), Ω(p)=1-S/S_max salta abruptamente con pico de dΩ/dp "
            "en p_c (±0.05) y el coarse-graining 2×2×2 preserva la subsunción de fase en cadenas ICE de longitud k=2,3,4."
        ),
        falsification_criterion=(
            "FALSIFIED si Ω sale de [0,1], si |p̂(dΩ/dp) - p_c| > 0.05, si el salto de Ω < 0.45, "
            "o si la brecha de subsunción ICE en k=2,3,4 cae por debajo de 0.70 o Ω^(k)(super) < 0.80."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source="antigravity",
    )


if __name__ == "__main__":
    main()
