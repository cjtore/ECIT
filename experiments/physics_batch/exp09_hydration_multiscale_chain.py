#!/usr/bin/env python3
"""
ECIT Physics Stress Batch — Exp 09: Global Hydration Multi-Scale ICE Chain (N0–N6)

Couples 6 physically grounded levels of the terrestrial hydrological/hydration cycle
using exact SI thermodynamic and hydraulic relations:
  - N0/N1 (Molecular -> Phase): Emergent surface tension gamma(T), latent heat Lv(T),
    and Clausius-Clapeyron / Magnus-Tetens saturation vapor pressure e_s(T).
  - N2 (Soil-Root-Xylem Capillarity): Capillary rise h_cap = 2*gamma(T)/(rho*g*r),
    soil moisture theta(t), xylem tension |Psi_xylem|, and stomatal closure C_min_cav.
  - N3 (Snowpack & Watershed): Degree-day snowmelt (T > 0 C) and saturation-excess
    runoff into river discharge Q_river(t) feeding the reservoir/ocean.
  - N4 (Atmospheric Boundary Layer & Clouds): Bulk aerodynamic evaporation E(t),
    column relative humidity RH(t), and cloud condensation/precipitation Psi_4 at RH >= 1.
  - N5 (Diurnal & Seasonal Solar Forcing): Coupled seasonal + diurnal temperature T(t)
    and thermal-gradient wind u(t).
  - N6 (Techno-Hydrological Irrigation): Active feedback irrigation from reservoir
    when soil moisture drops below agronomic threshold C_min_irrig, stabilizing N2.

Tests ECIT cross-scale subsumption (T30), C_min transitions (T5, T31), and sawtooth
tension discharge R_n(t) -> R_c^(n) --(Phi/Psi)--> new normality across coupled levels.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np

# Allow running both standalone and via package import
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from runner_base import run_standardized_experiment


# ---------------------------------------------------------------------------
# Physical constants (SI) — Level N0/N1 emergent water properties
# ---------------------------------------------------------------------------
RHO_WATER = 1000.0       # kg / m^3
G_ACCEL = 9.81           # m / s^2
R_PORE_XYLEM = 1.5e-5    # m (15 um typical xylem vessel / fine soil pore radius)


def surface_tension_water(temp_c: float) -> float:
    """N0->N1 emergent surface tension gamma(T) in N/m (0 to 50 C)."""
    return max(0.055, 0.07564 - 1.48e-4 * temp_c)


def latent_heat_vaporization(temp_c: float) -> float:
    """N0->N1 emergent latent heat L_v(T) in J/kg."""
    return (2.501 - 0.00236 * temp_c) * 1e6


def saturation_vapor_pressure(temp_c: float) -> float:
    """N1 Clausius-Clapeyron (Magnus-Tetens) saturation vapor pressure e_s(T) in Pa."""
    return 610.94 * math.exp((17.625 * temp_c) / (temp_c + 243.04))


def capillary_rise_height(temp_c: float, r_pore: float = R_PORE_XYLEM) -> float:
    """N1->N2 subsumption: Jurin's law capillary height h = 2*gamma(T)/(rho*g*r) in m."""
    gamma = surface_tension_water(temp_c)
    return (2.0 * gamma) / (RHO_WATER * G_ACCEL * r_pore)


# ---------------------------------------------------------------------------
# Coupled Multi-Scale Simulation (N1..N6)
# ---------------------------------------------------------------------------
def simulate_hydration_chain(
    days: int = 730,
    dt_days: float = 0.25,
    enable_irrigation: bool = True,
    enable_stomatal_control: bool = True,
    seed: int = 42,
) -> Dict[str, Any]:
    """Run coupled N1-N6 hydrological/biophysical ICE chain over `days` days."""
    rng = np.random.default_rng(seed)
    n_steps = int(days / dt_days)
    t = np.arange(n_steps, dtype=float) * dt_days

    # State arrays
    temp_c_arr = np.zeros(n_steps)
    wind_arr = np.zeros(n_steps)
    h_cap_arr = np.zeros(n_steps)
    snow_arr = np.zeros(n_steps)        # mm SWE (N3)
    soil_arr = np.zeros(n_steps)        # volumetric fraction theta in [0.05, 0.48] (N2)
    atm_w_arr = np.zeros(n_steps)       # precipitable water mm (N4)
    rh_arr = np.zeros(n_steps)          # relative humidity [0, 1.3] (N4)
    precip_arr = np.zeros(n_steps)      # mm/day (N4->N3/N2)
    runoff_arr = np.zeros(n_steps)      # mm/day (N3)
    irrig_arr = np.zeros(n_steps)       # mm/day (N6->N2)
    res_arr = np.zeros(n_steps)         # reservoir storage mm eq. (N6)
    xylem_psi_arr = np.zeros(n_steps)   # MPa tension magnitude (N2)
    stomata_arr = np.zeros(n_steps)     # conductance factor in [0.15, 1.0] (N2)

    # Dimensionless ECIT relational tensions R_n(t) >= 0 (R_c = 1.0 normalized threshold)
    R2_bio = np.zeros(n_steps)          # N2 hydraulic/cavitation tension
    R3_basin = np.zeros(n_steps)        # N3 watershed melt/runoff tension
    R4_atm = np.zeros(n_steps)          # N4 atmospheric supersaturation tension
    R6_irrig = np.zeros(n_steps)        # N6 agronomic water-deficit tension

    # Physical thresholds C_min^(n)
    C_MIN_MELT_C = 0.0          # N3: snowmelt threshold (0 C)
    THETA_WILT = 0.12           # N2: permanent wilting point
    THETA_IRRIG = 0.22          # N6: agronomic irrigation trigger C_min_irrig
    THETA_FC = 0.36             # N3: soil field capacity (saturation-excess runoff)
    THETA_SAT = 0.45            # N2/N3: full porosity
    SOIL_DEPTH_MM = 450.0       # active root-zone depth (mm)
    PSI_CAV_MPA = 1.50          # N2: xylem cavitation onset C_min_cav (MPa)
    RH_CLOUD_CRIT = 1.00        # N4: cloud condensation C_min_cloud (RH = 100%)

    # Initial state (mid-winter start with snowpack, moist soil, healthy reservoir)
    snow = 110.0                # mm SWE
    theta = 0.30                # volumetric soil moisture
    atm_w = 18.0                # mm precipitable water
    reservoir = 220.0           # mm equivalent storage

    # Transition counters & pre/post discharge trackers
    n_melt_steps = 0
    n_cloud_events = 0
    n_runoff_events = 0
    n_stomatal_events = 0
    n_irrig_events = 0

    r4_pre_peaks = []
    r4_post_vals = []
    r2_pre_irrig = []
    r2_post_irrig = []
    in_cloud = False
    in_irrig = False

    # Synoptic weather noise (AR(1) moisture advection from ocean, N5)
    adv_noise = 0.0

    for i in range(n_steps):
        day = t[i]
        # --- Level N5: Diurnal + Seasonal solar forcing & thermal wind ---
        t_seas = 12.0 + 13.5 * math.sin(2.0 * math.pi * (day - 100.0) / 365.0)
        t_diur = 4.5 * math.sin(2.0 * math.pi * day)
        temp_c = t_seas + t_diur
        wind = 2.5 + 1.4 * abs(math.sin(2.0 * math.pi * day)) + 0.8 * math.cos(2.0 * math.pi * day / 365.0)

        # --- Level N0/N1: Emergent water thermodynamics ---
        e_s = saturation_vapor_pressure(temp_c)
        lv = latent_heat_vaporization(temp_c)
        h_cap = capillary_rise_height(temp_c)
        # Column saturation capacity scales with Clausius-Clapeyron e_s(T)
        w_sat = max(6.0, 26.0 * (e_s / saturation_vapor_pressure(18.0)))

        # --- Level N4: Atmospheric tension R4 & cloud/rain Psi_4 ---
        adv_noise = 0.85 * adv_noise + 0.15 * float(rng.normal(0.0, 1.0))
        rh = atm_w / w_sat
        r4 = rh / RH_CLOUD_CRIT

        precip = 0.0
        if rh >= RH_CLOUD_CRIT:
            # Phi/Psi cloud condensation & precipitation discharge
            excess = atm_w - 0.82 * w_sat
            precip = max(0.0, 1.4 * excess)  # mm/day rate
            if not in_cloud:
                n_cloud_events += 1
                r4_pre_peaks.append(r4)
                in_cloud = True
        else:
            if in_cloud:
                r4_post_vals.append(r4)
                in_cloud = False

        # Partition precipitation into snow vs rain (N1/N3 phase transition at 0 C)
        rain_in = precip if temp_c > C_MIN_MELT_C else 0.0
        snow_in = precip if temp_c <= C_MIN_MELT_C else 0.0

        # --- Level N3: Snowmelt & Watershed Runoff ---
        melt = 0.0
        if temp_c > C_MIN_MELT_C and snow > 0.0:
            melt = min(snow / dt_days, 3.2 * (temp_c - C_MIN_MELT_C))
            n_melt_steps += 1
        snow = max(0.0, snow + (snow_in - melt) * dt_days)

        # Tension N3: combined melt + soil-saturation excess pressure
        r3 = max(0.0, (theta - THETA_FC) / (THETA_SAT - THETA_FC)) + (
            0.5 * max(0.0, temp_c) / 15.0 if snow > 1.0 else 0.0
        )

        # --- Level N2: Soil-Root-Xylem Capillarity & Stomatal Control ---
        # Soil matric potential rises sharply as theta -> THETA_WILT; modulated by N1 h_cap
        s_eff = max(0.02, min(1.0, (theta - THETA_WILT) / (THETA_FC - THETA_WILT)))
        cap_factor = h_cap / capillary_rise_height(15.0)  # N1->N2 explicit subsumption
        vpd_kpa = max(0.0, (1.0 - min(1.0, rh)) * e_s / 1000.0)
        psi_xylem = (0.28 / (s_eff ** 0.85)) * (1.0 + 0.35 * vpd_kpa) / cap_factor
        r2 = psi_xylem / PSI_CAV_MPA

        if enable_stomatal_control and psi_xylem >= 0.80 * PSI_CAV_MPA:
            # Biological Psi_bio: stomatal closure limits transpiration
            stomata = max(0.15, 1.0 - 0.85 * min(1.0, (psi_xylem - 0.80 * PSI_CAV_MPA) / (0.60 * PSI_CAV_MPA)))
            if psi_xylem >= PSI_CAV_MPA:
                n_stomatal_events += 1
        else:
            stomata = 1.0

        # Evapotranspiration (N2->N4) scaled by latent heat Lv(T) and wind
        et_pot = (2.8e6 / lv) * 2.45 * vpd_kpa * (0.45 + 0.28 * wind)
        et_actual = et_pot * stomata * min(1.0, s_eff / 0.35)

        # --- Level N6: Active Techno-Hydrological Irrigation Feedback ---
        r6 = max(0.0, (THETA_IRRIG - theta) / (THETA_IRRIG - THETA_WILT))
        irrig = 0.0
        if enable_irrigation and theta < THETA_IRRIG and reservoir > 5.0:
            irrig = min(reservoir / dt_days, 14.0 * min(1.0, r6 + 0.3))
            if not in_irrig:
                n_irrig_events += 1
                r2_pre_irrig.append(r2)
                in_irrig = True
        else:
            if in_irrig:
                r2_post_irrig.append(r2)
                in_irrig = False

        # --- Soil water balance & N3 runoff discharge ---
        water_in = rain_in + melt + irrig
        theta_tentative = theta + (water_in - et_actual) * dt_days / SOIL_DEPTH_MM
        runoff = 0.0
        if theta_tentative > THETA_FC:
            runoff = (theta_tentative - THETA_FC) * SOIL_DEPTH_MM / dt_days * 0.65
            n_runoff_events += 1
        theta = max(THETA_WILT * 0.75, min(THETA_SAT, theta_tentative - runoff * dt_days / SOIL_DEPTH_MM))

        # Reservoir balance (recharged by N3 river runoff, drawn by N6 irrigation, spills to ocean)
        reservoir = max(0.0, min(450.0, reservoir + (0.65 * runoff - irrig - 0.05) * dt_days))

        # Atmospheric moisture balance (recharged by ocean advection + land ET, discharged by N4 precip)
        seas_storm = 1.0 - 0.78 * math.sin(2.0 * math.pi * (day - 100.0) / 365.0)
        ocean_evap = 1.65 * max(0.12, seas_storm) * (0.55 + 0.22 * wind) + 1.1 * adv_noise
        atm_w = max(2.0, atm_w + (max(0.0, ocean_evap) + 0.45 * et_actual - precip) * dt_days)

        # Record step
        temp_c_arr[i] = temp_c
        wind_arr[i] = wind
        h_cap_arr[i] = h_cap
        snow_arr[i] = snow
        soil_arr[i] = theta
        atm_w_arr[i] = atm_w
        rh_arr[i] = rh
        precip_arr[i] = precip
        runoff_arr[i] = runoff
        irrig_arr[i] = irrig
        res_arr[i] = reservoir
        xylem_psi_arr[i] = psi_xylem
        stomata_arr[i] = stomata
        R2_bio[i] = r2
        R3_basin[i] = r3
        R4_atm[i] = r4
        R6_irrig[i] = r6

    # Align pre/post discharge arrays
    m4 = min(len(r4_pre_peaks), len(r4_post_vals))
    r4_drop = float(np.mean(np.array(r4_pre_peaks[:m4]) - np.array(r4_post_vals[:m4]))) if m4 > 0 else 0.0

    m2 = min(len(r2_pre_irrig), len(r2_post_irrig))
    r2_drop = float(np.mean(np.array(r2_pre_irrig[:m2]) - np.array(r2_post_irrig[:m2]))) if m2 > 0 else 0.0

    return {
        "t": t,
        "temp_c": temp_c_arr,
        "h_cap": h_cap_arr,
        "snow": snow_arr,
        "soil": soil_arr,
        "rh": rh_arr,
        "precip": precip_arr,
        "runoff": runoff_arr,
        "irrig": irrig_arr,
        "reservoir": res_arr,
        "xylem_psi": xylem_psi_arr,
        "R2": R2_bio,
        "R3": R3_basin,
        "R4": R4_atm,
        "R6": R6_irrig,
        "counts": {
            "melt_steps": n_melt_steps,
            "cloud_events": n_cloud_events,
            "runoff_events": n_runoff_events,
            "stomatal_events": n_stomatal_events,
            "irrig_events": n_irrig_events,
        },
        "r4_mean_discharge_drop": r4_drop,
        "r2_mean_irrig_drop": r2_drop,
        "r2_p95": float(np.percentile(R2_bio, 95)),
        "r2_max": float(np.max(R2_bio)),
        "r4_max": float(np.max(R4_atm)),
    }


def save_figure(coupled: Dict[str, Any], ablated: Dict[str, Any], fig_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_path.parent.mkdir(parents=True, exist_ok=True)
    t = coupled["t"]

    fig, axes = plt.subplots(4, 1, figsize=(11, 10.5), sharex=True, dpi=150)
    fig.suptitle(
        "ECIT Multi-Scale Global Hydration ICE Chain (N0–N6): C_min Transitions & R_n(t) Discharge",
        fontsize=12.5,
        fontweight="bold",
        y=0.985,
    )

    # Panel 1: N5 Thermal forcing + N3 Snowpack & Runoff
    ax = axes[0]
    ax.plot(t, coupled["temp_c"], color="#c84b31", lw=0.9, alpha=0.85, label="T(t) [°C] (N5)")
    ax.axhline(0.0, color="#333333", ls="--", lw=0.9, label="C_min melt (0 °C)")
    ax.set_ylabel("Temp [°C]", color="#c84b31")
    ax2 = ax.twinx()
    ax2.fill_between(t, 0, coupled["snow"], color="#4a90d9", alpha=0.28, label="Snowpack [mm] (N3)")
    ax2.set_ylabel("Snow [mm]", color="#2b6cb0")
    ax.set_title("N5 Forzamiento diurno/estacional → N3 Deshielo y escorrentía", fontsize=10, loc="left")
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=8, frameon=True)
    ax.grid(alpha=0.25)

    # Panel 2: N4 Atmospheric tension R4(t) & precipitation discharge
    ax = axes[1]
    ax.plot(t, coupled["R4"], color="#1d4ed8", lw=1.0, label="R_4(t) = RH / RH_crit (N4)")
    ax.axhline(1.0, color="#dc2626", ls="--", lw=0.9, label="R_c^(4) = 1.0 (C_min nube)")
    ax.set_ylabel("Tensión R_4(t)")
    ax2 = ax.twinx()
    ax2.bar(t, coupled["precip"], width=0.8, color="#0ea5e9", alpha=0.45, label="Precipitación Ψ_4 [mm/d]")
    ax2.set_ylabel("Precip [mm/d]", color="#0284c7")
    ax.set_title("N4 Tensión atmosférica R_4(t) y descarga en diente de sierra vía Ψ_4 (nubes/lluvia)", fontsize=10, loc="left")
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8, frameon=True)
    ax.grid(alpha=0.25)

    # Panel 3: N2 Soil-Xylem tension WITH vs WITHOUT N6 irrigation + stomatal feedback
    ax = axes[2]
    ax.plot(t, ablated["R2"], color="#9ca3af", lw=1.0, ls=":", label="R_2(t) SIN N6/estomas (ablación)")
    ax.plot(t, coupled["R2"], color="#15803d", lw=1.2, label="R_2(t) Cadena ICE completa (N2+N6)")
    ax.axhline(1.0, color="#dc2626", ls="--", lw=0.9, label="R_c^(2) = 1.0 (C_min cavitación)")
    ax.set_ylabel("Tensión R_2(t)")
    ax2 = ax.twinx()
    ax2.fill_between(t, 0, coupled["irrig"], color="#f59e0b", alpha=0.35, label="Riego N6 [mm/d]")
    ax2.set_ylabel("Riego [mm/d]", color="#b45309")
    ax.set_title("N2 Capilaridad/Xilema (acoplado a γ(T) de N1) y estabilización por retroalimentación N6", fontsize=10, loc="left")
    l1, lb1 = ax.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8, frameon=True)
    ax.grid(alpha=0.25)

    # Panel 4: Multi-level tension envelope R_2, R_3, R_4, R_6
    ax = axes[3]
    ax.plot(t, coupled["R2"], color="#15803d", lw=1.0, label="R_2 (Xilema/Suelo)")
    ax.plot(t, coupled["R3"], color="#0284c7", lw=1.0, label="R_3 (Cuenca/Deshielo)")
    ax.plot(t, coupled["R4"], color="#1d4ed8", lw=0.9, alpha=0.8, label="R_4 (Atmósfera/Nubes)")
    ax.plot(t, coupled["R6"], color="#d97706", lw=1.0, label="R_6 (Déficit riego)")
    ax.axhline(1.0, color="#dc2626", ls="--", lw=0.9, label="Umbral crítico R_c = 1.0")
    ax.set_ylabel("R_n(t) normalizada")
    ax.set_xlabel("Tiempo [días] (2 ciclos estacionales acoplados)")
    ax.set_title("Mapa transversal de tensiones R_n(t) en la Cadena ICE (N2–N6)", fontsize=10, loc="left")
    ax.legend(loc="upper right", ncol=3, fontsize=8, frameon=True)
    ax.grid(alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.965])
    plt.savefig(fig_path, dpi=150)
    plt.close(fig)


def run_experiment(fast: bool, seed: int, out_dir: Path) -> Dict[str, Any]:
    days = 400 if fast else 730
    dt_days = 0.25

    coupled = simulate_hydration_chain(
        days=days, dt_days=dt_days, enable_irrigation=True, enable_stomatal_control=True, seed=seed
    )
    ablated = simulate_hydration_chain(
        days=days, dt_days=dt_days, enable_irrigation=False, enable_stomatal_control=False, seed=seed
    )

    fig_path = out_dir / "figures" / "exp09_hydration_multiscale_chain.png"
    save_figure(coupled, ablated, fig_path)

    c = coupled["counts"]
    all_transitions_fired = (
        c["melt_steps"] > 0
        and c["cloud_events"] >= 5
        and c["runoff_events"] > 0
        and c["irrig_events"] >= 1
    )
    cloud_discharge_ok = coupled["r4_mean_discharge_drop"] > 0.05
    irrig_stabilizes_n2 = coupled["r2_p95"] < ablated["r2_p95"] and coupled["r2_max"] < ablated["r2_max"]

    passed = all_transitions_fired and cloud_discharge_ok and irrig_stabilizes_n2
    status = "PASS" if passed else "FALSIFIED"

    metrics = {
        "days_simulated": days,
        "dt_days": dt_days,
        "n1_gamma_range_N_m": [
            round(float(surface_tension_water(float(np.max(coupled["temp_c"])))), 5),
            round(float(surface_tension_water(float(np.min(coupled["temp_c"])))), 5),
        ],
        "n2_capillary_rise_range_m": [
            round(float(np.min(coupled["h_cap"])), 4),
            round(float(np.max(coupled["h_cap"])), 4),
        ],
        "transitions_fired": c,
        "all_transitions_fired": all_transitions_fired,
        "r4_cloud_mean_discharge_drop": round(coupled["r4_mean_discharge_drop"], 4),
        "r2_irrig_mean_discharge_drop": round(coupled["r2_mean_irrig_drop"], 4),
        "r2_p95_coupled": round(coupled["r2_p95"], 4),
        "r2_p95_ablated": round(ablated["r2_p95"], 4),
        "r2_max_coupled": round(coupled["r2_max"], 4),
        "r2_max_ablated": round(ablated["r2_max"], 4),
        "n2_peak_tension_reduction_pct": round(
            100.0 * (ablated["r2_max"] - coupled["r2_max"]) / max(1e-9, ablated["r2_max"]), 2
        ),
        "cloud_discharge_ok": cloud_discharge_ok,
        "irrig_stabilizes_n2": irrig_stabilizes_n2,
    }

    summary = (
        f"Cadena ICE Hidratación Global ({days}d): transiciones={c['cloud_events']} nubes, "
        f"{c['irrig_events']} riegos, {c['runoff_events']} escorrentías; "
        f"descarga Ψ_4 ΔR_4=-{metrics['r4_cloud_mean_discharge_drop']:.3f}; "
        f"estabilización N6→N2 R_2(max)={metrics['r2_max_coupled']:.2f} vs ablado={metrics['r2_max_ablated']:.2f} "
        f"(-{metrics['n2_peak_tension_reduction_pct']:.1f}%)."
    )

    return {
        "status": status,
        "summary": summary,
        "metrics": metrics,
        "failure_mode": "" if passed else (
            f"all_transitions={all_transitions_fired}, cloud_drop={cloud_discharge_ok}, "
            f"irrig_stabilizes={irrig_stabilizes_n2}"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Exp 09: Global Hydration Multi-Scale ICE Chain")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=Path("outlet/physics_batch"))
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--agent-source", type=str, default="ecit-ci-batch")
    args = parser.parse_args()

    run_standardized_experiment(
        experiment_id="exp09_hydration_multiscale_chain",
        title="Cadena ICE Multi-Escala de Hidratación Global (N0–N6)",
        ecit_mechanism="Subsunción ICE (T30), umbrales C_min (T5/T31) y descarga de tensión R_n(t) vía Φ/Ψ",
        hypothesis=(
            "Un sistema acoplado de 6 niveles físicos (termodinámica Clausius-Clapeyron N1, "
            "capilaridad/xilema N2, deshielo/escorrentía N3, nubes/lluvia N4, ciclo diurno-estacional N5 "
            "y riego activo N6) exhibe transiciones nítidas en C_min^(n), descargas en diente de sierra "
            "de R_4(t) y estabilización de la tensión biológica R_2(t) respecto al control ablado."
        ),
        falsification_criterion=(
            "FALSIFIED si falta alguna transición física C_min, si la descarga media de R_4 tras "
            "precipitación es <= 0.05, o si la retroalimentación N6+estomas no reduce R_2(p95) y R_2(max)."
        ),
        fn=lambda: run_experiment(fast=args.fast, seed=args.seed, out_dir=args.out_dir),
        out_dir=args.out_dir,
        seed=args.seed,
        agent_source=args.agent_source,
    )


if __name__ == "__main__":
    main()
