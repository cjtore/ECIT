#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 11 (IDEA-013):
Wiki ICE Cross-Chain: Dictyostelium discoideum Multicellular Aggregation
(DIC-N0..N4) <-> Water Film (HYD-N1/N2) & Bacterial Prey (BIO-N0)

Simulates 1D spatial Keller-Segel chemotactic aggregation with volume-filling
saturation on a periodic domain (N = 64 sites):
  - Incoming C_min^hyd from HYD-N1/N2: liquid film theta > 0.16 enables cAMP
    diffusion D_c(theta) and chemotactic motility chi(theta).
  - Incoming C_min^starv from BIO-N0: depletion of bacterial prey below 0.25
    switches solitary amoebae (DIC-N0) into cooperative cAMP signaling (DIC-N1).
  - DIC-N2/N3: Keller-Segel chemotaxis aggregates uniform amoebae into a dense
    multicellular mound/slug (rho > rho_agg).
  - DIC-N4: Only cells inside the dense multicellular aggregate differentiate
    into resistant fruiting-body spores surviving prolonged famine.

Falsification criteria (non-circular):
  1. Chemotaxis/cAMP ablation (chi = 0) must collapse spore survival by > 0.40
     and coupled aggregation peak contrast (max rho / mean rho) must exceed 2.5.
  2. Dry-film control (theta <= 0.16, violating HYD-N2 C_min^hyd) must prevent
     aggregation (contrast <= 1.25, spores = 0).
  3. Well-fed control (food > C_min^starv, BIO-N0 abundant) must keep amoebae
     solitary without premature aggregation (contrast <= 1.25).
  4. Non-tautological triadic AIC (rank-normal total correlation over
     (contrast, cAMP, spore fraction) with circular-shift null) must detect
     genuine triadic coupling (triadic_coupled=True, excess_bits > 0).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
EXPERIMENTS_DIR = THIS_DIR.parent
for _p in (THIS_DIR, EXPERIMENTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ecit_metrics import compute_triadic_aic_bits
from runner_base import run_standardized_experiment


# ---------------------------------------------------------------------------
# Physical & Biological Parameters (1D dimensionless spatial grid, hourly scale)
# ---------------------------------------------------------------------------
THETA_HYD_CMIN = 0.16   # HYD-N2 aqueous film threshold for cAMP diffusion & motility
FOOD_STARV_CMIN = 0.25  # BIO-N0 bacterial prey threshold triggering starvation switch

RHO_MAX = 6.5           # volume-filling packing cap in multicellular mound
RHO_AGG_THRESH = 1.8    # local density threshold for mound/fruiting-body sporulation

D_RHO = 0.045           # random amoeba motility diffusion
CHI_MAX = 1.15          # Keller-Segel chemotactic sensitivity
D_CAMP = 0.45           # extracellular cAMP diffusion coefficient
ALPHA_CAMP = 1.6        # cooperative cAMP relay secretion
ALPHA_BASAL = 0.12      # basal starved cAMP secretion
K_CAMP = 0.35           # half-saturation of cAMP relay
GAMMA_CAMP = 0.90       # phosphodiesterase cAMP degradation


def aqueous_gate(theta: float) -> float:
    """HYD-N1/N2 -> DIC-N1/N2 gate: strictly 0 when film dries below THETA_HYD_CMIN."""
    if theta <= THETA_HYD_CMIN:
        return 0.0
    x = theta - THETA_HYD_CMIN
    k = 0.05
    return (x * x) / (k * k + x * x)


def simulate_dictyostelium(
    n_grid: int = 64,
    steps: int = 1800,
    dt: float = 0.05,
    theta: float = 0.30,
    food_initial: float = 0.45,
    replenish_food: bool = False,
    enable_chemotaxis: bool = True,
    seed: int = 42,
) -> Dict[str, Any]:
    """Integrate 1D periodic Keller-Segel + cAMP + bacterial food depletion PDE."""
    rng = np.random.default_rng(seed)
    dx = 1.0
    f_aq = aqueous_gate(theta)

    # Initial near-uniform amoeba population (mean = 1.0) with small spatial seed noise
    rho = 1.0 + 0.04 * np.cos(2.0 * math.pi * np.arange(n_grid) / n_grid) + rng.normal(0.0, 0.015, size=n_grid)
    rho = np.clip(rho, 0.2, 2.0)
    rho = rho / np.mean(rho)

    camp = np.full(n_grid, 0.02, dtype=float)
    food = np.full(n_grid, food_initial, dtype=float)

    t_arr = np.arange(steps, dtype=float) * dt
    contrast_hist = np.zeros(steps, dtype=float)
    camp_hist = np.zeros(steps, dtype=float)
    food_hist = np.zeros(steps, dtype=float)
    spore_hist = np.zeros(steps, dtype=float)

    chi = (CHI_MAX * f_aq) if enable_chemotaxis else 0.0
    d_c = D_CAMP * f_aq
    d_r = D_RHO * (0.15 + 0.85 * f_aq)

    for s in range(steps):
        # Bacterial prey depletion (BIO-N0 -> DIC-N0)
        if replenish_food:
            food[:] = food_initial
        else:
            food = np.maximum(0.0, food - dt * 0.025 * rho * food)

        mean_food = float(np.mean(food))
        starv = max(0.0, 1.0 - mean_food / FOOD_STARV_CMIN)

        # Record observables
        contrast_hist[s] = float(np.max(rho) / max(1e-9, np.mean(rho)))
        camp_hist[s] = float(np.mean(camp))
        food_hist[s] = mean_food
        # Spore fraction: mass located inside dense multicellular mound (rho >= RHO_AGG_THRESH)
        agg_mass = float(np.sum(rho[rho >= RHO_AGG_THRESH]))
        spore_hist[s] = agg_mass / max(1e-9, float(np.sum(rho))) if starv > 0.2 else 0.0

        # Periodic Laplacian for cAMP
        lap_c = (np.roll(camp, -1) - 2.0 * camp + np.roll(camp, 1)) / (dx * dx)
        relay = ALPHA_CAMP * (camp * camp) / (K_CAMP * K_CAMP + camp * camp)
        dc = d_c * lap_c + starv * f_aq * rho * (ALPHA_BASAL + relay) - GAMMA_CAMP * camp

        # Conservative finite-volume flux for Keller-Segel chemotaxis + diffusion
        # Face i+1/2 between cell i and cell i+1
        rho_r = np.roll(rho, -1)
        c_r = np.roll(camp, -1)
        grad_c_face = (c_r - camp) / dx
        # Upwind chemotactic velocity v = chi * starv * grad_c_face
        v_face = chi * starv * grad_c_face
        mob_l = rho * np.maximum(0.0, 1.0 - rho / RHO_MAX)
        mob_r = rho_r * np.maximum(0.0, 1.0 - rho_r / RHO_MAX)
        chemo_flux = np.where(v_face >= 0.0, v_face * mob_l, v_face * mob_r)
        diff_flux = -d_r * (rho_r - rho) / dx
        total_flux = chemo_flux + diff_flux

        drho = -(total_flux - np.roll(total_flux, 1)) / dx

        camp = np.clip(camp + dt * dc, 0.0, 10.0)
        rho = np.clip(rho + dt * drho, 0.0, RHO_MAX)

    return {
        "t": t_arr,
        "x": np.arange(n_grid, dtype=float),
        "rho_final": rho,
        "camp_final": camp,
        "contrast": contrast_hist,
        "camp_mean": camp_hist,
        "food_mean": food_hist,
        "spore_frac": spore_hist,
    }


def save_figure(
    out_path: Path,
    coupled: Dict[str, Any],
    ablated: Dict[str, Any],
    dry_run: Dict[str, Any],
    fed_run: Dict[str, Any],
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), dpi=140)
    fig.suptitle(
        "ECIT Wiki ICE (IDEA-013): Agregación en Dictyostelium (DIC-N0..N4) ↔ Agua (HYD-N2) y Presa (BIO-N0)",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Final spatial mound profile rho(x)
    ax = axes[0, 0]
    ax.plot(coupled["x"], coupled["rho_final"], color="#1b7837", lw=2.3, label="Acoplado (agregado multicelular)")
    ax.plot(ablated["x"], ablated["rho_final"], color="#d95f02", lw=2.0, ls="--", label="Ablado (sin quimiotaxis cAMP)")
    ax.plot(dry_run["x"], dry_run["rho_final"], color="#b2182b", lw=1.8, ls=":", label="Seco (θ ≤ C_min^hyd)")
    ax.axhline(RHO_AGG_THRESH, color="#444444", ls="-.", lw=1.3, label=f"Umbral esporulación ρ = {RHO_AGG_THRESH}")
    ax.set_title("A. Perfil Espacial de Agregación ρ(x) Final", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Posición espacial x (celdas)")
    ax.set_ylabel("Densidad de amebas ρ(x)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0, loc="best")

    # Panel B: Aggregation contrast vs time
    ax = axes[0, 1]
    ax.plot(coupled["t"], coupled["contrast"], color="#1b7837", lw=2.2, label="Acoplado (inanición + agua)")
    ax.plot(ablated["t"], ablated["contrast"], color="#d95f02", lw=2.0, ls="--", label="Ablado (χ = 0)")
    ax.plot(fed_run["t"], fed_run["contrast"], color="#2166ac", lw=2.0, ls="-.", label="Control bien alimentado (BIO-N0 alto)")
    ax.set_title("B. Contraste de Agregación max(ρ)/⟨ρ⟩ en el Tiempo", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (u.a.)")
    ax.set_ylabel("Contraste espacial max(ρ)/⟨ρ⟩")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    # Panel C: Food depletion (BIO-N0) triggering cAMP signaling (DIC-N1)
    ax = axes[1, 0]
    ax.plot(coupled["t"], coupled["food_mean"], color="#e66101", lw=2.2, label="Presa bacteriana BIO-N0")
    ax.axhline(FOOD_STARV_CMIN, color="#444444", ls=":", lw=1.6, label=f"C_min^starv = {FOOD_STARV_CMIN}")
    ax.plot(coupled["t"], coupled["camp_mean"], color="#7570b3", lw=2.2, label="Señal cAMP media (DIC-N1)")
    ax.set_title("C. Agotamiento BIO-N0 y Disparo Cooperativo de cAMP", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (u.a.)")
    ax.set_ylabel("Concentración normalizada")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    # Panel D: Multicellular spore survival fraction (DIC-N4)
    ax = axes[1, 1]
    ax.plot(coupled["t"], coupled["spore_frac"], color="#1b7837", lw=2.3, label="Esporas acopladas (DIC-N4)")
    ax.plot(ablated["t"], ablated["spore_frac"], color="#d95f02", lw=2.0, ls="--", label="Ablado (sin agregación)")
    ax.plot(dry_run["t"], dry_run["spore_frac"], color="#b2182b", lw=1.8, ls=":", label="Seco (sin difusión cAMP)")
    ax.set_title("D. Fracción de Supervivencia en Esporas (DIC-N4)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (u.a.)")
    ax.set_ylabel("Fracción de masa en cuerpo fructífero")
    ax.set_ylim(-0.04, 1.05)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    n_grid = 48 if fast else 64
    steps = 1600 if fast else 1800

    coupled = simulate_dictyostelium(n_grid=n_grid, steps=steps, theta=0.30, enable_chemotaxis=True, seed=seed)
    ablated = simulate_dictyostelium(n_grid=n_grid, steps=steps, theta=0.30, enable_chemotaxis=False, seed=seed)
    dry_run = simulate_dictyostelium(n_grid=n_grid, steps=steps, theta=0.14, enable_chemotaxis=True, seed=seed)
    fed_run = simulate_dictyostelium(n_grid=n_grid, steps=steps, theta=0.30, replenish_food=True, enable_chemotaxis=True, seed=seed)

    contrast_coupled = float(coupled["contrast"][-1])
    contrast_ablated = float(ablated["contrast"][-1])
    contrast_dry = float(dry_run["contrast"][-1])
    contrast_fed = float(fed_run["contrast"][-1])

    spores_coupled = float(coupled["spore_frac"][-1])
    spores_ablated = float(ablated["spore_frac"][-1])
    spores_dry = float(dry_run["spore_frac"][-1])
    spores_fed = float(fed_run["spore_frac"][-1])

    aic = compute_triadic_aic_bits(
        coupled["contrast"], coupled["camp_mean"], coupled["spore_frac"], n_surrogates=200, seed=seed
    )

    fig_path = out_dir / "figures" / "exp11_dictyostelium_multiscale.png"
    save_figure(fig_path, coupled, ablated, dry_run, fed_run)

    ablation_ok = (spores_coupled - spores_ablated > 0.40) and (contrast_coupled > 2.5)
    dry_gate_ok = (contrast_dry <= 1.25) and (spores_dry == 0.0)
    fed_control_ok = (contrast_fed <= 1.25) and (spores_fed == 0.0)
    aic_ok = bool(aic["triadic_coupled"] and aic["excess_bits"] > 0.0)

    passed = ablation_ok and dry_gate_ok and fed_control_ok and aic_ok
    status = "PASS" if passed else "FALSIFIED"

    metrics = {
        "n_grid": n_grid,
        "steps": steps,
        "contrast_coupled": round(contrast_coupled, 4),
        "contrast_ablated": round(contrast_ablated, 4),
        "contrast_dry_control": round(contrast_dry, 4),
        "contrast_well_fed": round(contrast_fed, 4),
        "spores_coupled": round(spores_coupled, 4),
        "spores_ablated": round(spores_ablated, 4),
        "spores_dry_control": round(spores_dry, 4),
        "ablation_delta_spores": round(spores_coupled - spores_ablated, 4),
        "aic_bits": round(aic["aic_bits"], 4),
        "aic_null_p95_bits": round(aic["null_p95_bits"], 4),
        "aic_excess_bits": round(aic["excess_bits"], 4),
        "aic_p_value": round(aic["p_value"], 4),
        "aic_min_pair_corr": round(aic["min_pair_corr"], 4),
        "aic_triadic_coupled": aic["triadic_coupled"],
        "ablation_ok": ablation_ok,
        "dry_gate_ok": dry_gate_ok,
        "fed_control_ok": fed_control_ok,
        "aic_ok": aic_ok,
    }

    summary = (
        f"Wiki ICE Dictyostelium ({n_grid} celdas, {steps} pasos): contraste={metrics['contrast_coupled']:.2f} "
        f"vs ablado={metrics['contrast_ablated']:.2f}; esporas ΔS={metrics['ablation_delta_spores']:.3f} "
        f"(acoplado={metrics['spores_coupled']:.2f} vs ablado={metrics['spores_ablated']:.2f}); "
        f"controles seco={metrics['contrast_dry_control']:.2f} y alimentado={metrics['contrast_well_fed']:.2f}; "
        f"AIC triádico={metrics['aic_bits']:.3f} bits (nulo p95={metrics['aic_null_p95_bits']:.3f}, "
        f"excess={metrics['aic_excess_bits']:.3f}, p={metrics['aic_p_value']:.4f}, "
        f"triadic={metrics['aic_triadic_coupled']})."
    )

    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else (
            f"ablation={ablation_ok}, dry_gate={dry_gate_ok}, fed_control={fed_control_ok}, aic={aic_ok}"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 11 (IDEA-013): Wiki ICE Dictyostelium <-> Water & Prey")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp11_dictyostelium_multiscale",
        title="Wiki ICE (IDEA-013): Agregación Multicelular en Dictyostelium ↔ Agua y Presa Bacteriana",
        ecit_mechanism="Doble compuerta C_min (HYD-N2 hídrico + BIO-N0 inanición, T5), Keller-Segel y sinergia AIC (T39)",
        hypothesis=(
            "Al agotarse la presa bacteriana (BIO-N0 < C_min^starv) sobre película hídrica activa "
            "(HYD-N2 > C_min^hyd), la quimiotaxis cooperativa por cAMP induce agregación multicelular "
            "espontánea (contraste > 2.5) y supervivencia en esporas, mientras que la ablación de "
            "quimiotaxis, la desecación o el alimento abundante suprimen la transición."
        ),
        falsification_criterion=(
            "FALSIFIED si la ablación reduce esporas en <= 0.40 o contraste <= 2.5, si el control seco "
            "o bien alimentado agrega (contraste > 1.25 o esporas > 0), o si el AIC triádico "
            "adimensional no supera el nulo circular (triadic_coupled=False o excess_bits<=0)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
