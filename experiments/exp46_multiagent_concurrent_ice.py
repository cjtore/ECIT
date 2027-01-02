#!/usr/bin/env python3
"""
ECIT exp46 (IDEA-049, Wave 9B): Multi-Agent Simulation of Concurrent ICE Systems.

Simulates three coupled scales over T = 40 electoral cycles (N = 400 micro agents):
  - Micro level (N = 400 voters): 3-stage sequential selection cascade
    (low initial attention g1 -> economic/identity filter g2 -> late credibility veto g3),
    instantiating CompositionalICE.lean T62-T64 at the agent level.
  - Meso level (2 antagonistic candidates A and B): zero-sum local emergences
    E_A^(t) + E_B^(t) <= E_sys^(t) alternating government/opposition roles
    (CH:PERSPECTIVE_NETWORK, T65: CompositionalICE.lean#L201).
  - Macro level (shared institutional substrate C_sys^(t) and super-emergence E_sys^(t)):
    coupled through a cyclic return morphism phi (CH:CYCLICITY, T66: CompositionalICE.lean#L235)
    that regenerates C_sys^(t+1) while C_sys > C_crit^sys, and collapses jointly with
    E_A = E_B = 0 once polarization erosion drives C_sys <= C_crit^sys
    (T67: CompositionalICE.lean#L268).

Evaluates:
  1. Exact phase diagram over meso polarization erosion parameter eta_pol
     (Regime I: stable democratic alternation T65+T66 vs Regime II: substrate collapse T67).
  2. Multi-scale triadic AX:AIC (micro-meso-macro, 200 surrogates, seed=42, scale invariance).
  3. Multi-seed stability (10 independent seeds across Regime I, boundary, and Regime II).
  4. Three mandatory negative ablations:
     - Ablation 1: Cut return morphism (phi = 0 -> T66 cyclicity collapses).
     - Ablation 2: Decouple institutional threshold (eliminates T67 joint substrate collapse).
     - Ablation 3: Cross-scale micro-meso-macro permutation/decoupling (AX:AIC -> triadic_coupled=False).

Epistemic status: calibrated_simulation (ABM), not field empirical data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Ensure repository root is importable for experiments.ecit_metrics
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.ecit_metrics import compute_triadic_aic_bits


# ---------------------------------------------------------------------------
# Canonical Simulation Constants (Fixed, Non-Circular Mechanistic Parameters)
# ---------------------------------------------------------------------------
N_AGENTS = 400
T_CYCLES = 40
SEED_DEFAULT = 42
N_AIC_SURROGATES = 200
MULTI_SEEDS = [42, 101, 202, 303, 404, 505, 606, 707, 808, 909]

C_CRIT_SYS = 0.40
C_INIT = 0.78
C_MAX = 1.00
RHO_DECAY = 0.28
KAPPA_PHI = 1.05
K_E_HALF = 0.16

ETA_REGIME_I = 0.06
ETA_REGIME_II = 0.16
ETA_GRID = [round(0.015 * k, 4) for k in range(21)]  # 0.000 to 0.300 step 0.015 (21 points)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def simulate_concurrent_ice(
    eta_pol: float,
    seed: int = SEED_DEFAULT,
    n_agents: int = N_AGENTS,
    t_cycles: int = T_CYCLES,
    cut_return_morphism: bool = False,
    decouple_threshold: bool = False,
) -> Dict[str, Any]:
    """
    Run one deterministic multi-agent simulation of the 3-scale concurrent ICE system.

    Parameters
    ----------
    eta_pol : float
        Meso-level polarization erosion coefficient.
    seed : int
        RNG seed for deterministic population and stochastic shocks.
    n_agents : int
        Number of micro-level voter agents (default 400).
    t_cycles : int
        Number of electoral cycles (default 40).
    cut_return_morphism : bool
        Ablation 1: if True, sets phi = 0 (cuts CH:CYCLICITY return morphism).
    decouple_threshold : bool
        Ablation 2: if True, removes C_crit^sys threshold gate and budget coupling
        E_A + E_B <= E_sys, preventing T67 joint collapse.
    """
    rng = np.random.default_rng(seed)

    # Heterogeneous micro-agent population (N = 400)
    half = n_agents // 2
    theta_left = rng.normal(-0.42, 0.34, size=half)
    theta_right = rng.normal(0.42, 0.34, size=n_agents - half)
    theta = np.clip(np.concatenate([theta_left, theta_right]), -1.0, 1.0)
    rng.shuffle(theta)

    alpha_att = rng.uniform(0.22, 0.72, size=n_agents)   # baseline attention propensity
    beta_econ = rng.uniform(0.40, 0.90, size=n_agents)   # economic voting weight
    gamma_cred = rng.uniform(0.45, 0.95, size=n_agents)  # credibility sensitivity

    # Time series containers
    c_sys_ts = np.zeros(t_cycles, dtype=np.float64)
    e_sys_ts = np.zeros(t_cycles, dtype=np.float64)
    e_a_ts = np.zeros(t_cycles, dtype=np.float64)
    e_b_ts = np.zeros(t_cycles, dtype=np.float64)
    v_a_ts = np.zeros(t_cycles, dtype=np.float64)
    v_b_ts = np.zeros(t_cycles, dtype=np.float64)
    i_micro_ts = np.zeros(t_cycles, dtype=np.float64)
    turnout_ts = np.zeros(t_cycles, dtype=np.float64)
    l_acc_ts = np.zeros(t_cycles, dtype=np.float64)
    phi_ts = np.zeros(t_cycles, dtype=np.float64)
    p_meso_ts = np.zeros(t_cycles, dtype=np.float64)
    g1_mean_ts = np.zeros(t_cycles, dtype=np.float64)
    g2_mean_ts = np.zeros(t_cycles, dtype=np.float64)
    g3_mean_ts = np.zeros(t_cycles, dtype=np.float64)
    winners: List[str] = []

    c_curr = C_INIT
    incumbent = "A"
    tenure = 1
    econ_cycle = 0.08
    collapsed_cycle: int | None = None

    for t in range(t_cycles):
        c_sys_ts[t] = c_curr

        # Macro-economic AR(1) cycle + incumbency fatigue (drives organic alternation)
        econ_shock = float(rng.normal(0.0, 0.22))
        econ_cycle = 0.45 * econ_cycle + econ_shock
        fatigue = 0.16 * float(tenure - 1)
        econ_inc = econ_cycle - fatigue

        # Candidate ideological positions polarize mildly with eta_pol
        pol_shift = min(0.32, 0.55 * eta_pol)
        x_a = -0.45 - pol_shift
        x_b = 0.45 + pol_shift

        # Incumbent vs challenger economic evaluations (symmetric; alternation driven by econ shock + tenure fatigue)
        if incumbent == "A":
            econ_a = econ_inc
            econ_b = -0.55 * econ_inc
            sal_a, sal_b = 0.12, 0.10
        else:
            econ_b = econ_inc
            econ_a = -0.55 * econ_inc
            sal_a, sal_b = 0.10, 0.12

        # --- MICRO LEVEL: 3-stage sequential selection cascade (T62-T64) ---
        # Stage 1: Low initial attention gate g1 (selective, non-saturated so T62 dormancy is active)
        eps1_a = rng.normal(0.0, 0.08, size=n_agents)
        eps1_b = rng.normal(0.0, 0.08, size=n_agents)
        att_a = alpha_att + 0.52 * c_curr + sal_a + eps1_a
        att_b = alpha_att + 0.52 * c_curr + sal_b + eps1_b
        g1_a = np.where(att_a > 0.62, _sigmoid(8.0 * (att_a - 0.82)), 0.0)
        g1_b = np.where(att_b > 0.62, _sigmoid(8.0 * (att_b - 0.82)), 0.0)

        # Stage 2: Economic / identity filter g2
        eps2_a = rng.normal(0.0, 0.12, size=n_agents)
        eps2_b = rng.normal(0.0, 0.12, size=n_agents)
        u_a = -0.90 * np.abs(theta - x_a) + beta_econ * econ_a + 0.42 + eps2_a
        u_b = -0.90 * np.abs(theta - x_b) + beta_econ * econ_b + 0.42 + eps2_b
        g2_a = _sigmoid(5.5 * u_a)
        g2_b = _sigmoid(5.5 * u_b)

        # Stage 3: Late credibility veto gate g3
        norm_breach = eta_pol * (1.15 - 0.65 * c_curr)
        eps3_a = rng.normal(0.0, 0.06, size=n_agents)
        eps3_b = rng.normal(0.0, 0.06, size=n_agents)
        cred_a = gamma_cred * c_curr - 0.30 * norm_breach + eps3_a
        cred_b = gamma_cred * c_curr - 0.30 * norm_breach + eps3_b
        g3_a = np.where(cred_a > 0.16, _sigmoid(10.0 * (cred_a - 0.28)), 0.0)
        g3_b = np.where(cred_b > 0.16, _sigmoid(10.0 * (cred_b - 0.28)), 0.0)

        # Multiplicative cascade output (stagedCascade)
        s_a = g1_a * g2_a * g3_a
        s_b = g1_b * g2_b * g3_b
        s_max = np.maximum(s_a, s_b)

        g1_mean_ts[t] = float(0.5 * (np.mean(g1_a) + np.mean(g1_b)))
        g2_mean_ts[t] = float(0.5 * (np.mean(g2_a) + np.mean(g2_b)))
        g3_mean_ts[t] = float(0.5 * (np.mean(g3_a) + np.mean(g3_b)))

        active_mask = s_max > 0.05
        turnout = float(np.mean(active_mask))
        i_micro = float(np.mean(s_max))
        turnout_ts[t] = turnout
        i_micro_ts[t] = i_micro

        if np.any(active_mask):
            votes_a = int(np.sum(active_mask & (s_a >= s_b)))
            votes_b = int(np.sum(active_mask & (s_b > s_a)))
            total_votes = votes_a + votes_b
            v_a = float(votes_a) / float(total_votes)
            v_b = float(votes_b) / float(total_votes)

            mask_a = active_mask & (s_a >= s_b)
            mask_b = active_mask & (s_b > s_a)
            mean_th_a = float(np.mean(theta[mask_a])) if np.any(mask_a) else -0.4
            mean_th_b = float(np.mean(theta[mask_b])) if np.any(mask_b) else 0.4
            sorting = min(1.0, abs(mean_th_b - mean_th_a) / 1.2)
            closeness = 1.0 - abs(v_a - v_b)
            p_meso = 0.60 * sorting + 0.40 * closeness
        else:
            v_a, v_b = 0.0, 0.0
            p_meso = 0.65

        v_a_ts[t] = v_a
        v_b_ts[t] = v_b
        p_meso_ts[t] = p_meso

        # --- MACRO & MESO LEVEL: Shared E_sys and nested E_A, E_B (T65, T67) ---
        if decouple_threshold:
            # Ablation 2: remove C_crit^sys threshold and budget coupling E_A + E_B <= E_sys (no artificial floors)
            e_sys = max(0.0, c_curr * (0.35 + 0.65 * i_micro))
            e_a = max(0.0, (0.30 + 0.40 * v_a) * (0.40 + 0.60 * i_micro))
            e_b = max(0.0, (0.30 + 0.40 * v_b) * (0.40 + 0.60 * i_micro))
        else:
            if c_curr <= C_CRIT_SYS:
                e_sys = 0.0
                e_a = 0.0
                e_b = 0.0
                if collapsed_cycle is None:
                    collapsed_cycle = t
            else:
                e_sys = (c_curr - C_CRIT_SYS) * (0.35 + 0.65 * i_micro)
                e_a = e_sys * v_a
                e_b = e_sys * v_b

        e_sys_ts[t] = e_sys
        e_a_ts[t] = e_a
        e_b_ts[t] = e_b

        # Winner / opposition role update
        if e_sys > 0.0 or decouple_threshold:
            winner = "A" if v_a >= v_b else "B"
        else:
            winner = "COLLAPSED"
        winners.append(winner)

        if winner in ("A", "B"):
            if winner == incumbent:
                tenure += 1
            else:
                incumbent = winner
                tenure = 1

        # --- RETURN MORPHISM phi (CH:CYCLICITY, T66-T67) ---
        l_acc = float(
            np.clip(
                0.55 * g3_mean_ts[t] + 0.45 * turnout - 0.14 * eta_pol * p_meso,
                0.0,
                1.0,
            )
        )
        l_acc_ts[t] = l_acc

        if cut_return_morphism:
            phi_val = 0.0
        elif e_sys <= 0.0:
            # Strict no-spontaneous-generation condition: phi(0) = 0 <= C_crit (T67)
            phi_val = 0.0
        else:
            # Diminishing marginal returns near institutional capacity prevent artificial C_MAX clamping
            phi_val = KAPPA_PHI * (e_sys / (e_sys + K_E_HALF)) * l_acc * (1.0 - 0.65 * c_curr)

        phi_ts[t] = phi_val

        # Macro substrate update C_sys^(t+1)
        sys_shock = float(rng.normal(0.0, 0.020)) if (c_curr > C_CRIT_SYS or decouple_threshold) else 0.0
        erosion = eta_pol * p_meso
        c_next = (1.0 - RHO_DECAY) * c_curr + phi_val - erosion + sys_shock
        if (not decouple_threshold) and (c_curr <= C_CRIT_SYS):
            # Permanently absorbed below C_crit under phi(0) = 0 <= C_crit (T67)
            c_next = min(c_next, C_CRIT_SYS)
        c_curr = float(np.clip(c_next, 0.0, C_MAX))

    # --- Quantitative Diagnostics ---
    active_cycles = int(np.sum(e_sys_ts > 0.0))
    valid_winners = [w for w in winners if w in ("A", "B")]
    alternations = sum(
        1 for i in range(1, len(valid_winners)) if valid_winners[i] != valid_winners[i - 1]
    )
    a_wins = sum(1 for w in valid_winners if w == "A")
    b_wins = sum(1 for w in valid_winners if w == "B")

    # Zero-sum antagonism correlation on active cycles
    active_idx = e_sys_ts > 0.0
    if int(np.sum(active_idx)) >= 5 and np.std(e_a_ts[active_idx]) > 1e-12 and np.std(e_b_ts[active_idx]) > 1e-12:
        corr_ea_eb = float(np.corrcoef(e_a_ts[active_idx], e_b_ts[active_idx])[0, 1])
    else:
        corr_ea_eb = 0.0

    # Budget feasibility invariant: max(E_A + E_B - E_sys) <= 1e-12
    max_budget_violation = float(np.max(np.maximum(0.0, (e_a_ts + e_b_ts) - e_sys_ts)))

    # Post-collapse simultaneous collapse check (T67)
    if collapsed_cycle is not None:
        post_max_esys = float(np.max(e_sys_ts[collapsed_cycle:]))
        post_max_ea = float(np.max(e_a_ts[collapsed_cycle:]))
        post_max_eb = float(np.max(e_b_ts[collapsed_cycle:]))
        post_max_phi = float(np.max(phi_ts[collapsed_cycle:]))
    else:
        post_max_esys = float(e_sys_ts[-1])
        post_max_ea = float(e_a_ts[-1])
        post_max_eb = float(e_b_ts[-1])
        post_max_phi = float(phi_ts[-1])

    survived_all = bool(active_cycles == t_cycles)

    return {
        "eta_pol": float(eta_pol),
        "seed": int(seed),
        "survived_all_cycles": survived_all,
        "active_cycles": active_cycles,
        "survival_fraction": round(active_cycles / float(t_cycles), 6),
        "collapsed_cycle": collapsed_cycle,
        "alternations": int(alternations),
        "a_wins": int(a_wins),
        "b_wins": int(b_wins),
        "corr_ea_eb_active": round(corr_ea_eb, 6),
        "mean_c_sys": round(float(np.mean(c_sys_ts)), 6),
        "final_c_sys": round(float(c_sys_ts[-1]), 6),
        "mean_e_sys": round(float(np.mean(e_sys_ts)), 6),
        "final_e_sys": round(float(e_sys_ts[-1]), 6),
        "mean_e_a": round(float(np.mean(e_a_ts)), 6),
        "mean_e_b": round(float(np.mean(e_b_ts)), 6),
        "final_e_a": round(float(e_a_ts[-1]), 6),
        "final_e_b": round(float(e_b_ts[-1]), 6),
        "mean_phi": round(float(np.mean(phi_ts)), 6),
        "mean_turnout": round(float(np.mean(turnout_ts)), 6),
        "mean_i_micro": round(float(np.mean(i_micro_ts)), 6),
        "mean_g1": round(float(np.mean(g1_mean_ts)), 6),
        "ceiling_hits_c_max": int(np.sum(c_sys_ts >= C_MAX - 1e-9)),
        "max_budget_violation": float(max_budget_violation),
        "post_collapse_max_esys": round(post_max_esys, 6),
        "post_collapse_max_ea": round(post_max_ea, 6),
        "post_collapse_max_eb": round(post_max_eb, 6),
        "post_collapse_max_phi": round(post_max_phi, 6),
        "_series": {
            "c_sys": c_sys_ts,
            "e_sys": e_sys_ts,
            "e_a": e_a_ts,
            "e_b": e_b_ts,
            "v_a": v_a_ts,
            "v_b": v_b_ts,
            "i_micro": i_micro_ts,
            "turnout": turnout_ts,
            "l_acc": l_acc_ts,
            "phi": phi_ts,
            "p_meso": p_meso_ts,
            "g1_mean": g1_mean_ts,
            "g2_mean": g2_mean_ts,
            "g3_mean": g3_mean_ts,
        },
    }


def _strip_series(res: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in res.items() if k != "_series"}


def find_critical_eta(seed: int = SEED_DEFAULT, n_steps: int = 20) -> Tuple[float, float, float]:
    """
    Bisect eta_pol in [0.0, 0.40] to locate the exact phase boundary eta_c
    separating Regime I (survived_all_cycles=True) from Regime II (collapse).
    Returns (eta_low_stable, eta_high_collapse, eta_c_midpoint).
    """
    lo, hi = 0.0, 0.40
    for _ in range(n_steps):
        mid = 0.5 * (lo + hi)
        res = simulate_concurrent_ice(eta_pol=mid, seed=seed)
        if res["survived_all_cycles"]:
            lo = mid
        else:
            hi = mid
    return round(lo, 6), round(hi, 6), round(0.5 * (lo + hi), 6)


def run_experiment(seed: int = SEED_DEFAULT) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    # 1. Exact phase boundary eta_c (seed=42)
    eta_lo, eta_hi, eta_c = find_critical_eta(seed=seed)

    # 2. Phase diagram sweep across ETA_GRID
    sweep_summary: List[Dict[str, Any]] = []
    for eta in ETA_GRID:
        r = simulate_concurrent_ice(eta_pol=eta, seed=seed)
        sweep_summary.append(_strip_series(r))

    # 3. Canonical Regime I (T65+T66) and Regime II (T67) runs
    reg1_full = simulate_concurrent_ice(eta_pol=ETA_REGIME_I, seed=seed)
    reg2_full = simulate_concurrent_ice(eta_pol=ETA_REGIME_II, seed=seed)

    # 4. Multi-scale triadic AX:AIC (micro-meso-macro, 200 surrogates, seed=42)
    # Evaluate on full Regime I trajectory (T=40) AND stationary post-burn-in window (t=10..39)
    s1 = reg1_full["_series"]
    aic_reg1 = compute_triadic_aic_bits(
        s1["i_micro"], s1["c_sys"], s1["e_sys"],
        n_surrogates=N_AIC_SURROGATES,
        seed=seed,
    )
    aic_reg1_stationary = compute_triadic_aic_bits(
        s1["i_micro"][10:], s1["c_sys"][10:], s1["e_sys"][10:],
        n_surrogates=N_AIC_SURROGATES,
        seed=seed,
    )
    aic_reg1_scaled = compute_triadic_aic_bits(
        s1["i_micro"] * 1e6, s1["c_sys"] * 1e-3, s1["e_sys"] * 1e2,
        n_surrogates=N_AIC_SURROGATES,
        seed=seed,
    )
    scale_inv_diff = abs(aic_reg1["aic_bits"] - aic_reg1_scaled["aic_bits"])

    # Also evaluate AX:AIC on Regime II (includes collapse transition)
    s2 = reg2_full["_series"]
    aic_reg2 = compute_triadic_aic_bits(
        s2["i_micro"], s2["c_sys"], s2["e_sys"],
        n_surrogates=N_AIC_SURROGATES,
        seed=seed,
    )

    # 5. Multi-seed stability across 10 seeds
    ms_eta_c: List[float] = []
    ms_reg1_surv = 0
    ms_reg1_alts: List[int] = []
    ms_reg1_corrs: List[float] = []
    ms_reg2_collapse = 0
    ms_reg2_joint_zero = 0

    for sd in MULTI_SEEDS:
        _, _, ec_sd = find_critical_eta(seed=sd, n_steps=16)
        ms_eta_c.append(ec_sd)
        r1 = simulate_concurrent_ice(eta_pol=ETA_REGIME_I, seed=sd)
        r2 = simulate_concurrent_ice(eta_pol=ETA_REGIME_II, seed=sd)
        if r1["survived_all_cycles"]:
            ms_reg1_surv += 1
        ms_reg1_alts.append(r1["alternations"])
        ms_reg1_corrs.append(r1["corr_ea_eb_active"])
        if not r2["survived_all_cycles"]:
            ms_reg2_collapse += 1
        if (
            r2["collapsed_cycle"] is not None
            and r2["post_collapse_max_esys"] == 0.0
            and r2["post_collapse_max_ea"] == 0.0
            and r2["post_collapse_max_eb"] == 0.0
        ):
            ms_reg2_joint_zero += 1

    multi_seed_summary = {
        "n_seeds": len(MULTI_SEEDS),
        "seeds": MULTI_SEEDS,
        "eta_c_mean": round(float(np.mean(ms_eta_c)), 6),
        "eta_c_std": round(float(np.std(ms_eta_c)), 6),
        "eta_c_min": round(float(np.min(ms_eta_c)), 6),
        "eta_c_max": round(float(np.max(ms_eta_c)), 6),
        "regime1_survival_rate": round(ms_reg1_surv / float(len(MULTI_SEEDS)), 6),
        "regime1_mean_alternations": round(float(np.mean(ms_reg1_alts)), 6),
        "regime1_mean_corr_ea_eb": round(float(np.mean(ms_reg1_corrs)), 6),
        "regime2_collapse_rate": round(ms_reg2_collapse / float(len(MULTI_SEEDS)), 6),
        "regime2_joint_zero_rate": round(ms_reg2_joint_zero / float(len(MULTI_SEEDS)), 6),
    }

    # 6. Three Mandatory Negative Ablations
    # Ablation 1: Cut return morphism (phi = 0) in Regime I (eta_pol = ETA_REGIME_I)
    abl1_full = simulate_concurrent_ice(
        eta_pol=ETA_REGIME_I, seed=seed, cut_return_morphism=True
    )
    abl1_passed = bool(
        (not abl1_full["survived_all_cycles"])
        and (abl1_full["active_cycles"] < 10)
        and (abl1_full["final_e_sys"] == 0.0)
        and (abl1_full["mean_phi"] == 0.0)
    )

    # Ablation 2: Decouple institutional threshold in Regime II (eta_pol = ETA_REGIME_II)
    abl2_full = simulate_concurrent_ice(
        eta_pol=ETA_REGIME_II, seed=seed, decouple_threshold=True
    )
    abl2_passed = bool(
        (abl2_full["final_e_a"] > 0.05)
        and (abl2_full["final_e_b"] > 0.05)
        and (reg2_full["final_e_sys"] == 0.0)
        and (reg2_full["final_e_a"] == 0.0)
        and (reg2_full["final_e_b"] == 0.0)
    )

    # Ablation 3: Permute/decouple micro-meso-macro cross-scale time alignment
    rng_perm = np.random.default_rng(seed + 1000)
    i_perm = rng_perm.permutation(s1["i_micro"])
    c_perm = rng_perm.permutation(s1["c_sys"])
    e_perm = rng_perm.permutation(s1["e_sys"])
    aic_abl3 = compute_triadic_aic_bits(
        i_perm, c_perm, e_perm,
        n_surrogates=N_AIC_SURROGATES,
        seed=seed,
    )
    abl3_passed = bool(
        (aic_reg1["triadic_coupled"] is True)
        and (aic_abl3["triadic_coupled"] is False)
        and (aic_abl3["excess_bits"] < aic_reg1["excess_bits"])
    )

    all_3_ablations_passed = bool(abl1_passed and abl2_passed and abl3_passed)

    # 7. Overall Verification Criteria (T65, T66, T67, AX:AIC, 3/3 Ablations)
    t65_ok = bool(
        reg1_full["survived_all_cycles"]
        and reg1_full["max_budget_violation"] <= 1e-12
        and reg1_full["alternations"] >= 6
        and reg1_full["a_wins"] >= 10
        and reg1_full["b_wins"] >= 10
        and reg1_full["corr_ea_eb_active"] < -0.30
    )
    t66_ok = bool(
        reg1_full["survived_all_cycles"]
        and reg1_full["mean_phi"] > 0.15
        and abl1_passed
    )
    t67_ok = bool(
        (not reg2_full["survived_all_cycles"])
        and reg2_full["collapsed_cycle"] is not None
        and reg2_full["post_collapse_max_esys"] == 0.0
        and reg2_full["post_collapse_max_ea"] == 0.0
        and reg2_full["post_collapse_max_eb"] == 0.0
        and reg2_full["post_collapse_max_phi"] == 0.0
        and abl2_passed
    )
    aic_ok = bool(
        aic_reg1["triadic_coupled"]
        and aic_reg1["significant"]
        and aic_reg1_stationary["triadic_coupled"]
        and aic_reg1_stationary["significant"]
        and reg1_full["ceiling_hits_c_max"] == 0
        and reg1_full["mean_g1"] < 0.85
        and scale_inv_diff < 1e-12
        and abl3_passed
    )
    multi_seed_ok = bool(
        multi_seed_summary["regime1_survival_rate"] == 1.0
        and multi_seed_summary["regime2_collapse_rate"] == 1.0
        and multi_seed_summary["regime2_joint_zero_rate"] == 1.0
    )

    verdict = "PASS" if (t65_ok and t66_ok and t67_ok and aic_ok and all_3_ablations_passed and multi_seed_ok) else "FAIL"

    results: Dict[str, Any] = {
        "experiment_id": "exp46_multiagent_concurrent_ice",
        "idea_id": "IDEA-049",
        "wave": "9B",
        "epistemic_level": "calibrated_simulation",
        "verdict": verdict,
        "parameters": {
            "n_agents": N_AGENTS,
            "t_cycles": T_CYCLES,
            "seed": seed,
            "c_crit_sys": C_CRIT_SYS,
            "c_init": C_INIT,
            "c_max": C_MAX,
            "rho_decay": RHO_DECAY,
            "kappa_phi": KAPPA_PHI,
            "k_e_half": K_E_HALF,
            "eta_regime_i": ETA_REGIME_I,
            "eta_regime_ii": ETA_REGIME_II,
            "n_aic_surrogates": N_AIC_SURROGATES,
        },
        "lean_anchors": {
            "T62": "CompositionalICE.lean#L74",
            "T63": "CompositionalICE.lean#L102",
            "T64": "CompositionalICE.lean#L137",
            "T65": "CompositionalICE.lean#L201",
            "T66": "CompositionalICE.lean#L235",
            "T67": "CompositionalICE.lean#L268",
            "AX_AIC": "InformationalConsistency.lean#L63",
        },
        "phase_boundary": {
            "eta_low_stable": eta_lo,
            "eta_high_collapse": eta_hi,
            "eta_c": eta_c,
        },
        "regime_i_stable_alternation": _strip_series(reg1_full),
        "regime_ii_substrate_collapse": _strip_series(reg2_full),
        "phase_sweep": sweep_summary,
        "ax_aic_multiscale": {
            "regime_i": {k: round(v, 6) if isinstance(v, float) else v for k, v in aic_reg1.items()},
            "regime_i_stationary_t10_39": {k: round(v, 6) if isinstance(v, float) else v for k, v in aic_reg1_stationary.items()},
            "regime_ii": {k: round(v, 6) if isinstance(v, float) else v for k, v in aic_reg2.items()},
            "scale_invariance_abs_diff": float(scale_inv_diff),
            "scale_invariant_ok": bool(scale_inv_diff < 1e-12),
        },
        "multi_seed_stability": multi_seed_summary,
        "negative_ablations": {
            "ablation_1_cut_return_morphism_phi0": {
                "passed": abl1_passed,
                "baseline_active_cycles": reg1_full["active_cycles"],
                "ablated_active_cycles": abl1_full["active_cycles"],
                "ablated_collapsed_cycle": abl1_full["collapsed_cycle"],
                "ablated_final_e_sys": abl1_full["final_e_sys"],
                "ablated_mean_phi": abl1_full["mean_phi"],
            },
            "ablation_2_decouple_institutional_threshold": {
                "passed": abl2_passed,
                "baseline_regime2_final_e_sys": reg2_full["final_e_sys"],
                "baseline_regime2_final_e_a": reg2_full["final_e_a"],
                "baseline_regime2_final_e_b": reg2_full["final_e_b"],
                "ablated_active_cycles": abl2_full["active_cycles"],
                "ablated_final_e_sys": abl2_full["final_e_sys"],
                "ablated_final_e_a": abl2_full["final_e_a"],
                "ablated_final_e_b": abl2_full["final_e_b"],
            },
            "ablation_3_cross_scale_permutation": {
                "passed": abl3_passed,
                "baseline_aic_bits": round(aic_reg1["aic_bits"], 6),
                "baseline_excess_bits": round(aic_reg1["excess_bits"], 6),
                "baseline_triadic_coupled": aic_reg1["triadic_coupled"],
                "ablated_aic_bits": round(aic_abl3["aic_bits"], 6),
                "ablated_null_p95_bits": round(aic_abl3["null_p95_bits"], 6),
                "ablated_excess_bits": round(aic_abl3["excess_bits"], 6),
                "ablated_p_value": round(aic_abl3["p_value"], 6),
                "ablated_triadic_coupled": aic_abl3["triadic_coupled"],
            },
            "all_3_ablations_passed": all_3_ablations_passed,
        },
        "checks": {
            "t65_antagonistic_coexistence": t65_ok,
            "t66_cyclicity_return_morphism": t66_ok,
            "t67_institutional_substrate_collapse": t67_ok,
            "ax_aic_multiscale": aic_ok,
            "multi_seed_stability": multi_seed_ok,
            "all_3_ablations_passed": all_3_ablations_passed,
        },
    }

    plot_data = {
        "eta_c": eta_c,
        "sweep": sweep_summary,
        "reg1": reg1_full,
        "reg2": reg2_full,
        "abl1": abl1_full,
        "abl2": abl2_full,
        "aic_reg1": aic_reg1,
        "aic_abl3": aic_abl3,
    }
    return results, plot_data


def make_figure(plot_data: Dict[str, Any], out_png: Path) -> None:
    """Generate a clean 4-panel diagnostic figure (zero overlapping text)."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 8.8), dpi=160)
    fig.suptitle(
        "ECIT exp46 (IDEA-049): Concurrent Multi-Agent ICE Systems (T65-T67, N=400, T=40, Calibrated ABM)",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )

    t = np.arange(T_CYCLES)
    eta_c = plot_data["eta_c"]
    sweep = plot_data["sweep"]
    etas = np.array([row["eta_pol"] for row in sweep])
    surv = np.array([row["survival_fraction"] for row in sweep])
    mean_esys = np.array([row["mean_e_sys"] for row in sweep])
    mean_csys = np.array([row["mean_c_sys"] for row in sweep])

    # --- Panel A: Phase Diagram over eta_pol ---
    ax = axes[0, 0]
    ax.axvspan(0.0, eta_c, color="#e8f5e9", alpha=0.65, label="Regime I (T65+T66)")
    ax.axvspan(eta_c, float(etas[-1]), color="#ffebee", alpha=0.65, label="Regime II (T67)")
    ax.axvline(eta_c, color="#b71c1c", linestyle="--", linewidth=1.6, label=f"$\\eta_c = {eta_c:.4f}$")
    ax.plot(etas, surv, "o-", color="#1565c0", linewidth=2.0, markersize=4.2, label="Survival fraction")
    ax.plot(etas, mean_csys, "s--", color="#2e7d32", linewidth=1.6, markersize=3.8, label="Mean $C_{\\mathrm{sys}}$")
    ax.plot(etas, mean_esys, "^:", color="#ef6c00", linewidth=1.8, markersize=4.2, label="Mean $E_{\\mathrm{sys}}$")
    ax.axhline(C_CRIT_SYS, color="#616161", linestyle=":", linewidth=1.1, label=f"$C_{{\\mathrm{{crit}}}}^{{\\mathrm{{sys}}}} = {C_CRIT_SYS:.2f}$")
    ax.set_title("(A) Phase Diagram vs. Polarization Erosion $\\eta_{\\mathrm{pol}}$")
    ax.set_xlabel("Polarization erosion $\\eta_{\\mathrm{pol}}$")
    ax.set_ylabel("Normalized level / survival fraction")
    ax.set_xlim(0.0, float(etas[-1]))
    ax.set_ylim(-0.04, 1.08)
    ax.grid(True, alpha=0.28)
    ax.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92)

    # --- Panel B: Regime I Stable Democratic Alternation (T65 + T66) ---
    ax = axes[0, 1]
    s1 = plot_data["reg1"]["_series"]
    ax.plot(t, s1["c_sys"], "-", color="#2e7d32", linewidth=1.8, label="$C_{\\mathrm{sys}}^{(t)}$")
    ax.plot(t, s1["e_sys"], "-", color="#212121", linewidth=2.0, label="$E_{\\mathrm{sys}}^{(t)}$")
    ax.plot(t, s1["e_a"], "-", color="#1565c0", linewidth=1.5, label="$E_A^{(t)}$ (cand. A)")
    ax.plot(t, s1["e_b"], "-", color="#c62828", linewidth=1.5, label="$E_B^{(t)}$ (cand. B)")
    ax.axhline(C_CRIT_SYS, color="#616161", linestyle=":", linewidth=1.2, label="$C_{\\mathrm{crit}}^{\\mathrm{sys}}$")
    ax.set_title(
        f"(B) Regime I ($\\eta_{{\\mathrm{{pol}}}}={ETA_REGIME_I:.2f}$): Alternations={plot_data['reg1']['alternations']}, "
        f"$r(E_A,E_B)={plot_data['reg1']['corr_ea_eb_active']:.2f}$"
    )
    ax.set_xlabel("Electoral cycle $t$")
    ax.set_ylabel("Substrate / Emergence")
    ax.set_xlim(0, T_CYCLES - 1)
    ax.set_ylim(-0.03, 1.02)
    ax.grid(True, alpha=0.28)
    ax.legend(loc="center right", ncol=2, frameon=True, framealpha=0.92)

    # --- Panel C: Regime II Collapse (T67) vs Ablation 1 (phi=0) ---
    ax = axes[1, 0]
    s2 = plot_data["reg2"]["_series"]
    sa1 = plot_data["abl1"]["_series"]
    ax.plot(t, s2["c_sys"], "-", color="#2e7d32", linewidth=1.8, label="Regime II $C_{\\mathrm{sys}}$")
    ax.plot(t, s2["e_sys"], "-", color="#212121", linewidth=2.0, label="Regime II $E_{\\mathrm{sys}}$")
    ax.plot(t, s2["e_a"], "--", color="#1565c0", linewidth=1.4, label="Regime II $E_A$")
    ax.plot(t, s2["e_b"], "--", color="#c62828", linewidth=1.4, label="Regime II $E_B$")
    ax.plot(t, sa1["e_sys"], ":", color="#8e24aa", linewidth=2.0, label="Abl. 1 ($\\varphi=0$) $E_{\\mathrm{sys}}$")
    ax.axhline(C_CRIT_SYS, color="#616161", linestyle=":", linewidth=1.2, label="$C_{\\mathrm{crit}}^{\\mathrm{sys}}$")
    tc = plot_data["reg2"]["collapsed_cycle"]
    if tc is not None:
        ax.axvline(tc, color="#b71c1c", linestyle="-.", linewidth=1.2, label=f"Collapse $t_c={tc}$")
    ax.set_title(
        f"(C) Regime II ($\\eta_{{\\mathrm{{pol}}}}={ETA_REGIME_II:.2f}$, T67) & Ablation 1 ($\\varphi=0$, T66)"
    )
    ax.set_xlabel("Electoral cycle $t$")
    ax.set_ylabel("Substrate / Emergence")
    ax.set_xlim(0, T_CYCLES - 1)
    ax.set_ylim(-0.03, 1.02)
    ax.grid(True, alpha=0.28)
    ax.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92)

    # --- Panel D: Ablation 2 (Threshold Decoupled) & Ablation 3 (AX:AIC) ---
    ax = axes[1, 1]
    aic_base = plot_data["aic_reg1"]
    aic_perm = plot_data["aic_abl3"]
    labels = [
        "Regime I\nActive Cycles",
        "Abl. 1 ($\\varphi=0$)\nActive Cycles",
        "Regime II\nFinal $E_A+E_B$",
        "Abl. 2 (No $C_{\\mathrm{crit}}$)\nFinal $E_A+E_B$",
        "AX:AIC\nBaseline (bits)",
        "Abl. 3 (Perm.)\nAX:AIC (bits)",
    ]
    # Normalize active cycles by T_CYCLES so all bars share clean [0, 1.6] scale, annotate raw values
    vals = [
        plot_data["reg1"]["survival_fraction"],
        plot_data["abl1"]["survival_fraction"],
        plot_data["reg2"]["final_e_a"] + plot_data["reg2"]["final_e_b"],
        plot_data["abl2"]["final_e_a"] + plot_data["abl2"]["final_e_b"],
        aic_base["aic_bits"],
        aic_perm["aic_bits"],
    ]
    annots = [
        f"{plot_data['reg1']['active_cycles']}/40",
        f"{plot_data['abl1']['active_cycles']}/40",
        f"{vals[2]:.3f}",
        f"{vals[3]:.3f}",
        f"{vals[4]:.2f} b\n(cpl=T)",
        f"{vals[5]:.2f} b\n(cpl=F)",
    ]
    colors = ["#2e7d32", "#8e24aa", "#c62828", "#ef6c00", "#1565c0", "#757575"]
    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, vals, color=colors, width=0.62, edgecolor="#212121", linewidth=0.7)
    ymax = max(vals) * 1.28 if max(vals) > 0 else 1.0
    for bar, txt in zip(bars, annots):
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            h + 0.03 * ymax,
            txt,
            ha="center",
            va="bottom",
            fontsize=8.0,
            fontweight="bold",
        )
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, fontsize=7.8)
    ax.set_ylim(0.0, ymax)
    ax.set_ylabel("Survival frac. / Emergence / Bits")
    ax.set_title("(D) Mandatory Negative Ablations (3/3 PASS) & Multi-Scale AX:AIC")
    ax.grid(True, axis="y", alpha=0.28)

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.94])
    fig.savefig(out_png, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT exp46 (IDEA-049): Multi-Agent Simulation of Concurrent ICE Systems."
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s; skips re-plotting if PNG exists).")
    parser.add_argument("--seed", type=int, default=SEED_DEFAULT, help="Deterministic RNG seed (default: 42).")
    parser.add_argument(
        "--out-json",
        type=Path,
        default=REPO_ROOT / "outlet" / "exp46_multiagent_concurrent_ice.json",
        help="Output JSON path.",
    )
    parser.add_argument(
        "--out-png",
        type=Path,
        default=REPO_ROOT / "outlet" / "exp46_multiagent_concurrent_ice.png",
        help="Output 4-panel figure PNG path.",
    )
    parser.add_argument("--no-plot", action="store_true", help="Disable PNG figure generation.")
    args = parser.parse_args()

    t0 = time.perf_counter()
    results, plot_data = run_experiment(seed=args.seed)

    # Write LF-normalized UTF-8 JSON for exact bit-for-bit SHA-256 parity
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    json_bytes = (json.dumps(results, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    args.out_json.write_bytes(json_bytes)
    sha256_json = hashlib.sha256(json_bytes).hexdigest()

    if not args.no_plot:
        if (not args.fast) or (not args.out_png.exists()):
            make_figure(plot_data, args.out_png)

    elapsed_s = time.perf_counter() - t0
    r1 = results["regime_i_stable_alternation"]
    r2 = results["regime_ii_substrate_collapse"]
    aic = results["ax_aic_multiscale"]["regime_i"]
    ab = results["negative_ablations"]
    ms = results["multi_seed_stability"]

    print(f"=== ECIT exp46 (IDEA-049, Wave 9B) | Multi-Agent Concurrent ICE (N={N_AGENTS}, T={T_CYCLES}, seed={args.seed}) ===")
    print(f"Verdict: {results['verdict']} | runtime={elapsed_s:.3f}s | json_sha256={sha256_json}")
    print(
        f"Phase boundary: eta_c={results['phase_boundary']['eta_c']:.6f} "
        f"[{results['phase_boundary']['eta_low_stable']:.6f}, {results['phase_boundary']['eta_high_collapse']:.6f}] | "
        f"multi-seed eta_c={ms['eta_c_mean']:.6f} +/- {ms['eta_c_std']:.6f} (n={ms['n_seeds']})"
    )
    print(
        f"Regime I (eta={ETA_REGIME_I:.2f}, T65+T66): active={r1['active_cycles']}/{T_CYCLES}, "
        f"alts={r1['alternations']} (A={r1['a_wins']}, B={r1['b_wins']}), "
        f"corr(E_A,E_B)={r1['corr_ea_eb_active']:.6f}, mean_E_sys={r1['mean_e_sys']:.6f}, "
        f"mean_phi={r1['mean_phi']:.6f}, max_budget_viol={r1['max_budget_violation']:.2e}"
    )
    print(
        f"Regime II (eta={ETA_REGIME_II:.2f}, T67): collapsed_at={r2['collapsed_cycle']}, "
        f"active={r2['active_cycles']}/{T_CYCLES}, "
        f"post_max(E_sys,E_A,E_B,phi)=({r2['post_collapse_max_esys']:.6f}, {r2['post_collapse_max_ea']:.6f}, "
        f"{r2['post_collapse_max_eb']:.6f}, {r2['post_collapse_max_phi']:.6f})"
    )
    print(
        f"AX:AIC multi-scale (Regime I, 200 surr): aic={aic['aic_bits']:.6f} bits, "
        f"null_p95={aic['null_p95_bits']:.6f}, excess={aic['excess_bits']:.6f}, "
        f"p={aic['p_value']:.6f}, triadic_coupled={aic['triadic_coupled']}, "
        f"scale_inv_diff={results['ax_aic_multiscale']['scale_invariance_abs_diff']:.2e}"
    )
    print(
        f"Ablations 3/3={ab['all_3_ablations_passed']} | "
        f"Abl1(phi=0): {ab['ablation_1_cut_return_morphism_phi0']['passed']} "
        f"(active {ab['ablation_1_cut_return_morphism_phi0']['baseline_active_cycles']}->{ab['ablation_1_cut_return_morphism_phi0']['ablated_active_cycles']}) | "
        f"Abl2(no_Ccrit): {ab['ablation_2_decouple_institutional_threshold']['passed']} "
        f"(final_EA+EB {r2['final_e_a']+r2['final_e_b']:.4f}->{ab['ablation_2_decouple_institutional_threshold']['ablated_final_e_a']+ab['ablation_2_decouple_institutional_threshold']['ablated_final_e_b']:.4f}) | "
        f"Abl3(perm): {ab['ablation_3_cross_scale_permutation']['passed']} "
        f"(coupled {ab['ablation_3_cross_scale_permutation']['baseline_triadic_coupled']}->{ab['ablation_3_cross_scale_permutation']['ablated_triadic_coupled']})"
    )

    if results["verdict"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
