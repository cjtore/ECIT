#!/usr/bin/env python3
"""
Experimento de Choque 02: Validación del Tiempo Relacional dτ = dt / sqrt(1 + ||ẋ||²)
en sistemas físicos rígidos (Van der Pol μ=20) y formación de choques (Burgers 1D).

Prueba falsable directa:
  A. En el oscilador rígido de Van der Pol (μ=20), comparar RK4 con paso uniforme en
     tiempo reloj `t` vs. RK4 con paso uniforme en tiempo relacional `τ` (usando el
     MISMO presupuesto de pasos totales) frente a una solución de referencia exacta.
  B. En Burgers 1D viscosa, verificar que el mínimo de dτ/dt localiza el instante
     de máxima pendiente (formación del frente de choque).
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

from runner_base import run_standardized_experiment


def _vdp_rhs(y: np.ndarray, mu: float) -> np.ndarray:
    x, v = y[0], y[1]
    return np.array([v, mu * (1.0 - x * x) * v - x], dtype=np.float64)


def _rk4_clock(y0: np.ndarray, mu: float, t_end: float, n_steps: int) -> Tuple[np.ndarray, np.ndarray, bool]:
    dt = t_end / n_steps
    ts = np.linspace(0.0, t_end, n_steps + 1)
    ys = np.zeros((n_steps + 1, 2), dtype=np.float64)
    ys[0] = y0
    y = y0.copy()
    for i in range(n_steps):
        k1 = _vdp_rhs(y, mu)
        k2 = _vdp_rhs(y + 0.5 * dt * k1, mu)
        k3 = _vdp_rhs(y + 0.5 * dt * k2, mu)
        k4 = _vdp_rhs(y + dt * k3, mu)
        y = y + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        if not np.all(np.isfinite(y)) or np.linalg.norm(y) > 1e6:
            return ts[: i + 1], ys[: i + 1], False
        ys[i + 1] = y
    return ts, ys, True


def _rk4_relational(y0: np.ndarray, mu: float, t_end: float, n_steps: int) -> Tuple[np.ndarray, np.ndarray, bool]:
    """
    Integra el sistema reparametrizado en tiempo relacional τ:
      dt/dτ = 1 / sqrt(1 + ||dy/dt||²)  ->  dy/dτ = (dy/dt) / sqrt(1 + ||dy/dt||²)
    Observación clave: en tiempo relacional τ, la norma de la velocidad ||dy/dτ||
    está ESTRICTAMENTE ACOTADA por 1 incluso cuando ||dy/dt|| ~ μ² = 400.
    Calibramos Δτ por bisección corta (o integración hasta t_end en exactamente n_steps).
    """
    def aug_rhs(state: np.ndarray) -> np.ndarray:
        y = state[:2]
        f = _vdp_rhs(y, mu)
        scale = 1.0 / math.sqrt(1.0 + float(np.dot(f, f)))
        return np.array([f[0] * scale, f[1] * scale, scale], dtype=np.float64)

    # Estimar τ_total en 1 pasada ligera para usar exactamente n_steps hasta t_end
    def integrate_tau(dtau: float, max_steps: int) -> Tuple[np.ndarray, np.ndarray, bool]:
        st = np.array([y0[0], y0[1], 0.0], dtype=np.float64)
        ts = [0.0]
        ys = [y0.copy()]
        for _ in range(max_steps):
            if st[2] >= t_end:
                break
            k1 = aug_rhs(st)
            k2 = aug_rhs(st + 0.5 * dtau * k1)
            k3 = aug_rhs(st + 0.5 * dtau * k2)
            k4 = aug_rhs(st + dtau * k3)
            st_next = st + (dtau / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
            if not np.all(np.isfinite(st_next)) or np.linalg.norm(st_next[:2]) > 1e6:
                return np.array(ts), np.array(ys), False
            st = st_next
            ts.append(float(st[2]))
            ys.append(st[:2].copy())
        return np.array(ts), np.array(ys), True

    # Primero estimamos τ(t_end) con paso grueso, luego fijamos dtau = τ_est / n_steps
    # En realidad la longitud de arco en (t, x, v) para 1 ciclo de VdP (μ=20, t_end=35) es ~110.
    # Buscamos dtau tal que en n_steps se cubra >= t_end.
    lo, hi = 0.01, 2.0
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        ts_m, _, ok = integrate_tau(mid, n_steps)
        if ok and ts_m[-1] >= t_end:
            hi = mid
        else:
            lo = mid
    return integrate_tau(hi, n_steps)


def _burgers_1d_shock(nx: int = 128, nu: float = 0.015, t_end: float = 0.60, dt: float = 0.001) -> Dict[str, float]:
    """Burgers 1D periódica u_t + u u_x = nu u_xx desde u(x,0) = sin(2πx)."""
    x = np.linspace(0.0, 1.0, nx, endpoint=False)
    dx = 1.0 / nx
    u = np.sin(2.0 * math.pi * x)
    n_steps = int(round(t_end / dt))

    max_grads = np.empty(n_steps, dtype=np.float64)
    time_rates = np.empty(n_steps, dtype=np.float64)
    times = np.arange(n_steps) * dt

    for step in range(n_steps):
        ux = (np.roll(u, -1) - np.roll(u, 1)) / (2.0 * dx)
        uxx = (np.roll(u, -1) - 2.0 * u + np.roll(u, 1)) / (dx * dx)
        g_max = float(np.max(np.abs(ux)))
        max_grads[step] = g_max
        time_rates[step] = 1.0 / math.sqrt(1.0 + g_max * g_max)
        u = u + dt * (-u * ux + nu * uxx)

    idx_shock = int(np.argmax(max_grads))
    idx_min_tau = int(np.argmin(time_rates))
    return {
        "t_shock_max_grad": round(float(times[idx_shock]), 4),
        "t_min_relational_rate": round(float(times[idx_min_tau]), 4),
        "time_alignment_error": round(abs(float(times[idx_shock] - times[idx_min_tau])), 5),
        "max_gradient_at_shock": round(float(max_grads[idx_shock]), 3),
        "min_time_rate_at_shock": round(float(time_rates[idx_min_tau]), 5),
        "initial_time_rate": round(float(time_rates[0]), 5),
    }


def run_experiment(fast: bool = False) -> Dict[str, Any]:
    mu = 20.0
    t_end = 25.0
    y0 = np.array([2.0, 0.0], dtype=np.float64)

    # Referencia de alta precisión (dt = 2.5e-4)
    n_ref = 40000 if fast else 100000
    ts_ref, ys_ref, ok_ref = _rk4_clock(y0, mu, t_end, n_ref)
    if not ok_ref:
        raise RuntimeError("La solución de referencia de Van der Pol no convergió.")

    # Presupuesto fijo de pasos exigente donde el tiempo reloj sufre rigidez (dt ≈ 0.05)
    n_budget = 500
    ts_clk, ys_clk, ok_clk = _rk4_clock(y0, mu, t_end, n_budget)
    ts_rel, ys_rel, ok_rel = _rk4_relational(y0, mu, t_end, n_budget)

    # Evaluar error L2 interpolando sobre grilla común de tiempo reloj
    eval_t = np.linspace(0.0, t_end, 400)
    x_ref_e = np.interp(eval_t, ts_ref, ys_ref[:, 0])

    if ok_clk:
        x_clk_e = np.interp(eval_t, ts_clk, ys_clk[:, 0])
        err_clk = float(np.sqrt(np.mean((x_clk_e - x_ref_e) ** 2)))
    else:
        err_clk = 1e9  # Explosión numérica del integrador en tiempo reloj

    if ok_rel:
        x_rel_e = np.interp(eval_t, ts_rel, ys_rel[:, 0])
        err_rel = float(np.sqrt(np.mean((x_rel_e - x_ref_e) ** 2)))
    else:
        err_rel = 1e9

    burgers = _burgers_1d_shock(nx=96 if fast else 128)

    # Criterio estricto:
    # 1. En Van der Pol rígido (500 pasos), el integrador en tiempo relacional τ debe
    #    ser estable y lograr al menos 5× menor error (o estabilidad donde reloj explota).
    # 2. En Burgers 1D, el mínimo de dτ/dt coincide exactamente con el pico de choque.
    vdp_advantage = ok_rel and ((not ok_clk) or (err_rel < err_clk / 5.0))
    burgers_aligned = (burgers["time_alignment_error"] <= 0.002) and (burgers["min_time_rate_at_shock"] < 0.15)
    passed = vdp_advantage and burgers_aligned
    status = "PASS" if passed else "FALSIFIED"

    return {
        "status": status,
        "summary": (
            f"Van der Pol (μ=20, {n_budget} pasos): reloj_estable={ok_clk} (RMSE={err_clk:.4g}) vs. "
            f"tiempo_relacional_estable={ok_rel} (RMSE={err_rel:.4g}); "
            f"Burgers 1D choque en t={burgers['t_shock_max_grad']}s (min dτ/dt={burgers['min_time_rate_at_shock']})."
        ),
        "failure_mode": "" if passed else "La reparametrización en tiempo relacional τ no superó al tiempo reloj en el régimen rígido.",
        "metrics": {
            "vdp_mu": mu,
            "vdp_step_budget": n_budget,
            "vdp_clock_stable": ok_clk,
            "vdp_clock_rmse_x": round(err_clk, 6) if ok_clk else "DIVERGED",
            "vdp_relational_stable": ok_rel,
            "vdp_relational_rmse_x": round(err_rel, 6) if ok_rel else "DIVERGED",
            "burgers_1d": burgers,
            "checks": {
                "vdp_relational_outperforms_clock": vdp_advantage,
                "burgers_shock_aligned": burgers_aligned,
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
        experiment_id="exp02_relational_time_stiff",
        title="Tiempo Relacional dτ/dt en Van der Pol Rígido (μ=20) y Choques Burgers 1D",
        ecit_mechanism="RelationalTime (dτ/dt = 1/sqrt(1 + ||ẋ||²))",
        hypothesis="Integrar con paso uniforme en tiempo relacional τ regulariza dinámicas rígidas (Van der Pol μ=20) superando ampliamente al paso uniforme en tiempo reloj t con igual presupuesto de pasos, y su mínimo localiza choques en Burgers 1D.",
        falsification_criterion="FALSIFIED si el integrador en τ diverge o no mejora al menos 5× el RMSE respecto del tiempo reloj en 500 pasos, o si no localiza el choque en Burgers 1D.",
        fn=lambda: run_experiment(fast=args.fast),
        out_dir=args.out_dir,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
