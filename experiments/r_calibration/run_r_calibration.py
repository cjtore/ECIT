#!/usr/bin/env python3
"""
ECIT — IDEA-006: Calibración Exacta y Prueba de Ablación/Transferencia de (α, β, γ) en ℛ(t)

Módulo A — Calibración cerrada sin parámetros libres (sistemas conocidos):
  A1. Termodinámica estocástica (cadena acoplada de Langevin / Ginzburg–Landau +
      Onsager–Machlup): mide independientemente α̂ = κ̂/2, β̂ = k_B T̂ y γ̂ = 1/(4 D̂)
      a través de 5 temperaturas y verifica la ligadura de Einstein β·γ = μ/4 (T26).
  A2. Filtro óptimo de Kalman–Bucy (sistema lineal-gaussiano con Q y R_obs conocidos):
      verifica que el mínimo de MSE del filtro variacional ℛ(t) se alcanza en el
      cociente teórico exacto α*/γ* = R_obs / Q y muestra degradación severa al
      suprimir α o γ.

Módulo B — Dominio indeterminado (osciladores acoplados de Kuramoto con ruido):
  - Clasificación de alerta temprana de transiciones de sincronización frente a
    estados estacionarios y ráfagas de ruido exógeno (falsos positivos).
  - Normalización adimensional (T27) respecto del régimen basal.
  - Calibración de (α, β, γ) SOLO en red N=32, σ=0.25 y transferencia ZERO-SHOT
    (pesos congelados) a red OOD N=48, σ=0.40.
  - Estudio completo de ablación (1 vs. 2 vs. 3 términos, T28).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np


# =============================================================================
# MÓDULO A1: Langevin / Ginzburg–Landau + Onsager–Machlup (T26)
# =============================================================================

def run_langevin_calibration(
    temperatures: Sequence[float] = (0.4, 0.8, 1.2, 1.8, 2.5),
    kappa: float = 1.5,
    mass_a: float = 1.0,
    mu: float = 1.0,
    n_sites: int = 16,
    dt: float = 0.01,
    n_steps: int = 6000,
    burn_in: int = 1500,
    seed: int = 42,
) -> Dict[str, object]:
    """
    Simula una cadena 1D periódica de Ginzburg–Landau lineal (armónica acoplada):
      dφ_i = μ [ κ (φ_{i+1} - 2φ_i + φ_{i-1}) - a φ_i ] dt + sqrt(2 D) dW_i
    con D = μ k_B T (k_B = 1).

    Propiedades exactas (sin parámetros libres):
      - En equilibrio, la matriz de precisión es A = a I - κ Δ.
      - Equipartición exacta: ⟨φᵀ A φ⟩ / M = k_B T  ->  β̂ = k_B T̂
      - Variación cuadrática de innovaciones: ⟨(Δφ - μ f(φ) dt)²⟩ / (2 dt) = D̂
        -> γ̂ = 1 / (4 D̂) = 1 / (4 μ k_B T)
      - Producto de Einstein (con μ=1): β̂ · γ̂ = 1 / (4 μ)  (T26: β·γ = μ/4 cuando D=k_BT/μ).
        Aquí usamos D = k_B T / μ (convención de movilidad de Einstein), de modo que
        dφ_i = (1/μ) f_i dt + sqrt(2 k_B T / μ) dW_i y β · γ = μ / 4 exactamente.
    """
    rng = np.random.default_rng(seed)

    # Matriz de rigidez exacta A = a I - κ Δ (periódica)
    A = np.zeros((n_sites, n_sites), dtype=np.float64)
    for i in range(n_sites):
        A[i, i] = mass_a + 2.0 * kappa
        A[i, (i + 1) % n_sites] = -kappa
        A[i, (i - 1) % n_sites] = -kappa

    # Fracción teórica de energía en el término de gradiente κ/2 ∑ (φ_{i+1}-φ_i)²
    # Usando equipartición exacta de modos de Fourier:
    ks = 2.0 * math.pi * np.arange(n_sites) / n_sites
    lap_eigs = 2.0 * (1.0 - np.cos(ks))
    grad_energy_factor = float(np.sum(kappa * lap_eigs / (mass_a + kappa * lap_eigs)))

    rows: List[Dict[str, float]] = []
    target_product = mu / 4.0

    for idx_t, T in enumerate(temperatures):
        D_true = T / mu
        noise_scale = math.sqrt(2.0 * D_true * dt)
        phi = np.zeros(n_sites, dtype=np.float64)

        quad_form_acc = 0.0
        grad_sq_acc = 0.0
        innov_sq_acc = 0.0
        count = 0

        for step in range(n_steps):
            lap = np.roll(phi, -1) + np.roll(phi, 1) - 2.0 * phi
            force = kappa * lap - mass_a * phi
            drift = (force / mu) * dt
            dphi = drift + noise_scale * rng.standard_normal(n_sites)
            phi_next = phi + dphi

            if step >= burn_in:
                # 1. Equipartición total: E[φᵀ A φ] = M * T -> β̂ = T̂
                quad_form_acc += float(phi @ (A @ phi)) / n_sites
                # 2. Gradiente espacial: ∑ (φ_{i+1} - φ_i)²
                grad_sq = float(np.sum((np.roll(phi, -1) - phi) ** 2))
                grad_sq_acc += grad_sq
                # 3. Variación cuadrática de Onsager–Machlup: E[(dφ - drift)²] = 2 D dt
                resid = dphi - drift
                innov_sq_acc += float(np.mean(resid ** 2)) / (2.0 * dt)
                count += 1

            phi = phi_next

        beta_hat = quad_form_acc / count
        mean_grad_sq = grad_sq_acc / count
        # κ̂ desde equipartición de gradiente: E[κ ∑(Δφ)²] = T * grad_energy_factor
        kappa_hat = (beta_hat * grad_energy_factor) / mean_grad_sq
        alpha_hat = kappa_hat / 2.0
        D_hat = innov_sq_acc / count
        gamma_hat = 1.0 / (4.0 * D_hat)

        product_hat = beta_hat * gamma_hat
        rel_err = abs(product_hat - target_product) / target_product

        rows.append(
            {
                "T_true": float(T),
                "alpha_true": kappa / 2.0,
                "alpha_hat": float(alpha_hat),
                "beta_true": float(T),
                "beta_hat": float(beta_hat),
                "gamma_true": float(mu / (4.0 * T)),
                "gamma_hat": float(gamma_hat),
                "einstein_product_true": target_product,
                "einstein_product_hat": float(product_hat),
                "einstein_rel_error": float(rel_err),
            }
        )

    max_rel_err = max(r["einstein_rel_error"] for r in rows)
    mean_rel_err = float(np.mean([r["einstein_rel_error"] for r in rows]))
    return {
        "kappa_true": kappa,
        "mu_true": mu,
        "einstein_target_mu_over_4": target_product,
        "mean_einstein_rel_error": mean_rel_err,
        "max_einstein_rel_error": max_rel_err,
        "rows": rows,
    }


# =============================================================================
# MÓDULO A2: Filtro Óptimo de Kalman–Bucy como Mínimo de ℛ(t)
# =============================================================================

def run_kalman_calibration(
    a: float = 0.95,
    Q: float = 0.25,
    R_obs: float = 1.0,
    n_steps: int = 2000,
    seed: int = 101,
) -> Dict[str, object]:
    """
    Proceso lineal-gaussiano:
      x_{k+1} = a x_k + w_k,  w_k ~ N(0, Q)
      y_k     = x_k + v_k,    v_k ~ N(0, R_obs)

    En el filtro variacional que minimiza ℛ(t) con rigidez α = 1/(2Q),
    entropía β = 1 y error de innovación γ = 1/(2 R_obs), el cociente exacto
    es ρ* = α*/γ* = R_obs / Q.
    Evaluamos la ganancia estacionaria óptima para cada ρ = α/γ sobre
    trayectorias reales y comparamos contra ablaciones α→0 y γ→0.
    """
    rng = np.random.default_rng(seed)
    x = np.zeros(n_steps, dtype=np.float64)
    y = np.zeros(n_steps, dtype=np.float64)
    for k in range(1, n_steps):
        x[k] = a * x[k - 1] + math.sqrt(Q) * rng.standard_normal()
    y = x + math.sqrt(R_obs) * rng.standard_normal(n_steps)

    def eval_ratio(rho: float) -> float:
        # Ecuación de Riccati estacionaria para razón efectiva R_eff / Q_eff = rho
        # Normalizando Q_eff = 1, R_eff = rho:
        p = 1.0
        for _ in range(200):
            p_pred = (a ** 2) * p + 1.0
            K = p_pred / (p_pred + rho)
            p = (1.0 - K) * p_pred
        x_hat = np.zeros(n_steps, dtype=np.float64)
        for k in range(1, n_steps):
            x_pred = a * x_hat[k - 1]
            x_hat[k] = x_pred + K * (y[k] - x_pred)
        return float(np.mean((x_hat[100:] - x[100:]) ** 2))

    rho_true = R_obs / Q
    ratios = np.geomspace(rho_true / 16.0, rho_true * 16.0, 41)
    mses = [eval_ratio(float(r)) for r in ratios]
    best_idx = int(np.argmin(mses))
    best_rho = float(ratios[best_idx])
    best_mse = float(mses[best_idx])
    exact_mse = eval_ratio(rho_true)

    # Ablaciones extremas: α→0 (sin rigidez de proceso -> sigue ruido crudo y_k)
    mse_ablate_alpha = float(np.mean((y[100:] - x[100:]) ** 2))
    # γ→0 (sin corrección por observación -> predicción abierta x_hat=0)
    mse_ablate_gamma = float(np.mean((0.0 - x[100:]) ** 2))

    return {
        "a": a,
        "Q_true": Q,
        "R_obs_true": R_obs,
        "rho_true_alpha_over_gamma": rho_true,
        "rho_empirical_min": best_rho,
        "rho_log10_error": abs(math.log10(best_rho / rho_true)),
        "mse_at_exact_rho": exact_mse,
        "mse_at_empirical_min": best_mse,
        "mse_ablate_alpha_zero": mse_ablate_alpha,
        "mse_ablate_gamma_zero": mse_ablate_gamma,
        "scan_ratios": [float(r) for r in ratios],
        "scan_mses": mses,
    }


# =============================================================================
# MÓDULO B: Red de Osciladores de Kuramoto con Ruido (Ablación + Transfer OOD)
# =============================================================================

def _compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """AUROC exacto por rangos (sin dependencias externas)."""
    y = np.asarray(y_true, dtype=np.int32)
    s = np.asarray(scores, dtype=np.float64)
    pos = s[y == 1]
    neg = s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    diff = pos[:, None] - neg[None, :]
    return float(np.mean((diff > 0).astype(np.float64) + 0.5 * (diff == 0).astype(np.float64)))


def _simulate_kuramoto_features(
    regime: str,
    N: int,
    sigma: float,
    rng: np.random.Generator,
    dt: float = 0.05,
    n_steps: int = 240,
) -> Tuple[float, float, float]:
    """
    Simula una trayectoria de N osciladores de Kuramoto y devuelve los 3
    términos crudos (rigidez², entropía condicional, integral de error emergente):

    Regímenes:
      - 'stable': K constante = 2.6 (sincronizado estable), ruido σ.
      - 'noise_burst': K constante = 2.6 (SIN transición), pero sufre una ráfaga
        de ruido exógeno 3.5×σ en la mitad final (trampa de falsos positivos para
        detectores de 1 solo término como entropía o error).
      - 'transition': K(t) desciende gradualmente desde 2.6 hasta 1.0 cruzando
        el punto crítico K_c ≈ 1.6 (desincronización real).
    """
    omega = rng.normal(0.0, 0.8, size=N)
    theta = rng.normal(0.0, 0.25, size=N)  # inicio sincronizado

    # Calentamiento corto en K=2.6
    for _ in range(40):
        z = np.mean(np.exp(1j * theta))
        r = abs(z)
        psi = np.angle(z)
        dtheta = (omega + 2.6 * r * np.sin(psi - theta)) * dt + sigma * math.sqrt(dt) * rng.standard_normal(N)
        theta = (theta + dtheta) % (2.0 * math.pi)

    r_series = np.empty(n_steps, dtype=np.float64)
    ent_series = np.empty(n_steps, dtype=np.float64)
    rig_series = np.empty(n_steps, dtype=np.float64)

    for step in range(n_steps):
        frac = step / max(1, n_steps - 1)
        if regime == "stable":
            K_t = 2.6
            sig_t = sigma
        elif regime == "noise_burst":
            K_t = 2.6
            sig_t = sigma * (2.6 if 0.45 <= frac <= 0.68 else 1.0)
        elif regime == "transition":
            K_t = 2.6 - 1.6 * frac
            sig_t = sigma
        else:
            raise ValueError(f"Unknown regime: {regime}")

        z = np.mean(np.exp(1j * theta))
        r = float(abs(z))
        psi = float(np.angle(z))
        r_series[step] = r

        # Término 2: Entropía condicional de fase respecto a la fase media ψ (12 bins)
        rel_phase = ((theta - psi + math.pi) % (2.0 * math.pi)) - math.pi
        hist, _ = np.histogram(rel_phase, bins=12, range=(-math.pi, math.pi))
        probs = hist / float(N)
        nz = probs[probs > 0]
        ent_series[step] = float(-np.sum(nz * np.log(nz)))

        # Término 1: Sensibilidad / rigidez local ||δI/δC|| bajo perturbación δK
        # Medimos cuánto cambia la velocidad de fase media al perturbar K en δK=0.1
        dtheta_base = omega + K_t * r * np.sin(psi - theta)
        dtheta_pert = omega + (K_t + 0.1) * r * np.sin(psi - theta)
        theta_b = theta + dtheta_base * dt
        theta_p = theta + dtheta_pert * dt
        dr_dk = abs(abs(np.mean(np.exp(1j * theta_p))) - abs(np.mean(np.exp(1j * theta_b)))) / 0.1
        rig_series[step] = float(dr_dk)

        dtheta = dtheta_base * dt + sig_t * math.sqrt(dt) * rng.standard_normal(N)
        theta = (theta + dtheta) % (2.0 * math.pi)

    # Ventana de observación: última mitad de la trayectoria
    half = n_steps // 2
    # Rigidez cuadrática media (sensibilidad al parámetro de control)
    rig_sq = float(np.mean(rig_series[half:] ** 2))
    # Entropía condicional media en ventana final
    ent_mean = float(np.mean(ent_series[half:]))
    # Integral de error emergente respecto a la expectativa estacionaria inicial E_ICE
    e_ice_baseline = float(np.mean(r_series[: n_steps // 4]))
    err_int = float(np.sum((r_series[half:] - e_ice_baseline) ** 2) * dt)
    return rig_sq, ent_mean, err_int


def _generate_kuramoto_dataset(
    N: int,
    sigma: float,
    n_per_regime: int,
    seed: int,
) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    rng = np.random.default_rng(seed)
    feats: List[Tuple[float, float, float]] = []
    labels: List[int] = []
    regimes: List[str] = []
    for reg, lab in (("stable", 0), ("noise_burst", 0), ("transition", 1)):
        for _ in range(n_per_regime):
            feats.append(_simulate_kuramoto_features(reg, N=N, sigma=sigma, rng=rng))
            labels.append(lab)
            regimes.append(reg)
    return np.array(feats, dtype=np.float64), np.array(labels, dtype=np.int32), regimes


def run_kuramoto_ablation_and_transfer(
    fast: bool = False,
    seed: int = 2026,
) -> Dict[str, object]:
    """
    Calibra (α, β, γ) en red N=32, σ=0.25 y evalúa con PESOS CONGELADOS en
    red OOD N=48, σ=0.40, comparando las 7 ablaciones posibles.
    """
    n_per = 12 if fast else 24

    X_cal, y_cal, reg_cal = _generate_kuramoto_dataset(N=32, sigma=0.25, n_per_regime=n_per, seed=seed)
    X_ood, y_ood, reg_ood = _generate_kuramoto_dataset(N=48, sigma=0.40, n_per_regime=n_per, seed=seed + 77)

    # Adimensionalización canónica (T27): normalizar cada término por su escala
    # en el régimen estacionario basal ('stable') de cada dominio
    def normalize_by_stable(X: np.ndarray, regs: List[str]) -> Tuple[np.ndarray, np.ndarray]:
        stable_mask = np.array([r == "stable" for r in regs])
        scales = np.mean(X[stable_mask], axis=0) + 1e-12
        return np.log1p(X / scales), scales

    X_cal_norm, scales_cal = normalize_by_stable(X_cal, reg_cal)
    X_ood_norm, scales_ood = normalize_by_stable(X_ood, reg_ood)

    # Búsqueda en simplex Δ² (α + β + γ = 1, α,β,γ ≥ 0) en calibración
    def fit_subset(cols: Sequence[int]) -> Tuple[np.ndarray, float]:
        best_auc = -1.0
        best_w = np.zeros(3, dtype=np.float64)
        if len(cols) == 1:
            w = np.zeros(3, dtype=np.float64)
            w[cols[0]] = 1.0
            return w, _compute_auroc(y_cal, X_cal_norm @ w)
        if len(cols) == 2:
            for p in np.linspace(0.05, 0.95, 37):
                w = np.zeros(3, dtype=np.float64)
                w[cols[0]] = p
                w[cols[1]] = 1.0 - p
                auc = _compute_auroc(y_cal, X_cal_norm @ w)
                if auc > best_auc:
                    best_auc = auc
                    best_w = w.copy()
            return best_w, best_auc
        # 3 términos activos (α, β, γ > 0)
        grid = np.linspace(0.05, 0.90, 18)
        for a in grid:
            for b in grid:
                c = 1.0 - a - b
                if c >= 0.05:
                    w = np.array([a, b, c], dtype=np.float64)
                    auc = _compute_auroc(y_cal, X_cal_norm @ w)
                    if auc > best_auc:
                        best_auc = auc
                        best_w = w.copy()
        return best_w, best_auc

    subsets = {
        "only_alpha": [0],
        "only_beta": [1],
        "only_gamma": [2],
        "alpha_beta": [0, 1],
        "alpha_gamma": [0, 2],
        "beta_gamma": [1, 2],
        "full_ECIT_3terms": [0, 1, 2],
    }

    ablation_table: Dict[str, Dict[str, object]] = {}
    for name, cols in subsets.items():
        w_fit, auc_cal = fit_subset(cols)
        auc_ood = _compute_auroc(y_ood, X_ood_norm @ w_fit)
        # Separación específica frente a la trampa de falsos positivos ('noise_burst')
        nb_mask_ood = np.array([r in ("noise_burst", "transition") for r in reg_ood])
        auc_ood_vs_burst = _compute_auroc(y_ood[nb_mask_ood], (X_ood_norm @ w_fit)[nb_mask_ood])
        ablation_table[name] = {
            "weights_frozen": [round(float(x), 4) for x in w_fit],
            "auroc_cal_N32": round(float(auc_cal), 4),
            "auroc_ood_N48_frozen": round(float(auc_ood), 4),
            "auroc_ood_vs_noise_burst": round(float(auc_ood_vs_burst), 4),
        }

    # Resumen por régimen (medias normalizadas en OOD)
    ood_regime_means = {}
    for reg in ("stable", "noise_burst", "transition"):
        mask = np.array([r == reg for r in reg_ood])
        m = np.mean(X_ood_norm[mask], axis=0)
        ood_regime_means[reg] = {
            "T1_rigidity_sq_norm": round(float(m[0]), 3),
            "T2_entropy_norm": round(float(m[1]), 3),
            "T3_err_int_norm": round(float(m[2]), 3),
        }

    return {
        "n_per_regime": n_per,
        "cal_domain": {"N": 32, "sigma": 0.25, "baseline_scales": [round(float(s), 5) for s in scales_cal]},
        "ood_domain": {"N": 48, "sigma": 0.40, "baseline_scales": [round(float(s), 5) for s in scales_ood]},
        "ood_regime_means": ood_regime_means,
        "ablation_table": ablation_table,
    }


def plot_idea006(report: Dict[str, object], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "legend.fontsize": 8.2,
            "figure.facecolor": "white",
            "axes.facecolor": "#fafafa",
            "axes.grid": True,
            "grid.alpha": 0.35,
        }
    )

    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.8), dpi=160)

    # Panel A: Ligadura de Einstein β·γ = μ/4 en Langevin (T26)
    ax = axes[0]
    lang = report["module_A1_langevin"]
    rows = lang["rows"]
    Ts = [r["T_true"] for r in rows]
    prods = [r["einstein_product_hat"] for r in rows]
    target = lang["einstein_target_mu_over_4"]
    ax.plot(Ts, prods, "-o", lw=2.2, ms=6.5, color="#2563eb", label=r"$\hat{\beta}\cdot\hat{\gamma}$ medido")
    ax.axhline(target, color="#111827", ls="--", lw=1.6, label=rf"Teórico $\mu/4 = {target:.2f}$ (T26)")
    ax.set_ylim(target * 0.75, target * 1.25)
    ax.set_title("A1. Calibración Langevin / Onsager–Machlup")
    ax.set_xlabel("Temperatura $T$")
    ax.set_ylabel(r"Producto de Einstein $\hat{\beta}\cdot\hat{\gamma}$")
    ax.legend(loc="best")

    # Panel B: Escaneo de ρ = α/γ en Kalman–Bucy
    ax = axes[1]
    kal = report["module_A2_kalman"]
    ax.semilogx(kal["scan_ratios"], kal["scan_mses"], "-o", ms=3.0, lw=2.0, color="#059669", label=r"MSE filtro $\mathcal{R}(t)$")
    ax.axvline(kal["rho_true_alpha_over_gamma"], color="#dc2626", ls="--", lw=1.6, label=rf"Exacto $\alpha^*/\gamma^* = R_{{obs}}/Q = {kal['rho_true_alpha_over_gamma']:.1f}$")
    ax.axhline(kal["mse_ablate_alpha_zero"], color="#9ca3af", ls=":", lw=1.5, label=rf"Ablación $\alpha=0$ (MSE={kal['mse_ablate_alpha_zero']:.2f})")
    ax.set_title("A2. Calibración Kalman–Bucy (sin ajuste libre)")
    ax.set_xlabel(r"Cociente de pesos $\rho = \alpha / \gamma$")
    ax.set_ylabel("Error cuadrático medio (MSE)")
    ax.legend(loc="upper right")

    # Panel C: Ablación y Transferencia OOD en Kuramoto (pesos congelados)
    ax = axes[2]
    ab = report["module_B_kuramoto"]["ablation_table"]
    keys = ["only_alpha", "only_beta", "only_gamma", "alpha_beta", "alpha_gamma", "beta_gamma", "full_ECIT_3terms"]
    labels = [r"$\alpha$", r"$\beta$", r"$\gamma$", r"$\alpha,\beta$", r"$\alpha,\gamma$", r"$\beta,\gamma$", "ECIT\n(3 térm.)"]
    aucs_ood = [ab[k]["auroc_ood_N48_frozen"] for k in keys]
    aucs_burst = [ab[k]["auroc_ood_vs_noise_burst"] for k in keys]
    x = np.arange(len(keys))
    w = 0.36
    ax.bar(x - w / 2, aucs_ood, width=w, color="#2563eb", label="AUROC OOD (N=48, global)")
    ax.bar(x + w / 2, aucs_burst, width=w, color="#dc2626", alpha=0.85, label="AUROC vs. ráfaga de ruido")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0.0, 1.08)
    ax.set_title("B. Kuramoto OOD: Ablación con Pesos Congelados")
    ax.set_ylabel("AUROC (transferencia zero-shot)")
    ax.legend(loc="lower right")

    fig.suptitle(
        r"ECIT IDEA-006 — Validación de $(\alpha, \beta, \gamma)$ en $\mathcal{R}(t)$: Calibración Exacta y Ablación OOD",
        fontsize=12.0,
        fontweight="bold",
        y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    plt.close(fig)


def run_all(fast: bool = False, seed: int = 42, out_dir: Path = Path("results")) -> Dict[str, object]:
    t0 = time.perf_counter()
    a1 = run_langevin_calibration(
        n_steps=2500 if fast else 6000,
        burn_in=600 if fast else 1500,
        seed=seed,
    )
    a2 = run_kalman_calibration(
        n_steps=1000 if fast else 2500,
        seed=seed + 59,
    )
    b = run_kuramoto_ablation_and_transfer(fast=fast, seed=seed + 2000)

    out_dir.mkdir(parents=True, exist_ok=True)
    report: Dict[str, object] = {
        "experiment": "IDEA-006_r_calibration_and_ablation",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "module_A1_langevin": a1,
        "module_A2_kalman": a2,
        "module_B_kuramoto": b,
    }
    (out_dir / "r_calibration_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    plot_idea006(report, out_dir / "r_calibration_results.png")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT IDEA-006: Calibración exacta y ablación de (α, β, γ) en ℛ(t)")
    parser.add_argument("--fast", action="store_true", help="Modo rápido para CI")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    args = parser.parse_args()

    rep = run_all(fast=args.fast, seed=args.seed, out_dir=args.out_dir)
    a1 = rep["module_A1_langevin"]
    a2 = rep["module_A2_kalman"]
    b = rep["module_B_kuramoto"]
    print(f"=== ECIT IDEA-006 ({rep['mode']}) — {rep['elapsed_seconds']}s ===")
    print(f"[A1 Langevin] Einstein β·γ target={a1['einstein_target_mu_over_4']:.4f} | mean_rel_err={a1['mean_einstein_rel_error']:.4f} | max_rel_err={a1['max_einstein_rel_error']:.4f}")
    print(f"[A2 Kalman]   ρ*=α*/γ*={a2['rho_true_alpha_over_gamma']:.2f} | ρ_emp={a2['rho_empirical_min']:.2f} | MSE(ρ*)={a2['mse_at_exact_rho']:.4f} vs MSE(α=0)={a2['mse_ablate_alpha_zero']:.4f} vs MSE(γ=0)={a2['mse_ablate_gamma_zero']:.4f}")
    print("[B Kuramoto OOD N=48 frozen weights]")
    for k, v in b["ablation_table"].items():
        print(f"  {k:<18s} | w={v['weights_frozen']} | cal={v['auroc_cal_N32']:.4f} | OOD={v['auroc_ood_N48_frozen']:.4f} | vs_burst={v['auroc_ood_vs_noise_burst']:.4f}")


if __name__ == "__main__":
    main()
