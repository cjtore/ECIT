#!/usr/bin/env python3
"""
Experimento de Choque 04 (IDEA-008): Incremento Contextual y Parámetro de Orden Ω(p)
en Percolación de Sitios 2D (umbral crítico exacto p_c ≈ 0.592746).

Evalúa dos predicciones falsables de `theory/incremento_contextual/incremento_contextual.md`:
  1. Umbral de contexto mínimo C_min: al incrementar la densidad contextual `p` de 0.20 a 0.85,
     la emergencia de conectividad macroscópica E(p) (clúster percolante de borde a borde) pasa
     de ~0 a ~1 cruzando p_c ≈ 0.5927.
  2. Parámetro de orden estructural Ω(p) = 1 - S(clústeres)/S_max ∈ [0, 1] (T31a):
     al formarse el clúster gigante (p > p_c), la masa se concentra en un único componente
     y Ω(p) salta abruptamente hacia 1, reflejando la transición orden-desorden topológica.
"""

from __future__ import annotations

import argparse
import math
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from runner_base import run_standardized_experiment

PERCOLATION_PC_2D = 0.592746


def _analyze_percolation_sample(grid: np.ndarray) -> Tuple[bool, float, float]:
    """
    Devuelve (percolates_top_to_bottom, giant_cluster_fraction, omega_order_param).
    Ω = 1 - S(p_cluster) / ln(N_occ), donde p_cluster son las fracciones de masa de cada clúster.
    """
    L = grid.shape[0]
    visited = np.zeros_like(grid, dtype=bool)
    cluster_sizes: List[int] = []
    percolates = False

    for r in range(L):
        for c in range(L):
            if grid[r, c] and not visited[r, c]:
                q = deque([(r, c)])
                visited[r, c] = True
                size = 0
                touches_top = False
                touches_bot = False
                while q:
                    cr, cc = q.popleft()
                    size += 1
                    if cr == 0:
                        touches_top = True
                    if cr == L - 1:
                        touches_bot = True
                    for nr, nc in ((cr - 1, cc), (cr + 1, cc), (cr, cc - 1), (cr, cc + 1)):
                        if 0 <= nr < L and 0 <= nc < L and grid[nr, nc] and not visited[nr, nc]:
                            visited[nr, nc] = True
                            q.append((nr, nc))
                cluster_sizes.append(size)
                if touches_top and touches_bot:
                    percolates = True

    total_occ = sum(cluster_sizes)
    if total_occ <= 1:
        return False, 0.0, 1.0

    probs = np.array(cluster_sizes, dtype=np.float64) / float(total_occ)
    entropy = float(-np.sum(probs * np.log(probs)))
    s_max = math.log(float(total_occ))
    omega = float(np.clip(1.0 - entropy / s_max, 0.0, 1.0))
    giant_frac = float(max(cluster_sizes)) / float(total_occ)
    return percolates, giant_frac, omega


def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    L = 24 if fast else 32
    n_trials = 12 if fast else 30
    ps = [0.25, 0.40, 0.50, 0.56, 0.59, 0.62, 0.68, 0.78, 0.88]

    curve: List[Dict[str, float]] = []
    for p in ps:
        perc_hits = 0
        omegas = []
        giants = []
        for _ in range(n_trials):
            grid = rng.random((L, L)) < p
            perc, gfrac, om = _analyze_percolation_sample(grid)
            perc_hits += int(perc)
            omegas.append(om)
            giants.append(gfrac)
        curve.append(
            {
                "p": p,
                "E_percolation_prob": round(perc_hits / n_trials, 4),
                "Omega_mean": round(float(np.mean(omegas)), 4),
                "giant_cluster_frac": round(float(np.mean(giants)), 4),
            }
        )

    # Estimar p_c donde E_percolation_prob cruza 0.5 y donde dΩ/dp es máximo
    p_arr = np.array([c["p"] for c in curve])
    e_arr = np.array([c["E_percolation_prob"] for c in curve])
    om_arr = np.array([c["Omega_mean"] for c in curve])
    dOm_dp = np.gradient(om_arr, p_arr)
    p_hat_omega = float(p_arr[int(np.argmax(dOm_dp))])

    # Criterios falsables:
    # 1. T31a: 0 <= Ω <= 1 en toda la curva
    omega_in_bounds = bool(np.all((om_arr >= 0.0) & (om_arr <= 1.0)))
    # 2. Umbral C_min: E(p=0.40) < 0.05 y E(p=0.78) > 0.95
    sharp_emergence = (curve[1]["E_percolation_prob"] < 0.05) and (curve[-2]["E_percolation_prob"] > 0.95)
    # 3. Salto de orden estructural Ω: Ω(0.88) - Ω(0.40) > 0.45 y pico dΩ/dp cerca de p_c (|p_hat - p_c| <= 0.12)
    omega_jump = float(curve[-1]["Omega_mean"] - curve[1]["Omega_mean"])
    omega_tracks_pc = (omega_jump > 0.45) and (abs(p_hat_omega - PERCOLATION_PC_2D) <= 0.12)

    passed = omega_in_bounds and sharp_emergence and omega_tracks_pc
    status = "PASS" if passed else "FALSIFIED"

    return {
        "status": status,
        "summary": (
            f"Percolación 2D (L={L}, p_c={PERCOLATION_PC_2D:.4f}): E(0.40)={curve[1]['E_percolation_prob']:.2f} → "
            f"E(0.78)={curve[-2]['E_percolation_prob']:.2f}; Ω salta +{omega_jump:.3f} "
            f"({curve[1]['Omega_mean']:.3f} → {curve[-1]['Omega_mean']:.3f}) con pico dΩ/dp en p̂={p_hat_omega:.2f}."
        ),
        "failure_mode": "" if passed else "Ω(p) no mostró salto de orden estructural o no localizó el umbral crítico de percolación p_c.",
        "metrics": {
            "L": L,
            "n_trials": n_trials,
            "p_c_exact_2d": PERCOLATION_PC_2D,
            "p_hat_max_dOmega_dp": p_hat_omega,
            "omega_jump_040_to_088": round(omega_jump, 4),
            "checks": {
                "T31a_omega_in_0_1": omega_in_bounds,
                "C_min_sharp_emergence": sharp_emergence,
                "omega_tracks_critical_threshold": omega_tracks_pc,
            },
            "curve": curve,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp04_context_order_increment",
        title="Incremento Contextual y Parámetro de Orden Ω(p) en Percolación 2D",
        ecit_mechanism="Incremento Contextual (C_min + parámetro de orden Ω = 1 - S/S_max, T31a)",
        hypothesis="Incrementar la densidad contextual p en percolación 2D dispara conectividad emergente E(p) al cruzar p_c≈0.5927 y produce un salto agudo en Ω(p)=1-S/S_max cuyo gradiente dΩ/dp localiza p_c.",
        falsification_criterion="FALSIFIED si Ω sale de [0,1], si no hay transición nítida de E(p), o si |p̂(dΩ/dp) - p_c| > 0.12.",
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed),
        out_dir=args.out_dir,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
