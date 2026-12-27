#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 12 (IDEA-014):
Wiki ICE Cross-Chain: Seed -> Photosynthesis -> Forest <-> Global Water Cycle

Demonstrates cross-domain ICE coupling ("Wiki ICE") between:
  - Chain A (Hydration Global, IDEA-011 / HYD-N1..N5): soil moisture theta(t),
    atmospheric vapor recycling, and regional precipitation P_tot(t).
  - Chain B (Forest-Climate, IDEA-014 / FOR-N0..N4):
      * FOR-N0 (Seed Germination): gated strictly by C_min^germ (theta > theta_germ)
        imported from HYD-N2/N5.
      * FOR-N1/N2 (Photosynthesis & Xylem): hydraulic conductance f_hyd(theta)
        setting contextual carrying capacity K(C) (Axiom 6 AAS, T37).
      * FOR-N3 (Forest Canopy Cover F): AAS logistic growth + seed recruitment
        - savanna-fire percolation mortality (Staver-Archibald-Levin 2011 / Hirota-Staal).
      * FOR-N4 (Evapotranspiration & Biotic Moisture Recycling): macroscopic
        emergence feeding back into HYD-N4/N5 precipitation.

Hydrological scaling anchored to tropical/subtropical forest-savanna transition
(1,000-1,600 mm/yr ~ 2.7-4.4 mm/day, tropical PET ~ 6 mm/day).

Falsification criteria (non-circular):
  1. Cross-chain ablation (cutting FOR-N4 -> HYD-N5 recycling + canopy shading)
     must collapse forest persistence by > 0.30 in the marginal rainfall regime.
  2. External rainfall down/up sweep must exhibit genuine hysteresis
     (max |F_down - F_up| > 0.25) between forest and savanna attractors.
  3. Transient drought pushing theta < theta_germ must shut off seed activation
     strictly (G = 0) and non-tautological triadic AIC over (F, theta, P_rec)
     must detect genuine triadic coupling (triadic_coupled=True, excess_bits > 0).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
EXPERIMENTS_DIR = THIS_DIR.parent
for _p in (THIS_DIR, EXPERIMENTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ecit_metrics import compute_triadic_aic_bits
from runner_base import run_standardized_experiment


# ---------------------------------------------------------------------------
# Physical & Ecological Parameters (Amazon-Cerrado transition SI scale)
# ---------------------------------------------------------------------------
THETA_SAT = 0.45       # m^3/m^3 soil saturation porosity
THETA_WILT = 0.14      # m^3/m^3 permanent wilting point (HYD-N2)
THETA_GERM = 0.22      # m^3/m^3 C_min^germ seed activation threshold (HYD-N2 -> FOR-N0)
Z_ROOT_MM = 600.0      # mm effective rooting zone depth

ALPHA_F = 0.014        # day^-1 AAS intrinsic canopy growth rate (Axiom 6)
R_SEED = 0.0022        # day^-1 max seed-to-sapling recruitment rate
M_BASE = 0.0014        # day^-1 background mortality
M_FIRE = 0.026         # day^-1 max savanna-fire percolation mortality (Staver et al.)
H_FIRE = 0.45          # open-canopy grass fire percolation threshold

E_SOIL_MAX = 6.2       # mm/day bare-soil potential evaporation scale (tropical PET)
Q_DRAIN_MAX = 4.5      # mm/day deep percolation/runoff scale
KAPPA_PUMP = 0.72      # fractional moisture recycling & biotic pump enhancement (FOR-N4 -> HYD-N5)


def f_hydraulic(theta: float) -> float:
    """FOR-N1/N2 stomatal & hydraulic availability above wilting point."""
    x = max(0.0, theta - THETA_WILT)
    k = 0.09
    return (x * x) / (k * k + x * x)


def seed_germination(theta: float) -> float:
    """FOR-N0 seed activation strictly gated by C_min^germ (theta > THETA_GERM)."""
    if theta <= THETA_GERM:
        return 0.0
    x = theta - THETA_GERM
    k = 0.06
    return (x * x) / (k * k + x * x)


def simulate_coupled_trajectory(
    p_ext_series: np.ndarray,
    dt: float = 1.0,
    f0: float = 0.85,
    theta0: float = 0.32,
    enable_recycling: bool = True,
) -> Dict[str, np.ndarray]:
    """Integrate the coupled Water (HYD) <-> Forest (FOR) ODE system (RK2 midpoint)."""
    n = len(p_ext_series)
    f_arr = np.zeros(n, dtype=float)
    th_arr = np.zeros(n, dtype=float)
    germ_arr = np.zeros(n, dtype=float)
    p_rec_arr = np.zeros(n, dtype=float)
    r_tension = np.zeros(n, dtype=float)

    f = float(f0)
    th = float(theta0)
    kappa = KAPPA_PUMP if enable_recycling else 0.0
    shade_factor = 0.60 if enable_recycling else 0.0

    def derivs(f_val: float, th_val: float, p_ext: float) -> Tuple[float, float, float, float]:
        fh = f_hydraulic(th_val)
        gm = seed_germination(th_val)
        # Contextual carrying capacity K(C) from Axiom 6 (AAS, T37)
        k_c = max(0.04, 0.96 * fh)
        aas_growth = ALPHA_F * f_val * (1.0 - f_val / k_c)
        recruit = R_SEED * gm * (1.0 - f_val)
        open_c = max(0.0, 1.0 - f_val)
        dryness = max(0.0, 1.0 - th_val / THETA_SAT)
        # Staver-Archibald-Levin grass fire percolation (Hill exponent 4)
        fire = M_FIRE * f_val * (open_c ** 4) / (H_FIRE ** 4 + open_c ** 4) * dryness
        df = aas_growth + recruit - M_BASE * f_val - fire

        # Cross-chain return FOR-N4 -> HYD-N4/N5 (moisture recycling + canopy shading)
        p_rec = kappa * p_ext * f_val * fh
        p_tot = p_ext + p_rec
        e_soil = E_SOIL_MAX * (1.0 - shade_factor * f_val) * (th_val / THETA_SAT)
        e_transp = 1.35 * f_val * fh
        q_drain = Q_DRAIN_MAX * max(0.0, (th_val / THETA_SAT) ** 3)
        dth = (p_tot - e_soil - e_transp - q_drain) / Z_ROOT_MM
        return df, dth, gm, p_rec

    for i in range(n):
        p_ext = float(p_ext_series[i])
        df1, dth1, gm1, prec1 = derivs(f, th, p_ext)
        f_arr[i] = f
        th_arr[i] = th
        germ_arr[i] = gm1
        p_rec_arr[i] = prec1
        r_tension[i] = max(0.0, (THETA_GERM - th) / THETA_GERM) + max(0.0, 1.0 - f) * 0.5

        f_mid = min(1.0, max(0.0, f + 0.5 * dt * df1))
        th_mid = min(THETA_SAT, max(0.02, th + 0.5 * dt * dth1))
        df2, dth2, _, _ = derivs(f_mid, th_mid, p_ext)
        f = min(1.0, max(0.0, f + dt * df2))
        th = min(THETA_SAT, max(0.02, th + dt * dth2))

    return {
        "F": f_arr,
        "theta": th_arr,
        "G": germ_arr,
        "P_rec": p_rec_arr,
        "R": r_tension,
    }


def run_hysteresis_sweep(n_points: int, relax_days: int) -> Dict[str, np.ndarray]:
    """Sweep external rainfall down (forest branch) and up (savanna branch)."""
    p_grid = np.linspace(5.4, 2.2, n_points)
    f_down = np.zeros(n_points, dtype=float)
    th_down = np.zeros(n_points, dtype=float)

    f_curr, th_curr = 0.85, 0.34
    for idx, p_val in enumerate(p_grid):
        res = simulate_coupled_trajectory(
            np.full(relax_days, p_val), f0=f_curr, theta0=th_curr, enable_recycling=True
        )
        f_curr, th_curr = float(res["F"][-1]), float(res["theta"][-1])
        f_down[idx] = f_curr
        th_down[idx] = th_curr

    p_up = p_grid[::-1]
    f_up_rev = np.zeros(n_points, dtype=float)
    th_up_rev = np.zeros(n_points, dtype=float)
    f_curr, th_curr = 0.02, 0.14
    for idx, p_val in enumerate(p_up):
        res = simulate_coupled_trajectory(
            np.full(relax_days, p_val), f0=f_curr, theta0=th_curr, enable_recycling=True
        )
        f_curr, th_curr = float(res["F"][-1]), float(res["theta"][-1])
        f_up_rev[idx] = f_curr
        th_up_rev[idx] = th_curr

    return {
        "P_ext": p_grid,
        "F_down": f_down,
        "F_up": f_up_rev[::-1],
        "theta_down": th_down,
        "theta_up": th_up_rev[::-1],
    }


def save_figure(
    out_path: Path,
    t_days: np.ndarray,
    coupled: Dict[str, np.ndarray],
    ablated: Dict[str, np.ndarray],
    hyst: Dict[str, np.ndarray],
    shock: Dict[str, np.ndarray],
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), dpi=140)
    fig.suptitle(
        "ECIT Wiki ICE (IDEA-014): Cruce Bosque–Clima (FOR-N0..N4) ↔ Ciclo del Agua (HYD-N1..N5)",
        fontsize=12.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Cross-chain ablation (Forest cover F)
    ax = axes[0, 0]
    ax.plot(t_days / 365.0, coupled["F"], color="#1b7837", lw=2.2, label="Acoplado (FOR-N4 → HYD-N5)")
    ax.plot(t_days / 365.0, ablated["F"], color="#d95f02", lw=2.0, ls="--", label="Ablado (sin reciclaje ni dosel)")
    ax.set_title("A. Ablación del Cruce en Lluvia Marginal (3.85 mm/día)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (años)")
    ax.set_ylabel("Cobertura Forestal F(t)")
    ax.set_ylim(-0.03, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, loc="best")

    # Panel B: Soil moisture theta vs C_min^germ
    ax = axes[0, 1]
    ax.plot(t_days / 365.0, coupled["theta"], color="#2166ac", lw=2.2, label="θ(t) acoplado")
    ax.plot(t_days / 365.0, ablated["theta"], color="#b2182b", lw=2.0, ls="--", label="θ(t) ablado")
    ax.axhline(THETA_GERM, color="#444444", ls=":", lw=1.6, label=f"C_min^germ = {THETA_GERM:.2f}")
    ax.set_title("B. Humedad del Suelo (HYD-N2) vs. Umbral Semilla", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (años)")
    ax.set_ylabel("Humedad volumétrica θ (m³/m³)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, loc="best")

    # Panel C: Bistability & Hysteresis loop
    ax = axes[1, 0]
    ax.plot(hyst["P_ext"], hyst["F_down"], "o-", color="#1b7837", ms=4, lw=2.0, label="Rama descendente (Bosque)")
    ax.plot(hyst["P_ext"], hyst["F_up"], "s--", color="#c51b7d", ms=4, lw=2.0, label="Rama ascendente (Sabana)")
    ax.fill_between(hyst["P_ext"], hyst["F_up"], hyst["F_down"], color="#a6dba0", alpha=0.28, label="Ventana biestable")
    ax.set_title("C. Biestabilidad e Histéresis Bosque ↔ Sabana", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Precipitación externa P_ext (mm/día)")
    ax.set_ylabel("Cobertura de equilibrio F*")
    ax.set_ylim(-0.03, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, loc="best")

    # Panel D: Drought shock below C_min^germ
    ax = axes[1, 1]
    t_sh = np.arange(len(shock["F"])) / 365.0
    ax.plot(t_sh, shock["F"], color="#1b7837", lw=2.0, label="Cobertura F(t)")
    ax.plot(t_sh, shock["G"], color="#7570b3", lw=1.8, ls="-.", label="Activación semilla G(θ)")
    ax.axvspan(2.0, 5.0, color="#fddbc7", alpha=0.45, label="Sequía severa (θ < C_min^germ)")
    ax.set_title("D. Shock de Sequía y Apagado Estricto de Semillas", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (años)")
    ax.set_ylabel("F(t), G(θ)")
    ax.set_ylim(-0.03, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, loc="best")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    days = 2555 if fast else 3650  # 7 yrs fast / 10 yrs full
    t = np.arange(days, dtype=float)

    # Marginal Amazon-Cerrado transition rainfall (~1150 mm/yr = 3.15 mm/day) + seasonal cycle
    p_marginal = 3.85 + 0.45 * np.sin(2.0 * math.pi * t / 365.0) + rng.normal(0.0, 0.08, size=days)
    p_marginal = np.clip(p_marginal, 0.5, 7.0)

    coupled = simulate_coupled_trajectory(p_marginal, f0=0.82, theta0=0.31, enable_recycling=True)
    ablated = simulate_coupled_trajectory(p_marginal, f0=0.82, theta0=0.31, enable_recycling=False)

    f_coupled_end = float(np.mean(coupled["F"][-365:]))
    f_ablated_end = float(np.mean(ablated["F"][-365:]))
    ablation_delta = f_coupled_end - f_ablated_end

    # Hysteresis sweep
    n_pts = 18 if fast else 28
    relax_days = 1600 if fast else 2400
    hyst = run_hysteresis_sweep(n_points=n_pts, relax_days=relax_days)
    hyst_gap = float(np.max(np.abs(hyst["F_down"] - hyst["F_up"])))
    bistable_mask = (hyst["F_down"] - hyst["F_up"]) > 0.25
    bistable_p_min = float(np.min(hyst["P_ext"][bistable_mask])) if np.any(bistable_mask) else 0.0
    bistable_p_max = float(np.max(hyst["P_ext"][bistable_mask])) if np.any(bistable_mask) else 0.0

    # Transient drought shock violating C_min^germ
    shock_days = 3650
    p_shock = np.full(shock_days, 3.85)
    p_shock[730:1825] = 1.40  # 3-year severe drought
    shock = simulate_coupled_trajectory(p_shock, f0=0.82, theta0=0.31, enable_recycling=True)
    below_cmin = shock["theta"] <= THETA_GERM
    cmin_violated_days = int(np.sum(below_cmin))
    max_germ_below_cmin = float(np.max(shock["G"][below_cmin])) if cmin_violated_days > 0 else -1.0
    f_post_shock = float(np.mean(shock["F"][-365:]))

    # Non-tautological triadic AIC (AX:AIC) on coupled trajectory
    aic = compute_triadic_aic_bits(coupled["F"], coupled["theta"], coupled["P_rec"], n_surrogates=200, seed=seed)

    # Save 4-panel figure
    fig_path = out_dir / "figures" / "exp12_photosynthesis_forest_tipping.png"
    save_figure(fig_path, t, coupled, ablated, hyst, shock)

    # Hard falsification checks
    ablation_ok = ablation_delta > 0.30
    hysteresis_ok = hyst_gap > 0.25
    cmin_gate_ok = (cmin_violated_days > 100) and (max_germ_below_cmin == 0.0)
    aic_ok = bool(aic["triadic_coupled"] and aic["excess_bits"] > 0.0)

    passed = ablation_ok and hysteresis_ok and cmin_gate_ok and aic_ok
    status = "PASS" if passed else "FALSIFIED"

    metrics = {
        "days": days,
        "f_coupled_end": round(f_coupled_end, 4),
        "f_ablated_end": round(f_ablated_end, 4),
        "ablation_delta_F": round(ablation_delta, 4),
        "theta_coupled_mean": round(float(np.mean(coupled["theta"][-365:])), 4),
        "theta_ablated_mean": round(float(np.mean(ablated["theta"][-365:])), 4),
        "hysteresis_max_gap_F": round(hyst_gap, 4),
        "bistable_P_ext_window_mm_day": [round(bistable_p_min, 3), round(bistable_p_max, 3)],
        "drought_cmin_violated_days": cmin_violated_days,
        "max_germination_below_cmin": round(max_germ_below_cmin, 6),
        "f_post_drought_shock": round(f_post_shock, 4),
        "aic_bits": round(aic["aic_bits"], 4),
        "aic_null_p95_bits": round(aic["null_p95_bits"], 4),
        "aic_excess_bits": round(aic["excess_bits"], 4),
        "aic_p_value": round(aic["p_value"], 4),
        "aic_min_pair_corr": round(aic["min_pair_corr"], 4),
        "aic_triadic_coupled": aic["triadic_coupled"],
        "ablation_ok": ablation_ok,
        "hysteresis_ok": hysteresis_ok,
        "cmin_gate_ok": cmin_gate_ok,
        "aic_ok": aic_ok,
    }

    summary = (
        f"Wiki ICE Bosque↔Agua ({days}d): ablación ΔF={metrics['ablation_delta_F']:.3f} "
        f"(acoplado={metrics['f_coupled_end']:.2f} vs ablado={metrics['f_ablated_end']:.2f}); "
        f"histéresis max ΔF={metrics['hysteresis_max_gap_F']:.3f} en P_ext∈{metrics['bistable_P_ext_window_mm_day']}; "
        f"apagado estricto C_min^germ ({cmin_violated_days}d, G_max={max_germ_below_cmin:.1f}); "
        f"AIC triádico={metrics['aic_bits']:.3f} bits (nulo p95={metrics['aic_null_p95_bits']:.3f}, "
        f"excess={metrics['aic_excess_bits']:.3f}, p={metrics['aic_p_value']:.4f}, "
        f"triadic={metrics['aic_triadic_coupled']})."
    )

    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else (
            f"ablation={ablation_ok}, hysteresis={hysteresis_ok}, cmin_gate={cmin_gate_ok}, aic={aic_ok}"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 12 (IDEA-014): Wiki ICE Forest <-> Water Cross-Chain")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp12_photosynthesis_forest_tipping",
        title="Wiki ICE (IDEA-014): Cruce Semilla–Bosque–Clima ↔ Ciclo del Agua",
        ecit_mechanism="Cruce multi-cadena C_min^germ (T5), capacidad contextual K(C) AAS (T37) y sinergia AIC (T39)",
        hypothesis=(
            "Al acoplar la cadena forestal (FOR-N0..N4) con la cadena de Hidratación Global (HYD-N1..N5) "
            "mediante C_min^germ en nivel bajo y reciclaje de humedad FOR-N4→HYD-N5 en nivel macro, "
            "el bucle cruzado sostiene la persistencia forestal en lluvia marginal, exhibe biestabilidad "
            "bosque↔sabana con histéresis, apaga estrictamente la germinación bajo θ≤C_min^germ y satisface T39."
        ),
        falsification_criterion=(
            "FALSIFIED si la ablación del reciclaje reduce F en <= 0.30, si la brecha de histéresis "
            "es <= 0.25, si hay germinación > 0 bajo θ <= C_min^germ, o si el AIC triádico "
            "adimensional no supera el nulo circular (triadic_coupled=False o excess_bits<=0)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
