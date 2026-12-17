#!/usr/bin/env python3
"""
Experimento de Choque 03: Test de Ruptura / Límite de Validez en Caos Determinista (Lorenz 63).

Evalúa honestamente el límite de aplicabilidad de ECIT cuando el exponente de Lyapunov
máximo es positivo (λ₁ ≈ 0.9056 > 0):
  1. Nivel microscópico (trayectoria puntual): la persistencia puntual entre trayectorias
     cercanas COLAPSA exponencialmente (no hay atractor puntual ni descenso monótono T13).
  2. Nivel macroscópico (medida estadística del atractor vía Φ): la distribución de
     estados sobre el atractor (media y varianza de z) SÍ permanece invariante entre
     ventanas temporales independientes.

Este experimento está diseñado para acotar con precisión dónde falla PCP puntual y
dónde el cambio de nivel Φ rescata la invariancia.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Dict

import numpy as np

from runner_base import run_standardized_experiment


def _lorenz_rhs(s: np.ndarray, sigma: float = 10.0, rho: float = 28.0, beta: float = 8.0 / 3.0) -> np.ndarray:
    x, y, z = s[0], s[1], s[2]
    return np.array([sigma * (y - x), x * (rho - z) - y, x * y - beta * z], dtype=np.float64)


def _integrate_lorenz(s0: np.ndarray, dt: float, n_steps: int) -> np.ndarray:
    traj = np.empty((n_steps + 1, 3), dtype=np.float64)
    traj[0] = s0
    s = s0.copy()
    for i in range(n_steps):
        k1 = _lorenz_rhs(s)
        k2 = _lorenz_rhs(s + 0.5 * dt * k1)
        k3 = _lorenz_rhs(s + 0.5 * dt * k2)
        k4 = _lorenz_rhs(s + dt * k3)
        s = s + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        traj[i + 1] = s
    return traj


def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    dt = 0.01
    n_burn = 1000
    n_steps = 4000 if fast else 8000

    # Llevar al atractor
    s_init = _integrate_lorenz(np.array([1.0, 1.0, 1.0]), dt, n_burn)[-1]
    eps = 1e-5
    traj_a = _integrate_lorenz(s_init, dt, n_steps)
    traj_b = _integrate_lorenz(s_init + np.array([eps, 0.0, 0.0]), dt, n_steps)

    # 1. Nivel microscópico: divergencia exponencial de trayectorias (ruptura de invariancia puntual)
    dists = np.linalg.norm(traj_a - traj_b, axis=1)
    # Estimación de Lyapunov en ventana lineal de crecimiento (t = 1..10)
    idx1, idx2 = 100, 1000
    lyap_est = math.log(max(dists[idx2], 1e-12) / max(dists[idx1], 1e-12)) / ((idx2 - idx1) * dt)
    max_div = float(np.max(dists))

    # Potencial de tensión puntual R(t) = ||s(t) - <s_eq>||^2: en caos NO es antítono (T13 falla puntualmente)
    r_pointwise = np.sum((traj_a - np.mean(traj_a, axis=0)) ** 2, axis=1)
    frac_increasing = float(np.mean(np.diff(r_pointwise) > 0.0))

    # 2. Nivel macroscópico Φ (invariante estadístico SRB sobre el atractor):
    # Comparamos dos mitades independientes del atractor en la coordenada z
    half = n_steps // 2
    z1, z2 = traj_a[:half, 2], traj_a[half:, 2]
    hist1, _ = np.histogram(z1, bins=20, range=(0.0, 50.0), density=True)
    hist2, _ = np.histogram(z2, bins=20, range=(0.0, 50.0), density=True)
    p1 = hist1 / (np.sum(hist1) + 1e-12)
    p2 = hist2 / (np.sum(hist2) + 1e-12)
    # Distancia de variación total entre medidas empíricas de las dos mitades
    tv_dist = 0.5 * float(np.sum(np.abs(p1 - p2)))
    pc_macro_srb = 1.0 - tv_dist

    # Diagnóstico honesto:
    # - Micro: confirma que en caos (λ₁ > 0.5) la hipótesis puntual T13 NO aplica (frac_increasing ~ 0.5).
    # - Macro Φ: la medida estadística SRB del atractor SÍ persiste (pc_macro_srb > 0.85).
    micro_chaos_confirmed = (lyap_est > 0.5) and (max_div > 10.0) and (0.35 < frac_increasing < 0.65)
    macro_srb_persists = pc_macro_srb > 0.85

    passed = micro_chaos_confirmed and macro_srb_persists
    status = "PASS" if passed else "FALSIFIED"

    return {
        "status": status,
        "summary": (
            f"Lorenz 63 (λ₁≈{lyap_est:.3f}): PCP puntual NO aplica en caos (R(t) crece en {frac_increasing*100:.1f}% de los pasos, "
            f"div_max={max_div:.2f}); pero al elevar de nivel vía Φ (medida SRB), PC(I_macro)={pc_macro_srb:.4f} (TV={tv_dist:.4f})."
        ),
        "failure_mode": "" if passed else "Ni siquiera la medida estadística macroscópica del atractor mostró persistencia acotada.",
        "metrics": {
            "lyapunov_estimate": round(lyap_est, 4),
            "max_trajectory_divergence": round(max_div, 3),
            "pointwise_R_increasing_fraction": round(frac_increasing, 4),
            "pointwise_T13_applies": False,
            "macro_srb_tv_distance": round(tv_dist, 4),
            "macro_srb_persistence_PC": round(pc_macro_srb, 4),
            "checks": {
                "micro_chaos_breaks_pointwise_pcp": micro_chaos_confirmed,
                "macro_phi_recovers_statistical_invariance": macro_srb_persists,
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp03_lorenz_chaos_stress",
        title="Test de Ruptura en Caos Determinista (Lorenz 63): Límite de PCP Puntual vs. Φ Estadístico",
        ecit_mechanism="PCP puntual (límite de validez) + Phi (emergencia de medida SRB)",
        hypothesis="En caos determinista (λ₁ > 0), la monotonía puntual de PCP (T13) se rompe explícitamente, pero elevar el nivel de descripción vía Φ hacia la medida estadística del atractor recupera un invariante persistente PC(I_SRB) > 0.85.",
        falsification_criterion="FALSIFIED si la medida estadística del atractor tampoco persiste (PC_SRB <= 0.85) o si el régimen no exhibe caos real (λ₁ <= 0.5).",
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed),
        out_dir=args.out_dir,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
