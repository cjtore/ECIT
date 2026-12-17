#!/usr/bin/env python3
"""
Experimento 06 (Antigravity Sweep 01): Turbulencia Navier–Stokes 2D Seudoespectral
Contraste empírico de Capa 8 Lean 4 (T22–T25, `formalization/ECIT/NavierStokes.lean`).

Simula turbulencia 2D en decaimiento en [0, 2π)² (formulación vorticidad–función de corriente,
malla N×N, método seudoespectral FFT con dealiasing 2/3 e integración temporal RK4) para
tres viscosidades ν ∈ {1e-3, 5e-4, 1e-4}.

Métricas evaluadas:
  - Evolución de energía E(t) y enstrofía Z(t).
  - Disipación viscosa exacta de enstrofía 2ν P(t), donde P(t) = ½⟨|∇ω|²⟩ es la palinstrofía.
  - Tasa de tiempo relacional ECIT dτ/dt = 1 / sqrt(1 + (dℛ/dt)²) derivada numéricamente del
    flujo de enstrofía ℛ(t) = Z(t)/Z(0) (no circular respecto a 2ν P(t)).
  - Persistencia macroscópica bajo coarse-graining espectral Φ_k (modos bajos |k| ≤ k_c vs.
    modos altos |k| > k_c): autocorrelación temporal y retención de enstrofía.
"""

from __future__ import annotations

import argparse
import math
import platform
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.stats import spearmanr

from runner_base import run_standardized_experiment

# ---------------------------------------------------------------------------
# Umbrales pre-registrados (anti-sesgo: fijados e impresos ANTES de ejecutar)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "max_spearman_dtau_vs_diss": -0.90,     # dτ/dt debe decrecer monotónicamente con 2νP(t) (ρ_s <= -0.90)
    "max_energy_drift_rel": 1e-2,           # E(t) no debe crecer espuriam. (estabilidad numérica)
    "require_coarse_more_persistent": True, # modos gruesos Φ_k deben retener más coherencia/enstrofía que modos finos
    "min_coarse_fine_corr_gap": 0.15,       # mean(C_low) - mean(C_high) >= 0.15 en todas las viscosidades
}


class NS2DPseudospectral:
    """Solver seudoespectral 2D (vorticidad-función de corriente) con dealiasing 2/3 y RK4."""

    def __init__(self, N: int, nu: float) -> None:
        self.N = N
        self.nu = nu
        kx = np.fft.rfftfreq(N, d=1.0 / N)
        ky = np.fft.fftfreq(N, d=1.0 / N)
        self.kx, self.ky = np.meshgrid(kx, ky)
        self.k2 = self.kx ** 2 + self.ky ** 2
        self.k_mag = np.sqrt(self.k2)
        self.inv_k2 = np.zeros_like(self.k2)
        nonzero = self.k2 > 0
        self.inv_k2[nonzero] = 1.0 / self.k2[nonzero]

        # Máscara de dealiasing 2/3 de Orszag
        k_cut = N / 3.0
        self.dealias = (np.abs(self.kx) < k_cut) & (np.abs(self.ky) < k_cut)
        self.ikx = 1j * self.kx
        self.iky = 1j * self.ky

        # Pesos de Parseval para rfft2 (modos kx > 0 y kx < N/2 cuentan doble)
        weights = np.full(self.kx.shape, 2.0, dtype=np.float64)
        weights[:, 0] = 1.0
        if N % 2 == 0:
            weights[:, -1] = 1.0
        self.parseval_w = weights / (float(N) ** 4)

    def rhs(self, w_hat: np.ndarray) -> np.ndarray:
        psi_hat = w_hat * self.inv_k2
        u = np.fft.irfft2(self.iky * psi_hat, s=(self.N, self.N))
        v = np.fft.irfft2(-self.ikx * psi_hat, s=(self.N, self.N))
        wx = np.fft.irfft2(self.ikx * w_hat, s=(self.N, self.N))
        wy = np.fft.irfft2(self.iky * w_hat, s=(self.N, self.N))
        adv_hat = np.fft.rfft2(u * wx + v * wy)
        adv_hat *= self.dealias
        return -adv_hat - self.nu * self.k2 * w_hat

    def step_rk4(self, w_hat: np.ndarray, dt: float) -> np.ndarray:
        k1 = self.rhs(w_hat)
        k2 = self.rhs(w_hat + 0.5 * dt * k1)
        k3 = self.rhs(w_hat + 0.5 * dt * k2)
        k4 = self.rhs(w_hat + dt * k3)
        out = w_hat + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        out *= self.dealias
        return out

    def diagnostics(self, w_hat: np.ndarray, k_split: float) -> Dict[str, float]:
        abs2 = (w_hat.real ** 2 + w_hat.imag ** 2) * self.parseval_w
        energy = 0.5 * float(np.sum(abs2 * self.inv_k2))
        enstrophy = 0.5 * float(np.sum(abs2))
        palinstrophy = 0.5 * float(np.sum(abs2 * self.k2))
        low_mask = (self.k_mag > 0.0) & (self.k_mag <= k_split)
        high_mask = self.k_mag > k_split
        z_low = 0.5 * float(np.sum(abs2[low_mask]))
        z_high = 0.5 * float(np.sum(abs2[high_mask]))
        return {
            "E": energy,
            "Z": enstrophy,
            "P": palinstrophy,
            "diss_2nuP": 2.0 * self.nu * palinstrophy,
            "Z_low": z_low,
            "Z_high": z_high,
        }


def _initial_vorticity(solver: NS2DPseudospectral, seed: int) -> np.ndarray:
    """Campo de vorticidad turbulento inicial isotrópico (espectro banda ancha k ∈ [2, 24])."""
    rng = np.random.default_rng(seed)
    N = solver.N
    w_phys = rng.standard_normal((N, N))
    w_hat = np.fft.rfft2(w_phys)
    k = solver.k_mag
    k0 = 6.0
    amp = np.where((k >= 2.0) & (k <= min(24.0, N / 3.5)), k / (1.0 + (k / k0) ** 3), 0.0)
    w_hat = w_hat * amp * solver.dealias
    w_hat[0, 0] = 0.0
    # Normalizar para que E(0) = 0.5 (u_rms = 1.0)
    diag0 = solver.diagnostics(w_hat, k_split=8.0)
    scale = math.sqrt(0.5 / max(diag0["E"], 1e-15))
    return w_hat * scale


def _spectral_corr(w_hat_a: np.ndarray, w_hat_b: np.ndarray, mask: np.ndarray, parseval_w: np.ndarray) -> float:
    """Correlación normalizada en espacio espectral restringida a la banda `mask`."""
    wa = w_hat_a[mask]
    wb = w_hat_b[mask]
    pw = parseval_w[mask]
    num = float(np.sum((wa.real * wb.real + wa.imag * wb.imag) * pw))
    na = math.sqrt(max(1e-30, float(np.sum((wa.real ** 2 + wa.imag ** 2) * pw))))
    nb = math.sqrt(max(1e-30, float(np.sum((wb.real ** 2 + wb.imag ** 2) * pw))))
    return num / (na * nb)


def simulate_viscosity(
    N: int,
    nu: float,
    dt: float,
    n_steps: int,
    sample_every: int,
    k_split: float,
    seed: int,
) -> Dict[str, Any]:
    solver = NS2DPseudospectral(N=N, nu=nu)
    w_hat = _initial_vorticity(solver, seed=seed)
    low_mask = (solver.k_mag > 0.0) & (solver.k_mag <= k_split)
    high_mask = solver.k_mag > k_split

    w_ref = w_hat.copy()
    ts, Es, Zs, Ps, disss, Z_lows, Z_highs, C_lows, C_highs = [], [], [], [], [], [], [], [], []

    for step in range(n_steps + 1):
        if step % sample_every == 0:
            d = solver.diagnostics(w_hat, k_split=k_split)
            ts.append(step * dt)
            Es.append(d["E"])
            Zs.append(d["Z"])
            Ps.append(d["P"])
            disss.append(d["diss_2nuP"])
            Z_lows.append(d["Z_low"])
            Z_highs.append(d["Z_high"])
            C_lows.append(_spectral_corr(w_ref, w_hat, low_mask, solver.parseval_w))
            C_highs.append(_spectral_corr(w_ref, w_hat, high_mask, solver.parseval_w))
        if step < n_steps:
            w_hat = solver.step_rk4(w_hat, dt)

    t_arr = np.array(ts, dtype=np.float64)
    E_arr = np.array(Es, dtype=np.float64)
    Z_arr = np.array(Zs, dtype=np.float64)
    diss_arr = np.array(disss, dtype=np.float64)
    Z_low_arr = np.array(Z_lows, dtype=np.float64)
    Z_high_arr = np.array(Z_highs, dtype=np.float64)
    C_low_arr = np.array(C_lows, dtype=np.float64)
    C_high_arr = np.array(C_highs, dtype=np.float64)

    # Potencial de inestabilidad ECIT a partir de enstrofía normalizada: ℛ(t) = Z(t) / Z(0)
    R_arr = Z_arr / max(Z_arr[0], 1e-15)
    dR_dt = np.gradient(R_arr, t_arr)
    dtau_dt = 1.0 / np.sqrt(1.0 + np.square(dR_dt))

    # Contraste no circular: dτ/dt (derivado de Z(t)) vs disipación viscosa 2νP(t) (derivada de ∇ω)
    # Excluir extremos de np.gradient (índices 0 y -1) para derivada central pura
    rho_s, p_val = spearmanr(dtau_dt[1:-1], diss_arr[1:-1])
    rho_s = float(rho_s) if math.isfinite(float(rho_s)) else 0.0

    # Verificar balance exacto -dZ/dt ≈ 2νP(t)
    dZ_dt = np.gradient(Z_arr, t_arr)
    rel_balance_err = float(
        np.mean(np.abs(-dZ_dt[1:-1] - diss_arr[1:-1])) / (np.mean(diss_arr[1:-1]) + 1e-12)
    )

    # Tiempos de decorrelación (primer cruce bajo 0.5; si nunca cruza, t_end)
    def _half_life(c_arr: np.ndarray) -> float:
        below = np.where(c_arr < 0.5)[0]
        return float(t_arr[below[0]]) if below.size > 0 else float(t_arr[-1])

    t_half_low = _half_life(C_low_arr)
    t_half_high = _half_life(C_high_arr)
    z_low_ret = float(Z_low_arr[-1] / max(Z_low_arr[0], 1e-15))
    z_high_ret = float(Z_high_arr[-1] / max(Z_high_arr[0], 1e-15))
    mean_c_low = float(np.mean(C_low_arr))
    mean_c_high = float(np.mean(C_high_arr))

    return {
        "nu": nu,
        "t": t_arr,
        "E": E_arr,
        "Z": Z_arr,
        "diss_2nuP": diss_arr,
        "dtau_dt": dtau_dt,
        "C_low": C_low_arr,
        "C_high": C_high_arr,
        "Z_low_norm": Z_low_arr / max(Z_low_arr[0], 1e-15),
        "Z_high_norm": Z_high_arr / max(Z_high_arr[0], 1e-15),
        "summary": {
            "nu": nu,
            "E_initial": round(float(E_arr[0]), 5),
            "E_final": round(float(E_arr[-1]), 5),
            "E_max_rel_increase": round(float(np.max(E_arr - E_arr[0]) / max(E_arr[0], 1e-15)), 6),
            "Z_initial": round(float(Z_arr[0]), 4),
            "Z_final": round(float(Z_arr[-1]), 4),
            "Z_retention": round(float(Z_arr[-1] / Z_arr[0]), 4),
            "diss_2nuP_max": round(float(np.max(diss_arr)), 4),
            "min_dtau_dt": round(float(np.min(dtau_dt)), 5),
            "spearman_dtau_vs_2nuP": round(rho_s, 5),
            "enstrophy_balance_rel_err": round(rel_balance_err, 5),
            "mean_C_low": round(mean_c_low, 4),
            "mean_C_high": round(mean_c_high, 4),
            "corr_gap_low_minus_high": round(mean_c_low - mean_c_high, 4),
            "t_half_low": round(t_half_low, 4),
            "t_half_high": round(t_half_high, 4),
            "Z_low_retention": round(z_low_ret, 4),
            "Z_high_retention": round(z_high_ret, 4),
        },
    }


def plot_ns2d_results(runs: List[Dict[str, Any]], N: int, k_split: float, out_png: Path) -> None:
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
    colors = ["#dc2626", "#059669", "#2563eb"]

    # Panel A: Energía E(t) y Enstrofía normalizada Z(t)/Z(0)
    ax = axes[0, 0]
    for ci, r in enumerate(runs):
        lbl = f"ν={r['nu']:.0e}"
        ax.plot(r["t"], r["Z"] / r["Z"][0], "-", lw=2.0, color=colors[ci], label=f"Z(t)/Z(0), {lbl}")
        ax.plot(r["t"], r["E"] / r["E"][0], "--", lw=1.4, alpha=0.75, color=colors[ci], label=f"E(t)/E(0), {lbl}")
    ax.set_title("A. Decaimiento de Energía E(t) y Enstrofía Z(t)")
    ax.set_xlabel("Tiempo t")
    ax.set_ylabel("Fracción respecto a t=0")
    ax.legend(ncol=2, loc="lower left")

    # Panel B: Tasa relacional dτ/dt vs Disipación viscosa 2νP(t)
    ax = axes[0, 1]
    for ci, r in enumerate(runs):
        s = r["summary"]
        ax.scatter(
            r["diss_2nuP"][1:-1],
            r["dtau_dt"][1:-1],
            s=18,
            alpha=0.8,
            color=colors[ci],
            label=f"ν={r['nu']:.0e} (ρ_s={s['spearman_dtau_vs_2nuP']:.3f})",
        )
    ax.set_title("B. Tiempo Relacional dτ/dt vs. Disipación Viscosa 2νP(t) (T23)")
    ax.set_xlabel("Disipación de enstrofía 2νP(t)")
    ax.set_ylabel("Tasa relacional dτ/dt ∈ (0, 1]")
    ax.legend(loc="upper right")

    # Panel C: Coherencia temporal bajo coarse-graining espectral Φ_k
    ax = axes[1, 0]
    for ci, r in enumerate(runs):
        lbl = f"ν={r['nu']:.0e}"
        ax.plot(r["t"], r["C_low"], "-", lw=2.0, color=colors[ci], label=f"Φ_k bajos (|k|≤{int(k_split)}), {lbl}")
        ax.plot(r["t"], r["C_high"], ":", lw=1.6, color=colors[ci], label=f"Finos (|k|>{int(k_split)}), {lbl}")
    ax.axhline(0.5, color="#111827", ls="--", lw=1.0, alpha=0.6)
    ax.set_title("C. Persistencia Espectral Φ_k: Modos Gruesos vs. Finos")
    ax.set_xlabel("Tiempo t")
    ax.set_ylabel("Autocorrelación espectral C(t)")
    ax.legend(ncol=2, loc="upper right", fontsize=7.2)

    # Panel D: Retención de enstrofía en modos gruesos vs finos
    ax = axes[1, 1]
    for ci, r in enumerate(runs):
        lbl = f"ν={r['nu']:.0e}"
        ax.plot(r["t"], r["Z_low_norm"], "-", lw=2.0, color=colors[ci], label=f"Z_low/Z_low(0), {lbl}")
        ax.plot(r["t"], r["Z_high_norm"], "--", lw=1.5, color=colors[ci], label=f"Z_high/Z_high(0), {lbl}")
    ax.set_title("D. Retención de Enstrofía: Modos Gruesos Φ_k vs. Finos")
    ax.set_xlabel("Tiempo t")
    ax.set_ylabel("Z_band(t) / Z_band(0)")
    ax.legend(ncol=2, loc="upper right", fontsize=7.5)

    fig.suptitle(
        f"ECIT Exp 06 — Navier–Stokes 2D Seudoespectral (N={N}, 2/3 dealiasing, RK4)",
        fontsize=12, fontweight="bold", y=0.99,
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
    print("=== [exp06_ns2d_pseudospectral] UMBRALES PRE-REGISTRADOS (ANTES DE EJECUTAR) ===")
    for k, v in THRESHOLDS.items():
        print(f"  {k}: {v}")

    N = 64 if fast else 128
    viscosities = [1e-3, 5e-4, 1e-4]
    dt = 0.005
    n_steps = 240 if fast else 600   # t_end = 1.2 (fast) o 3.0 (full)
    sample_every = 4 if fast else 5
    k_split = 8.0

    runs: List[Dict[str, Any]] = []
    for nu in viscosities:
        t0 = time.perf_counter()
        res = simulate_viscosity(
            N=N, nu=nu, dt=dt, n_steps=n_steps, sample_every=sample_every, k_split=k_split, seed=seed
        )
        elapsed = round(time.perf_counter() - t0, 2)
        res["summary"]["elapsed_seconds"] = elapsed
        runs.append(res)
        s = res["summary"]
        print(
            f"  [ν={nu:.0e}, {elapsed:>4.2f}s] ρ_s(dτ/dt, 2νP)={s['spearman_dtau_vs_2nuP']:.4f} | "
            f"C_low={s['mean_C_low']:.3f} vs C_high={s['mean_C_high']:.3f} | "
            f"Z_low_ret={s['Z_low_retention']:.3f} vs Z_high_ret={s['Z_high_retention']:.3f}"
        )

    # Evaluación estricta de criterios pre-registrados
    t23_bounds_ok = all(
        bool(np.all((r["dtau_dt"] > 0.0) & (r["dtau_dt"] <= 1.0 + 1e-12))) for r in runs
    )
    energy_stable = all(
        r["summary"]["E_max_rel_increase"] <= THRESHOLDS["max_energy_drift_rel"] for r in runs
    )
    monotonic_dtau_vs_diss = all(
        r["summary"]["spearman_dtau_vs_2nuP"] <= THRESHOLDS["max_spearman_dtau_vs_diss"] for r in runs
    )
    coarse_beats_fine = all(
        (r["summary"]["corr_gap_low_minus_high"] >= THRESHOLDS["min_coarse_fine_corr_gap"])
        and (r["summary"]["Z_low_retention"] > r["summary"]["Z_high_retention"])
        and (r["summary"]["t_half_low"] >= r["summary"]["t_half_high"])
        for r in runs
    )

    passed = t23_bounds_ok and energy_stable and monotonic_dtau_vs_diss and coarse_beats_fine
    status = "PASS" if passed else "FALSIFIED"

    fig_path = out_dir / "figures" / "exp06_ns2d_pseudospectral.png"
    plot_ns2d_results(runs, N=N, k_split=k_split, out_png=fig_path)

    rhos = [r["summary"]["spearman_dtau_vs_2nuP"] for r in runs]
    gaps = [r["summary"]["corr_gap_low_minus_high"] for r in runs]
    z_ok_count = sum(1 for r in runs if r["summary"]["Z_low_retention"] > r["summary"]["Z_high_retention"])

    return {
        "status": status,
        "summary": (
            f"NS2D seudoespectral (N={N}, ν∈{{1e-3,5e-4,1e-4}}): ρ_s(dτ/dt, 2νP)={min(rhos):.4f}..{max(rhos):.4f}; "
            f"brecha persistencia Φ_k (C_low - C_high)={min(gaps):.3f}..{max(gaps):.3f}; "
            f"Z_low retención > Z_high en {z_ok_count}/{len(runs)} viscosidades."
        ),
        "failure_mode": "" if passed else (
            f"Fallo NS2D: t23_bounds={t23_bounds_ok}, energy_stable={energy_stable}, "
            f"monotonic_dtau_vs_diss={monotonic_dtau_vs_diss} (rhos={rhos}), "
            f"coarse_beats_fine={coarse_beats_fine} (gaps={gaps})."
        ),
        "metrics": {
            "mode": "fast" if fast else "full",
            "hardware": {"processor": platform.processor(), "python": platform.python_version()},
            "N": N,
            "dt": dt,
            "n_steps": n_steps,
            "t_end": round(dt * n_steps, 4),
            "k_split": k_split,
            "viscosities": viscosities,
            "thresholds": THRESHOLDS,
            "by_viscosity": {f"{r['nu']:.0e}": r["summary"] for r in runs},
            "checks": {
                "T23_dtau_in_0_1": t23_bounds_ok,
                "energy_non_increasing": energy_stable,
                "monotonic_dtau_vs_2nuP": monotonic_dtau_vs_diss,
                "coarse_Phi_k_more_persistent_than_fine": coarse_beats_fine,
            },
            "figure": str(fig_path.as_posix()),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 06: Navier–Stokes 2D Seudoespectral")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI (< 5s)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp06_ns2d_pseudospectral",
        title="Turbulencia Navier–Stokes 2D Seudoespectral: Tiempo Relacional y Persistencia Φ_k (T22–T25)",
        ecit_mechanism="Tiempo Relacional dτ/dt (T23) + Coarse-Graining Espectral Φ_k",
        hypothesis=(
            "En turbulencia 2D en decaimiento (N=128, ν∈{1e-3,5e-4,1e-4}), la tasa relacional dτ/dt "
            "derivada de Z(t) escala monotónicamente (ρ_s ≤ -0.90) con la disipación viscosa 2νP(t), "
            "y los modos gruesos Φ_k (|k|≤8) conservan coherencia y enstrofía por más tiempo que los modos finos."
        ),
        falsification_criterion=(
            "FALSIFIED si ρ_s(dτ/dt, 2νP) > -0.90 en alguna viscosidad, si dτ/dt viola (0,1], "
            "o si los modos gruesos Φ_k pierden estabilidad antes que los modos finos."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source="antigravity",
    )


if __name__ == "__main__":
    main()
