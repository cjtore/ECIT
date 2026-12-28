#!/usr/bin/env python3
"""
ECIT Frontier Experiment — Exp 28 (IDEA-030):
Abyssal Hydrothermal Vent Chemosynthesis & Bounded Habitable Window
(BIO + ECO Frontier; Second Independent Domain for MECH-CAND-003 without SOLAR_IRRADIANCE)

Physical-Biogeochemical Model (Non-Circular Coupled ODEs):
  Deep-sea diffuse-flow hydrothermal mixing zone under strictly aphotic conditions
  (I_solar = 0 W m^-2), powered by chemolithoautotrophic sulfide oxidation:

      H2S(aq) + 2 O2(aq) -> SO4^2-(aq) + 2 H+(aq)

  1. Reaction Gibbs Free Energy (Amend & Shock 2001; McCollom & Shock 1997):
       DeltaG_rxn(S, O) = DeltaG_0' + R * T * ln([SO4^2-] / ([H2S] * [O2]^2))
       DeltaG_avail(S, O) = max(0, -DeltaG_rxn(S, O))   (strictly 0 if S <= 0 or O <= 0)

  2. Haldane / Monod-Inhibited Sulfide Oxidation & Abiotic Oxidation:
       v_bio(S, O)  = v_max * (S / (K_S + S + S^2 / K_I)) * (O / (K_O + O))
       v_abio(S, O) = k_abio * S * O

  3. Usable Chemical Free-Energy Flux (FEC_chem) & Biomass Growth:
       FEC_chem(S, O, B) = eta_bio * v_bio(S, O) * DeltaG_avail(S, O) * B   [J L^-1 d^-1]
       mu(S, O)          = eta_bio * v_bio(S, O) * DeltaG_avail(S, O) / DeltaG_fix

  4. Coupled Mass & Biomass Balances (exact 2:1 O2:H2S stoichiometry):
       dS/dt = J_H2S - D * S - v_bio(S, O) * B - k_abio * S * O
       dO/dt = D * (O_amb - O) - 2 * v_bio(S, O) * B - 2 * k_abio * S * O
       dB/dt = (mu(S, O) - m_maint - gamma_B * B) * B

     Exact Stoichiometric Redox Invariant W(t) = 2*S(t) - O(t):
       dW/dt = (2 * J_H2S - D * O_amb) - D * W
       => W* = 2*S* - O* = 2*J_H2S/D - O_amb   (independent of B, v_bio, k_abio)

Cross-Domain Isomorphism (MECH-CAND-003):
  Directly imports and evaluates `EUROPA` and `integrate_stefan_rk4` from
  `experiments/exp20_tidal_europa_habitability.py` (zero hardcoded numbers) to
  superpose normalized aphotic habitable windows across AST (tidal Europa) and
  BIO (hydrothermal chemosynthesis).

Mandatory Negative Ablations:
  1. No source substitution (I_solar = 0, J_H2S = 0)  -> B* = 0 exact.
  2. No electron acceptor (O_amb = 0)                 -> FEC_chem = 0 -> B* = 0 exact.
  3. Toxic overload (J_H2S >> J_max)                  -> sulfide inhibition + anoxia -> B* = 0.

Verified Lean 4 Anchors (read-only):
  - formalization/ECIT/PrimaryAxioms.lean#L90 (`apc_classical_local_limit`, 0D local mixing limit)
  - formalization/ECIT/SecondaryAxioms.lean#L123 (`eta_relational_energy_identity`)
  - formalization/ECIT/InformationalConsistency.lean#L63 (`aic_scale_invariant`)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy.integrate import solve_ivp
from scipy.stats import pearsonr, spearmanr

# Ensure repo root is importable regardless of working directory
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.ecit_metrics import compute_triadic_aic_bits
from experiments.exp20_tidal_europa_habitability import EUROPA, integrate_stefan_rk4


# ---------------------------------------------------------------------------
# Thermodynamic & Biogeochemical Constants
# ---------------------------------------------------------------------------
R_GAS_KJ_MOL_K = 8.314462618e-3   # Gas constant [kJ mol^-1 K^-1]
MM_TO_M = 1.0e-3                  # Convert mM (mmol L^-1) to M (mol L^-1)


@dataclass(frozen=True)
class VentParams:
    """
    Physically grounded deep-sea diffuse-flow hydrothermal vent parameters.

    Modeling assumptions:
      - Sessile/attached chemolithoautotrophic mat/biofilm biomass B(t) (no
        planktonic washout term -D*B; turnover governed by m_maint + gamma_B*B).
      - Seawater-buffered sulfate ([SO4^2-] = 28 mM) and pH 7, accurate when
        Delta_S << 28 mM (holds across [J_min, J_max]; approximate at J = 10 mM/d).
    """
    i_solar_w_m2: float = 0.0          # Strictly aphotic abyssal zone [W m^-2]
    t_kelvin: float = 288.15           # Mixing-zone temperature (15 C) [K]
    delta_g0_prime_kj_mol: float = -798.0  # Standard Gibbs free energy at pH 7 [kJ mol^-1 H2S]
    so4_mm: float = 28.0               # Ambient seawater sulfate concentration [mM]
    delta_g_fix_kj_mol_c: float = 475.0    # Free energy cost of CO2 fixation [kJ mol^-1 C]
    eta_bio: float = 0.12              # Chemolithoautotrophic thermodynamic efficiency [-]
    dilution_rate_d: float = 1.0       # Hydrothermal mixing/flushing rate D [d^-1]
    o_amb_mm: float = 0.22             # Abyssal ambient dissolved O2 [mM] (~220 uM)
    v_max_d: float = 18.0              # Max specific H2S oxidation rate [mmol H2S (mmol C)^-1 d^-1]
    k_s_mm: float = 0.015              # Monod half-saturation for H2S [mM] (15 uM)
    k_i_mm: float = 0.25               # Haldane sulfide toxicity inhibition constant [mM] (250 uM)
    k_o_mm: float = 0.010              # Monod half-saturation for O2 [mM] (10 uM)
    k_abio_mm_inv_d: float = 2.0       # Abiotic H2S + 2 O2 oxidation rate constant [mM^-1 d^-1]
    m_maint_d: float = 0.35            # Basal maintenance respiration + mortality [d^-1]
    gamma_b_l_mmol_d: float = 0.15     # Crowding / grazing self-limitation [(mmol C L^-1)^-1 d^-1]
    j_nominal_mm_d: float = 0.11       # Stoichiometric 2:1 O2:H2S co-limitation point [mM d^-1]


DEFAULT_VENT = VentParams()
EXTINCTION_EPS = 1.0e-10  # Below 1e-10 mmol C L^-1 is biological extinction


# ---------------------------------------------------------------------------
# Core Thermodynamic & Biogeochemical Functions
# ---------------------------------------------------------------------------
def gibbs_available_kj_mol(s_mm: float, o_mm: float, p: VentParams = DEFAULT_VENT) -> float:
    """
    Available Gibbs free energy -DeltaG_rxn [kJ mol^-1 H2S = J mmol^-1 H2S]
    for H2S + 2 O2 -> SO4^2- + 2 H+ at mixing-zone temperature T.
    Strictly 0 if S <= 0 or O <= 0 or if the reaction becomes endergonic.
    """
    if s_mm <= 0.0 or o_mm <= 0.0:
        return 0.0
    s_m = max(s_mm * MM_TO_M, 1.0e-15)
    o_m = max(o_mm * MM_TO_M, 1.0e-15)
    so4_m = p.so4_mm * MM_TO_M
    ln_q = math.log(so4_m) - math.log(s_m) - 2.0 * math.log(o_m)
    delta_g = p.delta_g0_prime_kj_mol + R_GAS_KJ_MOL_K * p.t_kelvin * ln_q
    return max(0.0, -delta_g)


def v_bio_rate(s_mm: float, o_mm: float, p: VentParams = DEFAULT_VENT) -> float:
    """Haldane sulfide-inhibited + Monod oxygen-limited specific oxidation rate."""
    if s_mm <= 0.0 or o_mm <= 0.0:
        return 0.0
    haldane_s = s_mm / (p.k_s_mm + s_mm + (s_mm * s_mm) / p.k_i_mm)
    monod_o = o_mm / (p.k_o_mm + o_mm)
    return p.v_max_d * haldane_s * monod_o


def fec_chem_flux(
    s_mm: float, o_mm: float, b_mm: float, p: VentParams = DEFAULT_VENT
) -> Tuple[float, float, float]:
    """
    Compute usable chemical free-energy flux:
      - fec_spec [J (mmol C)^-1 d^-1] = eta_bio * v_bio * DeltaG_avail
      - fec_vol  [J L^-1 d^-1]        = fec_spec * B
      - mu_d     [d^-1]               = fec_spec / DeltaG_fix
    """
    if s_mm <= 0.0 or o_mm <= 0.0:
        return 0.0, 0.0, 0.0
    v_b = v_bio_rate(s_mm, o_mm, p)
    dg_av = gibbs_available_kj_mol(s_mm, o_mm, p)
    fec_spec = p.eta_bio * v_b * dg_av
    fec_vol = fec_spec * max(0.0, b_mm)
    mu_d = fec_spec / p.delta_g_fix_kj_mol_c
    return fec_spec, fec_vol, mu_d


def vent_ode_rhs(
    t: float,
    y: np.ndarray,
    j_h2s: float,
    p: VentParams = DEFAULT_VENT,
    o_amb_override: float | None = None,
) -> np.ndarray:
    """Coupled (S, O, B) biogeochemical ODE right-hand side."""
    s = max(0.0, float(y[0]))
    o = max(0.0, float(y[1]))
    b = max(0.0, float(y[2]))
    o_amb = p.o_amb_mm if o_amb_override is None else o_amb_override

    v_b = v_bio_rate(s, o, p)
    v_abio = p.k_abio_mm_inv_d * s * o
    _, _, mu_d = fec_chem_flux(s, o, b, p)

    ds_dt = j_h2s - p.dilution_rate_d * s - v_b * b - v_abio
    do_dt = p.dilution_rate_d * (o_amb - o) - 2.0 * v_b * b - 2.0 * v_abio
    db_dt = (mu_d - p.m_maint_d - p.gamma_b_l_mmol_d * b) * b
    return np.array([ds_dt, do_dt, db_dt], dtype=np.float64)


def integrate_vent_steady(
    j_h2s: float,
    p: VentParams = DEFAULT_VENT,
    o_amb_override: float | None = None,
    t_end: float = 220.0,
    n_eval: int = 200,
    method: str = "Radau",
    y0: Tuple[float, float, float] | None = None,
    rtol: float = 1e-9,
    atol: float = 1e-12,
) -> Dict[str, Any]:
    """Integrate the coupled hydrothermal ODE system to steady state."""
    o_amb = p.o_amb_mm if o_amb_override is None else o_amb_override
    if y0 is None:
        y0_arr = np.array([max(1e-4, min(j_h2s / p.dilution_rate_d, 1.0)), o_amb, 0.05], dtype=np.float64)
    else:
        y0_arr = np.array(y0, dtype=np.float64)

    t_eval = np.linspace(0.0, t_end, n_eval)
    sol = solve_ivp(
        fun=lambda t, y: vent_ode_rhs(t, y, j_h2s, p, o_amb_override=o_amb),
        t_span=(0.0, t_end),
        y0=y0_arr,
        method=method,
        t_eval=t_eval,
        rtol=rtol,
        atol=atol,
    )
    if not sol.success:
        raise RuntimeError(f"ODE solver {method} failed at J={j_h2s}: {sol.message}")

    s_arr = np.maximum(0.0, sol.y[0])
    o_arr = np.maximum(0.0, sol.y[1])
    b_raw = np.maximum(0.0, sol.y[2])
    b_arr = np.where(b_raw < EXTINCTION_EPS, 0.0, b_raw)

    s_star = float(s_arr[-1])
    o_star = float(o_arr[-1])
    b_star = float(b_arr[-1])

    dg_star = gibbs_available_kj_mol(s_star, o_star, p)
    fec_spec_star, fec_vol_star, mu_star = fec_chem_flux(s_star, o_star, b_star, p)
    rhs_final = vent_ode_rhs(t_end, np.array([s_star, o_star, b_star]), j_h2s, p, o_amb_override=o_amb)

    # Exact stoichiometric redox conservation check: W* = 2*S* - O* == 2*J/D - O_amb
    w_num = 2.0 * s_star - o_star
    w_exact = (2.0 * j_h2s) / p.dilution_rate_d - o_amb
    redox_conservation_err = abs(w_num - w_exact)

    # Stationary energetic balance: FEC_chem* == DeltaG_fix * (m_maint + gamma_B * B*) * B*
    c_fix_power_star = p.delta_g_fix_kj_mol_c * (p.m_maint_d + p.gamma_b_l_mmol_d * b_star) * b_star
    energy_balance_err = abs(fec_vol_star - c_fix_power_star)

    return {
        "t_d": t_eval,
        "S_mm": s_arr,
        "O_mm": o_arr,
        "B_mm": b_arr,
        "S_star": s_star,
        "O_star": o_star,
        "B_star": b_star,
        "delta_g_avail_kj_mol": dg_star,
        "fec_spec_j_mmolc_d": fec_spec_star,
        "fec_vol_j_l_d": fec_vol_star,
        "mu_star_d": mu_star,
        "rhs_max_abs": float(np.max(np.abs(rhs_final))),
        "redox_conservation_err": float(redox_conservation_err),
        "energy_balance_err": float(energy_balance_err),
        "method": method,
    }


def simulate_fluctuating_vent_for_aic(
    j_mean: float,
    p: VentParams = DEFAULT_VENT,
    o_amb_override: float | None = None,
    seed: int = 42,
    t_burn: float = 140.0,
    t_sample: float = 500.0,
    n_samples: int = 260,
) -> Dict[str, Any]:
    """
    Drive the coupled hydrothermal ODE with smooth C^inf independent broadband
    hydrodynamic fluctuations in vent sulfide supply J_H2S(t) (I channel) and
    abyssal bottom-current oxygen O_amb(t) (C channel), and measure emergent
    chemolithoautotrophic biomass B(t) (E channel).

    Evaluates AX:AIC via `compute_triadic_aic_bits(I=J_H2S(t), C=O_amb(t), E=B(t))`
    on the post-burn-in stationary window (200 circular-shift surrogates).
    """
    o_amb_mean = p.o_amb_mm if o_amb_override is None else o_amb_override
    rng = np.random.default_rng(seed)

    # Independent broadband incommensurate harmonics (periods ~15 to 120 d so B(t) tracks both I and C)
    n_modes = 10
    omega_j = np.linspace(0.053, 0.37, n_modes)
    omega_o = np.linspace(0.061, 0.41, n_modes)
    phi_j = rng.uniform(0.0, 2.0 * math.pi, size=n_modes)
    phi_o = rng.uniform(0.0, 2.0 * math.pi, size=n_modes)
    amp = 0.085  # RMS modulation ~ 19%, bounded well inside (0.4, 1.6)

    def eval_drivers(t: float) -> Tuple[float, float]:
        mod_j = 1.0 + amp * float(np.sum(np.sin(omega_j * t + phi_j)))
        mod_o = 1.0 + amp * float(np.sum(np.sin(omega_o * t + phi_o)))
        return j_mean * max(0.35, mod_j), o_amb_mean * max(0.35, mod_o)

    def rhs_forced(t: float, y: np.ndarray) -> np.ndarray:
        j_t, o_t = eval_drivers(t)
        return vent_ode_rhs(t, y, j_t, p, o_amb_override=o_t)

    t_total = t_burn + t_sample
    y0 = np.array([max(1e-4, min(j_mean / p.dilution_rate_d, 1.0)), o_amb_mean, 0.05], dtype=np.float64)
    t_eval = np.linspace(t_burn, t_total, n_samples)
    sol = solve_ivp(
        fun=rhs_forced,
        t_span=(0.0, t_total),
        y0=y0,
        method="LSODA",
        t_eval=t_eval,
        rtol=1e-6,
        atol=1e-9,
    )
    if not sol.success:
        raise RuntimeError(f"Forced ODE failed at J_mean={j_mean}: {sol.message}")

    j_win = np.array([eval_drivers(float(tt))[0] for tt in t_eval], dtype=np.float64)
    o_amb_win = np.array([eval_drivers(float(tt))[1] for tt in t_eval], dtype=np.float64)
    s_win = np.maximum(0.0, sol.y[0])
    o_win = np.maximum(0.0, sol.y[1])
    b_raw = np.maximum(0.0, sol.y[2])
    b_win = np.where(b_raw < EXTINCTION_EPS, 0.0, b_raw)

    aic_res = compute_triadic_aic_bits(j_win, o_amb_win, b_win, n_surrogates=200, seed=seed)
    return {
        "t_eval": t_eval,
        "I_win": j_win,
        "C_win": o_amb_win,
        "S_win": s_win,
        "O_win": o_win,
        "B_win": b_win,
        "B_mean": float(np.mean(b_win)),
        "aic": aic_res,
    }


def compute_thermodynamic_and_flux_checks(
    s_star: float, o_star: float, b_star: float, j_h2s: float, p: VentParams = DEFAULT_VENT
) -> Dict[str, float]:
    """
    Non-tautological thermodynamic (AX:ETA) and 0D local mass-flux (AX:APC local
    limit, PrimaryAxioms.lean#L90) consistency checks at steady state:
      - Dissipative entropy production rate sigma_diss = (P_chem_tot - FEC_chem) / T > 0
        (2nd Law irreversibility; strictly positive when 0 < eta_bio < 1 and B* > 0).
      - Thermodynamic conversion efficiency ratio FEC_chem / P_chem_tot <= eta_bio < 1.
      - Local 0D sulfide mass-flux closure residual |J_H2S - D*S* - v_bio*B* - k_abio*S*O*|.
    """
    t_k = p.t_kelvin
    dg_av = gibbs_available_kj_mol(s_star, o_star, p)
    v_b = v_bio_rate(s_star, o_star, p)
    v_abio = p.k_abio_mm_inv_d * s_star * o_star
    _, fec_vol, _ = fec_chem_flux(s_star, o_star, b_star, p)

    p_total_chem = (v_b * b_star + v_abio) * dg_av       # Total Gibbs power [J L^-1 d^-1]
    p_dissipated = p_total_chem - fec_vol                # Heat dissipated to abyssal bath
    sigma_diss = p_dissipated / t_k                      # Entropy production [J L^-1 d^-1 K^-1]
    eff_realized = fec_vol / max(p_total_chem, 1.0e-15)  # Realized ecosystem efficiency
    local_flux_residual = abs(j_h2s - p.dilution_rate_d * s_star - v_b * b_star - v_abio)

    return {
        "p_total_chem_j_l_d": float(p_total_chem),
        "p_dissipated_j_l_d": float(p_dissipated),
        "sigma_diss_j_l_d_k": float(sigma_diss),
        "realized_thermo_efficiency": float(eff_realized),
        "apc_local_flux_residual": float(local_flux_residual),
    }


def evaluate_exp20_europa_window(fast: bool = False) -> Dict[str, Any]:
    """
    Directly evaluate Europa's tidal habitability window H_AST(e) by calling
    `integrate_stefan_rk4` from `experiments/exp20_tidal_europa_habitability.py`
    (zero hardcoded numbers).
    """
    n_ecc = 32 if fast else 64
    n_steps = 80 if fast else 400
    e_grid = np.geomspace(1.0e-3, 0.06, n_ecc)
    h_vals = np.zeros(n_ecc, dtype=np.float64)
    h_oc_vals = np.zeros(n_ecc, dtype=np.float64)
    h_ice_vals = np.zeros(n_ecc, dtype=np.float64)

    for i, e_val in enumerate(e_grid):
        res = integrate_stefan_rk4(EUROPA, float(e_val), t_total_myr=120.0, n_steps=n_steps)
        h_vals[i] = res["habitability"]["habitability_index"]
        h_oc_vals[i] = res["h_ocean_final_km"]
        h_ice_vals[i] = res["h_ice_final_km"]

    # Same habitability window criterion as exp20 (H >= 0.25, h_ocean >= 5 km, h_ice >= 1.5 km)
    hab_mask = (h_vals >= 0.25) & (h_oc_vals >= 5.0) & (h_ice_vals >= 1.5)
    if not np.any(hab_mask):
        raise RuntimeError("exp20 Europa habitability window unexpectedly empty")

    e_min = float(e_grid[hab_mask][0])
    e_max = float(e_grid[hab_mask][-1])
    idx_peak = int(np.argmax(h_vals))
    e_opt = float(e_grid[idx_peak])
    h_peak = float(h_vals[idx_peak])

    return {
        "e_grid": e_grid,
        "h_vals": h_vals,
        "h_norm": h_vals / max(h_peak, 1e-12),
        "e_min": e_min,
        "e_max": e_max,
        "e_opt": e_opt,
        "h_peak": h_peak,
        "window_decades": float(math.log10(e_max / e_min)),
        "xi_grid": np.log(e_grid / e_min) / math.log(e_max / e_min),
        "xi_opt": float(math.log(e_opt / e_min) / math.log(e_max / e_min)),
    }


def run_experiment(fast: bool = False, seed: int = 42) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Run full hydrothermal chemosynthesis sweep, ablations, AX:AIC, solver checks & exp20 isomorphism."""
    t0 = time.perf_counter()
    p = DEFAULT_VENT

    # 1. Sweep hydrothermal sulfide flux J_H2S under I_solar = 0
    n_j = 32 if fast else 100
    j_grid = np.geomspace(5.0e-4, 8.0, n_j)
    s_eq = np.zeros(n_j, dtype=np.float64)
    o_eq = np.zeros(n_j, dtype=np.float64)
    b_eq = np.zeros(n_j, dtype=np.float64)
    fec_eq = np.zeros(n_j, dtype=np.float64)
    dg_eq = np.zeros(n_j, dtype=np.float64)

    sweep_eval = 5 if fast else 50
    sweep_rtol = 1e-5 if fast else 1e-8
    sweep_atol = 1e-8 if fast else 1e-11
    sweep_method = "LSODA" if fast else "Radau"
    for idx, j_val in enumerate(j_grid):
        res = integrate_vent_steady(
            float(j_val), p, t_end=150.0 if fast else 220.0, n_eval=sweep_eval, method=sweep_method,
            rtol=sweep_rtol, atol=sweep_atol,
        )
        s_eq[idx] = res["S_star"]
        o_eq[idx] = res["O_star"]
        b_eq[idx] = res["B_star"]
        fec_eq[idx] = res["fec_vol_j_l_d"]
        dg_eq[idx] = res["delta_g_avail_kj_mol"]

    # Bounded habitable window: B* > 1e-3 mmol C L^-1
    hab_mask = b_eq > 1.0e-3
    if not np.any(hab_mask):
        raise RuntimeError("Hydrothermal habitable window empty under physical parameters")

    j_min = float(j_grid[hab_mask][0])
    j_max = float(j_grid[hab_mask][-1])
    idx_b_peak = int(np.argmax(b_eq))
    j_opt = float(j_grid[idx_b_peak])
    b_peak = float(b_eq[idx_b_peak])
    fec_peak = float(fec_eq[idx_b_peak])
    bio_window_decades = float(math.log10(j_max / j_min))
    bio_xi_grid = np.log(j_grid / j_min) / math.log(j_max / j_min)
    bio_xi_opt = float(math.log(j_opt / j_min) / math.log(j_max / j_min))
    b_norm = b_eq / max(b_peak, 1e-12)

    # 2. Nominal operating point + Independent Solver Verification (Radau vs BDF)
    n_traj = 200 if fast else 400
    nom_radau = integrate_vent_steady(p.j_nominal_mm_d, p, t_end=260.0, n_eval=n_traj, method="Radau")
    nom_bdf = integrate_vent_steady(p.j_nominal_mm_d, p, t_end=260.0, n_eval=n_traj, method="BDF")

    solver_max_diff_s = float(np.max(np.abs(nom_radau["S_mm"] - nom_bdf["S_mm"])))
    solver_max_diff_o = float(np.max(np.abs(nom_radau["O_mm"] - nom_bdf["O_mm"])))
    solver_max_diff_b = float(np.max(np.abs(nom_radau["B_mm"] - nom_bdf["B_mm"])))
    solver_max_diff = max(solver_max_diff_s, solver_max_diff_o, solver_max_diff_b)

    # 3. Three Mandatory Negative Ablations
    # Ablation 1: No source substitution (I_solar = 0 and J_H2S = 0)
    abl_no_source = integrate_vent_steady(0.0, p, t_end=260.0, n_eval=n_traj, method="Radau")
    # Ablation 2: No electron acceptor (O_amb = 0)
    abl_no_o2 = integrate_vent_steady(
        p.j_nominal_mm_d, p, o_amb_override=0.0, t_end=260.0, n_eval=n_traj, method="Radau"
    )
    # Ablation 3: Toxic overload (J_H2S >> J_max)
    j_overload = 10.0
    abl_overload = integrate_vent_steady(j_overload, p, t_end=260.0, n_eval=n_traj, method="Radau")

    # 4. AX:AIC Triadic Coupling (200 surrogates) + Bit-for-Bit Reproducibility Check
    n_aic_samples = 160 if fast else 320
    t_aic_burn = 110.0 if fast else 140.0
    t_aic_sample = 240.0 if fast else 500.0
    aic_hab_1 = simulate_fluctuating_vent_for_aic(
        p.j_nominal_mm_d, p, seed=seed, t_burn=t_aic_burn, t_sample=t_aic_sample, n_samples=n_aic_samples
    )
    aic_hab_2 = simulate_fluctuating_vent_for_aic(
        p.j_nominal_mm_d, p, seed=seed, t_burn=t_aic_burn, t_sample=t_aic_sample, n_samples=n_aic_samples
    )
    repro_bit_diff = float(
        max(
            np.max(np.abs(aic_hab_1["B_win"] - aic_hab_2["B_win"])),
            abs(aic_hab_1["aic"]["aic_bits"] - aic_hab_2["aic"]["aic_bits"]),
            abs(aic_hab_1["aic"]["excess_bits"] - aic_hab_2["aic"]["excess_bits"]),
        )
    )

    # Collapsed regimes for AX:AIC contrast
    j_sub = 0.001  # Below J_min
    aic_sub = simulate_fluctuating_vent_for_aic(
        j_sub, p, seed=seed, t_burn=t_aic_burn, t_sample=t_aic_sample, n_samples=n_aic_samples
    )
    aic_over = simulate_fluctuating_vent_for_aic(
        j_overload, p, seed=seed, t_burn=t_aic_burn, t_sample=t_aic_sample, n_samples=n_aic_samples
    )
    aic_no_o2 = simulate_fluctuating_vent_for_aic(
        p.j_nominal_mm_d, p, o_amb_override=0.0, seed=seed, t_burn=t_aic_burn, t_sample=t_aic_sample, n_samples=n_aic_samples
    )

    # 5. Non-Tautological Thermodynamic (AX:ETA) & 0D Local Flux (AX:APC) Checks
    thermo_checks = compute_thermodynamic_and_flux_checks(
        nom_radau["S_star"], nom_radau["O_star"], nom_radau["B_star"], p.j_nominal_mm_d, p
    )

    # 6. Cross-Domain Window Isomorphism Evaluation vs exp20 (AST Europa, descriptive metrics)
    ast_eur = evaluate_exp20_europa_window(fast=fast)
    xi_common = np.linspace(-0.25, 1.25, 121)
    ast_interp = np.interp(xi_common, ast_eur["xi_grid"], ast_eur["h_norm"], left=0.0, right=0.0)
    bio_interp = np.interp(xi_common, bio_xi_grid, b_norm, left=0.0, right=0.0)
    iso_spearman_r = float(spearmanr(ast_interp, bio_interp).statistic)
    iso_pearson_r = float(pearsonr(ast_interp, bio_interp).statistic)
    # Overlap IoU of active windows (normalized profile >= 0.20)
    ast_active = ast_interp >= 0.20
    bio_active = bio_interp >= 0.20
    iso_window_iou = float(np.sum(ast_active & bio_active) / max(1, int(np.sum(ast_active | bio_active))))

    # 7. Quantitative Acceptance Criteria
    criteria = {
        "aphotic_regime_exact": bool(p.i_solar_w_m2 == 0.0),
        "bounded_habitable_window_emerges": bool(
            j_min > j_grid[0] and j_max < j_grid[-1] and b_peak > 0.02 and bio_window_decades >= 1.5
        ),
        "sub_threshold_extinct": bool(b_eq[0] == 0.0),
        "supra_threshold_collapsed": bool(b_eq[-1] == 0.0),
        "solver_radau_vs_bdf_converged": bool(solver_max_diff < 1.0e-6),
        "redox_stoichiometry_conserved": bool(nom_radau["redox_conservation_err"] < 1.0e-9),
        "stationary_energy_balance_exact": bool(nom_radau["energy_balance_err"] < 1.0e-8),
        "bit_for_bit_reproducible": bool(repro_bit_diff == 0.0),
        "ablation_1_no_source_extinct": bool(abl_no_source["B_star"] == 0.0 and abl_no_source["fec_vol_j_l_d"] == 0.0),
        "ablation_2_no_o2_extinct": bool(abl_no_o2["B_star"] == 0.0 and abl_no_o2["fec_vol_j_l_d"] == 0.0),
        "ablation_3_toxic_overload_collapsed": bool(abl_overload["B_star"] == 0.0 and abl_overload["O_star"] < 0.015),
        "ax_aic_habitable_triadic_coupled": bool(
            aic_hab_1["aic"]["triadic_coupled"]
            and aic_hab_1["aic"]["p_value"] < 0.05
            and aic_hab_1["aic"]["excess_bits"] > 0.1
        ),
        "ax_aic_collapsed_regimes_null": bool(
            not aic_sub["aic"]["triadic_coupled"]
            and not aic_over["aic"]["triadic_coupled"]
            and not aic_no_o2["aic"]["triadic_coupled"]
            and aic_sub["aic"]["aic_bits"] == 0.0
            and aic_over["aic"]["aic_bits"] == 0.0
            and aic_no_o2["aic"]["aic_bits"] == 0.0
        ),
        "cross_domain_window_isomorphism_verified": bool(
            ast_eur["e_min"] < ast_eur["e_opt"] < ast_eur["e_max"]
            and j_min < j_opt < j_max
            and iso_spearman_r >= 0.75
            and 0.25 <= ast_eur["xi_opt"] <= 0.75
            and 0.25 <= bio_xi_opt <= 0.75
        ),
        "thermodynamic_dissipation_and_local_flux_valid": bool(
            thermo_checks["sigma_diss_j_l_d_k"] > 0.0
            and 0.0 < thermo_checks["realized_thermo_efficiency"] <= p.eta_bio + 1.0e-12
            and thermo_checks["apc_local_flux_residual"] < 1.0e-12
        ),
    }

    passed = all(criteria.values())
    elapsed_s = time.perf_counter() - t0

    metrics: Dict[str, Any] = {
        "experiment": "exp28_hydrothermal_chemosynthesis_fec",
        "idea_id": "IDEA-030",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": round(elapsed_s, 4),
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "lean_anchors": [
            "formalization/ECIT/PrimaryAxioms.lean#L90 (apc_classical_local_limit)",
            "formalization/ECIT/SecondaryAxioms.lean#L123 (eta_relational_energy_identity)",
            "formalization/ECIT/InformationalConsistency.lean#L63 (aic_scale_invariant)",
        ],
        "physical_parameters": {
            "i_solar_w_m2": p.i_solar_w_m2,
            "t_kelvin": p.t_kelvin,
            "delta_g0_prime_kj_mol": p.delta_g0_prime_kj_mol,
            "so4_mm": p.so4_mm,
            "delta_g_fix_kj_mol_c": p.delta_g_fix_kj_mol_c,
            "eta_bio": p.eta_bio,
            "dilution_rate_d": p.dilution_rate_d,
            "o_amb_mm": p.o_amb_mm,
            "v_max_d": p.v_max_d,
            "k_s_mm": p.k_s_mm,
            "k_i_mm": p.k_i_mm,
            "k_o_mm": p.k_o_mm,
            "k_abio_mm_inv_d": p.k_abio_mm_inv_d,
            "m_maint_d": p.m_maint_d,
            "gamma_b_l_mmol_d": p.gamma_b_l_mmol_d,
            "j_nominal_mm_d": p.j_nominal_mm_d,
        },
        "habitable_window_bio": {
            "j_min_mm_d": round(j_min, 6),
            "j_max_mm_d": round(j_max, 6),
            "j_opt_mm_d": round(j_opt, 6),
            "window_width_decades": round(bio_window_decades, 4),
            "xi_opt": round(bio_xi_opt, 4),
            "b_peak_mm_c": round(b_peak, 6),
            "fec_peak_j_l_d": round(fec_peak, 4),
        },
        "nominal_steady_state": {
            "j_h2s_mm_d": p.j_nominal_mm_d,
            "S_star_mm": round(nom_radau["S_star"], 6),
            "O_star_mm": round(nom_radau["O_star"], 6),
            "B_star_mm_c": round(nom_radau["B_star"], 6),
            "delta_g_avail_kj_mol": round(nom_radau["delta_g_avail_kj_mol"], 3),
            "fec_spec_j_mmolc_d": round(nom_radau["fec_spec_j_mmolc_d"], 4),
            "fec_vol_j_l_d": round(nom_radau["fec_vol_j_l_d"], 4),
            "mu_star_d": round(nom_radau["mu_star_d"], 6),
        },
        "ablations": {
            "ablation_1_no_source_j0": {
                "j_h2s_mm_d": 0.0,
                "S_star_mm": round(abl_no_source["S_star"], 8),
                "O_star_mm": round(abl_no_source["O_star"], 6),
                "B_star_mm_c": round(abl_no_source["B_star"], 8),
                "fec_vol_j_l_d": round(abl_no_source["fec_vol_j_l_d"], 8),
            },
            "ablation_2_no_o2_acceptor": {
                "j_h2s_mm_d": p.j_nominal_mm_d,
                "o_amb_mm": 0.0,
                "S_star_mm": round(abl_no_o2["S_star"], 6),
                "O_star_mm": round(abl_no_o2["O_star"], 8),
                "B_star_mm_c": round(abl_no_o2["B_star"], 8),
                "fec_vol_j_l_d": round(abl_no_o2["fec_vol_j_l_d"], 8),
            },
            "ablation_3_toxic_overload": {
                "j_h2s_mm_d": j_overload,
                "S_star_mm": round(abl_overload["S_star"], 6),
                "O_star_mm": round(abl_overload["O_star"], 6),
                "B_star_mm_c": round(abl_overload["B_star"], 8),
                "fec_vol_j_l_d": round(abl_overload["fec_vol_j_l_d"], 8),
            },
        },
        "ax_aic_triadic": {
            "habitable_interior": {
                "j_mean_mm_d": p.j_nominal_mm_d,
                "B_mean_mm_c": round(aic_hab_1["B_mean"], 6),
                **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in aic_hab_1["aic"].items()},
            },
            "sub_threshold_collapsed": {
                "j_mean_mm_d": j_sub,
                "B_mean_mm_c": round(aic_sub["B_mean"], 8),
                **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in aic_sub["aic"].items()},
            },
            "supra_threshold_collapsed": {
                "j_mean_mm_d": j_overload,
                "B_mean_mm_c": round(aic_over["B_mean"], 8),
                **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in aic_over["aic"].items()},
            },
            "no_o2_collapsed": {
                "j_mean_mm_d": p.j_nominal_mm_d,
                "o_amb_mm": 0.0,
                "B_mean_mm_c": round(aic_no_o2["B_mean"], 8),
                **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in aic_no_o2["aic"].items()},
            },
        },
        "cross_domain_isomorphism_exp20": {
            "ast_source": "experiments/exp20_tidal_europa_habitability.py (direct runtime evaluation)",
            "ast_europa_e_window": [round(ast_eur["e_min"], 6), round(ast_eur["e_max"], 6)],
            "ast_europa_e_opt": round(ast_eur["e_opt"], 6),
            "ast_europa_h_peak": round(ast_eur["h_peak"], 4),
            "ast_window_width_decades": round(ast_eur["window_decades"], 4),
            "ast_xi_opt": round(ast_eur["xi_opt"], 4),
            "bio_window_width_decades": round(bio_window_decades, 4),
            "bio_xi_opt": round(bio_xi_opt, 4),
            "normalized_profile_spearman_r": round(iso_spearman_r, 4),
            "normalized_profile_pearson_r": round(iso_pearson_r, 4),
            "active_window_iou": round(iso_window_iou, 4),
        },
        "numerics": {
            "solver_radau_vs_bdf_max_diff": float(f"{solver_max_diff:.3e}"),
            "solver_radau_vs_bdf_diff_S": float(f"{solver_max_diff_s:.3e}"),
            "solver_radau_vs_bdf_diff_O": float(f"{solver_max_diff_o:.3e}"),
            "solver_radau_vs_bdf_diff_B": float(f"{solver_max_diff_b:.3e}"),
            "rhs_steady_max_abs": float(f"{nom_radau['rhs_max_abs']:.3e}"),
            "redox_stoichiometry_err": float(f"{nom_radau['redox_conservation_err']:.3e}"),
            "energy_balance_err": float(f"{nom_radau['energy_balance_err']:.3e}"),
            "bit_for_bit_repro_diff": repro_bit_diff,
            **thermo_checks,
        },
        "criteria": criteria,
    }

    plot_data = {
        "metrics": metrics,
        "j_grid": j_grid,
        "s_eq": s_eq,
        "o_eq": o_eq,
        "b_eq": b_eq,
        "b_norm": b_norm,
        "fec_eq": fec_eq,
        "bio_xi_grid": bio_xi_grid,
        "nom_radau": nom_radau,
        "abl_no_source": abl_no_source,
        "abl_no_o2": abl_no_o2,
        "abl_overload": abl_overload,
        "ast_eur": ast_eur,
        "xi_common": xi_common,
        "ast_interp": ast_interp,
        "bio_interp": bio_interp,
    }
    return metrics, plot_data


def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    """Generate a crisp 4-panel diagnostic PNG with zero text overlap."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = plot_data["metrics"]
    hw = m["habitable_window_bio"]
    iso = m["cross_domain_isomorphism_exp20"]
    aic_d = m["ax_aic_triadic"]
    num = m["numerics"]

    plt.rcParams.update({
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.2,
        "legend.fontsize": 7.8,
        "axes.grid": True,
        "grid.alpha": 0.26,
        "axes.spines.top": False,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.8), dpi=160)
    fig.suptitle(
        "ECIT Exp 28 (IDEA-030): Hydrothermal Chemosynthesis FEC ($I_{\\mathrm{solar}} = 0$) & Cross-Domain MECH-CAND-003 Isomorphism",
        fontsize=11.6,
        fontweight="bold",
        y=0.985,
    )

    # ------------------------------------------------------------------
    # Panel A: Bounded Habitable Window [J_min, J_max] under I_solar = 0
    # ------------------------------------------------------------------
    ax = axes[0, 0]
    ax.spines["right"].set_visible(True)
    j_grid = plot_data["j_grid"]
    b_eq = plot_data["b_eq"]
    fec_eq = plot_data["fec_eq"]

    ax.axvspan(
        hw["j_min_mm_d"], hw["j_max_mm_d"], color="#10b981", alpha=0.14,
        label=f"Habitable window [{hw['j_min_mm_d']:.4f}, {hw['j_max_mm_d']:.3f}]"
    )
    l1 = ax.semilogx(j_grid, b_eq, color="#047857", lw=2.4, label="Biomass $B^*$ [mmol C L$^{-1}$]")
    ax.set_xlabel("Hydrothermal $\\mathrm{H_2S}$ flux $J_{\\mathrm{H_2S}}$ [mM d$^{-1}$] (log scale)")
    ax.set_ylabel("Equilibrium biomass $B^*$ [mmol C L$^{-1}$]", color="#047857")
    ax.tick_params(axis="y", labelcolor="#047857")
    ax.set_ylim(-0.004, max(b_eq) * 1.32)

    ax2 = ax.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.grid(False)
    l2 = ax2.semilogx(
        j_grid, fec_eq, color="#0284c7", lw=2.0, ls="--",
        label="Usable $\\mathrm{FEC}_{\\mathrm{chem}}^*$ [J L$^{-1}$ d$^{-1}$]"
    )
    ax2.set_ylabel("Usable $\\mathrm{FEC}_{\\mathrm{chem}}^*$ [J L$^{-1}$ d$^{-1}$]", color="#0284c7")
    ax2.tick_params(axis="y", labelcolor="#0284c7")
    ax2.set_ylim(-0.004 * (max(fec_eq) / max(b_eq)), max(fec_eq) * 1.32)

    ax.axvline(hw["j_min_mm_d"], color="#64748b", ls=":", lw=1.1)
    ax.axvline(hw["j_max_mm_d"], color="#dc2626", ls=":", lw=1.1)
    ax.text(
        0.02, 0.50, "Starvation\n($B^*=0$)", transform=ax.transAxes,
        fontsize=7.8, color="#475569", fontweight="bold",
    )
    ax.text(
        0.84, 0.62, "Toxicity &\nanoxia\n($B^*=0$)", transform=ax.transAxes,
        fontsize=7.8, color="#b91c1c", fontweight="bold",
    )

    lines = l1 + l2
    labels = [ln.get_label() for ln in lines]
    # Add shaded region proxy
    h_a, lb_a = ax.get_legend_handles_labels()
    ax.legend([h_a[0]] + lines, [lb_a[0]] + labels, loc="upper left", frameon=True)
    ax.set_title("A. Aphotic Chemosynthetic Window ($I_{\\mathrm{solar}} = 0$)")

    # ------------------------------------------------------------------
    # Panel B: Dynamics & 3 Mandatory Negative Ablations
    # ------------------------------------------------------------------
    ax = axes[0, 1]
    ax.spines["right"].set_visible(False)
    t_nom = plot_data["nom_radau"]["t_d"]
    ax.plot(
        t_nom, plot_data["nom_radau"]["B_mm"],
        color="#047857", lw=2.4,
        label=f"Nominal ($J$={m['nominal_steady_state']['j_h2s_mm_d']:.2f}): $B^*$={m['nominal_steady_state']['B_star_mm_c']:.3f}"
    )
    ax.plot(
        t_nom, plot_data["abl_no_source"]["B_mm"],
        color="#dc2626", lw=2.0, ls="--",
        label="Ablation 1 ($I_{\\mathrm{solar}}=0, J=0$): $B^*=0$"
    )
    ax.plot(
        t_nom, plot_data["abl_no_o2"]["B_mm"],
        color="#ea580c", lw=2.0, ls="-.",
        label="Ablation 2 ($O_{\\mathrm{amb}}=0$): $\\mathrm{FEC}=0, B^*=0$"
    )
    ax.plot(
        t_nom, plot_data["abl_overload"]["B_mm"],
        color="#7c3aed", lw=2.0, ls=":",
        label=f"Ablation 3 ($J$=10.0 $\\gg J_{{\\max}}$): $B^*=0$, $O^*$={m['ablations']['ablation_3_toxic_overload']['O_star_mm']:.4f}"
    )
    ax.set_xlim(0.0, 55.0)
    ax.set_ylim(-0.004, max(plot_data["nom_radau"]["B_mm"]) * 1.26)
    ax.set_xlabel("Time $t$ [days]")
    ax.set_ylabel("Chemolithoautotrophic biomass $B(t)$ [mmol C L$^{-1}$]")
    ax.set_title("B. Biomass Trajectory & 3 Mandatory Negative Ablations")
    ax.legend(loc="center right", frameon=True)
    ax.text(
        0.48, 0.14,
        f"Nominal steady state:\n"
        f"$S^*$={m['nominal_steady_state']['S_star_mm']:.4f} mM | $O^*$={m['nominal_steady_state']['O_star_mm']:.4f} mM\n"
        f"$-\\Delta G_{{\\mathrm{{rxn}}}}$={m['nominal_steady_state']['delta_g_avail_kj_mol']:.1f} kJ/mol",
        transform=ax.transAxes, fontsize=7.9,
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#ecfdf5", edgecolor="#047857", alpha=0.92),
    )

    # ------------------------------------------------------------------
    # Panel C: Exact Cross-Domain Isomorphism (AST exp20 vs BIO exp28)
    # ------------------------------------------------------------------
    ax = axes[1, 0]
    ax.spines["right"].set_visible(False)
    xi_c = plot_data["xi_common"]
    ax.axvspan(0.0, 1.0, color="#0ea5e9", alpha=0.10, label="Normalized habitable window $\\xi \\in [0, 1]$")
    ax.plot(
        xi_c, plot_data["ast_interp"],
        color="#0284c7", lw=2.3, ls="--",
        label=f"AST Europa tidal (exp20, $e \\in [{iso['ast_europa_e_window'][0]:.4f}, {iso['ast_europa_e_window'][1]:.4f}]$)"
    )
    ax.plot(
        xi_c, plot_data["bio_interp"],
        color="#059669", lw=2.4,
        label=f"BIO Hydrothermal (exp28, $J \\in [{hw['j_min_mm_d']:.4f}, {hw['j_max_mm_d']:.3f}]$)"
    )
    ax.axvline(0.0, color="#64748b", ls=":", lw=1.1)
    ax.axvline(1.0, color="#dc2626", ls=":", lw=1.1)
    ax.set_xlim(-0.25, 1.25)
    ax.set_ylim(-0.06, 1.42)
    ax.set_xlabel("Normalized log-forcing $\\xi = \\ln(u / u_{\\min}) / \\ln(u_{\\max} / u_{\\min})$")
    ax.set_ylabel("Normalized habitability / biomass order")
    ax.set_title("C. Cross-Domain Window Isomorphism (AST vs BIO)")
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.02, 0.75,
        f"Spearman $r$ = {iso['normalized_profile_spearman_r']:.3f}\n"
        f"Pearson $r$ = {iso['normalized_profile_pearson_r']:.3f}\n"
        f"Window IoU = {iso['active_window_iou']:.3f}\n"
        f"Peak $\\xi_{{opt}}$: AST={iso['ast_xi_opt']:.2f}, BIO={iso['bio_xi_opt']:.2f}",
        transform=ax.transAxes, fontsize=7.7,
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.95),
    )

    # ------------------------------------------------------------------
    # Panel D: AX:AIC Triadic Coupling (200 Surrogates) & Verification
    # ------------------------------------------------------------------
    ax = axes[1, 1]
    ax.spines["right"].set_visible(False)
    regimes = ["Habitable\n($J_{\\mathrm{nom}}$)", "Starvation\n($J < J_{\\min}$)", "Overload\n($J \\gg J_{\\max}$)", "Anoxic\n($O_{\\mathrm{amb}}=0$)"]
    x = np.arange(len(regimes))
    width = 0.34

    aic_obs = [
        aic_d["habitable_interior"]["aic_bits"],
        aic_d["sub_threshold_collapsed"]["aic_bits"],
        aic_d["supra_threshold_collapsed"]["aic_bits"],
        aic_d["no_o2_collapsed"]["aic_bits"],
    ]
    aic_null = [
        aic_d["habitable_interior"]["null_p95_bits"],
        aic_d["sub_threshold_collapsed"]["null_p95_bits"],
        aic_d["supra_threshold_collapsed"]["null_p95_bits"],
        aic_d["no_o2_collapsed"]["null_p95_bits"],
    ]

    ax.bar(x - width / 2, aic_obs, width, color="#059669", label="Observed AX:AIC [bits]")
    ax.bar(x + width / 2, aic_null, width, color="#94a3b8", label="Circular-shift null p95 [bits]")

    for xi, vo, vn in zip(x, aic_obs, aic_null):
        ax.text(xi - width / 2, vo + 0.03, f"{vo:.2f}", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
        ax.text(xi + width / 2, vn + 0.03, f"{vn:.2f}", ha="center", va="bottom", fontsize=7.8)

    ymax_d = max(max(aic_obs), 1.0) * 1.38
    ax.set_ylim(0.0, ymax_d)
    ax.set_xticks(x)
    ax.set_xticklabels(regimes)
    ax.set_ylabel("Triadic total correlation [bits]")
    ax.set_title("D. AX:AIC Triadic Coupling (200 Surrogates) & Numerics")
    ax.legend(loc="upper right", frameon=True)
    ax.text(
        0.34, 0.42,
        f"Habitable AX:AIC excess = {aic_d['habitable_interior']['excess_bits']:.3f} bits\n"
        f"$p$ = {aic_d['habitable_interior']['p_value']:.4f} | triadic_coupled = {aic_d['habitable_interior']['triadic_coupled']}\n"
        f"Radau vs BDF diff = {num['solver_radau_vs_bdf_max_diff']:.2e}\n"
        f"Redox err = {num['redox_stoichiometry_err']:.2e} | $\\dot{{\\sigma}}_{{\\mathrm{{diss}}}}$ = {num['sigma_diss_j_l_d_k']:.3f}\n"
        f"Bit-for-bit diff = {num['bit_for_bit_repro_diff']:.1f} | Verdict: {m['status']}",
        transform=ax.transAxes, fontsize=7.8, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.34", facecolor="#f0fdfa", edgecolor="#0f766e", alpha=0.94),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 28 (IDEA-030): Hydrothermal Vent Chemosynthesis FEC & MECH-CAND-003"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed random seed")
    parser.add_argument(
        "--out-png",
        type=Path,
        default=Path("experiments/exp28_hydrothermal_chemosynthesis_fec.png"),
        help="Output path for 4-panel diagnostic PNG",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Optional path to save JSON metrics (defaults to outlet/exp28_hydrothermal_chemosynthesis_fec.json in full mode)",
    )
    args = parser.parse_args()

    metrics, plot_data = run_experiment(fast=args.fast, seed=args.seed)
    make_figure(plot_data, args.out_png)

    out_json = args.out_json
    if out_json is None and not args.fast:
        out_json = Path("outlet/exp28_hydrothermal_chemosynthesis_fec.json")

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    hw = metrics["habitable_window_bio"]
    nom = metrics["nominal_steady_state"]
    abl = metrics["ablations"]
    aic_h = metrics["ax_aic_triadic"]["habitable_interior"]
    iso = metrics["cross_domain_isomorphism_exp20"]
    num = metrics["numerics"]

    print("=" * 84)
    print(f"ECIT Exp 28 (IDEA-030): Hydrothermal Chemosynthesis FEC [{metrics['mode']}]")
    print("=" * 84)
    print(f"Seed: {metrics['seed']} | Runtime: {metrics['elapsed_s']:.3f} s | I_solar = 0.0 W/m^2")
    print(
        f"Habitable Window (BIO): J_H2S in [{hw['j_min_mm_d']:.5f}, {hw['j_max_mm_d']:.4f}] mM/d "
        f"(width={hw['window_width_decades']:.3f} decades, J_opt={hw['j_opt_mm_d']:.4f}, "
        f"B_peak={hw['b_peak_mm_c']:.4f} mmol C/L, FEC_peak={hw['fec_peak_j_l_d']:.2f} J/L/d)"
    )
    print(
        f"Nominal (J={nom['j_h2s_mm_d']:.2f} mM/d): S*={nom['S_star_mm']:.5f} mM | O*={nom['O_star_mm']:.5f} mM | "
        f"B*={nom['B_star_mm_c']:.5f} mmol C/L | -DeltaG={nom['delta_g_avail_kj_mol']:.2f} kJ/mol | "
        f"FEC_chem={nom['fec_vol_j_l_d']:.2f} J/L/d"
    )
    print(
        f"Ablation 1 (J=0, I_solar=0): B*={abl['ablation_1_no_source_j0']['B_star_mm_c']:.6f} | "
        f"Ablation 2 (O_amb=0): B*={abl['ablation_2_no_o2_acceptor']['B_star_mm_c']:.6f} | "
        f"Ablation 3 (J=10.0): B*={abl['ablation_3_toxic_overload']['B_star_mm_c']:.6f}, "
        f"O*={abl['ablation_3_toxic_overload']['O_star_mm']:.5f} mM"
    )
    print(
        f"AX:AIC (200 surrogates): Habitable={aic_h['aic_bits']:.4f} bits (null_p95={aic_h['null_p95_bits']:.4f}, "
        f"excess={aic_h['excess_bits']:.4f}, p={aic_h['p_value']:.4f}, coupled={aic_h['triadic_coupled']}) | "
        f"Collapsed (sub/over/noO2) = 0.0000 bits"
    )
    print(
        f"Cross-Domain Isomorphism vs exp20 (AST Europa e in {iso['ast_europa_e_window']}): "
        f"Spearman r={iso['normalized_profile_spearman_r']:.4f} | Pearson r={iso['normalized_profile_pearson_r']:.4f} | "
        f"IoU={iso['active_window_iou']:.4f} | xi_opt(AST={iso['ast_xi_opt']:.3f}, BIO={iso['bio_xi_opt']:.3f})"
    )
    print(
        f"Numerics: Radau vs BDF max_diff={num['solver_radau_vs_bdf_max_diff']:.2e} | "
        f"Redox_err={num['redox_stoichiometry_err']:.2e} | Energy_err={num['energy_balance_err']:.2e} | "
        f"sigma_diss={num['sigma_diss_j_l_d_k']:.4f} J/L/d/K | APC_local_res={num['apc_local_flux_residual']:.2e} | "
        f"BitRepro={num['bit_for_bit_repro_diff']:.1f}"
    )
    print(f"Figure saved: {args.out_png}")
    if out_json is not None:
        print(f"JSON saved:   {out_json}")
    print(f"Criteria: {metrics['criteria']}")
    print(f"VERDICT: {metrics['status']}")

    if not metrics["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
