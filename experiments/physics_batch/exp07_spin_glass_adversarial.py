#!/usr/bin/env python3
"""
Experimento 07 (Antigravity Sweep 01): Búsqueda Adversarial de Límites de PCP
Vidrio de Espín 2D de Edwards–Anderson (±J aleatorio, L ∈ {32, 48}, temple lento y quench).

Objetivo:
  Estresar deliberadamente el Principio de Conservación de Persistencia (PCP: dℛ/dt ≤ 0)
  en un paisaje energético frustrado con abundantes trampas metaestables y ruptura de ergodicidad.

Métricas:
  1. Fracción de pasos con Δℛ_micro(t) > 0 (violaciones puntuales de PCP).
  2. Distribución de tiempos de escape entre valles metaestables (mediana, media, p90, máx).
  3. Proyección macroscópica Φ basada en el solapamiento de Edwards–Anderson q_EA(t)
     (magnetización local promediada en ventana temporal W): cuantifica si Φ rescata o no
     la monotonicidad macroscópica del potencial ℛ_Φ(t) = 1 - q_EA(t).
  4. Contraste de control contra ferromagneto sin frustración (J_ij = +1).
"""

from __future__ import annotations

import argparse
import math
import platform
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from runner_base import run_standardized_experiment

EA_GROUND_STATE_REF = -1.402  # Energía por espín de referencia del estado base 2D ±J

# ---------------------------------------------------------------------------
# Umbrales pre-registrados (anti-sesgo: fijados e impresos ANTES de ejecutar)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "max_pointwise_violation_frac_for_pass": 0.05,  # PCP puntual estricto exige ≤ 5% pasos con Δℛ > 0
    "phi_rescue_violation_ceiling": 0.15,           # Φ se considera rescate efectivo si violaciones ≤ 15%
    "phi_rescue_reduction_factor": 0.50,            # y reduce violaciones al menos a la mitad
    "valley_hamming_escape_threshold": 0.05,        # 5% de espines volteados respecto a referencia del valle
}


def _make_ea_bonds(L: int, rng: np.random.Generator, frustrated: bool = True) -> Tuple[np.ndarray, np.ndarray]:
    if not frustrated:
        return np.ones((L, L), dtype=np.int8), np.ones((L, L), dtype=np.int8)
    jh = rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))
    jv = rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))
    return jh, jv


def _ea_energy_per_spin(spins: np.ndarray, jh: np.ndarray, jv: np.ndarray) -> float:
    right = np.roll(spins, -1, axis=1)
    down = np.roll(spins, -1, axis=0)
    e_tot = -float(np.sum(jh * spins * right + jv * spins * down))
    return e_tot / float(spins.size)


def _ea_metropolis_sweep(
    spins: np.ndarray,
    jh: np.ndarray,
    jv: np.ndarray,
    beta: float,
    even_mask: np.ndarray,
    odd_mask: np.ndarray,
    rng: np.random.Generator,
) -> None:
    p4 = math.exp(-4.0 * beta)
    p8 = math.exp(-8.0 * beta)
    jh_left = np.roll(jh, 1, axis=1)
    jv_up = np.roll(jv, 1, axis=0)
    for mask in (even_mask, odd_mask):
        local_h = (
            jh * np.roll(spins, -1, axis=1)
            + jh_left * np.roll(spins, 1, axis=1)
            + jv * np.roll(spins, -1, axis=0)
            + jv_up * np.roll(spins, 1, axis=0)
        )
        dE = 2 * spins * local_h
        u = rng.random(spins.shape)
        accept = (dE <= 0) | ((dE == 4) & (u < p4)) | ((dE == 8) & (u < p8))
        flip = mask & accept
        spins[flip] = -spins[flip]


def _simulate_protocol(
    L: int,
    protocol: str,
    n_steps: int,
    window_phi: int,
    seed: int,
    frustrated: bool = True,
) -> Dict[str, Any]:
    """
    Ejecuta un protocolo ('quench' a T=0.6 o 'anneal' de T=2.4 -> 0.6) en red L×L.
    Registra:
      - ℛ_micro(t) = 1 + e(t)/|e_ref| (potencial de exceso energético normalizado)
      - q_EA(t) = (1/N) ∑_i ⟨s_i⟩_W² sobre ventana móvil W -> ℛ_Φ(t) = 1 - q_EA(t)
      - Tiempos de escape entre valles metaestables (distancia de Hamming ≥ δ_H)
    """
    rng = np.random.default_rng(seed)
    idx = np.indices((L, L))
    even_mask = ((idx[0] + idx[1]) % 2) == 0
    odd_mask = ~even_mask

    jh, jv = _make_ea_bonds(L, rng, frustrated=frustrated)
    spins = rng.choice(np.array([-1, 1], dtype=np.int8), size=(L, L))

    if protocol == "quench":
        temps = np.full(n_steps, 0.60, dtype=np.float64)
    elif protocol == "anneal":
        # Temple lento en primera mitad, meseta vidriosa T=0.60 en segunda mitad
        n_cool = n_steps // 2
        t_cool = np.geomspace(2.40, 0.60, n_cool)
        t_hold = np.full(n_steps - n_cool, 0.60, dtype=np.float64)
        temps = np.concatenate([t_cool, t_hold])
    else:
        raise ValueError(f"Protocolo desconocido: {protocol}")

    e_ref = abs(EA_GROUND_STATE_REF) if frustrated else 2.0
    e_traj = np.empty(n_steps, dtype=np.float64)
    r_micro = np.empty(n_steps, dtype=np.float64)
    q_ea = np.empty(n_steps, dtype=np.float64)

    # Buffer circular para ventana móvil W del solapamiento Edwards-Anderson q_EA
    buf = np.zeros((window_phi, L, L), dtype=np.float32)
    running_sum = np.zeros((L, L), dtype=np.float32)

    # Seguimiento de escapes de valles metaestables (basado en configuración promediada en ventana
    # para filtrar espines "rattlers" con campo local h_i=0 en ±J y medir saltos reales de valle)
    valley_ref: np.ndarray | None = None
    last_escape_step = 0
    escape_times: List[int] = []
    hamming_thr = THRESHOLDS["valley_hamming_escape_threshold"]

    for t in range(n_steps):
        beta = 1.0 / float(temps[t])
        _ea_metropolis_sweep(spins, jh, jv, beta, even_mask, odd_mask, rng)

        e_val = _ea_energy_per_spin(spins, jh, jv)
        e_traj[t] = e_val
        r_micro[t] = max(0.0, 1.0 + e_val / e_ref)

        slot = t % window_phi
        if t >= window_phi:
            running_sum -= buf[slot]
        buf[slot] = spins
        running_sum += spins
        denom = float(min(t + 1, window_phi))
        local_m = running_sum / denom
        q_ea[t] = float(np.mean(local_m * local_m))

        # Detectar escape de valle metaestable (solo en régimen frío T <= 0.85 tras llenar ventana)
        if temps[t] <= 0.85 and t >= window_phi:
            coarse_sign = np.where(local_m >= 0.0, 1, -1).astype(np.int8)
            if valley_ref is None:
                valley_ref = coarse_sign.copy()
                last_escape_step = t
            else:
                hamming = float(np.mean(coarse_sign != valley_ref))
                if hamming >= hamming_thr:
                    escape_times.append(t - last_escape_step)
                    last_escape_step = t
                    valley_ref = coarse_sign.copy()

    # Evaluar violaciones PCP en la fase estacionaria/vidriosa (después de transitorio inicial W)
    start = window_phi
    dR_micro = np.diff(r_micro[start:])
    frac_viol_micro = float(np.mean(dR_micro > 1e-12))

    # Potencial proyectado macroscópico Φ: ℛ_Φ(t) = 1 - q_EA(t)
    r_phi = 1.0 - q_ea
    # Muestrear ℛ_Φ a paso de ventana W/2 para evaluar monotonicidad macroscópica gruesa
    step_phi = max(1, window_phi // 2)
    r_phi_coarse = r_phi[start::step_phi]
    dR_phi_coarse = np.diff(r_phi_coarse)
    frac_viol_phi = float(np.mean(dR_phi_coarse > 1e-12)) if dR_phi_coarse.size > 0 else 0.0

    # Estadísticos de tiempos de escape
    if escape_times:
        esc_arr = np.array(escape_times, dtype=np.float64)
        esc_stats = {
            "n_escapes": int(esc_arr.size),
            "median": round(float(np.median(esc_arr)), 2),
            "mean": round(float(np.mean(esc_arr)), 2),
            "p90": round(float(np.percentile(esc_arr, 90)), 2),
            "max": int(np.max(esc_arr)),
            "tail_ratio_max_over_median": round(float(np.max(esc_arr) / max(float(np.median(esc_arr)), 1.0)), 2),
        }
    else:
        # Sistema completamente congelado en un único valle durante toda la ventana fría
        esc_stats = {
            "n_escapes": 0,
            "median": float(n_steps - last_escape_step),
            "mean": float(n_steps - last_escape_step),
            "p90": float(n_steps - last_escape_step),
            "max": int(n_steps - last_escape_step),
            "tail_ratio_max_over_median": 1.0,
        }

    return {
        "L": L,
        "protocol": protocol,
        "frustrated": frustrated,
        "r_micro": r_micro,
        "r_phi": r_phi,
        "q_ea": q_ea,
        "e_traj": e_traj,
        "escape_times": escape_times,
        "summary": {
            "L": L,
            "protocol": protocol,
            "frustrated": frustrated,
            "e_final": round(float(e_traj[-1]), 4),
            "R_micro_initial": round(float(r_micro[0]), 4),
            "R_micro_final": round(float(r_micro[-1]), 4),
            "frac_pcp_violations_micro": round(frac_viol_micro, 4),
            "q_EA_final": round(float(q_ea[-1]), 4),
            "R_phi_final": round(float(r_phi[-1]), 4),
            "frac_pcp_violations_phi": round(frac_viol_phi, 4),
            "escape_stats": esc_stats,
        },
    }


def plot_spin_glass_results(
    runs: Dict[str, Dict[str, Any]],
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

    # Panel A: Evolución de ℛ_micro(t) (vidrio vs control ferromagnético)
    ax = axes[0, 0]
    for key, color, ls in [
        ("ea_Lmax_quench", "#dc2626", "-"),
        ("ea_Lmax_anneal", "#7c3aed", "-"),
        ("ferro_control_quench", "#059669", "--"),
    ]:
        if key in runs:
            r = runs[key]
            ax.plot(r["r_micro"], ls, lw=1.6, color=color, label=f"{key} (viol={r['summary']['frac_pcp_violations_micro']:.2%})")
    ax.set_title("A. Potencial Microscópico ℛ_micro(t): Vidrio EA vs. Ferromagneto")
    ax.set_xlabel("Barridos Monte Carlo t")
    ax.set_ylabel("ℛ_micro(t)")
    ax.legend(loc="upper right")

    # Panel B: Proyección Macroscópica Φ: q_EA(t) y ℛ_Φ(t) = 1 - q_EA(t)
    ax = axes[0, 1]
    for key, color in [("ea_Lmax_quench", "#dc2626"), ("ea_Lmax_anneal", "#7c3aed"), ("ferro_control_quench", "#059669")]:
        if key in runs:
            r = runs[key]
            ax.plot(r["q_ea"], lw=1.8, color=color, label=f"q_EA ({key}, viol_Φ={r['summary']['frac_pcp_violations_phi']:.2%})")
    ax.set_title("B. Proyección Macroscópica Φ: Solapamiento Edwards–Anderson q_EA(t)")
    ax.set_xlabel("Barridos Monte Carlo t")
    ax.set_ylabel("q_EA(t) ∈ [0, 1]")
    ax.set_ylim(0.0, 1.05)
    ax.legend(loc="lower right")

    # Panel C: Comparativa de fracción de violaciones Δℛ > 0 (micro vs Φ)
    ax = axes[1, 0]
    labels = list(runs.keys())
    micro_v = [runs[k]["summary"]["frac_pcp_violations_micro"] for k in labels]
    phi_v = [runs[k]["summary"]["frac_pcp_violations_phi"] for k in labels]
    x = np.arange(len(labels))
    w = 0.36
    ax.bar(x - w / 2, micro_v, width=w, color="#dc2626", alpha=0.85, label="Δℛ_micro > 0 (puntual)")
    ax.bar(x + w / 2, phi_v, width=w, color="#2563eb", alpha=0.85, label="Δℛ_Φ > 0 (proyección q_EA)")
    ax.axhline(THRESHOLDS["max_pointwise_violation_frac_for_pass"], color="#111827", ls=":", lw=1.4, label="Umbral PCP puntual (5%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=18, ha="right", fontsize=8)
    ax.set_ylabel("Fracción de pasos con Δℛ > 0")
    ax.set_title("C. Mapa de Ruptura de PCP Puntual vs. Proyección Φ")
    ax.legend(loc="upper right")

    # Panel D: Distribución de tiempos de escape entre valles metaestables
    ax = axes[1, 1]
    all_esc = []
    for k, r in runs.items():
        if r["frustrated"] and r["escape_times"]:
            all_esc.extend(r["escape_times"])
    if all_esc:
        ax.hist(all_esc, bins=min(25, max(8, len(all_esc) // 3)), color="#7c3aed", alpha=0.8, edgecolor="white")
        ax.set_xlabel("Tiempo de residencia/escape entre valles (barridos MC)")
        ax.set_ylabel("Frecuencia")
    else:
        ax.text(0.5, 0.5, "Congelamiento total\n(0 escapes > 5% Hamming)", ha="center", va="center", transform=ax.transAxes)
    ax.set_title("D. Distribución de Tiempos de Escape en Valles Metaestables (EA)")

    fig.suptitle(
        "ECIT Exp 07 — Búsqueda Adversarial de Límites de PCP en Vidrio de Espín 2D Edwards–Anderson",
        fontsize=11.8, fontweight="bold", y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def run_experiment(
    fast: bool = False,
    seed: int = 42,
    out_dir: Path = Path("outlet/physics_batch"),
) -> Dict[str, Any]:
    print("=== [exp07_spin_glass_adversarial] UMBRALES PRE-REGISTRADOS (ANTES DE EJECUTAR) ===")
    for k, v in THRESHOLDS.items():
        print(f"  {k}: {v}")

    sizes = [16, 24] if fast else [32, 48]
    n_steps = 220 if fast else 700
    window_phi = 16 if fast else 24

    all_summaries: Dict[str, Any] = {}
    plot_runs: Dict[str, Dict[str, Any]] = {}

    ea_micro_viols: List[float] = []
    ea_phi_viols: List[float] = []

    for idx_L, L in enumerate(sizes):
        for idx_p, proto in enumerate(("quench", "anneal")):
            t0 = time.perf_counter()
            res = _simulate_protocol(
                L=L,
                protocol=proto,
                n_steps=n_steps,
                window_phi=window_phi,
                seed=seed + idx_L * 100 + idx_p * 17,
                frustrated=True,
            )
            dt = round(time.perf_counter() - t0, 2)
            res["summary"]["elapsed_seconds"] = dt
            key = f"ea_L{L}_{proto}"
            all_summaries[key] = res["summary"]
            ea_micro_viols.append(res["summary"]["frac_pcp_violations_micro"])
            ea_phi_viols.append(res["summary"]["frac_pcp_violations_phi"])

            if L == sizes[-1]:
                plot_runs[f"ea_Lmax_{proto}"] = res
            else:
                plot_runs[key] = res

            s = res["summary"]
            print(
                f"  [{key:<15s}, {dt:>4.2f}s] e_fin={s['e_final']:.4f} | "
                f"viol_micro={s['frac_pcp_violations_micro']:.2%} | "
                f"viol_Φ(q_EA)={s['frac_pcp_violations_phi']:.2%} | "
                f"q_EA={s['q_EA_final']:.3f} | escapes={s['escape_stats']['n_escapes']} (max={s['escape_stats']['max']})"
            )

    # Control no frustrado (ferromagneto J_ij = +1) al mayor L
    ctrl = _simulate_protocol(
        L=sizes[-1],
        protocol="quench",
        n_steps=n_steps,
        window_phi=window_phi,
        seed=seed + 999,
        frustrated=False,
    )
    all_summaries["ferro_control_quench"] = ctrl["summary"]
    plot_runs["ferro_control_quench"] = ctrl
    print(
        f"  [ferro_control  ] e_fin={ctrl['summary']['e_final']:.4f} | "
        f"viol_micro={ctrl['summary']['frac_pcp_violations_micro']:.2%} | "
        f"viol_Φ(q_EA)={ctrl['summary']['frac_pcp_violations_phi']:.2%} | "
        f"q_EA={ctrl['summary']['q_EA_final']:.3f}"
    )

    mean_viol_micro = float(np.mean(ea_micro_viols))
    mean_viol_phi = float(np.mean(ea_phi_viols))

    strict_pointwise_pcp_holds = all(
        v <= THRESHOLDS["max_pointwise_violation_frac_for_pass"] for v in ea_micro_viols
    )
    phi_rescues_macro = (
        mean_viol_phi <= THRESHOLDS["phi_rescue_violation_ceiling"]
        and mean_viol_phi <= THRESHOLDS["phi_rescue_reduction_factor"] * max(mean_viol_micro, 1e-9)
    )

    # Veredicto honesto: se espera FALSIFIED en PCP puntual bajo frustración vidriosa
    status = "PASS" if strict_pointwise_pcp_holds else "FALSIFIED"

    fig_path = out_dir / "figures" / "exp07_spin_glass_adversarial.png"
    plot_spin_glass_results(plot_runs, out_png=fig_path)

    return {
        "status": status,
        "summary": (
            f"Vidrio EA 2D (L={sizes}, quench+anneal): PCP puntual ROTO con {mean_viol_micro:.1%} de pasos "
            f"Δℛ_micro>0 (umbral ≤5%); proyección Φ(q_EA) registra {mean_viol_phi:.1%} violaciones "
            f"({'rescata monotonicidad macro' if phi_rescues_macro else 'rescate parcial/insuficiente'}); "
            f"control ferromagnético={ctrl['summary']['frac_pcp_violations_micro']:.1%}."
        ),
        "failure_mode": "" if status == "PASS" else (
            f"Ruptura esperada de PCP puntual en régimen vidrioso frustrado (±J): promedio {mean_viol_micro:.1%} "
            f"pasos con Δℛ_micro>0 por activación térmica sobre barreras metaestables. "
            f"Proyección Φ(q_EA): violaciones={mean_viol_phi:.1%} (phi_rescues_macro={phi_rescues_macro})."
        ),
        "metrics": {
            "mode": "fast" if fast else "full",
            "hardware": {"processor": platform.processor(), "python": platform.python_version()},
            "sizes": sizes,
            "n_steps": n_steps,
            "window_phi": window_phi,
            "thresholds": THRESHOLDS,
            "mean_frac_violations_micro_ea": round(mean_viol_micro, 4),
            "mean_frac_violations_phi_ea": round(mean_viol_phi, 4),
            "phi_rescues_macro_monotonicity": phi_rescues_macro,
            "strict_pointwise_pcp_holds": strict_pointwise_pcp_holds,
            "runs": all_summaries,
            "figure": str(fig_path.as_posix()),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 07: Spin Glass 2D Edwards-Anderson Adversarial PCP")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI (< 5s)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp07_spin_glass_adversarial",
        title="Búsqueda Adversarial de Límites de PCP en Vidrio de Espín 2D Edwards–Anderson (±J)",
        ecit_mechanism="PCP (dℛ/dt ≤ 0) + Proyección Macroscópica Φ (solapamiento q_EA)",
        hypothesis=(
            "En un vidrio de espín 2D Edwards–Anderson (±J, L=32,48), el PCP puntual estricto (Δℛ_micro ≤ 0) "
            "se rompe por trampas metaestables y activación térmica; se mide si la proyección macroscópica Φ "
            "vía solapamiento q_EA rescata monotonicidad."
        ),
        falsification_criterion=(
            "FALSIFIED (esperado en régimen vidrioso puntual) si la fracción de pasos con Δℛ_micro(t) > 0 "
            "supera el 5% en cualquiera de los protocolos frustrados."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source="antigravity",
    )


if __name__ == "__main__":
    main()
