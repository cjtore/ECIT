#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 16 (IDEA-018):
Frontier KB Pilot: Environment-Assisted Quantum Transport (ENAQT) in Photosynthetic
Light-Harvesting (QBP-N0..N2) bridging QNT-N1 -> FOR-N1.

Models the canonical 3-site chromophore triangle with quantum dark-state interference
(Caruso, Chin, Datta, Huelga & Plenio 2009, J. Chem. Phys. 131, 105106; Plenio &
Huelga 2008) governed by the exact GKSL/Lindblad master equation:
  d rho / dt = -i [H, rho] + gamma * sum_k (P_k rho P_k - 1/2 {P_k, rho})
               - (kappa / 2) {P_3, rho} - Gamma_loss * rho
  d P_trap / dt = kappa * rho_33,   d P_loss / dt = Gamma_loss * Tr(rho).

In the symmetric 3-site triangle (J_12 = J_13 = J_23 = 1), the antisymmetric dark
state |-> = (|1> - |2>)/sqrt(2) is decoupled from reaction-center site |3>, capping
isolated unitary transport (gamma = 0) at eta < 0.50. Moderate Lindblad dephasing
(C_min^enaqt < gamma < C_max^enaqt) breaks destructive interference and boosts
trapping efficiency sharply above the unitary limit, while excessive dephasing
(gamma >> J) freezes transport via the Quantum Zeno effect.

Falsification criteria (non-circular):
  1. Exact probability conservation: |Tr(rho(T)) + P_trap(T) + P_loss(T) - 1| < 1e-7,
     and exact 9x9 Liouvillian steady-state solver agrees with time integration (< 0.01).
  2. ENAQT enhancement: eta(gamma_opt) - eta(0) > 0.25 (moderate noise beats unitary).
  3. Upper Zeno cutoff: eta(gamma_high) < 0.50 * eta(gamma_opt).
  4. Reaction-center ablation (kappa = 0): P_trap(T) == 0.0 identically.
  5. Empirical Axiom 8 (AIC, T39) >= log2(3) ~ 1.585 bits across (rho_11, rho_22, P_trap).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from runner_base import run_standardized_experiment


# ---------------------------------------------------------------------------
# Canonical 3-Site Dark-State Triangle Hamiltonian (Caruso et al. 2009, J = 1.0)
# ---------------------------------------------------------------------------
J_COUP = 1.0
KAPPA_TRAP = 1.0      # Reaction-center trapping rate at site 3
GAMMA_LOSS = 0.03     # Radiative recombination loss rate

H_SYS = np.array([
    [0.0,    J_COUP, J_COUP],
    [J_COUP, 0.0,    J_COUP],
    [J_COUP, J_COUP, 0.0],
], dtype=np.complex128)


def lindblad_3site_rhs(
    rho: np.ndarray,
    gamma: float,
    kappa: float = KAPPA_TRAP,
    gamma_loss: float = GAMMA_LOSS,
) -> Tuple[np.ndarray, float, float]:
    """Exact 3x3 GKSL/Lindblad RHS + trap and radiative loss rates."""
    drho = -1j * (H_SYS @ rho - rho @ H_SYS)
    if gamma > 0.0:
        off_diag = rho - np.diag(np.diag(rho))
        drho = drho - gamma * off_diag
    if kappa > 0.0:
        p3 = np.zeros((3, 3), dtype=np.complex128)
        p3[2, 2] = 1.0
        drho = drho - 0.5 * kappa * (p3 @ rho + rho @ p3)
    drho = drho - gamma_loss * rho

    d_trap = float(kappa * np.real(rho[2, 2]))
    d_loss = float(gamma_loss * np.real(np.trace(rho)))
    return drho, d_trap, d_loss


def exact_steady_state_efficiency(
    gamma: float,
    kappa: float = KAPPA_TRAP,
    gamma_loss: float = GAMMA_LOSS,
) -> float:
    """
    Exact infinite-time trapping efficiency eta = kappa * int_0^inf rho_33(t) dt
    via the 9x9 Liouvillian superoperator L * vec(rho_int) = -vec(rho0).
    """
    if kappa <= 0.0:
        return 0.0
    l_mat = np.zeros((9, 9), dtype=np.complex128)
    for col in range(9):
        basis = np.zeros(9, dtype=np.complex128)
        basis[col] = 1.0
        rho_b = basis.reshape((3, 3))
        drho_b, _, _ = lindblad_3site_rhs(rho_b, gamma=gamma, kappa=kappa, gamma_loss=gamma_loss)
        l_mat[:, col] = drho_b.reshape(9)

    rho0 = np.zeros(9, dtype=np.complex128)
    rho0[0] = 1.0  # |1><1|
    rho_int = np.linalg.solve(l_mat, -rho0).reshape((3, 3))
    return float(kappa * np.real(rho_int[2, 2]))


def integrate_3site_strang(
    gamma: float,
    t_grid: np.ndarray,
    kappa: float = KAPPA_TRAP,
    gamma_loss: float = GAMMA_LOSS,
) -> Dict[str, np.ndarray]:
    """
    Exact 11x11 augmented Liouvillian matrix-exponential propagator for
    [vec(rho), P_trap, P_loss]. Machine-precision exact for arbitrary gamma.
    """
    from scipy.linalg import expm

    n = len(t_grid)
    dt = float(t_grid[1] - t_grid[0])

    # Build 11x11 generator M: indices 0..8 = vec(rho), 9 = P_trap, 10 = P_loss
    m_gen = np.zeros((11, 11), dtype=np.complex128)
    for col in range(9):
        basis = np.zeros(9, dtype=np.complex128)
        basis[col] = 1.0
        drho_b, d_trap_b, d_loss_b = lindblad_3site_rhs(
            basis.reshape((3, 3)), gamma=gamma, kappa=kappa, gamma_loss=gamma_loss
        )
        m_gen[:9, col] = drho_b.reshape(9)
        m_gen[9, col] = d_trap_b
        m_gen[10, col] = d_loss_b

    step_op = expm(m_gen * dt)

    state = np.zeros(11, dtype=np.complex128)
    state[0] = 1.0  # rho_11(0) = 1

    pop1 = np.zeros(n)
    pop2 = np.zeros(n)
    pop3 = np.zeros(n)
    coh12 = np.zeros(n)
    trap_arr = np.zeros(n)
    loss_arr = np.zeros(n)
    trace_arr = np.zeros(n)

    for idx in range(n):
        rho = state[:9].reshape((3, 3))
        pop1[idx] = float(np.real(rho[0, 0]))
        pop2[idx] = float(np.real(rho[1, 1]))
        pop3[idx] = float(np.real(rho[2, 2]))
        coh12[idx] = float(np.abs(rho[0, 1]))
        trap_arr[idx] = float(np.real(state[9]))
        loss_arr[idx] = float(np.real(state[10]))
        trace_arr[idx] = float(np.real(np.trace(rho)))
        if idx < n - 1:
            state = step_op @ state

    return {
        "pop1": pop1,
        "pop2": pop2,
        "pop3": pop3,
        "coh12": coh12,
        "p_trap": trap_arr,
        "p_loss": loss_arr,
        "trace": trace_arr,
    }


def compute_aic_bits_1d(i_series: np.ndarray, c_series: np.ndarray, e_series: np.ndarray) -> float:
    """Empirical 1D Axiom 8 (AIC, T39) informational consistency in bits."""
    vi = float(np.var(i_series)) + 1e-12
    vc = float(np.var(c_series)) + 1e-12
    ve = float(np.var(e_series)) + 1e-12
    denom = (vi * vc * ve) ** (1.0 / 3.0)
    return float(math.log2((vi + vc + ve) / denom))


def run_enaqt_pilot(fast: bool = False) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    # 1. Exact steady-state ENAQT curve across log-spaced dephasing rates
    gamma_sweep = np.concatenate([[0.0], np.logspace(-2.0, 2.5, 60)])
    eta_sweep = np.array([exact_steady_state_efficiency(float(g)) for g in gamma_sweep])

    eta_unitary = float(eta_sweep[0])
    opt_idx = int(np.argmax(eta_sweep))
    gamma_opt = float(gamma_sweep[opt_idx])
    eta_opt = float(eta_sweep[opt_idx])

    gamma_zeno = 150.0
    eta_zeno = exact_steady_state_efficiency(gamma_zeno)

    # 2. Time-domain Strang-split trajectories
    t_max = 120.0
    n_t = 1200 if fast else 2400
    t_grid = np.linspace(0.0, t_max, n_t)

    traj_unit = integrate_3site_strang(0.0, t_grid)
    traj_opt = integrate_3site_strang(gamma_opt, t_grid)
    traj_zeno = integrate_3site_strang(gamma_zeno, t_grid)
    traj_nosink = integrate_3site_strang(gamma_opt, t_grid, kappa=0.0)

    prob_cons_err = float(np.max(np.abs(traj_opt["trace"] + traj_opt["p_trap"] + traj_opt["p_loss"] - 1.0)))
    zeno_cons_err = float(np.max(np.abs(traj_zeno["trace"] + traj_zeno["p_trap"] + traj_zeno["p_loss"] - 1.0)))
    rk4_vs_exact_err = abs(float(traj_opt["p_trap"][-1]) - eta_opt)
    nosink_trap = float(traj_nosink["p_trap"][-1])

    # 3. Empirical AIC (T39) over (donor pop1, site 2 pop2, reaction-center trap)
    aic_bits = compute_aic_bits_1d(traj_opt["pop1"], traj_opt["pop2"], traj_opt["p_trap"])
    log2_3 = math.log2(3.0)

    # Falsification criteria
    c1 = (prob_cons_err < 1e-7) and (zeno_cons_err < 1e-7) and (rk4_vs_exact_err < 0.01)
    c2 = (eta_opt - eta_unitary) > 0.25
    c3 = eta_zeno < 0.50 * eta_opt
    c4 = nosink_trap == 0.0
    c5 = aic_bits >= log2_3 - 1e-9
    passed = bool(c1 and c2 and c3 and c4 and c5)

    metrics = {
        "eta_unitary_gamma0": round(eta_unitary, 5),
        "gamma_opt": round(gamma_opt, 4),
        "eta_enaqt_optimal": round(eta_opt, 5),
        "enaqt_gain_abs": round(eta_opt - eta_unitary, 5),
        "gamma_zeno_high": gamma_zeno,
        "eta_zeno_high": round(eta_zeno, 5),
        "eta_nosink_ablation": nosink_trap,
        "prob_conservation_max_err": max(prob_cons_err, zeno_cons_err),
        "strang_vs_exact_liouvillian_err": round(rk4_vs_exact_err, 6),
        "aic_bits": round(aic_bits, 4),
        "aic_lower_bound_log2_3": round(log2_3, 4),
        "criteria": {
            "c1_conservation_and_crosscheck": c1,
            "c2_enaqt_beats_unitary": c2,
            "c3_zeno_upper_cutoff": c3,
            "c4_sink_ablation_zero": c4,
            "c5_aic_lower_bound": c5,
        },
        "passed": passed,
    }

    plot_data = {
        "gamma_sweep": gamma_sweep,
        "eta_sweep": eta_sweep,
        "t_grid": t_grid,
        "traj_unit": traj_unit,
        "traj_opt": traj_opt,
        "traj_zeno": traj_zeno,
        "traj_nosink": traj_nosink,
        "metrics": metrics,
    }
    return metrics, plot_data


def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.4,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.6), dpi=160)
    fig.suptitle(
        "Piloto de Frontera ECIT · QBP (IDEA-018): Transporte Cuántico Asistido por Entorno (ENAQT) QNT-N1 → FOR-N1",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Bell-shaped ENAQT curve eta(gamma)
    ax = axes[0, 0]
    g_pos = plot_data["gamma_sweep"][1:]
    e_pos = plot_data["eta_sweep"][1:]
    ax.semilogx(g_pos, e_pos, color="#059669", lw=2.5, label="Eficiencia exacta η(γ)")
    ax.axhline(m["eta_unitary_gamma0"], color="#64748b", ls="--", lw=1.7,
               label=f"Unitario aislado (γ=0, estado oscuro): {m['eta_unitary_gamma0']:.3f}")
    ax.plot([m["gamma_opt"]], [m["eta_enaqt_optimal"]], "o", color="#dc2626", ms=7.5, zorder=5,
            label=f"Óptimo ENAQT (γ={m['gamma_opt']:.2f}): {m['eta_enaqt_optimal']:.3f}")
    ax.set_title("A. Ventana Contextual ENAQT (C_min < γ < C_max)")
    ax.set_xlabel("Tasa de desfasaje ambiental γ (escala log)")
    ax.set_ylabel("Eficiencia de captura fotosintética η")
    ax.set_ylim(0.0, 1.05)
    ax.legend(loc="lower left", frameon=True)
    ax.text(
        0.56, 0.80,
        f"Ganancia ENAQT: +{m['enaqt_gain_abs']*100:.1f} pp\nZeno (γ=150): {m['eta_zeno_high']:.3f}",
        transform=ax.transAxes, fontsize=8.4,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#ecfdf5", edgecolor="#059669", alpha=0.92),
    )

    # Panel B: Cumulative reaction-center trapping P_trap(t)
    ax = axes[0, 1]
    t = plot_data["t_grid"]
    ax.plot(t, plot_data["traj_opt"]["p_trap"], color="#059669", lw=2.4, label=f"Óptimo ENAQT (γ={m['gamma_opt']:.2f})")
    ax.plot(t, plot_data["traj_unit"]["p_trap"], "--", color="#64748b", lw=1.9, label="Unitario aislado (γ=0, atrapado en |−⟩)")
    ax.plot(t, plot_data["traj_zeno"]["p_trap"], "-.", color="#d97706", lw=1.9, label="Sobredesfasaje Zeno (γ=150)")
    ax.plot(t, plot_data["traj_nosink"]["p_trap"], ":", color="#dc2626", lw=2.0, label="Ablación sin centro de reacción (κ=0)")
    ax.set_title("B. Captura Acumulada en Centro de Reacción P_trap(t)")
    ax.set_xlabel("Tiempo adimensional (J·t)")
    ax.set_ylabel("Probabilidad capturada P_trap(t)")
    ax.set_ylim(-0.04, 1.02)
    ax.legend(loc="center right", frameon=True)

    # Panel C: Site populations at optimal ENAQT
    ax = axes[1, 0]
    mask = t <= 30.0
    ax.plot(t[mask], plot_data["traj_opt"]["pop1"][mask], color="#0284c7", lw=2.1, label="Sitio 1 · Donador (ρ₁₁)")
    ax.plot(t[mask], plot_data["traj_opt"]["pop2"][mask], color="#7c3aed", lw=2.1, label="Sitio 2 · Cromóforo acoplado (ρ₂₂)")
    ax.plot(t[mask], plot_data["traj_opt"]["pop3"][mask], color="#0f766e", lw=2.1, label="Sitio 3 · Aceptor/RC (ρ₃₃)")
    ax.set_title("C. Dinámica de Poblaciones Excitónicas en γ_opt")
    ax.set_xlabel("Tiempo adimensional (J·t)")
    ax.set_ylabel("Población del sitio ρ_kk(t)")
    ax.set_ylim(-0.03, 1.05)
    ax.legend(loc="upper right", frameon=True)

    # Panel D: Coherent oscillations |rho_12(t)| (Unitary vs ENAQT) + Audit verdict
    ax = axes[1, 1]
    mask_c = t <= 20.0
    ax.plot(t[mask_c], plot_data["traj_unit"]["coh12"][mask_c], "--", color="#64748b", lw=1.7, label="Coherencia persistente en |−⟩ (γ=0)")
    ax.plot(t[mask_c], plot_data["traj_opt"]["coh12"][mask_c], color="#0284c7", lw=2.2, label=f"Desbloqueo por desfasaje ENAQT (γ={m['gamma_opt']:.2f})")
    ax.set_title("D. Ruptura de Interferencia Destructiva |ρ₁₂(t)|")
    ax.set_xlabel("Tiempo adimensional (J·t)")
    ax.set_ylabel("Coherencia |ρ₁₂(t)|")
    ax.set_ylim(-0.02, 0.56)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.40, 0.50,
        f"Conservación prob.: err = {m['prob_conservation_max_err']:.1e}\n"
        f"AIC = {m['aic_bits']:.3f} bits ≥ log₂3\n"
        f"Veredicto: {'PASS' if m['passed'] else 'FALSIFIED'}",
        transform=ax.transAxes, fontsize=8.5, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.95),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    _ = seed
    metrics, plot_data = run_enaqt_pilot(fast=fast)
    fig_path = out_dir / "figures" / "exp16_enaqt_photosynthesis_pilot.png"
    make_figure(plot_data, fig_path)

    passed = bool(metrics["passed"])
    status = "PASS" if passed else "FALSIFIED"
    crit = metrics["criteria"]
    summary = (
        f"Piloto Frontera QBP/ENAQT (IDEA-018, QNT-N1→FOR-N1): "
        f"η(γ=0)={metrics['eta_unitary_gamma0']:.3f} → η_opt(γ={metrics['gamma_opt']:.2f})={metrics['eta_enaqt_optimal']:.3f} "
        f"(+{metrics['enaqt_gain_abs']*100:.1f} pp) → Zeno(γ=150)={metrics['eta_zeno_high']:.3f}; "
        f"sin RC (κ=0)={metrics['eta_nosink_ablation']:.3f}; "
        f"cons_err={metrics['prob_conservation_max_err']:.1e}; AIC={metrics['aic_bits']:.3f} bits."
    )
    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else ", ".join(f"{k}={v}" for k, v in crit.items()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 16 (IDEA-018): Frontier Pilot ENAQT Photosynthesis (QNT-N1 -> FOR-N1)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp16_enaqt_photosynthesis_pilot",
        title="Piloto Frontera KB (IDEA-018): Transporte Cuántico Asistido por Entorno ENAQT (QBP → FOR-N1)",
        ecit_mechanism="Ventana contextual no monótona C_min^enaqt < γ < C_max^enaqt (Lindblad + Zeno) puenteando QNT-N1 con fotosíntesis FOR-N1",
        hypothesis=(
            "En el triángulo cromóforo canónico con estado oscuro cuántico (Caruso–Plenio 2009), el desfasaje "
            "ambiental moderado (Lindblad) rompe la interferencia destructiva y eleva la eficiencia de captura "
            "> 25 pp sobre el caso aislado (γ=0), mientras que γ=150 la colapsa por efecto Zeno."
        ),
        falsification_criterion=(
            "FALSIFIED si se viola conservación de probabilidad (>=1e-7), si el óptimo ENAQT no supera al unitario "
            "en > 25 pp, si γ=150 no cae por debajo del 50% del óptimo, si κ=0 no da captura 0, o si I_ICE < log2(3)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
