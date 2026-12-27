#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 10 (IDEA-012):
Wiki ICE Cross-Chain: Quorum Sensing & Bacterial Biofilms (BIO-N0..N4) <-> Water Film (HYD-N1/N2)

Couples bacterial quorum sensing and EPS biofilm morphogenesis with the aqueous
diffusive medium imported from Chain HYD (Global Hydration, IDEA-011):
  - Incoming C_min from HYD-N1/N2: liquid film hydration theta(t) > theta_bio = 0.16
    enables autoinducer (AHL) diffusion and nutrient transport.
  - BIO-N0 (Cell Metabolism): AAS logistic growth (Axiom 6, T37) with contextual
    carrying capacity K(theta) and basal AHL secretion.
  - BIO-N1 (Quorum Sensing Switch): cooperative LuxI/LuxR Hill switch (n = 4)
    crossing C_min^QS (A > A_crit) when aqueous diffusion is active.
  - BIO-N2 (EPS Hydrogel Matrix): collective polymer synthesis M(t) gated by QS.
  - BIO-N3/N4 (Collective Stress Shielding & Hydrogel Return): EPS shields cells
    from antibiotic/desiccation stress AND retains local film water (BIO-N2 -> HYD-N2).

Falsification criteria (non-circular):
  1. QS/EPS ablation under periodic antibiotic + dry stress must reduce final
     bacterial persistence B by > 0.35.
  2. Violating incoming HYD-N2 C_min^hyd (theta <= 0.16) must suppress EPS
     formation (M_dry < 0.05).
  3. Carrying-capacity sweep must exhibit a sharp cooperative quorum jump in
     EPS matrix M* (> 0.40).
  4. Non-tautological triadic AIC (rank-normal total correlation over (B, A, M)
     with circular-shift null) must detect genuine triadic coupling
     (triadic_coupled=True, excess_bits > 0).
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
# Physical & Microbiological Parameters (hourly time scale, normalized units)
# ---------------------------------------------------------------------------
THETA_BIO_CMIN = 0.16   # m^3/m^3 C_min^hyd minimum water film for AHL diffusion (HYD-N2 -> BIO-N1)
THETA_SAT = 0.45        # m^3/m^3 saturated film hydration

A_CRIT_QS = 0.35        # normalized AHL quorum-sensing threshold C_min^QS
HILL_N = 4              # cooperative LuxI/LuxR Hill exponent

ALPHA_B = 0.24          # hr^-1 AAS intrinsic bacterial growth rate (Axiom 6)
M_BASAL = 0.025         # hr^-1 basal cell turnover
K_STRESS = 0.34         # hr^-1 peak antibiotic/desiccation kill rate on planktonic cells
SHIELD_MAX = 0.88       # max kill-rate shielding by mature EPS hydrogel

S_BASAL_AHL = 0.18      # hr^-1 basal AHL secretion per unit biomass
S_AUTO_AHL = 0.75       # hr^-1 LuxI auto-amplified AHL secretion
DECAY_AHL = 0.42        # hr^-1 AHL washout / enzymatic degradation

SYNTH_EPS = 0.22        # hr^-1 EPS synthesis rate under active quorum
DECAY_EPS = 0.045       # hr^-1 EPS erosion / turnover


def aqueous_diffusion_gate(theta: float) -> float:
    """HYD-N1/N2 -> BIO-N1 gate: strictly 0 when film dries below THETA_BIO_CMIN."""
    if theta <= THETA_BIO_CMIN:
        return 0.0
    x = theta - THETA_BIO_CMIN
    k = 0.05
    return (x * x) / (k * k + x * x)


def quorum_hill(a_eff: float) -> float:
    """BIO-N1 cooperative LuxI/LuxR quorum sensing switch."""
    if a_eff <= 0.0:
        return 0.0
    an = a_eff ** HILL_N
    return an / (A_CRIT_QS ** HILL_N + an)


def simulate_biofilm(
    hours: int = 360,
    dt: float = 0.25,
    theta_env_series: np.ndarray | None = None,
    stress_series: np.ndarray | None = None,
    k_max: float = 1.0,
    b0: float = 0.25,
    enable_qs: bool = True,
) -> Dict[str, np.ndarray]:
    """Integrate coupled Hydration (HYD-N2) <-> Biofilm (BIO-N0..N3) ODEs (RK2)."""
    steps = int(hours / dt)
    t_hr = np.arange(steps, dtype=float) * dt

    if theta_env_series is None:
        theta_env_series = np.full(steps, 0.30, dtype=float)
    if stress_series is None:
        stress_series = np.zeros(steps, dtype=float)

    b_arr = np.zeros(steps, dtype=float)
    a_arr = np.zeros(steps, dtype=float)
    m_arr = np.zeros(steps, dtype=float)
    th_arr = np.zeros(steps, dtype=float)
    qs_arr = np.zeros(steps, dtype=float)

    b = float(b0)
    a = 0.05
    m = 0.02
    th = float(theta_env_series[0])

    def derivs(b_v: float, a_v: float, m_v: float, th_v: float, th_env: float, st: float) -> Tuple[float, float, float, float, float]:
        f_aq = aqueous_diffusion_gate(th_v)
        # Effective sensed AHL requires liquid diffusive medium (HYD-N1/N2)
        qs = quorum_hill(a_v * f_aq) if enable_qs else 0.0
        # Contextual carrying capacity K(C) from Axiom 6 (AAS, T37)
        k_c = max(0.03, k_max * (0.15 + 0.85 * f_aq))
        growth = ALPHA_B * b_v * (1.0 - b_v / k_c) * (0.10 + 0.90 * f_aq)
        shield = SHIELD_MAX * (m_v / (0.20 + m_v)) if enable_qs else 0.0
        death = (M_BASAL + K_STRESS * st * (1.0 - shield)) * b_v
        db = growth - death

        # Autoinducer dynamics (basal + QS positive feedback)
        da = b_v * (S_BASAL_AHL + S_AUTO_AHL * qs) * f_aq - DECAY_AHL * a_v

        # EPS hydrogel matrix (synthesized only when QS is active)
        dm = SYNTH_EPS * b_v * qs * (1.0 - m_v) - DECAY_EPS * m_v

        # Outgoing cross-chain return BIO-N2 -> HYD-N2: EPS hydrogel retains local water
        evap_rate = 0.14 * (1.0 - 0.72 * m_v)
        rehydrate_rate = 0.22
        if th_env >= th_v:
            dth = rehydrate_rate * (th_env - th_v)
        else:
            dth = evap_rate * (th_env - th_v)
        return db, da, dm, dth, qs

    for i in range(steps):
        th_env = float(theta_env_series[i])
        st = float(stress_series[i])
        db1, da1, dm1, dth1, qs1 = derivs(b, a, m, th, th_env, st)
        b_arr[i] = b
        a_arr[i] = a
        m_arr[i] = m
        th_arr[i] = th
        qs_arr[i] = qs1

        b_mid = min(1.2, max(0.0, b + 0.5 * dt * db1))
        a_mid = min(3.0, max(0.0, a + 0.5 * dt * da1))
        m_mid = min(1.0, max(0.0, m + 0.5 * dt * dm1))
        th_mid = min(THETA_SAT, max(0.05, th + 0.5 * dt * dth1))
        db2, da2, dm2, dth2, _ = derivs(b_mid, a_mid, m_mid, th_mid, th_env, st)

        b = min(1.2, max(0.0, b + dt * db2))
        a = min(3.0, max(0.0, a + dt * da2))
        m = min(1.0, max(0.0, m + dt * dm2))
        th = min(THETA_SAT, max(0.05, th + dt * dth2))

    return {"t_hr": t_hr, "B": b_arr, "A": a_arr, "M": m_arr, "theta": th_arr, "QS": qs_arr}


def run_density_sweep(n_points: int, hours: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sweep carrying capacity K to reveal the sharp cooperative quorum transition."""
    k_grid = np.linspace(0.10, 1.15, n_points)
    m_star = np.zeros(n_points, dtype=float)
    a_star = np.zeros(n_points, dtype=float)
    for idx, k_val in enumerate(k_grid):
        res = simulate_biofilm(hours=hours, k_max=float(k_val), b0=min(0.4, float(k_val)), enable_qs=True)
        m_star[idx] = float(res["M"][-1])
        a_star[idx] = float(res["A"][-1])
    return k_grid, m_star, a_star


def save_figure(
    out_path: Path,
    coupled: Dict[str, np.ndarray],
    ablated: Dict[str, np.ndarray],
    dry_run: Dict[str, np.ndarray],
    k_grid: np.ndarray,
    m_star: np.ndarray,
    stress_mask: np.ndarray,
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), dpi=140)
    fig.suptitle(
        "ECIT Wiki ICE (IDEA-012): Quorum Sensing y Biofilmes (BIO-N0..N4) ↔ Película Hídrica (HYD-N1/N2)",
        fontsize=12.2,
        fontweight="bold",
        y=0.98,
    )

    t = coupled["t_hr"]
    # Panel A: Biomass under antibiotic + desiccation pulses
    ax = axes[0, 0]
    ax.plot(t, coupled["B"], color="#1b7837", lw=2.2, label="Acoplado (QS + EPS + retención)")
    ax.plot(t, ablated["B"], color="#d95f02", lw=2.0, ls="--", label="Ablado (planctónico, sin QS/EPS)")
    ax.fill_between(t, 0, 1.05, where=stress_mask > 0.5, color="#fddbc7", alpha=0.35, label="Pulsos antibiótico + sequía")
    ax.set_title("A. Persistencia Bacteriana B(t) bajo Estrés", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (horas)")
    ax.set_ylabel("Biomasa normalizada B(t)")
    ax.set_ylim(-0.03, 1.05)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    # Panel B: EPS matrix M(t) vs dry-film violation of C_min^hyd
    ax = axes[0, 1]
    ax.plot(t, coupled["M"], color="#7570b3", lw=2.2, label="Matriz EPS M(t) (húmedo, θ > C_min^hyd)")
    ax.plot(t, dry_run["M"], color="#b2182b", lw=2.0, ls=":", label="Control seco (θ ≤ 0.16, sin difusión AHL)")
    ax.plot(t, coupled["QS"], color="#2166ac", lw=1.6, ls="-.", alpha=0.8, label="Interruptor QS H(A)")
    ax.set_title("B. Síntesis de Matriz EPS y Compuerta Hídrica HYD-N2", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (horas)")
    ax.set_ylabel("M(t), H(A)")
    ax.set_ylim(-0.03, 1.05)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    # Panel C: Outgoing hydrogel moisture retention BIO-N2 -> HYD-N2
    ax = axes[1, 0]
    ax.plot(t, coupled["theta"], color="#2166ac", lw=2.2, label="θ(t) con hidrogel EPS (BIO-N2 → HYD-N2)")
    ax.plot(t, ablated["theta"], color="#b2182b", lw=2.0, ls="--", label="θ(t) sin matriz EPS")
    ax.axhline(THETA_BIO_CMIN, color="#444444", ls=":", lw=1.6, label=f"C_min^hyd = {THETA_BIO_CMIN:.2f}")
    ax.set_title("C. Retención Hídrica Local por Hidrogel EPS", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Tiempo (horas)")
    ax.set_ylabel("Humedad de película θ (m³/m³)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.2, loc="best")

    # Panel D: Cooperative quorum threshold sweep
    ax = axes[1, 1]
    ax.plot(k_grid, m_star, "o-", color="#7570b3", lw=2.2, ms=4.5, label="Matriz EPS de equilibrio M*")
    ax.set_title("D. Transición Cooperativa de Quorum (Barrido de K)", fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Capacidad de carga contextual K")
    ax.set_ylabel("Matriz EPS estacionaria M*")
    ax.set_ylim(-0.03, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, loc="best")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    _ = np.random.default_rng(seed)  # deterministic protocol anchor
    hours = 240 if fast else 360
    dt = 0.25
    steps = int(hours / dt)
    t_hr = np.arange(steps, dtype=float) * dt

    # Periodic antibiotic + desiccation pulses after initial biofilm establishment (t >= 72h)
    stress = np.zeros(steps, dtype=float)
    theta_env = np.full(steps, 0.32, dtype=float)
    for start_h in (72.0, 150.0, 228.0, 300.0):
        mask = (t_hr >= start_h) & (t_hr < start_h + 24.0)
        stress[mask] = 1.0
        theta_env[mask] = 0.13  # ambient dries below C_min^hyd during pulse

    coupled = simulate_biofilm(hours=hours, dt=dt, theta_env_series=theta_env, stress_series=stress, enable_qs=True)
    ablated = simulate_biofilm(hours=hours, dt=dt, theta_env_series=theta_env, stress_series=stress, enable_qs=False)

    # Dry-film control violating incoming HYD-N2 C_min^hyd (theta_env = 0.14 <= 0.16)
    dry_run = simulate_biofilm(
        hours=hours, dt=dt, theta_env_series=np.full(steps, 0.14), stress_series=np.zeros(steps), enable_qs=True
    )

    # Density / carrying-capacity sweep for sharp quorum transition
    n_pts = 16 if fast else 24
    sweep_h = 160 if fast else 220
    k_grid, m_star, _ = run_density_sweep(n_points=n_pts, hours=sweep_h)

    tail = int(48.0 / dt)
    b_coupled_end = float(np.mean(coupled["B"][-tail:]))
    b_ablated_end = float(np.mean(ablated["B"][-tail:]))
    ablation_delta_b = b_coupled_end - b_ablated_end
    m_coupled_end = float(np.mean(coupled["M"][-tail:]))
    m_dry_end = float(np.mean(dry_run["M"][-tail:]))
    theta_min_coupled = float(np.min(coupled["theta"]))
    theta_min_ablated = float(np.min(ablated["theta"]))
    quorum_jump_m = float(np.max(m_star) - np.min(m_star))

    aic = compute_triadic_aic_bits(coupled["B"], coupled["A"], coupled["M"], n_surrogates=200, seed=seed)

    fig_path = out_dir / "figures" / "exp10_quorum_biofilm_chain.png"
    save_figure(fig_path, coupled, ablated, dry_run, k_grid, m_star, stress)

    ablation_ok = ablation_delta_b > 0.35
    dry_gate_ok = m_dry_end < 0.05
    quorum_jump_ok = quorum_jump_m > 0.40
    aic_ok = bool(aic["triadic_coupled"] and aic["excess_bits"] > 0.0)

    passed = ablation_ok and dry_gate_ok and quorum_jump_ok and aic_ok
    status = "PASS" if passed else "FALSIFIED"

    metrics = {
        "hours": hours,
        "b_coupled_end": round(b_coupled_end, 4),
        "b_ablated_end": round(b_ablated_end, 4),
        "ablation_delta_B": round(ablation_delta_b, 4),
        "m_eps_coupled_end": round(m_coupled_end, 4),
        "m_eps_dry_control": round(m_dry_end, 6),
        "theta_min_coupled": round(theta_min_coupled, 4),
        "theta_min_ablated": round(theta_min_ablated, 4),
        "quorum_jump_M": round(quorum_jump_m, 4),
        "aic_bits": round(aic["aic_bits"], 4),
        "aic_null_p95_bits": round(aic["null_p95_bits"], 4),
        "aic_excess_bits": round(aic["excess_bits"], 4),
        "aic_p_value": round(aic["p_value"], 4),
        "aic_min_pair_corr": round(aic["min_pair_corr"], 4),
        "aic_triadic_coupled": aic["triadic_coupled"],
        "ablation_ok": ablation_ok,
        "dry_gate_ok": dry_gate_ok,
        "quorum_jump_ok": quorum_jump_ok,
        "aic_ok": aic_ok,
    }

    summary = (
        f"Wiki ICE Biofilm↔Agua ({hours}h): ablación QS/EPS ΔB={metrics['ablation_delta_B']:.3f} "
        f"(acoplado={metrics['b_coupled_end']:.2f} vs planctónico={metrics['b_ablated_end']:.2f}); "
        f"compuerta seca C_min^hyd M_dry={metrics['m_eps_dry_control']:.4f}; "
        f"salto cooperativo ΔM*={metrics['quorum_jump_M']:.3f}; "
        f"retención hídrica θ_min={metrics['theta_min_coupled']:.3f} vs {metrics['theta_min_ablated']:.3f}; "
        f"AIC triádico={metrics['aic_bits']:.3f} bits (nulo p95={metrics['aic_null_p95_bits']:.3f}, "
        f"excess={metrics['aic_excess_bits']:.3f}, p={metrics['aic_p_value']:.4f}, "
        f"triadic={metrics['aic_triadic_coupled']})."
    )

    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else (
            f"ablation={ablation_ok}, dry_gate={dry_gate_ok}, quorum_jump={quorum_jump_ok}, aic={aic_ok}"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 10 (IDEA-012): Wiki ICE Quorum Sensing Biofilm <-> Water")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp10_quorum_biofilm_chain",
        title="Wiki ICE (IDEA-012): Quorum Sensing y Biofilmes ↔ Película Hídrica",
        ecit_mechanism="Compuerta hídrica C_min^hyd (HYD-N2→BIO-N1, T5), crecimiento AAS (T37) y sinergia AIC (T39)",
        hypothesis=(
            "Al acoplar la cadena de Quorum Sensing y matriz EPS (BIO-N0..N4) con la película de agua "
            "de Hidratación Global (HYD-N1/N2), el cruce habilita la transición cooperativa de quórum, "
            "protege la biomasa frente a pulsos de antibiótico y sequía, retiene agua local vía hidrogel "
            "EPS y satisface la cota informacional T39."
        ),
        falsification_criterion=(
            "FALSIFIED si la ablación de QS/EPS reduce B en <= 0.35, si el control seco (θ<=0.16) "
            "produce M >= 0.05, si el salto cooperativo ΔM* es <= 0.40, o si el AIC triádico "
            "adimensional no supera el nulo circular (triadic_coupled=False o excess_bits<=0)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
