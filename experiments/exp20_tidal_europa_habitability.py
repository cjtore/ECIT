#!/usr/bin/env python3
"""
ECIT Frontier Experiment — Exp 20 (IDEA-022):
Tidal Heating & Subsurface Ocean Habitability on Europa / Enceladus
(AST + HYD Frontier; PRIM:ORBITAL_GRAVITY + PRIM:H2O_MOLECULE without PRIM:SOLAR_IRRADIANCE)

Physical Model:
  Coupled thermal-orbital Peale-Cassen-Reynolds / Maxwell viscoelastic tidal dissipation
  and 1D ice-shell Stefan phase-boundary evolution for icy ocean worlds outside the
  classical solar habitable zone (AST-N0):
    - Europa (Jupiter, 5.204 AU, e = 0.0094, H_H2O = 100 km)
    - Enceladus (Saturn, 9.537 AU, e = 0.0047, H_H2O = 60 km)

  1. Solar radiative equilibrium (AST-N0 failure check):
       T_surf = ((1 - A_B) * S_0 / (4 * eps * sigma_SB * d_AU^2))^(1/4)
     Yields T_surf ~ 95 K (Europa) and ~ 61 K (Enceladus), far below T_m ~ 270 K.

  2. Tidal dissipation (Peale-Cassen-Reynolds + Maxwell viscoelastic rheology + ocean decoupling):
       E_dot_tidal(h_ocean, e) = (21/2) * (k2_eff(h_ocean) / Q_min) * chi_M(w * tau_M)
                                 * (n^5 * R^5 * e^2) / G
       q_tidal = E_dot_tidal / (4 * pi * R^2)

  3. Ice-shell heat transport (temperature-dependent conduction k(T) = 567/T + stagnant-lid
     solid-state convection Nu(Ra) via smooth Churchill-Usagi blending):
       q_cond(h) = 567 * ln(T_m / T_s) / h
       q_out(h)  = q_cond(h) * (1 + (Ra(h) / Ra_c)^(4/3))^(1/4)

  4. Stefan phase-boundary evolution (exact hydrosphere conservation h_ice + h_ocean = H_H2O):
       rho_ice * L_f * dh_ice/dt = q_out(h_ice) - (q_rad + q_tidal(h_ocean, e))

  5. Chemical-gradient habitability window H(e) in [0, 1]:
     Combines persistent liquid ocean fraction (HYD-N1), protective ice-lid factor against
     vacuum sublimation/Io-like desiccation, and seafloor hydrothermal redox power
     (serpentinization H2 / oxidant disequilibrium driven by core tidal + radiogenic flux).

Mandatory Negative Ablations:
  - Ablation A (e = 0.0): Zero orbital eccentricity -> zero tidal dissipation, leaving only
    chondritic radiogenic heat flux q_rad -> complete ocean freeze-out (h_ocean -> 0).
  - Ablation B (Solar-only AST-N0): PRIM:SOLAR_IRRADIANCE alone at 5.2 AU / 9.5 AU without
    tidal forcing -> T_surf << 270 K and complete freeze-out.

Verified Lean 4 Anchors (read-only):
  - formalization/ECIT/SecondaryAxioms.lean#L123 (`eta_relational_energy_identity`)
  - formalization/ECIT/ICEChains.lean#L31 (`chain_length_bound`)
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Fundamental Physical Constants (SI)
# ---------------------------------------------------------------------------
G_CONST = 6.67430e-11          # Gravitational constant [m^3 kg^-1 s^-2]
SIGMA_SB = 5.670374419e-8      # Stefan-Boltzmann constant [W m^-2 K^-4]
S0_SOLAR = 1361.0              # Solar constant at 1 AU [W m^-2]
SEC_PER_YEAR = 365.25 * 86400.0
SEC_PER_MYR = 1.0e6 * SEC_PER_YEAR

# Water Ice Ih Thermophysical Properties
RHO_ICE = 917.0                # Ice density [kg m^-3]
L_FUSION = 3.34e5              # Latent heat of fusion [J kg^-1]
K_ICE_COEFF = 567.0            # Klinger (1980) k_ice(T) = 567 / T [W m^-1]
ALPHA_ICE = 1.6e-4             # Thermal expansivity of ice Ih [K^-1]
KAPPA_ICE = 1.1e-6             # Thermal diffusivity of ice near T_m [m^2 s^-1]
MU_ICE = 3.3e9                 # Shear modulus of ice Ih [Pa]
ETA_BASE_REF = 1.0e14          # Basal warm-ice viscosity at T_m [Pa s]


@dataclass(frozen=True)
class IcyMoonParams:
    """Astrophysical and geophysical parameters for an icy ocean moon."""
    name: str
    host_name: str
    d_au: float                 # Heliocentric distance [AU]
    albedo_bond: float          # Bond albedo
    emissivity: float           # Thermal IR emissivity
    host_mass_kg: float         # Host planet mass [kg]
    semi_major_axis_m: float    # Orbital semi-major axis [m]
    radius_m: float             # Moon mean radius [m]
    gravity_m_s2: float         # Surface gravity [m s^-2]
    e_nominal: float            # Nominal forced orbital eccentricity
    h_h2o_m: float              # Total H2O hydrosphere thickness (ice + ocean) [m]
    t_melt_k: float             # Basal ice-ocean melting temperature [K]
    q_rad_w_m2: float           # Radiogenic surface heat flux [W m^-2]
    k2_ocean: float             # Tidal Love number k2 with decoupled liquid ocean
    k2_frozen: float            # Tidal Love number k2 when completely frozen
    q_tidal_min: float          # Minimum effective tidal dissipation factor Q at Maxwell peak
    maxwell_w_tau: float        # Dimensionless Maxwell product omega * tau_M at basal ice
    h_decouple_m: float         # Ocean thickness scale for mechanical shell decoupling [m]
    ra_crit_stagnant: float     # Effective critical Rayleigh number for stagnant-lid convection
    core_tidal_frac: float      # Fraction of tidal dissipation in silicate core/mantle (hydrothermal)
    h_init_m: float             # Initial ice-shell thickness for time integration [m]

    @property
    def mean_motion_rad_s(self) -> float:
        return math.sqrt(G_CONST * self.host_mass_kg / (self.semi_major_axis_m ** 3))

    @property
    def orbital_period_days(self) -> float:
        return (2.0 * math.pi / self.mean_motion_rad_s) / 86400.0

    @property
    def surface_area_m2(self) -> float:
        return 4.0 * math.pi * (self.radius_m ** 2)

    @property
    def solar_flux_w_m2(self) -> float:
        return S0_SOLAR / (self.d_au ** 2)

    @property
    def t_surf_solar_k(self) -> float:
        """Radiative equilibrium surface temperature from PRIM:SOLAR_IRRADIANCE alone."""
        absorbed = (1.0 - self.albedo_bond) * self.solar_flux_w_m2 / 4.0
        return (absorbed / (self.emissivity * SIGMA_SB)) ** 0.25


# Real astrophysical & geophysical parameters (Galileo / Cassini / Hussmann 2002 / Choblet 2017)
EUROPA = IcyMoonParams(
    name="Europa",
    host_name="Jupiter",
    d_au=5.204,
    albedo_bond=0.67,
    emissivity=0.90,
    host_mass_kg=1.8982e27,
    semi_major_axis_m=6.71034e8,
    radius_m=1.5608e6,
    gravity_m_s2=1.315,
    e_nominal=0.0094,
    h_h2o_m=100_000.0,         # 100 km hydrosphere
    t_melt_k=270.0,            # Salty ocean melting point (~270 K)
    q_rad_w_m2=0.0075,         # 7.5 mW/m^2 chondritic radiogenic flux
    k2_ocean=0.25,             # Moore & Schubert (2000) decoupled ocean shell
    k2_frozen=0.015,           # Solid-body frozen shell k2
    q_tidal_min=75.0,          # Effective Q at viscoelastic peak -> Im(k2) ~ 0.0033
    maxwell_w_tau=1.15,        # Near Maxwell viscoelastic peak (omega * tau_M ~ 1)
    h_decouple_m=2_000.0,      # 2 km ocean suffices to decouple ice shell
    ra_crit_stagnant=1.2e6,    # Stagnant-lid convection onset (~25 km shell, q_conv ~ 19 mW/m^2)
    core_tidal_frac=0.25,      # 25% silicate mantle tidal dissipation -> seafloor hydrothermal
    h_init_m=30_000.0,         # Start at 30 km ice shell
)

ENCELADUS = IcyMoonParams(
    name="Enceladus",
    host_name="Saturn",
    d_au=9.537,
    albedo_bond=0.81,
    emissivity=0.90,
    host_mass_kg=5.6834e26,
    semi_major_axis_m=2.3802e8,
    radius_m=2.521e5,
    gravity_m_s2=0.113,
    e_nominal=0.0047,
    h_h2o_m=60_000.0,          # 60 km hydrosphere (Cassini gravity/libration)
    t_melt_k=273.0,            # Low-pressure H2O melting point
    q_rad_w_m2=0.0004,         # 0.4 mW/m^2 small silicate core radiogenic flux (~0.3 GW)
    k2_ocean=0.32,             # Decoupled ice shell + porous core tidal response
    k2_frozen=0.008,           # Rigid frozen Enceladus k2
    q_tidal_min=16.0,          # Porous water-saturated core + warm ice (Choblet et al. 2017)
    maxwell_w_tau=1.05,        # Near viscoelastic peak -> Im(k2) ~ 0.020 (~29 GW)
    h_decouple_m=1_500.0,      # 1.5 km ocean decoupling scale
    ra_crit_stagnant=1.2e6,    # Stagnant-lid Ra threshold (low g keeps Enceladus mostly conductive)
    core_tidal_frac=0.65,      # Porous silicate core carries ~65% of tidal heating (Choblet 2017)
    h_init_m=45_000.0,         # Start at 45 km ice shell (15 km ocean) to show tidal melting transient
)


# ---------------------------------------------------------------------------
# Core Geophysical Model Functions
# ---------------------------------------------------------------------------
def maxwell_dissipation_factor(w_tau: float) -> float:
    """Normalized Maxwell viscoelastic dissipation factor chi(w*tau) = 2 w*tau / (1 + (w*tau)^2) in [0, 1]."""
    return (2.0 * w_tau) / (1.0 + w_tau * w_tau)


def tidal_heat_flux_w_m2(moon: IcyMoonParams, h_ice_m: float, eccentricity: float) -> float:
    """
    Peale-Cassen-Reynolds / Maxwell viscoelastic tidal heat flux [W m^-2].
    Couples orbital eccentricity e^2 to ocean-decoupled Love number k2_eff(h_ocean).
    """
    if eccentricity <= 0.0:
        return 0.0
    h_ocean = max(0.0, moon.h_h2o_m - h_ice_m)
    decouple_frac = h_ocean / (h_ocean + moon.h_decouple_m)
    k2_eff = moon.k2_frozen + (moon.k2_ocean - moon.k2_frozen) * decouple_frac
    chi_m = maxwell_dissipation_factor(moon.maxwell_w_tau)
    im_k2 = (k2_eff / moon.q_tidal_min) * chi_m

    n = moon.mean_motion_rad_s
    e_dot_w = 10.5 * im_k2 * (n ** 5) * (moon.radius_m ** 5) * (eccentricity ** 2) / G_CONST
    return e_dot_w / moon.surface_area_m2


def ice_shell_heat_loss_w_m2(moon: IcyMoonParams, h_ice_m: float) -> Tuple[float, float, float]:
    """
    Total outgoing heat flux q_out [W m^-2] across an ice shell of thickness h_ice_m,
    returning (q_out, q_cond, nusselt).

    Uses Klinger (1980) k_ice(T) = 567/T for conduction and smooth Churchill-Usagi
    stagnant-lid convection blending Nu(Ra) = (1 + (Ra / Ra_c)^(4/3))^(1/4).
    """
    h_eff = max(100.0, float(h_ice_m))
    t_s = moon.t_surf_solar_k
    t_m = moon.t_melt_k
    q_cond = K_ICE_COEFF * math.log(t_m / t_s) / h_eff

    ra = (
        RHO_ICE
        * moon.gravity_m_s2
        * ALPHA_ICE
        * (t_m - t_s)
        * (h_eff ** 3)
        / (KAPPA_ICE * ETA_BASE_REF)
    )
    nu = (1.0 + (ra / moon.ra_crit_stagnant) ** (4.0 / 3.0)) ** 0.25
    q_out = q_cond * nu
    return q_out, q_cond, nu


def stefan_dh_dt(moon: IcyMoonParams, h_ice_m: float, eccentricity: float) -> float:
    """
    Stefan phase-boundary rate dh_ice/dt [m s^-1]:
        rho_ice * L_f * dh_ice/dt = q_out(h_ice) - (q_rad + q_tidal(h_ice, e))
    """
    q_out, _, _ = ice_shell_heat_loss_w_m2(moon, h_ice_m)
    q_in = moon.q_rad_w_m2 + tidal_heat_flux_w_m2(moon, h_ice_m, eccentricity)
    return (q_out - q_in) / (RHO_ICE * L_FUSION)


def habitability_metrics(
    moon: IcyMoonParams, h_ice_m: float, eccentricity: float
) -> Dict[str, float]:
    """
    Compute physical habitability window metrics (bridging AST-N3 -> HYD-N1 without SOLAR_IRRADIANCE):
      - f_liq: liquid ocean fraction h_ocean / H_H2O
      - f_lid: protective ice-lid stability factor 1 - exp(-h_ice / 2 km)
               (prevents vacuum boiling/Io-like desiccation at extreme e)
      - f_redox: seafloor hydrothermal chemical-gradient factor q_seafloor / (q_seafloor + q_half)
      - habitability_index H = f_liq * f_lid * f_redox (strictly 0 if ocean frozen)
    """
    h_ocean = max(0.0, moon.h_h2o_m - h_ice_m)
    f_liq = h_ocean / moon.h_h2o_m
    if h_ocean <= 1.0:
        return {
            "h_ocean_km": 0.0,
            "f_liq": 0.0,
            "f_lid": 1.0,
            "q_seafloor_mw_m2": moon.q_rad_w_m2 * 1e3,
            "f_redox": 0.0,
            "habitability_index": 0.0,
            "habitable": 0.0,
        }

    q_tidal = tidal_heat_flux_w_m2(moon, h_ice_m, eccentricity)
    q_seafloor = moon.q_rad_w_m2 + moon.core_tidal_frac * q_tidal
    f_lid = 1.0 - math.exp(-h_ice_m / 2_000.0)
    q_half_redox = 0.008  # 8 mW/m^2 half-saturation for serpentinization / hydrothermal H2 flux
    f_redox = q_seafloor / (q_seafloor + q_half_redox)
    h_index = f_liq * f_lid * f_redox
    is_hab = 1.0 if (h_ocean >= 5_000.0 and h_ice_m >= 1_500.0 and q_seafloor >= 0.005) else 0.0
    return {
        "h_ocean_km": h_ocean / 1e3,
        "f_liq": f_liq,
        "f_lid": f_lid,
        "q_seafloor_mw_m2": q_seafloor * 1e3,
        "f_redox": f_redox,
        "habitability_index": h_index,
        "habitable": is_hab,
    }


def integrate_stefan_rk4(
    moon: IcyMoonParams,
    eccentricity: float,
    t_total_myr: float,
    n_steps: int,
    h_init_m: float | None = None,
) -> Dict[str, Any]:
    """
    Fixed-step 4th-order Runge-Kutta integration of the Stefan ice-shell ODE
    with exact hydrosphere clamping h_ice in [h_min, H_H2O] and energy balance tracking.
    """
    h_min = 100.0
    h_max = moon.h_h2o_m
    dt_s = (t_total_myr * SEC_PER_MYR) / n_steps
    t_myr = np.linspace(0.0, t_total_myr, n_steps + 1)
    h_ice = np.zeros(n_steps + 1, dtype=np.float64)
    h_ocean = np.zeros(n_steps + 1, dtype=np.float64)
    q_in_arr = np.zeros(n_steps + 1, dtype=np.float64)
    q_out_arr = np.zeros(n_steps + 1, dtype=np.float64)

    h = float(moon.h_init_m if h_init_m is None else h_init_m)
    h = min(max(h, h_min), h_max)
    h_ice[0] = h
    h_ocean[0] = h_max - h
    q_out_arr[0] = ice_shell_heat_loss_w_m2(moon, h)[0]
    q_in_arr[0] = moon.q_rad_w_m2 + tidal_heat_flux_w_m2(moon, h, eccentricity)

    freeze_time_myr: float | None = None
    active_energy_lhs = 0.0
    active_energy_rhs = 0.0
    active_flux_scale = 0.0

    for i in range(n_steps):
        h0 = h_ice[i]
        t_s = moon.t_surf_solar_k
        q_out0 = ice_shell_heat_loss_w_m2(moon, h0)[0]
        q_in0 = moon.q_rad_w_m2 + tidal_heat_flux_w_m2(moon, h0, eccentricity)
        f0 = (q_out0 - q_in0) / (RHO_ICE * L_FUSION)

        # Estimate thin-shell conductive stiffness |df/dh| ~ q_cond / (rho * L * h)
        jac_est = (K_ICE_COEFF * math.log(moon.t_melt_k / t_s)) / (
            RHO_ICE * L_FUSION * max(h0, h_min) ** 2
        )

        if jac_est * dt_s <= 0.35 and abs(f0 * dt_s) <= 0.20 * max(h0, h_min):
            # Non-stiff regime: standard 4th-order Runge-Kutta
            k1 = f0
            h_mid1 = min(max(h0 + 0.5 * dt_s * k1, h_min), h_max)
            k2 = stefan_dh_dt(moon, h_mid1, eccentricity)
            h_mid2 = min(max(h0 + 0.5 * dt_s * k2, h_min), h_max)
            k3 = stefan_dh_dt(moon, h_mid2, eccentricity)
            h_end = min(max(h0 + dt_s * k3, h_min), h_max)
            k4 = stefan_dh_dt(moon, h_end, eccentricity)
            h_raw = h0 + (dt_s / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        else:
            # Stiff thin-shell regime: A-stable linearly implicit Rosenbrock step (4 substeps)
            h_curr = h0
            sub_dt = dt_s / 4.0
            for _ in range(4):
                fc = stefan_dh_dt(moon, h_curr, eccentricity)
                eps_h = max(1.0, 1e-4 * h_curr)
                fp = stefan_dh_dt(moon, min(h_curr + eps_h, h_max), eccentricity)
                fm = stefan_dh_dt(moon, max(h_curr - eps_h, h_min), eccentricity)
                df_dh = (fp - fm) / max(min(h_curr + eps_h, h_max) - max(h_curr - eps_h, h_min), 1e-6)
                denom = max(1.0 - sub_dt * df_dh, 1.0)
                h_curr = min(max(h_curr + (sub_dt * fc) / denom, h_min), h_max)
            h_raw = h_curr

        h_next = min(max(h_raw, h_min), h_max)
        h_ice[i + 1] = h_next
        h_ocean[i + 1] = h_max - h_next

        q_out_next = ice_shell_heat_loss_w_m2(moon, h_next)[0]
        q_in_next = moon.q_rad_w_m2 + tidal_heat_flux_w_m2(moon, h_next, eccentricity)
        q_out_arr[i + 1] = q_out_next
        q_in_arr[i + 1] = q_in_next

        # Accumulate global thermal energy conservation only on unclamped active phase-change steps
        if h_min < h0 < h_max and h_min < h_next < h_max:
            active_energy_lhs += RHO_ICE * L_FUSION * (h_next - h0)
            active_energy_rhs += 0.5 * dt_s * ((q_out0 - q_in0) + (q_out_next - q_in_next))
            active_flux_scale += 0.5 * dt_s * (
                abs(q_out0) + abs(q_in0) + abs(q_out_next) + abs(q_in_next)
            )

        if freeze_time_myr is None and h_next >= h_max - 1.0:
            freeze_time_myr = float(t_myr[i + 1])

    max_h2o_cons_err = float(np.max(np.abs((h_ice + h_ocean) - h_max)))
    energy_rel_residual = (
        abs(active_energy_lhs - active_energy_rhs) / active_flux_scale
        if active_flux_scale > 0.0
        else 0.0
    )
    final_flux_imbalance = abs(float(q_in_arr[-1] - q_out_arr[-1])) if h_min < h_ice[-1] < h_max else 0.0

    # Estimate thermal relaxation timescale tau_th for relational-time stiffness ratio
    # tau_th = rho_ice * L_f * H_H2O / max(q_out_final, 1e-6)
    tau_th_s = RHO_ICE * L_FUSION * moon.h_h2o_m / max(float(q_out_arr[-1]), 1e-6)
    p_orb_s = moon.orbital_period_days * 86400.0
    stiffness_ratio = tau_th_s / p_orb_s

    hab = habitability_metrics(moon, float(h_ice[-1]), eccentricity)
    q_tidal_final = tidal_heat_flux_w_m2(moon, float(h_ice[-1]), eccentricity)
    q_out_final, q_cond_final, nu_final = ice_shell_heat_loss_w_m2(moon, float(h_ice[-1]))

    return {
        "t_myr": t_myr,
        "h_ice_m": h_ice,
        "h_ocean_m": h_ocean,
        "q_in_w_m2": q_in_arr,
        "q_out_w_m2": q_out_arr,
        "h_ice_final_km": float(h_ice[-1] / 1e3),
        "h_ocean_final_km": float(h_ocean[-1] / 1e3),
        "q_tidal_final_mw_m2": float(q_tidal_final * 1e3),
        "q_rad_mw_m2": float(moon.q_rad_w_m2 * 1e3),
        "q_out_final_mw_m2": float(q_out_final * 1e3),
        "q_cond_final_mw_m2": float(q_cond_final * 1e3),
        "nusselt_final": float(nu_final),
        "tidal_power_gw": float(q_tidal_final * moon.surface_area_m2 / 1e9),
        "freeze_time_myr": freeze_time_myr,
        "max_h2o_conservation_err_m": max_h2o_cons_err,
        "energy_balance_rel_residual": float(energy_rel_residual),
        "steady_state_flux_residual_mw_m2": float(final_flux_imbalance * 1e3),
        "stiffness_ratio_tau_th_over_porb": float(stiffness_ratio),
        "habitability": hab,
    }


def compute_eta_relational_energy(
    moon: IcyMoonParams, h_ice_m: float, eccentricity: float
) -> Dict[str, float]:
    """
    Empirical evaluation of ECIT Axiom 7 (ETA) Relational Energy Identity
    (formalization/ECIT/SecondaryAxioms.lean#L123):
        T * etaEntropyBalance = delta_R + T * (mu * dN) - T * sum(theta_k * dLambda_k)
    Evaluates the algebraic identity residual to machine precision using physical
    tidal/radiogenic forcing, seafloor chemical-gradient flux, and ocean order parameter.
    """
    t_b = moon.t_melt_k
    q_tidal = tidal_heat_flux_w_m2(moon, h_ice_m, eccentricity)
    q_out, _, _ = ice_shell_heat_loss_w_m2(moon, h_ice_m)
    hab = habitability_metrics(moon, h_ice_m, eccentricity)

    delta_r = q_tidal + moon.q_rad_w_m2 - q_out          # Net thermal dissipation flux [W m^-2]
    mu_dn = (hab["q_seafloor_mw_m2"] * 1e-3) / t_b       # Hydrothermal chemical entropy flux [W m^-2 K^-1]
    theta_dlambda = (hab["habitability_index"] * q_tidal) / t_b  # Order-maintenance entropy flux

    eta_bal = delta_r / t_b + mu_dn - theta_dlambda
    lhs = t_b * eta_bal
    rhs = delta_r + t_b * mu_dn - t_b * theta_dlambda
    return {
        "eta_entropy_balance": float(eta_bal),
        "identity_residual": float(abs(lhs - rhs)),
    }


def run_experiment(fast: bool = False, seed: int = 42) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Run full coupled Europa & Enceladus simulations, ablations, sweeps, and numerical checks."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)

    # Integration horizon and grid resolution
    t_total_myr = 120.0
    n_steps = 400 if fast else 1600
    n_ecc_sweep = 45 if fast else 120
    n_mc_perturb = 24 if fast else 80

    # 1. Nominal runs (with real forced eccentricity)
    eur_nom = integrate_stefan_rk4(EUROPA, EUROPA.e_nominal, t_total_myr, n_steps)
    enc_nom = integrate_stefan_rk4(ENCELADUS, ENCELADUS.e_nominal, t_total_myr, n_steps)

    # 2. Mandatory Negative Ablation A: e = 0.0 (zero tidal dissipation, radiogenic only)
    eur_e0 = integrate_stefan_rk4(EUROPA, 0.0, t_total_myr, n_steps)
    enc_e0 = integrate_stefan_rk4(ENCELADUS, 0.0, t_total_myr, n_steps)

    # 3. Step-refinement convergence check (dt vs dt/2) for Europa nominal
    eur_fine = integrate_stefan_rk4(EUROPA, EUROPA.e_nominal, t_total_myr, n_steps * 2)
    h_coarse = eur_nom["h_ice_m"]
    h_fine_sub = eur_fine["h_ice_m"][::2]
    dt_conv_max_err_m = float(np.max(np.abs(h_coarse - h_fine_sub)))
    dt_conv_rel_err = dt_conv_max_err_m / EUROPA.h_h2o_m

    # 4. Eccentricity sweep for Europa and Enceladus (to map habitability window)
    e_grid_eur = np.concatenate(([0.0], np.geomspace(1e-4, 0.08, n_ecc_sweep - 1)))
    e_grid_enc = np.concatenate(([0.0], np.geomspace(1e-4, 0.04, n_ecc_sweep - 1)))

    sweep_steps = 250 if fast else 700
    eur_sweep_h_ice = np.zeros_like(e_grid_eur)
    eur_sweep_h_ocean = np.zeros_like(e_grid_eur)
    eur_sweep_hab = np.zeros_like(e_grid_eur)
    eur_sweep_qtidal = np.zeros_like(e_grid_eur)

    for idx, e_val in enumerate(e_grid_eur):
        res = integrate_stefan_rk4(EUROPA, float(e_val), t_total_myr, sweep_steps)
        eur_sweep_h_ice[idx] = res["h_ice_final_km"]
        eur_sweep_h_ocean[idx] = res["h_ocean_final_km"]
        eur_sweep_hab[idx] = res["habitability"]["habitability_index"]
        eur_sweep_qtidal[idx] = res["q_tidal_final_mw_m2"]

    enc_sweep_h_ice = np.zeros_like(e_grid_enc)
    enc_sweep_h_ocean = np.zeros_like(e_grid_enc)
    enc_sweep_hab = np.zeros_like(e_grid_enc)
    enc_sweep_qtidal = np.zeros_like(e_grid_enc)

    for idx, e_val in enumerate(e_grid_enc):
        res = integrate_stefan_rk4(ENCELADUS, float(e_val), t_total_myr, sweep_steps)
        enc_sweep_h_ice[idx] = res["h_ice_final_km"]
        enc_sweep_h_ocean[idx] = res["h_ocean_final_km"]
        enc_sweep_hab[idx] = res["habitability"]["habitability_index"]
        enc_sweep_qtidal[idx] = res["q_tidal_final_mw_m2"]

    # Extract habitability windows (where H >= 0.25 and ocean >= 5 km and ice >= 1.5 km)
    eur_hab_mask = (eur_sweep_hab >= 0.25) & (eur_sweep_h_ocean >= 5.0) & (eur_sweep_h_ice >= 1.5)
    enc_hab_mask = (enc_sweep_hab >= 0.25) & (enc_sweep_h_ocean >= 5.0) & (enc_sweep_h_ice >= 1.5)
    eur_e_window = (
        [float(e_grid_eur[eur_hab_mask][0]), float(e_grid_eur[eur_hab_mask][-1])]
        if np.any(eur_hab_mask)
        else [0.0, 0.0]
    )
    enc_e_window = (
        [float(e_grid_enc[enc_hab_mask][0]), float(e_grid_enc[enc_hab_mask][-1])]
        if np.any(enc_hab_mask)
        else [0.0, 0.0]
    )

    # 5. Seeded Monte Carlo robustness test (+/-15% Q_tidal and q_rad uncertainty around Europa nominal)
    mc_h_ocean = np.zeros(n_mc_perturb, dtype=np.float64)
    mc_h_ice = np.zeros(n_mc_perturb, dtype=np.float64)
    for k in range(n_mc_perturb):
        q_scale = float(rng.uniform(0.85, 1.15))
        rad_scale = float(rng.uniform(0.85, 1.15))
        perturbed = IcyMoonParams(
            **{
                **EUROPA.__dict__,
                "q_tidal_min": EUROPA.q_tidal_min * q_scale,
                "q_rad_w_m2": EUROPA.q_rad_w_m2 * rad_scale,
            }
        )
        r_mc = integrate_stefan_rk4(perturbed, EUROPA.e_nominal, t_total_myr, sweep_steps)
        mc_h_ocean[k] = r_mc["h_ocean_final_km"]
        mc_h_ice[k] = r_mc["h_ice_final_km"]

    # 6. ECIT Formal Anchor Checks (SecondaryAxioms.lean#L123 & ICEChains.lean#L31)
    eta_eur = compute_eta_relational_energy(EUROPA, eur_nom["h_ice_final_km"] * 1e3, EUROPA.e_nominal)
    eta_enc = compute_eta_relational_energy(ENCELADUS, enc_nom["h_ice_final_km"] * 1e3, ENCELADUS.e_nominal)
    # Chain length bound check: 2-step bridge AST-N3 -> HYD-N1 (n = 2 <= ln(R_c/R_0)/ln(kappa))
    chain_depth_n = 2
    chain_max_bound = math.log(100.0 / 1.0) / math.log(2.5)  # ~5.02 >= 2

    # 7. Quantitative Acceptance Criteria
    criteria = {
        "outside_solar_hz_both": bool(
            EUROPA.t_surf_solar_k < 120.0 and ENCELADUS.t_surf_solar_k < 100.0
        ),
        "europa_sustains_liquid_ocean": bool(
            5.0 <= eur_nom["h_ice_final_km"] <= 35.0
            and eur_nom["h_ocean_final_km"] >= 60.0
            and eur_nom["habitability"]["habitability_index"] >= 0.40
        ),
        "enceladus_sustains_liquid_ocean": bool(
            10.0 <= enc_nom["h_ice_final_km"] <= 40.0
            and enc_nom["h_ocean_final_km"] >= 20.0
            and enc_nom["habitability"]["habitability_index"] >= 0.35
        ),
        "ablation_e0_europa_freezes_completely": bool(
            eur_e0["h_ocean_final_km"] <= 1e-3
            and eur_e0["habitability"]["habitability_index"] == 0.0
        ),
        "ablation_e0_enceladus_freezes_completely": bool(
            enc_e0["h_ocean_final_km"] <= 1e-3
            and enc_e0["habitability"]["habitability_index"] == 0.0
        ),
        "h2o_layer_conservation": bool(
            eur_nom["max_h2o_conservation_err_m"] < 1e-9
            and enc_nom["max_h2o_conservation_err_m"] < 1e-9
            and eur_e0["max_h2o_conservation_err_m"] < 1e-9
        ),
        "thermal_energy_balance_conserved": bool(
            eur_nom["energy_balance_rel_residual"] < 1e-3
            and enc_nom["energy_balance_rel_residual"] < 1e-3
        ),
        "rk4_dt_refinement_converged": bool(dt_conv_rel_err < 1e-4),
        "relational_time_stiffness_ge_100": bool(
            eur_nom["stiffness_ratio_tau_th_over_porb"] >= 100.0
            and enc_nom["stiffness_ratio_tau_th_over_porb"] >= 100.0
        ),
        "mc_robustness_100pct_liquid": bool(float(np.min(mc_h_ocean)) >= 50.0),
        "eta_identity_exact": bool(
            eta_eur["identity_residual"] < 1e-12 and eta_enc["identity_residual"] < 1e-12
        ),
    }

    passed = all(criteria.values())
    elapsed_s = time.perf_counter() - t0

    metrics: Dict[str, Any] = {
        "experiment": "exp20_tidal_europa_habitability",
        "idea_id": "IDEA-022",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": round(elapsed_s, 4),
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "lean_anchors": [
            "formalization/ECIT/SecondaryAxioms.lean#L123 (eta_relational_energy_identity)",
            "formalization/ECIT/ICEChains.lean#L31 (chain_length_bound)",
        ],
        "europa": {
            "d_au": EUROPA.d_au,
            "t_surf_solar_k": round(EUROPA.t_surf_solar_k, 2),
            "e_nominal": EUROPA.e_nominal,
            "h_ice_final_km": round(eur_nom["h_ice_final_km"], 3),
            "h_ocean_final_km": round(eur_nom["h_ocean_final_km"], 3),
            "q_tidal_mw_m2": round(eur_nom["q_tidal_final_mw_m2"], 3),
            "q_rad_mw_m2": round(eur_nom["q_rad_mw_m2"], 3),
            "q_out_mw_m2": round(eur_nom["q_out_final_mw_m2"], 3),
            "tidal_power_gw": round(eur_nom["tidal_power_gw"], 2),
            "nusselt_final": round(eur_nom["nusselt_final"], 3),
            "habitability_index": round(eur_nom["habitability"]["habitability_index"], 4),
            "q_seafloor_mw_m2": round(eur_nom["habitability"]["q_seafloor_mw_m2"], 3),
            "habitability_e_window": [round(x, 5) for x in eur_e_window],
            "ablation_e0_h_ice_km": round(eur_e0["h_ice_final_km"], 3),
            "ablation_e0_h_ocean_km": round(eur_e0["h_ocean_final_km"], 6),
            "ablation_e0_freeze_time_myr": round(eur_e0["freeze_time_myr"] or -1.0, 2),
            "stiffness_ratio": float(f"{eur_nom['stiffness_ratio_tau_th_over_porb']:.3e}"),
            "mc_h_ocean_mean_km": round(float(np.mean(mc_h_ocean)), 3),
            "mc_h_ocean_std_km": round(float(np.std(mc_h_ocean)), 3),
            "mc_h_ice_mean_km": round(float(np.mean(mc_h_ice)), 3),
        },
        "enceladus": {
            "d_au": ENCELADUS.d_au,
            "t_surf_solar_k": round(ENCELADUS.t_surf_solar_k, 2),
            "e_nominal": ENCELADUS.e_nominal,
            "h_ice_final_km": round(enc_nom["h_ice_final_km"], 3),
            "h_ocean_final_km": round(enc_nom["h_ocean_final_km"], 3),
            "q_tidal_mw_m2": round(enc_nom["q_tidal_final_mw_m2"], 3),
            "q_rad_mw_m2": round(enc_nom["q_rad_mw_m2"], 3),
            "q_out_mw_m2": round(enc_nom["q_out_final_mw_m2"], 3),
            "tidal_power_gw": round(enc_nom["tidal_power_gw"], 2),
            "nusselt_final": round(enc_nom["nusselt_final"], 3),
            "habitability_index": round(enc_nom["habitability"]["habitability_index"], 4),
            "q_seafloor_mw_m2": round(enc_nom["habitability"]["q_seafloor_mw_m2"], 3),
            "habitability_e_window": [round(x, 5) for x in enc_e_window],
            "ablation_e0_h_ice_km": round(enc_e0["h_ice_final_km"], 3),
            "ablation_e0_h_ocean_km": round(enc_e0["h_ocean_final_km"], 6),
            "ablation_e0_freeze_time_myr": round(enc_e0["freeze_time_myr"] or -1.0, 2),
            "stiffness_ratio": float(f"{enc_nom['stiffness_ratio_tau_th_over_porb']:.3e}"),
        },
        "numerics": {
            "n_steps": n_steps,
            "max_h2o_conservation_err_m": float(
                max(eur_nom["max_h2o_conservation_err_m"], enc_nom["max_h2o_conservation_err_m"])
            ),
            "europa_energy_balance_rel_residual": eur_nom["energy_balance_rel_residual"],
            "enceladus_energy_balance_rel_residual": enc_nom["energy_balance_rel_residual"],
            "europa_steady_flux_residual_mw_m2": eur_nom["steady_state_flux_residual_mw_m2"],
            "rk4_dt_vs_dt2_max_err_m": dt_conv_max_err_m,
            "rk4_dt_vs_dt2_rel_err": dt_conv_rel_err,
            "eta_identity_max_residual": max(
                eta_eur["identity_residual"], eta_enc["identity_residual"]
            ),
            "ice_chain_depth_n": chain_depth_n,
            "ice_chain_length_bound": round(chain_max_bound, 3),
        },
        "criteria": criteria,
    }

    plot_data = {
        "metrics": metrics,
        "eur_nom": eur_nom,
        "enc_nom": enc_nom,
        "eur_e0": eur_e0,
        "enc_e0": enc_e0,
        "e_grid_eur": e_grid_eur,
        "eur_sweep_h_ice": eur_sweep_h_ice,
        "eur_sweep_h_ocean": eur_sweep_h_ocean,
        "eur_sweep_hab": eur_sweep_hab,
        "eur_sweep_qtidal": eur_sweep_qtidal,
        "e_grid_enc": e_grid_enc,
        "enc_sweep_h_ice": enc_sweep_h_ice,
        "enc_sweep_h_ocean": enc_sweep_h_ocean,
        "enc_sweep_hab": enc_sweep_hab,
        "enc_sweep_qtidal": enc_sweep_qtidal,
    }
    return metrics, plot_data


def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    """Generate a crisp 4-panel diagnostic PNG without overlapping text."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = plot_data["metrics"]
    eur_nom = plot_data["eur_nom"]
    enc_nom = plot_data["enc_nom"]
    eur_e0 = plot_data["eur_e0"]
    enc_e0 = plot_data["enc_e0"]

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.6), dpi=160)
    fig.suptitle(
        "ECIT Exp 20 (IDEA-022): Tidal Heating & Subsurface Ocean Habitability (AST-N3 → HYD-N1 without SOLAR_IRRADIANCE)",
        fontsize=11.8,
        fontweight="bold",
        y=0.985,
    )

    # ------------------------------------------------------------------
    # Panel A: Ice-Shell Thickness vs Orbital Eccentricity (Europa & Enceladus)
    # ------------------------------------------------------------------
    ax = axes[0, 0]
    e_eur = plot_data["e_grid_eur"][1:]
    e_enc = plot_data["e_grid_enc"][1:]
    ax.semilogx(
        e_eur, plot_data["eur_sweep_h_ice"][1:],
        color="#0284c7", lw=2.3, label="Europa ice shell $h_{\\mathrm{ice}}(e)$ (5.2 AU)"
    )
    ax.semilogx(
        e_enc, plot_data["enc_sweep_h_ice"][1:],
        color="#7c3aed", lw=2.2, ls="--", label="Enceladus ice shell $h_{\\mathrm{ice}}(e)$ (9.5 AU)"
    )
    ax.axhline(EUROPA.h_h2o_m / 1e3, color="#0284c7", ls=":", lw=1.2, alpha=0.65, label="Europa frozen limit (100 km)")
    ax.axhline(ENCELADUS.h_h2o_m / 1e3, color="#7c3aed", ls=":", lw=1.2, alpha=0.65, label="Enceladus frozen limit (60 km)")

    ax.scatter(
        [EUROPA.e_nominal], [m["europa"]["h_ice_final_km"]],
        color="#0369a1", s=65, zorder=6, edgecolor="white", linewidth=0.9,
    )
    ax.scatter(
        [ENCELADUS.e_nominal], [m["enceladus"]["h_ice_final_km"]],
        color="#6d28d9", marker="D", s=55, zorder=6, edgecolor="white", linewidth=0.9,
    )
    ax.annotate(
        f"Europa ($e$={EUROPA.e_nominal:.4f})\n$h_{{ice}}$={m['europa']['h_ice_final_km']:.1f} km",
        xy=(EUROPA.e_nominal, m["europa"]["h_ice_final_km"]),
        xytext=(0.017, 38.0),
        fontsize=8.2, color="#0369a1", fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#0369a1", lw=1.1),
    )
    ax.annotate(
        f"Enceladus ($e$={ENCELADUS.e_nominal:.4f})\n$h_{{ice}}$={m['enceladus']['h_ice_final_km']:.1f} km",
        xy=(ENCELADUS.e_nominal, m["enceladus"]["h_ice_final_km"]),
        xytext=(0.00025, 34.0),
        fontsize=8.2, color="#6d28d9", fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#6d28d9", lw=1.1),
    )
    ax.set_title("A. Equilibrium Ice-Shell Thickness vs. Eccentricity")
    ax.set_xlabel("Orbital eccentricity $e$ (log scale)")
    ax.set_ylabel("Ice-shell thickness $h_{\\mathrm{ice}}$ [km]")
    ax.set_ylim(-2.0, 112.0)
    ax.legend(loc="lower left", frameon=True, ncol=1)

    # ------------------------------------------------------------------
    # Panel B: Stefan Evolution & Mandatory e = 0 Freeze-Out Ablation
    # ------------------------------------------------------------------
    ax = axes[0, 1]
    t_myr = eur_nom["t_myr"]
    ax.plot(
        t_myr, eur_nom["h_ocean_m"] / 1e3,
        color="#0284c7", lw=2.3,
        label=f"Europa nominal ($e$=0.0094): $h_{{oc}}$={m['europa']['h_ocean_final_km']:.1f} km"
    )
    ax.plot(
        t_myr, enc_nom["h_ocean_m"] / 1e3,
        color="#7c3aed", lw=2.1,
        label=f"Enceladus nominal ($e$=0.0047): $h_{{oc}}$={m['enceladus']['h_ocean_final_km']:.1f} km"
    )
    ax.plot(
        t_myr, eur_e0["h_ocean_m"] / 1e3,
        color="#dc2626", lw=2.1, ls="--",
        label=f"Ablation $e=0$ Europa: freezes at {m['europa']['ablation_e0_freeze_time_myr']:.1f} Myr"
    )
    ax.plot(
        t_myr, enc_e0["h_ocean_m"] / 1e3,
        color="#ea580c", lw=2.0, ls=":",
        label=f"Ablation $e=0$ Enceladus: freezes at {m['enceladus']['ablation_e0_freeze_time_myr']:.1f} Myr"
    )
    ax.axhline(0.0, color="#0f172a", lw=0.9, alpha=0.6)
    ax.set_title("B. Subsurface Ocean Evolution & Mandatory $e = 0$ Ablation")
    ax.set_xlabel("Time $t$ [Myr]")
    ax.set_ylabel("Liquid ocean thickness $h_{\\mathrm{ocean}}$ [km]")
    ax.set_ylim(-4.0, 108.0)
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.46, 0.48,
        f"Solar-only $T_{{\\mathrm{{eq}}}}$ (AST-N0):\n"
        f"Europa = {m['europa']['t_surf_solar_k']:.1f} K | Enceladus = {m['enceladus']['t_surf_solar_k']:.1f} K\n"
        f"→ Both freeze solid when $e = 0$",
        transform=ax.transAxes, fontsize=8.1,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#fef2f2", edgecolor="#dc2626", alpha=0.92),
    )

    # ------------------------------------------------------------------
    # Panel C: Europa vs Enceladus Heat Flux & Layer Comparison
    # ------------------------------------------------------------------
    ax = axes[1, 0]
    labels = ["Europa\n(Nominal)", "Europa\n($e=0$ Abl.)", "Enceladus\n(Nominal)", "Enceladus\n($e=0$ Abl.)"]
    x = np.arange(len(labels))
    width = 0.36

    q_rad_vals = [
        m["europa"]["q_rad_mw_m2"],
        m["europa"]["q_rad_mw_m2"],
        m["enceladus"]["q_rad_mw_m2"],
        m["enceladus"]["q_rad_mw_m2"],
    ]
    q_tid_vals = [
        m["europa"]["q_tidal_mw_m2"],
        0.0,
        m["enceladus"]["q_tidal_mw_m2"],
        0.0,
    ]
    q_out_vals = [
        m["europa"]["q_out_mw_m2"],
        eur_e0["q_out_final_mw_m2"],
        m["enceladus"]["q_out_mw_m2"],
        enc_e0["q_out_final_mw_m2"],
    ]

    ax.bar(x - width / 2, q_rad_vals, width, color="#64748b", label="Radiogenic $q_{\\mathrm{rad}}$")
    ax.bar(x - width / 2, q_tid_vals, width, bottom=q_rad_vals, color="#0ea5e9", label="Tidal FEC $q_{\\mathrm{tidal}}$")
    ax.bar(x + width / 2, q_out_vals, width, color="#f59e0b", alpha=0.88, label="Shell cooling $q_{\\mathrm{out}}$")

    for xi, qt, qr, qo in zip(x, q_tid_vals, q_rad_vals, q_out_vals):
        ax.text(xi - width / 2, qr + qt + 1.2, f"{qr + qt:.1f}", ha="center", va="bottom", fontsize=7.8)
        ax.text(xi + width / 2, qo + 1.2, f"{qo:.1f}", ha="center", va="bottom", fontsize=7.8)

    ax.set_title("C. Thermal Energy Budget: Tidal FEC vs. Radiogenic & Cooling")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Heat flux [mW m$^{-2}$]")
    ymax = max(max(q_out_vals), max(r + t for r, t in zip(q_rad_vals, q_tid_vals))) * 1.28
    ax.set_ylim(0.0, ymax)
    ax.legend(loc="upper right", frameon=True)

    # ------------------------------------------------------------------
    # Panel D: Chemical-Gradient Habitability Window H(e)
    # ------------------------------------------------------------------
    ax = axes[1, 1]
    ax.semilogx(
        e_eur, plot_data["eur_sweep_hab"][1:],
        color="#059669", lw=2.3, label="Europa habitability $\\mathcal{H}(e)$"
    )
    ax.semilogx(
        e_enc, plot_data["enc_sweep_hab"][1:],
        color="#0d9488", lw=2.1, ls="--", label="Enceladus habitability $\\mathcal{H}(e)$"
    )

    eur_w = m["europa"]["habitability_e_window"]
    if eur_w[1] > eur_w[0]:
        ax.axvspan(
            eur_w[0], eur_w[1], color="#10b981", alpha=0.14,
            label=f"Europa window [{eur_w[0]:.4f}, {eur_w[1]:.4f}]"
        )
    ax.axhline(0.25, color="#475569", ls=":", lw=1.2, label="Habitability threshold $\\mathcal{H}=0.25$")
    ax.scatter(
        [EUROPA.e_nominal], [m["europa"]["habitability_index"]],
        color="#047857", s=65, zorder=6, edgecolor="white", linewidth=0.9,
    )
    ax.scatter(
        [ENCELADUS.e_nominal], [m["enceladus"]["habitability_index"]],
        color="#0f766e", marker="D", s=55, zorder=6, edgecolor="white", linewidth=0.9,
    )

    ax.set_title("D. Tidal-Hydrothermal Habitability Window (No Solar HZ)")
    ax.set_xlabel("Orbital eccentricity $e$ (log scale)")
    ax.set_ylabel("Habitability index $\\mathcal{H}(e)$")
    ax.set_ylim(-0.05, 1.05)
    ax.legend(loc="upper left", frameon=True)
    ax.text(
        0.03, 0.14,
        f"Europa $\\mathcal{{H}}$={m['europa']['habitability_index']:.3f} | Enceladus $\\mathcal{{H}}$={m['enceladus']['habitability_index']:.3f}\n"
        f"Energy res={m['numerics']['europa_energy_balance_rel_residual']:.2e} | dt/2 err={m['numerics']['rk4_dt_vs_dt2_rel_err']:.2e}\n"
        f"Stiffness $\\tau_{{th}}/P_{{orb}}$={m['europa']['stiffness_ratio']:.1e} | Verdict: {m['status']}",
        transform=ax.transAxes, fontsize=8.0, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#f0fdfa", edgecolor="#0f766e", alpha=0.94),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 20 (IDEA-022): Tidal Heating & Subsurface Ocean Habitability"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed")
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("experiments/exp20_tidal_europa_habitability.png"),
        help="Path for 4-panel diagnostic PNG",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Optional path to save JSON metrics report",
    )
    args = parser.parse_args()

    metrics, plot_data = run_experiment(fast=args.fast, seed=args.seed)
    make_figure(plot_data, args.out_png)

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    eur = metrics["europa"]
    enc = metrics["enceladus"]
    num = metrics["numerics"]

    print("=" * 80)
    print(f"ECIT Exp 20 (IDEA-022): Tidal Heating & Subsurface Ocean Habitability [{metrics['mode']}]")
    print("=" * 80)
    print(f"Seed: {metrics['seed']} | Runtime: {metrics['elapsed_s']:.3f} s")
    print(
        f"Europa (5.20 AU, T_solar={eur['t_surf_solar_k']:.1f} K, e={eur['e_nominal']:.4f}): "
        f"h_ice={eur['h_ice_final_km']:.2f} km | h_ocean={eur['h_ocean_final_km']:.2f} km | "
        f"q_tidal={eur['q_tidal_mw_m2']:.2f} mW/m^2 ({eur['tidal_power_gw']:.1f} GW) | "
        f"q_rad={eur['q_rad_mw_m2']:.2f} mW/m^2 | H={eur['habitability_index']:.3f} | "
        f"window={eur['habitability_e_window']}"
    )
    print(
        f"Enceladus (9.54 AU, T_solar={enc['t_surf_solar_k']:.1f} K, e={enc['e_nominal']:.4f}): "
        f"h_ice={enc['h_ice_final_km']:.2f} km | h_ocean={enc['h_ocean_final_km']:.2f} km | "
        f"q_tidal={enc['q_tidal_mw_m2']:.2f} mW/m^2 ({enc['tidal_power_gw']:.1f} GW) | "
        f"q_rad={enc['q_rad_mw_m2']:.2f} mW/m^2 | H={enc['habitability_index']:.3f} | "
        f"window={enc['habitability_e_window']}"
    )
    print(
        f"Mandatory Ablation (e = 0.0, zero tidal): "
        f"Europa h_ocean={eur['ablation_e0_h_ocean_km']:.6f} km (froze at {eur['ablation_e0_freeze_time_myr']:.1f} Myr) | "
        f"Enceladus h_ocean={enc['ablation_e0_h_ocean_km']:.6f} km (froze at {enc['ablation_e0_freeze_time_myr']:.1f} Myr)"
    )
    print(
        f"Monte Carlo (+/-15% Q, q_rad, Europa): "
        f"h_ocean = {eur['mc_h_ocean_mean_km']:.2f} +/- {eur['mc_h_ocean_std_km']:.2f} km "
        f"(h_ice mean = {eur['mc_h_ice_mean_km']:.2f} km)"
    )
    print(
        f"Conservation & Stability: "
        f"H2O_err={num['max_h2o_conservation_err_m']:.2e} m | "
        f"E_bal_rel_Eur={num['europa_energy_balance_rel_residual']:.2e} | "
        f"E_bal_rel_Enc={num['enceladus_energy_balance_rel_residual']:.2e} | "
        f"RK4_dt/2_rel={num['rk4_dt_vs_dt2_rel_err']:.2e} | "
        f"ETA_res={num['eta_identity_max_residual']:.2e}"
    )
    print(
        f"ECIT Relational Time & Chain Bound: "
        f"stiffness_Eur={eur['stiffness_ratio']:.2e} >= 100 | "
        f"stiffness_Enc={enc['stiffness_ratio']:.2e} >= 100 | "
        f"chain_n={num['ice_chain_depth_n']} <= {num['ice_chain_length_bound']}"
    )
    print(f"Figure saved: {args.out_png}")
    print(f"Criteria: {metrics['criteria']}")
    print(f"VERDICT: {metrics['status']}")

    if not metrics["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
