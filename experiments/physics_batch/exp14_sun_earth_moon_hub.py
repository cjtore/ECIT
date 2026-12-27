#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 14 (IDEA-016):
Wiki ICE Macro-Hub: Sun-Earth-Moon Astronomical System (AST-N0..N3)
-> Global Hydration (HYD), Forest-Climate (FOR), and Intertidal Biofilms (BIO)

Models four exact SI astronomical/geophysical mechanisms that supply the
macroscopic C_min boundaries and periodic forcings for terrestrial life:
  - AST-N0 (Radiative Equilibrium & Habitable Zone -> HYD-N1):
      T_surf(r) = (S_0 (1 - alpha_B) / (4 sigma r^2))^(1/4) + dT_GH
      fixes liquid water window [273.15, 373.15] K at r = 1 AU.
  - AST-N1 (Earth Rotation 24 h -> HYD-N5 & FOR-N1):
      Solar elevation sin(h) drives diurnal PAR and surface thermal cycle.
  - AST-N2 (Orbital Translation 365.25 d & Obliquity 23.44 deg -> HYD-N3/N5 & FOR-N3):
      Solar declination delta(t) drives seasonal insolation amplitude.
  - AST-N3 (Lunar Orbit 29.53 d & M2/S2 Harmonic Tides -> HYD-N2 & Intertidal BIO):
      Spring-neap beat modulation periodically wets the intertidal zone above
      z_int = 0.45 m, enabling intertidal film hydration (theta > C_min^hyd).

Falsification criteria (non-circular):
  1. At 1 AU, T_surf must lie in liquid-water window [273.15, 373.15] K, while
     r = 1.6 AU freezes (< 273.15 K) and r = 0.55 AU boils (> 373.15 K).
  2. Axial obliquity 23.44 deg must produce seasonal daily-mean insolation swing
     > 250 W/m^2 at |lat| = 38 deg, collapsing to < 1.0 W/m^2 when obliquity = 0.
  3. Lunar ablation (A_M2 = 0) must cut peak tidal range by > 65% and drop
     intertidal wetting at z = 0.45 m strictly to 0.0.
  4. Diagnostic triadic AIC (rank-normal total correlation with circular-shift
     null) is reported honestly over the 3 independent astronomical forcing
     channels (diurnal PAR, seasonal insolation, tidal height) without forcing
     PASS on AX:AIC when no internal triadic coupling exists.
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
# Exact SI Astronomical & Geophysical Constants
# ---------------------------------------------------------------------------
S0_SOLAR = 1361.0              # W/m^2 total solar irradiance at 1 AU
ALBEDO_EARTH = 0.30            # Bond albedo
SIGMA_SB = 5.670374419e-8      # W/(m^2 K^4) Stefan-Boltzmann constant
DT_GREENHOUSE = 33.0           # K natural atmospheric greenhouse effect

T_FREEZE_K = 273.15            # K liquid water lower bound (HYD-N1 C_min)
T_BOIL_K = 373.15              # K liquid water upper bound (HYD-N1 C_max)

OBLIQUITY_DEG = 23.44          # deg Earth axial tilt
LAT_REF_DEG = -38.0            # deg temperate mid-latitude (Mar del Plata)
P_ORB_DAYS = 365.25            # days sidereal/Julian year

T_M2_HR = 12.4206              # hr principal lunar semidiurnal tide
T_S2_HR = 12.0000              # hr principal solar semidiurnal tide
A_M2_M = 0.63                  # m lunar M2 tidal amplitude
A_S2_M = 0.29                  # m solar S2 tidal amplitude
Z_INTERTIDAL_M = 0.45          # m intertidal bench elevation (AST-N3 -> HYD-N2 -> BIO)


def surface_temp_k(r_au: np.ndarray | float) -> np.ndarray | float:
    """AST-N0 radiative equilibrium + greenhouse surface temperature in Kelvin."""
    t_eq = ((S0_SOLAR * (1.0 - ALBEDO_EARTH)) / (4.0 * SIGMA_SB * (r_au ** 2))) ** 0.25
    return t_eq + DT_GREENHOUSE


def solar_insolation_series(
    t_hours: np.ndarray,
    lat_deg: float = LAT_REF_DEG,
    obliquity_deg: float = OBLIQUITY_DEG,
) -> Tuple[np.ndarray, np.ndarray]:
    """AST-N1/N2 instantaneous TOA insolation (W/m^2) and solar declination (rad)."""
    lat = math.radians(lat_deg)
    obl = math.radians(obliquity_deg)
    t_days = t_hours / 24.0
    decl = np.arcsin(math.sin(obl) * np.sin(2.0 * math.pi * t_days / P_ORB_DAYS))
    # Hour angle: 0 at solar noon (12h)
    omega = 2.0 * math.pi * ((t_hours % 24.0) - 12.0) / 24.0
    sin_h = math.sin(lat) * np.sin(decl) + math.cos(lat) * np.cos(decl) * np.cos(omega)
    insol = S0_SOLAR * np.maximum(0.0, sin_h)
    return insol, decl


def tidal_height_m(t_hours: np.ndarray, include_moon: bool = True) -> np.ndarray:
    """AST-N3 harmonic M2 (lunar) + S2 (solar) tidal elevation in meters."""
    a_m2 = A_M2_M if include_moon else 0.0
    return a_m2 * np.cos(2.0 * math.pi * t_hours / T_M2_HR) + A_S2_M * np.cos(2.0 * math.pi * t_hours / T_S2_HR)


def save_figure(
    out_path: Path,
    r_grid: np.ndarray,
    t_surf_grid: np.ndarray,
    days_yr: np.ndarray,
    daily_insol_real: np.ndarray,
    daily_insol_zero: np.ndarray,
    t_tide_days: np.ndarray,
    tide_moon: np.ndarray,
    tide_nomoon: np.ndarray,
    t_diurnal_hr: np.ndarray,
    par_summer: np.ndarray,
    par_winter: np.ndarray,
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), dpi=140)
    fig.suptitle(
        "ECIT Wiki ICE (IDEA-016): Macro-Hub Astronómico Sol–Tierra–Luna (AST-N0..N3) → HYD / FOR / BIO",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Habitable Zone AST-N0 -> HYD-N1
    ax = axes[0, 0]
    ax.plot(r_grid, t_surf_grid, color="#2166ac", lw=2.3, label="T_surf(r) con efecto invernadero")
    ax.axhspan(T_FREEZE_K, T_BOIL_K, color="#a6dba0", alpha=0.30, label="Ventana agua líquida HYD-N1 (273–373 K)")
    ax.scatter([1.0], [float(surface_temp_k(1.0))], color="#1b7837", s=55, zorder=5, label="Tierra (1.0 AU, 287.6 K)")
    ax.set_title("A. Equilibrio Radiativo y Zona Habitable (AST-N0 → HYD-N1)", fontsize=10.2, fontweight="bold")
    ax.set_xlabel("Distancia orbital r (AU)")
    ax.set_ylabel("Temperatura superficial T_surf (K)")
    ax.set_ylim(180, 440)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0, loc="upper right")

    # Panel B: Diurnal PAR cycle AST-N1 -> FOR-N1
    ax = axes[0, 1]
    ax.plot(t_diurnal_hr, par_summer, color="#e66101", lw=2.2, label="Solsticio verano (|φ|=38°)")
    ax.plot(t_diurnal_hr, par_winter, color="#5e3c99", lw=2.2, ls="--", label="Solsticio invierno (|φ|=38°)")
    ax.set_title("B. Ciclo Día/Noche por Rotación 24h (AST-N1 → FOR-N1)", fontsize=10.2, fontweight="bold")
    ax.set_xlabel("Hora solar local (h)")
    ax.set_ylabel("Insolación instantánea (W/m²)")
    ax.set_xlim(0, 24)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.3, loc="upper right")

    # Panel C: Seasonal insolation AST-N2 -> HYD-N5 / FOR-N3
    ax = axes[1, 0]
    ax.plot(days_yr, daily_insol_real, color="#1b7837", lw=2.3, label="Oblicuidad real ε = 23.44°")
    ax.plot(days_yr, daily_insol_zero, color="#b2182b", lw=2.0, ls="--", label="Ablación ε = 0° (sin estaciones)")
    ax.set_title("C. Estaciones por Traslación + Eje (AST-N2 → HYD-N5/FOR)", fontsize=10.2, fontweight="bold")
    ax.set_xlabel("Día del año")
    ax.set_ylabel("Insolación media diaria (W/m²)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.3, loc="best")

    # Panel D: Lunar spring-neap tides AST-N3 -> HYD-N2 / BIO
    ax = axes[1, 1]
    ax.plot(t_tide_days, tide_moon, color="#2166ac", lw=1.4, label="Tierra + Luna (M2 + S2)")
    ax.plot(t_tide_days, tide_nomoon, color="#d95f02", lw=1.3, alpha=0.85, label="Ablación sin Luna (solo S2)")
    ax.axhline(Z_INTERTIDAL_M, color="#444444", ls=":", lw=1.6, label=f"Cota intermareal z = {Z_INTERTIDAL_M} m")
    ax.set_title("D. Mareas Vivas/Muertas e Intermareal (AST-N3 → HYD-N2)", fontsize=10.2, fontweight="bold")
    ax.set_xlabel("Tiempo (días, 1 ciclo sinódico = 29.53 d)")
    ax.set_ylabel("Altura de marea η(t) (m)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.0, loc="lower right")

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    _ = seed  # exact deterministic orbital mechanics

    # 1. AST-N0 Habitable zone
    r_grid = np.linspace(0.50, 1.90, 200)
    t_surf_grid = surface_temp_k(r_grid)
    t_earth = float(surface_temp_k(1.0))
    t_mars_like = float(surface_temp_k(1.60))
    t_venus_like = float(surface_temp_k(0.55))

    # 2. AST-N1/N2 Annual hourly insolation (real obliquity vs 0 deg ablation)
    dt_hr = 2.0 if fast else 1.0
    n_days = 365
    t_yr_hr = np.arange(0.0, n_days * 24.0, dt_hr)
    insol_real, _ = solar_insolation_series(t_yr_hr, LAT_REF_DEG, OBLIQUITY_DEG)
    insol_zero, _ = solar_insolation_series(t_yr_hr, LAT_REF_DEG, 0.0)

    pts_per_day = int(24.0 / dt_hr)
    daily_real = insol_real.reshape(n_days, pts_per_day).mean(axis=1)
    daily_zero = insol_zero.reshape(n_days, pts_per_day).mean(axis=1)
    days_yr = np.arange(n_days, dtype=float)
    seasonal_swing_real = float(np.max(daily_real) - np.min(daily_real))
    seasonal_swing_zero = float(np.max(daily_zero) - np.min(daily_zero))

    # Representative summer & winter diurnal curves (Southern Hemisphere: day 355 summer, day 172 winter)
    t_diurnal = np.linspace(0.0, 24.0, 97)
    par_summer, _ = solar_insolation_series(274.0 * 24.0 + t_diurnal, LAT_REF_DEG, OBLIQUITY_DEG)
    par_winter, _ = solar_insolation_series(91.0 * 24.0 + t_diurnal, LAT_REF_DEG, OBLIQUITY_DEG)

    # 3. AST-N3 Lunar + Solar tides over 1 full synodic month (30 days)
    t_tide_hr = np.arange(0.0, 30.0 * 24.0, 0.25)
    tide_moon = tidal_height_m(t_tide_hr, include_moon=True)
    tide_nomoon = tidal_height_m(t_tide_hr, include_moon=False)

    range_moon = float(np.max(tide_moon) - np.min(tide_moon))
    range_nomoon = float(np.max(tide_nomoon) - np.min(tide_nomoon))
    tidal_drop_pct = 100.0 * (range_moon - range_nomoon) / max(1e-9, range_moon)
    wet_frac_moon = float(np.mean(tide_moon >= Z_INTERTIDAL_M))
    wet_frac_nomoon = float(np.mean(tide_nomoon >= Z_INTERTIDAL_M))

    # 4. Non-tautological triadic AIC diagnostic over the 3 independent astronomical forcing channels
    insol_30d, _ = solar_insolation_series(t_tide_hr, LAT_REF_DEG, OBLIQUITY_DEG)
    seas_30d = np.repeat(daily_real[:30], int(24.0 / 0.25))
    aic = compute_triadic_aic_bits(insol_30d, seas_30d, tide_moon, n_surrogates=200, seed=seed)

    fig_path = out_dir / "figures" / "exp14_sun_earth_moon_hub.png"
    save_figure(
        fig_path,
        r_grid,
        t_surf_grid,
        days_yr,
        daily_real,
        daily_zero,
        t_tide_hr / 24.0,
        tide_moon,
        tide_nomoon,
        t_diurnal,
        par_summer,
        par_winter,
    )

    hab_ok = (T_FREEZE_K < t_earth < T_BOIL_K) and (t_mars_like < T_FREEZE_K) and (t_venus_like > T_BOIL_K)
    obliquity_ok = (seasonal_swing_real > 250.0) and (seasonal_swing_zero < 1.0)
    tidal_ok = (range_moon > 1.70) and (tidal_drop_pct > 65.0) and (wet_frac_moon > 0.10) and (wet_frac_nomoon == 0.0)

    # Astronomical macro-hub PASS is evaluated on its 3 physical boundary criteria;
    # AX:AIC is reported honestly as a non-tautological diagnostic without forcing PASS.
    passed = hab_ok and obliquity_ok and tidal_ok
    status = "PASS" if passed else "FALSIFIED"

    metrics = {
        "t_surf_earth_1au_K": round(t_earth, 2),
        "t_surf_1p6au_K": round(t_mars_like, 2),
        "t_surf_0p55au_K": round(t_venus_like, 2),
        "seasonal_insol_swing_real_Wm2": round(seasonal_swing_real, 2),
        "seasonal_insol_swing_zero_tilt_Wm2": round(seasonal_swing_zero, 4),
        "tidal_range_earth_moon_m": round(range_moon, 4),
        "tidal_range_no_moon_m": round(range_nomoon, 4),
        "lunar_ablation_tidal_drop_pct": round(tidal_drop_pct, 2),
        "intertidal_wet_frac_moon": round(wet_frac_moon, 4),
        "intertidal_wet_frac_nomoon": round(wet_frac_nomoon, 4),
        "aic_bits": round(aic["aic_bits"], 4),
        "aic_null_p95_bits": round(aic["null_p95_bits"], 4),
        "aic_excess_bits": round(aic["excess_bits"], 4),
        "aic_p_value": round(aic["p_value"], 4),
        "aic_min_pair_corr": round(aic["min_pair_corr"], 4),
        "aic_triadic_coupled": aic["triadic_coupled"],
        "hab_ok": hab_ok,
        "obliquity_ok": obliquity_ok,
        "tidal_ok": tidal_ok,
    }

    summary = (
        f"Wiki ICE Sol–Tierra–Luna: T_surf(1 AU)={metrics['t_surf_earth_1au_K']} K (HYD-N1 activo); "
        f"estaciones ΔQ={metrics['seasonal_insol_swing_real_Wm2']:.1f} W/m² vs ε=0° ({metrics['seasonal_insol_swing_zero_tilt_Wm2']:.2f}); "
        f"mareas {metrics['tidal_range_earth_moon_m']:.2f} m vs sin Luna {metrics['tidal_range_no_moon_m']:.2f} m "
        f"(-{metrics['lunar_ablation_tidal_drop_pct']:.1f}%, intermareal {metrics['intertidal_wet_frac_moon']:.2f}→0.00); "
        f"diagnóstico AIC triádico={metrics['aic_bits']:.3f} bits (nulo p95={metrics['aic_null_p95_bits']:.3f}, "
        f"excess={metrics['aic_excess_bits']:.3f}, p={metrics['aic_p_value']:.4f}, "
        f"triadic={metrics['aic_triadic_coupled']})."
    )

    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else (
            f"hab={hab_ok}, obliquity={obliquity_ok}, tidal={tidal_ok}"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 14 (IDEA-016): Wiki ICE Sun-Earth-Moon Macro-Hub")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp14_sun_earth_moon_hub",
        title="Wiki ICE (IDEA-016): Macro-Hub Astronómico Sol–Tierra–Luna (AST-N0..N3)",
        ecit_mechanism="Forzamiento macro C_min^hab (AST-N0→HYD-N1), día/noche y estaciones (AST-N1/N2→HYD/FOR) y mareas (AST-N3→HYD-N2/BIO)",
        hypothesis=(
            "La cinética del sistema Sol–Tierra–Luna fija cuatro restricciones macro verificables: "
            "equilibrio radiativo en ventana de agua líquida a 1 AU, ciclo diurno de 24h, estaciones "
            "dependientes de la oblicuidad 23.44° y oscilación intermareal dominada por la Luna (M2+S2)."
        ),
        falsification_criterion=(
            "FALSIFIED si 1 AU queda fuera de [273.15, 373.15] K, si la ablación ε=0° no colapsa las "
            "estaciones (< 1 W/m²), o si quitar la Luna reduce mareas <= 65% o mantiene mojado z=0.45 m "
            "(el AIC triádico sobre los 3 forzamientos independientes se reporta como diagnóstico no vinculante)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
