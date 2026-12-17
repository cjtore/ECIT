#!/usr/bin/env python3
"""
Experimento de Choque 01: Renormalización por Bloques de Kadanoff en Ising 2D.
Evalúa el mecanismo Φ (emergencia / cambio de nivel de complejidad L=32 -> L=16 -> L=8).
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

from runner_base import run_standardized_experiment

ONSAGER_TC = 2.0 / math.log(1.0 + math.sqrt(2.0))


def _metropolis_sweep(spins: np.ndarray, beta: float, even: np.ndarray, odd: np.ndarray, rng: np.random.Generator) -> None:
    for mask in (even, odd):
        nb = (
            np.roll(spins, 1, axis=0)
            + np.roll(spins, -1, axis=0)
            + np.roll(spins, 1, axis=1)
            + np.roll(spins, -1, axis=1)
        )
        dE = 2.0 * spins * nb
        acc = (dE <= 0.0) | (rng.random(spins.shape) < np.exp(-beta * np.maximum(dE, 0.0)))
        flip = mask & acc
        spins[flip] = -spins[flip]


def _kadanoff_block_phi(spins: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Operador Φ de coarse-graining 2×2 por regla de mayoría (desempate aleatorio simétrico)."""
    L = spins.shape[0]
    blocks = spins.reshape(L // 2, 2, L // 2, 2).sum(axis=(1, 3))
    ties = blocks == 0
    out = np.sign(blocks).astype(np.int8)
    if np.any(ties):
        out[ties] = rng.choice(np.array([-1, 1], dtype=np.int8), size=int(np.sum(ties)))
    return out


def _measure_rg_flow(T: float, L: int, n_therm: int, n_meas: int, seed: int) -> Tuple[float, float, float]:
    """Devuelve <|m|> en niveles L=32, Φ(L=16) y Φ²(L=8)."""
    rng = np.random.default_rng(seed)
    idx = np.indices((L, L))
    even = ((idx[0] + idx[1]) % 2) == 0
    odd = ~even
    spins = np.ones((L, L), dtype=np.int8) if T < ONSAGER_TC else rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))
    beta = 1.0 / T
    for _ in range(n_therm):
        _metropolis_sweep(spins, beta, even, odd, rng)

    m0, m1, m2 = [], [], []
    for _ in range(n_meas):
        _metropolis_sweep(spins, beta, even, odd, rng)
        _metropolis_sweep(spins, beta, even, odd, rng)
        s1 = _kadanoff_block_phi(spins, rng)
        s2 = _kadanoff_block_phi(s1, rng)
        m0.append(abs(float(np.mean(spins))))
        m1.append(abs(float(np.mean(s1))))
        m2.append(abs(float(np.mean(s2))))
    return float(np.mean(m0)), float(np.mean(m1)), float(np.mean(m2))


def run_experiment(fast: bool = False, seed: int = 42) -> Dict[str, Any]:
    L = 32
    n_therm = 250 if fast else 600
    n_meas = 150 if fast else 400

    # 1. Fase ordenada (T = 1.85 < Tc): Φ debe reforzar o mantener el invariante (m2 >= m0 - 0.03)
    ord_m0, ord_m1, ord_m2 = _measure_rg_flow(1.85, L, n_therm, n_meas, seed)
    # 2. Región crítica (T ≈ Tc): invariancia de escala aproximada (|m1 - m0| acotado)
    crit_m0, crit_m1, crit_m2 = _measure_rg_flow(ONSAGER_TC, L, n_therm, n_meas, seed + 11)
    # 3. Fase desordenada (T = 3.20 > Tc): no debe crear orden ferromagnético espurio (m2 < 0.35)
    dis_m0, dis_m1, dis_m2 = _measure_rg_flow(3.20, L, n_therm, n_meas, seed + 22)

    # Chequeo de flujo RG coherente con Φ en ECIT
    ordered_preserved = (ord_m0 > 0.85) and (ord_m2 >= ord_m0 - 0.03)
    critical_scale_stable = abs(crit_m1 - crit_m0) < 0.15
    disordered_stays_low = (dis_m0 < 0.20) and (dis_m2 < 0.35)
    # Separación clara entre fase ordenada y desordenada tras dos pasos Φ²
    phase_gap_level2 = ord_m2 - dis_m2

    passed = ordered_preserved and critical_scale_stable and disordered_stays_low and (phase_gap_level2 > 0.60)
    status = "PASS" if passed else "FALSIFIED"

    return {
        "status": status,
        "summary": (
            f"Flujo Φ (32→16→8): ordenado={ord_m0:.3f}→{ord_m1:.3f}→{ord_m2:.3f}, "
            f"crítico={crit_m0:.3f}→{crit_m1:.3f}→{crit_m2:.3f}, "
            f"desordenado={dis_m0:.3f}→{dis_m1:.3f}→{dis_m2:.3f} (brecha nivel 2={phase_gap_level2:.3f})."
        ),
        "failure_mode": "" if passed else "El operador Φ de Kadanoff no preservó la separación de fases o la estabilidad en T_c.",
        "metrics": {
            "ordered_T1_85": {"L32": round(ord_m0, 4), "L16_Phi": round(ord_m1, 4), "L8_Phi2": round(ord_m2, 4)},
            "critical_Tc": {"L32": round(crit_m0, 4), "L16_Phi": round(crit_m1, 4), "L8_Phi2": round(crit_m2, 4)},
            "disordered_T3_20": {"L32": round(dis_m0, 4), "L16_Phi": round(dis_m1, 4), "L8_Phi2": round(dis_m2, 4)},
            "phase_gap_level2": round(phase_gap_level2, 4),
            "checks": {
                "ordered_preserved": ordered_preserved,
                "critical_scale_stable": critical_scale_stable,
                "disordered_stays_low": disordered_stays_low,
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
        experiment_id="exp01_kadanoff_phi",
        title="Renormalización por Bloques de Kadanoff en Ising 2D (Operador Φ)",
        ecit_mechanism="Phi (cambio de nivel de complejidad / coarse-graining)",
        hypothesis="El operador Φ (bloques 2×2 por mayoría) refuerza el invariante en T<T_c, mantiene estabilidad relativa en T_c y no induce orden espurio en T>T_c.",
        falsification_criterion="FALSIFIED si Φ destruye el orden en T<T_c (m2 < m0-0.03), si |m1-m0|>=0.15 en T_c, o si la brecha orden-desorden tras Φ² cae debajo de 0.60.",
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed),
        out_dir=args.out_dir,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
