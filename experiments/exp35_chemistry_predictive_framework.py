#!/usr/bin/env python3
"""
EXP-35 (IDEA-038): Automated ECIT Predictive Framework over a Curated Queue
of Real Physical-Chemical Invariances (N = 30, 5 Mechanisms).

Implements the ECIT Predictive Framework (I -> PC(I) -> C_min -> E) from
paper/Spanish/ecit_first_paper_es.md as a zero-dependency deterministic engine
(Python stdlib + NumPy/SciPy/Matplotlib only) with strict zero label leakage:

  1. Strips all ground-truth labels/boundaries before inference and runs an
     explicit leakage guard over every serialized input payload.
  2. Evaluates each physical-chemical model purely from its physical constants
     and control domain (1D response curves, 2D conjunctive surfaces, or 2D
     non-equilibrium kinetic ODE Jacobians).
  3. Computes numerical PC(I) critical points (grad_C I = 0, Hessian det(H) = 0,
     Hopf Re(lambda(J)) = 0 with Im(lambda) != 0) and C_min persistence
     boundaries via universal ECIT rules (no ML training on test labels, no
     hardcoded analytical boundary formulas).
  4. Predicts dominant ECIT mechanism, quantitative breakdown boundary dC, and
     synthesizes a system-specific falsifying ablation recommendation.
  5. Evaluates 3 mandatory negative ablations:
       - Ablation 1: 1000x random permutation of mechanism labels.
       - Ablation 2: Context & PC(I) ablation (context_features = 0, zero
         driving Delta_mu = 0, and removal of PC(I) boundary localization).
       - Ablation 3: 500x cross-pairing derangements (pi(i) != i) for dC.

Usage:
  python experiments/exp35_chemistry_predictive_framework.py --fast
  python experiments/exp35_chemistry_predictive_framework.py
  python experiments/exp35_chemistry_predictive_framework.py --check-parity
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import brentq, root


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = REPO_ROOT / "experiments" / "data" / "chemistry_invariances_queue.json"
DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp35_chemistry_predictive_framework.json"
DEFAULT_FIG_OUT = REPO_ROOT / "experiments" / "exp35_chemistry_predictive_framework.png"

MECHANISMS = [
    "AX:FSW",
    "AX:PCP",
    "AX:MCG",
    "CH:CONTEXT_COLLAPSE",
    "AX:NAF",
]

SHORT_LABELS = {
    "AX:FSW": "FSW",
    "AX:PCP": "PCP",
    "AX:MCG": "MCG",
    "CH:CONTEXT_COLLAPSE": "COLLAPSE",
    "AX:NAF": "NAF",
}

FORBIDDEN_LEAKAGE_TOKENS = (
    "AX:FSW",
    "AX:PCP",
    "AX:MCG",
    "AX:NAF",
    "CH:CONTEXT_COLLAPSE",
    "CH:CYCLICITY",
    "ground_truth",
    "dC_analytical",
    "dominant_mechanism",
)

R_GAS_KJ = 8.3144626e-3  # kJ / (mol K)
R_GAS_J = 8.3144626      # J / (mol K)
R_GAS_BAR = 0.083144626  # L bar / (mol K)
FARADAY = 96485.33212    # C / mol


# =============================================================================
# 1. Zero-Leakage Guard
# =============================================================================

def strip_ground_truth(item: Dict[str, Any]) -> Dict[str, Any]:
    """Return a deep copy of an item with all ground-truth fields removed."""
    clean = copy.deepcopy(item)
    clean.pop("ground_truth", None)
    return clean


def assert_no_label_leakage(items_clean: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify no mechanism labels or analytical boundaries leak into inputs."""
    violations: List[str] = []
    for item in items_clean:
        blob = json.dumps(item, sort_keys=True)
        for token in FORBIDDEN_LEAKAGE_TOKENS:
            if token in blob:
                violations.append(f"{item.get('id', '?')}: forbidden token '{token}'")
    return {
        "passed": len(violations) == 0,
        "checked_items": len(items_clean),
        "violations": violations,
    }


# =============================================================================
# 2. Pure Physical-Chemical Forward Evaluators (No Analytical dC Formulas)
# =============================================================================

def _solve_vdw_compressibility(P_bar: float, a: float, b: float) -> float:
    """Solve real cubic van der Waals EOS at critical isotherm T = Tc for Z(P)."""
    T_c = (8.0 * a) / (27.0 * R_GAS_BAR * b)
    RT = R_GAS_BAR * T_c
    # P V^3 - (P b + RT) V^2 + a V - a b = 0
    coeffs = [P_bar, -(P_bar * b + RT), a, -a * b]
    roots = np.roots(coeffs)
    real_roots = [float(r.real) for r in roots if abs(r.imag) < 1e-7 and r.real > b]
    if not real_roots:
        return 0.0
    # Vapor/supercritical compressibility branch (largest molar volume > b)
    V = max(real_roots)
    Z = (P_bar * V) / RT
    return float(max(0.0, min(1.5, Z)))


def eval_1d_invariance(model_spec: Dict[str, Any], C: float) -> float:
    """Evaluate scalar physical-chemical invariance observable I(C)."""
    law = model_spec["law"]
    p = model_spec["params"]

    if law == "henderson_hasselbalch_buffer":
        pKa = float(p["pKa"])
        ratio = 10.0 ** (C - pKa)
        return float((4.0 * ratio) / ((1.0 + ratio) ** 2))

    if law == "gibbs_kinetic_window":
        dH = float(p["dH_kJ"])
        dS = float(p["dS_J_K"]) * 1e-3  # kJ / (mol K)
        T_kin = float(p["T_kin_K"])
        sig_kin = float(p["sigma_kin_K"])
        dG = dH - C * dS
        # Kinetic activation factor * thermodynamic spontaneity factor
        f_kin = 1.0 / (1.0 + math.exp(max(-60.0, min(60.0, (T_kin - C) / sig_kin))))
        f_thermo = 1.0 / (1.0 + math.exp(max(-60.0, min(60.0, dG / (R_GAS_KJ * C)))))
        return float(f_kin * f_thermo)

    if law == "gibbs_helmholtz_protein":
        Tm = float(p["Tm_K"])
        dHm = float(p["dHm_kJ"])
        dCp = float(p["dCp_kJ_K"])
        dG_unfold = dHm * (1.0 - C / Tm) - dCp * ((Tm - C) + C * math.log(C / Tm))
        # Native folded fraction f_N = 1 / (1 + exp(-dG_unfold / RT))
        arg = max(-60.0, min(60.0, -dG_unfold / (R_GAS_KJ * C)))
        return float(1.0 / (1.0 + math.exp(arg)))

    if law == "haldane_substrate_inhibition":
        Km = float(p["Km_mM"])
        Ki = float(p["Ki_mM"])
        if C <= 0.0:
            return 0.0
        return float(C / (Km + C + (C * C) / Ki))

    if law == "arrhenius_denaturation":
        Ea = float(p["Ea_kJ"])
        dHd = float(p["dHd_kJ"])
        Tm = float(p["Tm_K"])
        # Normalized relative to reference T = Tm
        k_arr = math.exp(-(Ea / R_GAS_KJ) * (1.0 / C - 1.0 / Tm))
        f_active = 1.0 / (1.0 + math.exp(max(-60.0, min(60.0, (dHd / R_GAS_KJ) * (1.0 / Tm - 1.0 / C)))))
        return float(k_arr * f_active)

    if law == "vdw_compressibility":
        return _solve_vdw_compressibility(C, float(p["a_L2_bar_mol2"]), float(p["b_L_mol"]))

    if law == "margules_raoult_fidelity":
        A12 = float(p["A12"])
        A21 = float(p["A21"])
        x2 = max(0.0, min(1.0, C))
        x1 = 1.0 - x2
        ln_g1 = (x2 * x2) * (A12 + 2.0 * (A21 - A12) * x1)
        return float(math.exp(-ln_g1))

    if law == "michaelis_menten_linearity":
        Km = float(p["Km_mM"])
        return float(Km / (Km + C))

    if law == "electrochem_diffusion_limit":
        j_ratio = float(p["j0_over_jL"])
        alpha = float(p["alpha"])
        T_K = float(p["T_K"])
        arg = max(-60.0, min(60.0, (alpha * FARADAY * C) / (R_GAS_J * T_K)))
        return float(1.0 / (1.0 + j_ratio * math.exp(arg)))

    if law == "debye_huckel_fidelity":
        Ba0 = float(p["B_a0"])
        return float(1.0 / (1.0 + Ba0 * math.sqrt(max(0.0, C))))

    if law == "kramers_turnover":
        b = float(p["b"])
        return float(C / (b + C * C))

    if law == "mixing_shear_turnover":
        Km = float(p["Km_rpm"])
        Ns = float(p["Ns_rpm"])
        return float((C / (Km + C)) * math.exp(-((C / Ns) ** 2)))

    if law == "cavitation_attrition":
        Kp = float(p["Kp_W_L"])
        Pa = float(p["Pa_W_L"])
        return float((C / (Kp + C)) / (1.0 + (C / Pa) ** 3))

    if law == "schlogl_stochastic_resonance":
        dU = float(p["dU"])
        if C <= 1e-6:
            return 0.0
        return float((1.0 / (C * C)) * math.exp(-dU / C))

    if law == "baldyga_bourne_micromixing":
        a = float(p["a"])
        b = float(p["b"])
        c = float(p["c"])
        d = float(p["d"])
        return float((a * C) / (b + c * C + d * C * C))

    if law == "marcus_reorganization":
        dG0 = float(p["dG0_eV"])
        kBT = float(p["kBT_eV"])
        if C <= 1e-5:
            return 0.0
        arg = -((dG0 + C) ** 2) / (4.0 * C * kBT)
        return float((1.0 / math.sqrt(C)) * math.exp(max(-60.0, arg)))

    raise ValueError(f"Unknown 1D physical law: {law}")


def eval_2d_invariance(model_spec: Dict[str, Any], C1: float, C2: float) -> float:
    """Evaluate 2-variable chemical context response surface I(C1, C2)."""
    law = model_spec["law"]
    p = model_spec["params"]
    if law == "conjunctive_deficiency_gate":
        K_def = float(p["K_def"])
        K_sig = float(p["K_sig"])
        n = float(p["n_hill"])
        g_def = 1.0 / (1.0 + (C1 / K_def) ** n)
        g_sig = ((C2 / K_sig) ** n) / (1.0 + (C2 / K_sig) ** n)
        return float(g_def * g_sig)
    raise ValueError(f"Unknown 2D physical law: {law}")


def is_ode_law(law: str) -> bool:
    return law.startswith("ode_")


def eval_ode_rhs(model_spec: Dict[str, Any], state: np.ndarray, C: float) -> np.ndarray:
    """Evaluate 2D non-equilibrium chemical kinetics ODE rhs dx/dt = f(x; C)."""
    law = model_spec["law"]
    p = model_spec["params"]
    x, y = float(state[0]), float(state[1])

    if law == "ode_brusselator":
        A = float(p["A"])
        B = C
        dx = A - (B + 1.0) * x + x * x * y
        dy = B * x - x * x * y
        return np.array([dx, dy], dtype=float)

    if law == "ode_selkov":
        a = float(p["a"])
        b = C
        dx = -x + a * y + x * x * y
        dy = b - a * y - x * x * y
        return np.array([dx, dy], dtype=float)

    if law == "ode_schnakenberg":
        a = float(p["a"])
        b = C
        dx = a - x + x * x * y
        dy = b - x * x * y
        return np.array([dx, dy], dtype=float)

    if law == "ode_oregonator":
        eps = float(p["eps"])
        q = float(p["q"])
        f = C
        dx = (1.0 / eps) * (x * (1.0 - x) - f * y * (x - q) / (x + q))
        dy = x - y
        return np.array([dx, dy], dtype=float)

    if law == "ode_gray_scott":
        F = float(p["F"])
        k = C
        dx = -x * y * y + F * (1.0 - x)
        dy = x * y * y - (F + k) * y
        return np.array([dx, dy], dtype=float)

    raise ValueError(f"Unknown ODE law: {law}")


def find_ode_steady_state_and_jacobian(
    model_spec: Dict[str, Any], C: float
) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """Numerically locate positive non-trivial steady state and finite-diff Jacobian."""
    law = model_spec["law"]
    # Generic positive initial guesses (no hardcoded analytical steady states)
    guesses = [
        np.array([0.4, 0.3], dtype=float),
        np.array([1.2, 1.2], dtype=float),
        np.array([0.2, 0.8], dtype=float),
        np.array([2.0, 2.0], dtype=float),
    ]
    if law == "ode_oregonator":
        guesses = [np.array([0.1, 0.1], dtype=float), np.array([0.5, 0.5], dtype=float)]

    best_ss = None
    for g in guesses:
        sol = root(lambda s: eval_ode_rhs(model_spec, s, C), g, method="hybr", tol=1e-11)
        if sol.success and np.all(sol.x > 1e-5) and np.linalg.norm(eval_ode_rhs(model_spec, sol.x, C)) < 1e-7:
            # Prefer non-trivial autocatalytic branch (higher y if multiple)
            if best_ss is None or sol.x[1] > best_ss[1]:
                best_ss = sol.x

    if best_ss is None:
        return None

    # Central finite-difference Jacobian J(x*, C)
    h = 1e-6
    J = np.zeros((2, 2), dtype=float)
    for j in range(2):
        e = np.zeros(2, dtype=float)
        e[j] = h
        f_plus = eval_ode_rhs(model_spec, best_ss + e, C)
        f_minus = eval_ode_rhs(model_spec, best_ss - e, C)
        J[:, j] = (f_plus - f_minus) / (2.0 * h)
    return best_ss, J


# =============================================================================
# 3. Automated ECIT Predictive Framework Engine (I -> PC(I) -> C_min -> E)
# =============================================================================

def synthesize_falsifying_ablation(
    mech: str, control_var: str, dC_pred: float, units: str
) -> str:
    """Automatically generate the recommended ECIT falsifying experiment."""
    if mech == "AX:PCP":
        return (
            f"Drive system to closed thermodynamic equilibrium (Delta_mu/RT -> 0) and "
            f"perturb {control_var} across Hopf boundary dC = {dC_pred:.4g} {units}; "
            f"sustained limit-cycle oscillations must vanish."
        )
    if mech == "AX:MCG":
        c1_var = control_var.split(",")[0].strip()
        c1_unit = units.split(",")[0].strip()
        return (
            f"Test replete-inhibitor + high-signal quadrant ({c1_var} >> "
            f"{dC_pred:.4g} {c1_unit}) and zero-signal quadrant; verify AND gate suppresses false "
            f"alarms relative to additive OR control."
        )
    if mech == "AX:NAF":
        return (
            f"Test zero-fluctuation/mixing limit ({control_var} -> 0) for sub-threshold trapping, "
            f"high-intensity limit ({control_var} >> {dC_pred:.4g} {units}) for Zeno/shear collapse, "
            f"and remove activation barrier to confirm monotone degradation."
        )
    if mech == "AX:FSW":
        return (
            f"Verify bilateral viability collapse at both sub-threshold lower boundary and "
            f"upper overload/denaturation boundary {control_var} > {dC_pred:.4g} {units}."
        )
    return (
        f"Verify ideal reference invariance holds in the asymptotic limit {control_var} -> 0 "
        f"and monotonically breaks down across context collapse threshold dC = {dC_pred:.4g} {units}."
    )


class ECITPredictiveEngine:
    """
    Deterministic, zero-training ECIT Predictive Framework engine:
      Stage 1: Physical-chemical response characterization
      Stage 2: PC(I) critical-point, Hessian & Jacobian stability analysis
      Stage 3: C_min & dominant ECIT mechanism classification
      Stage 4: Quantitative dC localization & falsifying ablation synthesis
    """

    def __init__(self, grid_n: int = 400):
        self.grid_n = grid_n

    def predict(
        self,
        item_clean: Dict[str, Any],
        ablate_context: bool = False,
        ablate_pc: bool = False,
    ) -> Dict[str, Any]:
        spec = item_clean["model_spec"]
        ctx = dict(item_clean["observable_context"])
        law = spec["law"]
        control_var = item_clean["control_variable"]
        units = item_clean["control_units"]

        if ablate_context:
            ctx = {
                "context_dim": 1,
                "open_dissipative_flow": False,
                "thermodynamic_driving_dmu_RT": 0.0,
                "control_is_fluctuation_or_mixing": False,
                "has_activation_or_transport_barrier": False,
            }

        # --- Branch A: Open 2D Kinetic ODE (Jacobian Hopf Analysis) ---
        if is_ode_law(law):
            c_lo, c_hi = float(spec["domain_C"][0]), float(spec["domain_C"][1])
            if ablate_pc:
                # Without PC(I) Jacobian eigenvalue analysis, cannot detect Hopf
                dC_pred = math.sqrt(max(c_lo, 1e-9) * c_hi)
                mech = "CH:CONTEXT_COLLAPSE"
                return self._pack(item_clean, mech, dC_pred, {"branch": "ode_ablated_pc"})

            grid = np.linspace(c_lo, c_hi, max(80, self.grid_n // 3))
            max_re = []
            imag_mag = []
            valid_c = []
            for c_val in grid:
                res = find_ode_steady_state_and_jacobian(spec, float(c_val))
                if res is None:
                    continue
                _, J = res
                eigvals = np.linalg.eigvals(J)
                idx = int(np.argmax(eigvals.real))
                valid_c.append(float(c_val))
                max_re.append(float(eigvals[idx].real))
                imag_mag.append(float(abs(eigvals[idx].imag)))

            # Detect Hopf crossing: Re(lambda_max) changes sign with Im(lambda) > 1e-4
            hopf_roots: List[float] = []
            for i in range(len(valid_c) - 1):
                if max_re[i] * max_re[i + 1] <= 0.0 and max(imag_mag[i], imag_mag[i + 1]) > 1e-4:
                    def _re_eig(cv: float) -> float:
                        r = find_ode_steady_state_and_jacobian(spec, float(cv))
                        if r is None:
                            return -1.0
                        evs = np.linalg.eigvals(r[1])
                        return float(np.max(evs.real))

                    try:
                        c_hopf = float(brentq(_re_eig, valid_c[i], valid_c[i + 1], xtol=1e-9))
                        hopf_roots.append(c_hopf)
                    except ValueError:
                        hopf_roots.append(0.5 * (valid_c[i] + valid_c[i + 1]))

            has_hopf = len(hopf_roots) > 0
            dC_pred = hopf_roots[-1] if has_hopf else 0.5 * (c_lo + c_hi)

            # ECIT Rule 1: AX:PCP requires BOTH Hopf bifurcation AND far-from-equilibrium driving
            if (
                has_hopf
                and bool(ctx["open_dissipative_flow"])
                and float(ctx["thermodynamic_driving_dmu_RT"]) > 1.0
            ):
                mech = "AX:PCP"
            else:
                mech = "CH:CONTEXT_COLLAPSE"

            return self._pack(
                item_clean,
                mech,
                dC_pred,
                {
                    "branch": "ode_jacobian",
                    "has_hopf": has_hopf,
                    "hopf_roots": hopf_roots,
                },
            )

        # --- Branch B: 2D Contextual Response Surface ---
        if "domain_C1" in spec and "domain_C2" in spec:
            c1_lo, c1_hi = float(spec["domain_C1"][0]), float(spec["domain_C1"][1])
            c2_lo, c2_hi = float(spec["domain_C2"][0]), float(spec["domain_C2"][1])
            if ablate_pc:
                dC_pred = math.sqrt(max(c1_lo, 1e-9) * c1_hi)
                mech = "CH:CONTEXT_COLLAPSE"
                return self._pack(item_clean, mech, dC_pred, {"branch": "surface_2d_ablated_pc"})

            n2 = 35
            g1 = np.linspace(c1_lo, c1_hi, n2)
            g2 = np.linspace(c2_lo, c2_hi, n2)
            Z = np.zeros((n2, n2), dtype=float)
            for i, v1 in enumerate(g1):
                for j, v2 in enumerate(g2):
                    Z[i, j] = eval_2d_invariance(spec, float(v1), float(v2))

            dZ_dC1 = np.gradient(Z, g1, axis=0)
            dZ_dC2 = np.gradient(Z, g2, axis=1)
            mean_d1 = float(np.mean(dZ_dC1))
            mean_d2 = float(np.mean(dZ_dC2))
            opposite_polarity = (mean_d1 < -1e-4) and (mean_d2 > 1e-4)

            q_mix = float(Z[0, -1])       # low C1 (deficiency), high C2 (signal)
            q_healthy = float(Z[-1, -1])  # high C1 (replete), high C2 (signal)
            q_nosig = float(Z[0, 0])      # low C1, low C2
            conj_ratio = q_mix / max(q_healthy, q_nosig, 1e-9)

            # Locate primary breakdown boundary C1_c at high C2 via half-max persistence
            z_peak = float(np.max(Z[:, -1]))
            target = 0.5 * z_peak
            try:
                dC_pred = float(
                    brentq(
                        lambda c1: eval_2d_invariance(spec, float(c1), c2_hi) - target,
                        c1_lo,
                        c1_hi,
                        xtol=1e-9,
                    )
                )
            except ValueError:
                dC_pred = 0.5 * (c1_lo + c1_hi)

            # ECIT Rule 2: AX:MCG requires 2D context, opposite polarity & conjunctive suppression
            if int(ctx["context_dim"]) >= 2 and opposite_polarity and conj_ratio > 3.0:
                mech = "AX:MCG"
            else:
                mech = "CH:CONTEXT_COLLAPSE"

            return self._pack(
                item_clean,
                mech,
                dC_pred,
                {
                    "branch": "surface_2d",
                    "mean_dI_dC1": mean_d1,
                    "mean_dI_dC2": mean_d2,
                    "opposite_polarity": opposite_polarity,
                    "conjunctive_ratio": conj_ratio,
                },
            )

        # --- Branch C: 1D Scalar Invariance Curve I(C) ---
        c_lo, c_hi = float(spec["domain_C"][0]), float(spec["domain_C"][1])
        if ablate_pc:
            # Uninformative geometric mean of domain when PC(I) is removed
            dC_pred = math.sqrt(max(c_lo, 1e-9) * c_hi)
            mech = "CH:CONTEXT_COLLAPSE"
            return self._pack(item_clean, mech, dC_pred, {"branch": "curve_1d_ablated_pc"})

        # Use log-spaced + linear hybrid grid to resolve multi-decade kinetics cleanly
        if c_lo > 0.0 and (c_hi / c_lo) > 50.0:
            grid = np.unique(
                np.concatenate([
                    np.geomspace(c_lo, c_hi, self.grid_n // 2),
                    np.linspace(c_lo, c_hi, self.grid_n // 2),
                ])
            )
        else:
            grid = np.linspace(c_lo, c_hi, self.grid_n)

        vals = np.array([eval_1d_invariance(spec, float(c)) for c in grid], dtype=float)
        grad = np.gradient(vals, grid)
        hess = np.gradient(grad, grid)

        idx_max = int(np.argmax(vals))
        c_opt = float(grid[idx_max])
        v_max = float(vals[idx_max])
        v_lo = float(vals[0])
        v_hi = float(vals[-1])

        # PC(I) bilateral window check: interior peak with grad=0, H<0, and collapse on both sides
        is_interior_peak = (0 < idx_max < len(grid) - 1) and (hess[idx_max] < 0.0)
        is_bilateral_window = (
            is_interior_peak
            and (v_lo < 0.60 * v_max)
            and (v_hi < 0.65 * v_max)
        )

        # Universal ECIT half-persistence boundary localization (I(dC) = 0.5 * I_ref)
        if is_bilateral_window:
            target = 0.5 * v_max
            # Refine upper breakdown boundary dC in [c_opt, c_hi]
            upper_grid = grid[idx_max:]
            upper_vals = vals[idx_max:]
            cross_idx = np.where(upper_vals <= target)[0]
            if len(cross_idx) > 0 and cross_idx[0] > 0:
                k = int(cross_idx[0])
                a_br, b_br = float(upper_grid[k - 1]), float(upper_grid[k])
                try:
                    dC_pred = float(
                        brentq(lambda c: eval_1d_invariance(spec, float(c)) - target, a_br, b_br, xtol=1e-9)
                    )
                except ValueError:
                    dC_pred = 0.5 * (a_br + b_br)
            else:
                dC_pred = float(c_hi)

            # ECIT Rules 3 & 4: AX:NAF vs AX:FSW
            if bool(ctx["control_is_fluctuation_or_mixing"]) and bool(
                ctx["has_activation_or_transport_barrier"]
            ):
                mech = "AX:NAF"
            else:
                mech = "AX:FSW"
        else:
            # Unilateral / monotone context collapse from ideal reference regime
            target = 0.5 * max(v_lo, v_max)
            cross_idx = np.where(vals <= target)[0]
            if len(cross_idx) > 0 and cross_idx[0] > 0:
                k = int(cross_idx[0])
                a_br, b_br = float(grid[k - 1]), float(grid[k])
                try:
                    dC_pred = float(
                        brentq(lambda c: eval_1d_invariance(spec, float(c)) - target, a_br, b_br, xtol=1e-9)
                    )
                except ValueError:
                    dC_pred = 0.5 * (a_br + b_br)
            else:
                # Fallback: inflection point where |grad| is maximized
                idx_steep = int(np.argmax(np.abs(grad)))
                dC_pred = float(grid[idx_steep])

            mech = "CH:CONTEXT_COLLAPSE"

        return self._pack(
            item_clean,
            mech,
            dC_pred,
            {
                "branch": "curve_1d",
                "c_opt": c_opt,
                "v_lo": v_lo,
                "v_max": v_max,
                "v_hi": v_hi,
                "is_bilateral_window": is_bilateral_window,
            },
        )

    def _pack(
        self,
        item_clean: Dict[str, Any],
        mech: str,
        dC_pred: float,
        pc_diag: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "id": item_clean["id"],
            "name": item_clean["name"],
            "predicted_mechanism": mech,
            "predicted_dC": float(dC_pred),
            "recommended_ablation": synthesize_falsifying_ablation(
                mech,
                item_clean["control_variable"],
                float(dC_pred),
                item_clean["control_units"],
            ),
            "pc_diagnostics": pc_diag,
        }


# =============================================================================
# 4. Metrics, Bootstrap CIs & Negative Ablations
# =============================================================================

def compute_classification_metrics(
    y_true: List[str], y_pred: List[str], classes: List[str]
) -> Dict[str, Any]:
    """Compute Macro-F1, Balanced Accuracy, per-class F1, and confusion matrix."""
    idx_map = {c: i for i, c in enumerate(classes)}
    k = len(classes)
    cm = np.zeros((k, k), dtype=int)
    for yt, yp in zip(y_true, y_pred):
        cm[idx_map[yt], idx_map[yp]] += 1

    per_class: Dict[str, Dict[str, float]] = {}
    f1s: List[float] = []
    recalls: List[float] = []
    for i, c in enumerate(classes):
        tp = float(cm[i, i])
        fp = float(np.sum(cm[:, i]) - tp)
        fn = float(np.sum(cm[i, :]) - tp)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class[c] = {
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "support": int(np.sum(cm[i, :])),
        }
        f1s.append(f1)
        recalls.append(rec)

    return {
        "macro_f1": float(np.mean(f1s)),
        "balanced_accuracy": float(np.mean(recalls)),
        "accuracy": float(np.trace(cm) / max(1, np.sum(cm))),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
    }


def compute_boundary_metrics(
    dC_true: np.ndarray, dC_pred: np.ndarray
) -> Dict[str, float]:
    """Compute median/mean relative error, log10 R^2, and ECIT paper metric S_log."""
    rel_err = np.abs(dC_pred - dC_true) / np.maximum(dC_true, 1e-12)
    log_true = np.log10(np.maximum(dC_true, 1e-12))
    log_pred = np.log10(np.maximum(dC_pred, 1e-12))
    ss_res = float(np.sum((log_pred - log_true) ** 2))
    ss_tot = float(np.sum((log_true - np.mean(log_true)) ** 2))
    r2_log = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    s_metric = ss_res / ss_tot if ss_tot > 0 else float("inf")
    return {
        "median_rel_error": float(np.median(rel_err)),
        "mean_rel_error": float(np.mean(rel_err)),
        "max_rel_error": float(np.max(rel_err)),
        "r2_log10": float(r2_log),
        "ecit_S_log10": float(s_metric),
    }


def bootstrap_ci(
    y_true: List[str],
    y_pred: List[str],
    dC_true: np.ndarray,
    dC_pred: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
) -> Dict[str, List[float]]:
    """Non-parametric bootstrap 95% confidence intervals (B = 2000 in full mode)."""
    n = len(y_true)
    f1_samples = np.empty(n_boot, dtype=float)
    bal_samples = np.empty(n_boot, dtype=float)
    r2_samples = np.empty(n_boot, dtype=float)
    mre_samples = np.empty(n_boot, dtype=float)

    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt_b = [y_true[i] for i in idx]
        yp_b = [y_pred[i] for i in idx]
        cm_res = compute_classification_metrics(yt_b, yp_b, MECHANISMS)
        bm_res = compute_boundary_metrics(dC_true[idx], dC_pred[idx])
        f1_samples[b] = cm_res["macro_f1"]
        bal_samples[b] = cm_res["balanced_accuracy"]
        r2_samples[b] = bm_res["r2_log10"]
        mre_samples[b] = bm_res["median_rel_error"]

    def _ci(arr: np.ndarray) -> List[float]:
        return [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]

    return {
        "macro_f1_ci95": _ci(f1_samples),
        "balanced_accuracy_ci95": _ci(bal_samples),
        "r2_log10_ci95": _ci(r2_samples),
        "median_rel_error_ci95": _ci(mre_samples),
    }


def sample_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    """Uniformly sample a true derangement pi with pi(i) != i for all i."""
    idx = np.arange(n)
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == idx):
            return perm


# =============================================================================
# 5. Four-Panel Diagnostic Figure
# =============================================================================

def generate_figure(results: Dict[str, Any], fig_path: Path) -> None:
    """Generate 4-panel diagnostic PNG without overlapping text."""
    plt.rcParams.update({
        "font.size": 9,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 10.2), constrained_layout=True)
    short_names = [SHORT_LABELS[m] for m in MECHANISMS]
    palette = {
        "AX:FSW": "#1f77b4",
        "AX:PCP": "#d62728",
        "AX:MCG": "#2ca02c",
        "CH:CONTEXT_COLLAPSE": "#ff7f0e",
        "AX:NAF": "#9467bd",
    }

    # --- Panel A: 5x5 Confusion Matrix ---
    ax = axes[0, 0]
    cm = np.array(results["classification"]["confusion_matrix"], dtype=int)
    im = ax.imshow(cm, cmap="Blues", vmin=0, vmax=max(6, int(cm.max())))
    ax.set_xticks(range(len(MECHANISMS)))
    ax.set_yticks(range(len(MECHANISMS)))
    ax.set_xticklabels(short_names, rotation=25, ha="right")
    ax.set_yticklabels(short_names)
    ax.set_xlabel("Predicted ECIT Mechanism")
    ax.set_ylabel("Ground-Truth Mechanism")
    f1_val = results["classification"]["macro_f1"]
    bal_val = results["classification"]["balanced_accuracy"]
    ax.set_title(f"A. Confusion Matrix (Macro-F1 = {f1_val:.3f}, BalAcc = {bal_val:.3f})")
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            val = cm[i, j]
            color = "white" if val > cm.max() * 0.55 else "#1a1a1a"
            ax.text(j, i, str(val), ha="center", va="center", color=color, fontweight="bold", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    # --- Panel B: Predicted vs Analytical dC (log10-log10) ---
    ax = axes[0, 1]
    preds = results["predictions"]
    for mech in MECHANISMS:
        xs = [p["dC_analytical"] for p in preds if p["true_mechanism"] == mech]
        ys = [p["predicted_dC"] for p in preds if p["true_mechanism"] == mech]
        ax.scatter(xs, ys, label=SHORT_LABELS[mech], color=palette[mech], s=58, alpha=0.88, edgecolors="black", linewidths=0.5)

    all_v = [p["dC_analytical"] for p in preds] + [p["predicted_dC"] for p in preds]
    lo, hi = min(all_v) * 0.5, max(all_v) * 2.0
    ax.plot([lo, hi], [lo, hi], "k--", lw=1.2, alpha=0.7, label="Identity (y = x)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("Analytical Ground-Truth Boundary dC (log scale)")
    ax.set_ylabel("ECIT PC(I) Predicted Boundary dC (log scale)")
    r2_l = results["boundary_metrics"]["r2_log10"]
    mre = results["boundary_metrics"]["median_rel_error"] * 100.0
    ax.set_title(f"B. Boundary Prediction dC (R^2_log = {r2_l:.4f}, MedRE = {mre:.2f}%)")
    ax.grid(True, which="both", ls=":", alpha=0.4)
    ax.legend(loc="upper left", fontsize=8, framealpha=0.92, ncol=2)

    # --- Panel C: Mandatory Negative Ablations ---
    ax = axes[1, 0]
    abl1 = results["ablations"]["ablation_1_label_permutation"]
    abl2 = results["ablations"]["ablation_2_context_and_pc_ablation"]
    abl3 = results["ablations"]["ablation_3_cross_pairing_derangements"]

    labels_c = ["Full ECIT\nEngine", "Abl. 1:\nLabel Perm.\n(1000x)", "Abl. 2:\nContext+PC(I)\nRemoved", "Abl. 3:\nCross-Pair\n(500x)"]
    x_pos = np.arange(len(labels_c))
    width = 0.36

    # Bar 1: Macro-F1 (N/A for Abl 3 -> show Full vs Abl1 vs Abl2; for Abl3 show clamped R2_log)
    f1_bars = [
        results["classification"]["macro_f1"],
        abl1["null_macro_f1_mean"],
        abl2["macro_f1"],
        0.0,
    ]
    r2_bars = [
        max(-0.5, results["boundary_metrics"]["r2_log10"]),
        0.0,
        max(-0.5, abl2["r2_log10"]),
        max(-0.5, abl3["null_r2_log10_mean"]),
    ]

    b1 = ax.bar(x_pos[:3] - width / 2, f1_bars[:3], width, label="Macro-F1 (Mechanism)", color="#1f77b4", edgecolor="black", linewidth=0.6)
    b2 = ax.bar([0 + width / 2, 2 + width / 2, 3], [r2_bars[0], r2_bars[2], r2_bars[3]], width, label="R^2_log10 (dC Boundary, floored -0.5)", color="#ff7f0e", edgecolor="black", linewidth=0.6)
    ax.axhline(0.0, color="black", lw=0.9)
    ax.axhline(0.20, color="#666666", lw=0.9, ls="--", label="Chance F1 (0.20)")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels_c)
    ax.set_ylim(-0.62, 1.18)
    ax.set_ylabel("Metric Score")
    ax.set_title("C. Negative Ablation Controls (Mechanism & Boundary Collapse)")
    ax.grid(True, axis="y", ls=":", alpha=0.45)

    for rect in b1:
        h = rect.get_height()
        ax.text(rect.get_x() + rect.get_width() / 2, h + 0.03, f"{h:.2f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    raw_r2_vals = [results["boundary_metrics"]["r2_log10"], abl2["r2_log10"], abl3["null_r2_log10_mean"]]
    for rect, raw_v in zip(b2, raw_r2_vals):
        h = rect.get_height()
        va = "bottom" if h >= 0 else "top"
        off = 0.03 if h >= 0 else -0.03
        ax.text(rect.get_x() + rect.get_width() / 2, h + off, f"{raw_v:.2f}", ha="center", va=va, fontsize=8.2, fontweight="bold")
    ax.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    # --- Panel D: Per-Mechanism Coverage, F1 & Median Relative Error ---
    ax = axes[1, 1]
    y_pos = np.arange(len(MECHANISMS))
    per_cls = results["classification"]["per_class"]
    per_mre = results["boundary_metrics_by_mechanism"]

    f1_per_m = [per_cls[m]["f1"] for m in MECHANISMS]
    mre_per_m = [per_mre[m]["median_rel_error"] * 100.0 for m in MECHANISMS]

    bars = ax.barh(y_pos, f1_per_m, height=0.55, color=[palette[m] for m in MECHANISMS], edgecolor="black", linewidth=0.6, alpha=0.88)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([f"{SHORT_LABELS[m]} (n={per_cls[m]['support']})" for m in MECHANISMS])
    ax.set_xlim(0.0, 1.52)
    ax.set_xlabel("Per-Mechanism F1 Score (with Median dC Relative Error)")
    ax.set_title("D. Coverage, F1 & Quantitative dC Error by ECIT Mechanism")
    ax.grid(True, axis="x", ls=":", alpha=0.45)

    for bar, f1_m, err_m in zip(bars, f1_per_m, mre_per_m):
        ax.text(
            bar.get_width() + 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"F1={f1_m:.2f} | MedRE={err_m:.2f}%",
            va="center",
            ha="left",
            fontsize=8.3,
            fontweight="bold",
        )

    fig.suptitle(
        f"EXP-35 (IDEA-038): Automated ECIT Predictive Framework on Curated Chemistry Queue (N={results['dataset']['count']}, Verdict={results['verdict']})",
        fontsize=11.5,
        fontweight="bold",
    )
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(fig_path, dpi=180)
    plt.close(fig)


# =============================================================================
# 6. Main Pipeline Runner
# =============================================================================

def run_experiment(
    dataset_path: Path,
    seed: int = 42,
    fast: bool = False,
    fig_out: Optional[Path] = DEFAULT_FIG_OUT,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    items = raw["items"]
    n_items = len(items)

    # Zero-leakage isolation
    items_clean = [strip_ground_truth(it) for it in items]
    leakage_audit = assert_no_label_leakage(items_clean)
    if not leakage_audit["passed"]:
        raise RuntimeError(f"Label leakage detected: {leakage_audit['violations']}")

    grid_n = 250 if fast else 500
    n_boot = 400 if fast else 2000
    n_perm = 250 if fast else 1000
    n_derange = 150 if fast else 500

    engine = ECITPredictiveEngine(grid_n=grid_n)
    rng = np.random.default_rng(seed)

    # Full predictions
    predictions: List[Dict[str, Any]] = []
    y_true: List[str] = []
    y_pred: List[str] = []
    dC_true_list: List[float] = []
    dC_pred_list: List[float] = []

    for item_full, item_in in zip(items, items_clean):
        pred = engine.predict(item_in, ablate_context=False, ablate_pc=False)
        gt = item_full["ground_truth"]
        gt_mech = gt["dominant_mechanism"]
        gt_dC = float(gt["dC_analytical"])
        rel_err = abs(pred["predicted_dC"] - gt_dC) / max(gt_dC, 1e-12)

        y_true.append(gt_mech)
        y_pred.append(pred["predicted_mechanism"])
        dC_true_list.append(gt_dC)
        dC_pred_list.append(pred["predicted_dC"])

        predictions.append({
            "id": item_full["id"],
            "name": item_full["name"],
            "true_mechanism": gt_mech,
            "predicted_mechanism": pred["predicted_mechanism"],
            "mechanism_correct": pred["predicted_mechanism"] == gt_mech,
            "dC_analytical": gt_dC,
            "predicted_dC": round(pred["predicted_dC"], 8),
            "rel_error": round(rel_err, 8),
            "dC_units": gt["dC_units"],
            "recommended_ablation": pred["recommended_ablation"],
        })

    dC_true = np.array(dC_true_list, dtype=float)
    dC_pred = np.array(dC_pred_list, dtype=float)

    cls_metrics = compute_classification_metrics(y_true, y_pred, MECHANISMS)
    bnd_metrics = compute_boundary_metrics(dC_true, dC_pred)
    boot_cis = bootstrap_ci(y_true, y_pred, dC_true, dC_pred, n_boot=n_boot, rng=rng)

    # Per-mechanism boundary metrics
    bnd_by_mech: Dict[str, Dict[str, float]] = {}
    for m in MECHANISMS:
        idxs = [i for i, yt in enumerate(y_true) if yt == m]
        bnd_by_mech[m] = compute_boundary_metrics(dC_true[idxs], dC_pred[idxs])

    # --- Mandatory Ablation 1: Random Permutation of Mechanism Labels (1000x) ---
    perm_f1 = np.empty(n_perm, dtype=float)
    perm_bal = np.empty(n_perm, dtype=float)
    for k in range(n_perm):
        p_idx = rng.permutation(n_items)
        yt_perm = [y_true[i] for i in p_idx]
        m_res = compute_classification_metrics(yt_perm, y_pred, MECHANISMS)
        perm_f1[k] = m_res["macro_f1"]
        perm_bal[k] = m_res["balanced_accuracy"]

    p_perm_f1 = float((1 + np.sum(perm_f1 >= cls_metrics["macro_f1"])) / (n_perm + 1))
    p_perm_bal = float((1 + np.sum(perm_bal >= cls_metrics["balanced_accuracy"])) / (n_perm + 1))

    ablation_1 = {
        "n_permutations": n_perm,
        "null_macro_f1_mean": float(np.mean(perm_f1)),
        "null_macro_f1_ci95": [float(np.percentile(perm_f1, 2.5)), float(np.percentile(perm_f1, 97.5))],
        "null_balanced_acc_mean": float(np.mean(perm_bal)),
        "null_balanced_acc_ci95": [float(np.percentile(perm_bal, 2.5)), float(np.percentile(perm_bal, 97.5))],
        "p_value_macro_f1": p_perm_f1,
        "p_value_balanced_acc": p_perm_bal,
        "passed": bool(p_perm_f1 < 0.01 and float(np.mean(perm_f1)) < 0.35),
    }

    # --- Mandatory Ablation 2: Context = 0 & PC(I) Boundary Removal ---
    y_pred_abl2: List[str] = []
    dC_pred_abl2_list: List[float] = []
    y_pred_zero_driving_only: List[str] = []

    for item_in in items_clean:
        p_abl = engine.predict(item_in, ablate_context=True, ablate_pc=True)
        y_pred_abl2.append(p_abl["predicted_mechanism"])
        dC_pred_abl2_list.append(p_abl["predicted_dC"])

        # Sub-check: Context = 0 (equilibrium / zero-driving) with PC(I) intact
        p_ctx0 = engine.predict(item_in, ablate_context=True, ablate_pc=False)
        y_pred_zero_driving_only.append(p_ctx0["predicted_mechanism"])

    dC_pred_abl2 = np.array(dC_pred_abl2_list, dtype=float)
    cls_abl2 = compute_classification_metrics(y_true, y_pred_abl2, MECHANISMS)
    bnd_abl2 = compute_boundary_metrics(dC_true, dC_pred_abl2)
    cls_ctx0 = compute_classification_metrics(y_true, y_pred_zero_driving_only, MECHANISMS)
    pcp_at_zero_driving = sum(1 for m in y_pred_zero_driving_only if m == "AX:PCP")
    mcg_at_zero_context = sum(1 for m in y_pred_zero_driving_only if m == "AX:MCG")
    naf_at_zero_context = sum(1 for m in y_pred_zero_driving_only if m == "AX:NAF")

    ablation_2 = {
        "macro_f1": cls_abl2["macro_f1"],
        "balanced_accuracy": cls_abl2["balanced_accuracy"],
        "median_rel_error": bnd_abl2["median_rel_error"],
        "r2_log10": bnd_abl2["r2_log10"],
        "context_only_zero_macro_f1": cls_ctx0["macro_f1"],
        "context_only_zero_balanced_acc": cls_ctx0["balanced_accuracy"],
        "zero_driving_pcp_false_positives": int(pcp_at_zero_driving),
        "zero_context_mcg_predictions": int(mcg_at_zero_context),
        "zero_context_naf_predictions": int(naf_at_zero_context),
        "macro_f1_drop": float(cls_metrics["macro_f1"] - cls_abl2["macro_f1"]),
        "median_rel_error_ratio": float(
            bnd_abl2["median_rel_error"] / max(bnd_metrics["median_rel_error"], 1e-9)
        ),
        "passed": bool(
            (cls_metrics["macro_f1"] - cls_abl2["macro_f1"]) >= 0.30
            and pcp_at_zero_driving == 0
            and bnd_abl2["median_rel_error"] > 3.0 * max(bnd_metrics["median_rel_error"], 0.01)
        ),
    }

    # --- Mandatory Ablation 3: Cross-Pairing Derangements (500x, pi(i) != i) ---
    der_r2 = np.empty(n_derange, dtype=float)
    der_mre = np.empty(n_derange, dtype=float)
    for k in range(n_derange):
        perm = sample_derangement(n_items, rng)
        bm_d = compute_boundary_metrics(dC_true[perm], dC_pred)
        der_r2[k] = bm_d["r2_log10"]
        der_mre[k] = bm_d["median_rel_error"]

    p_der_r2 = float((1 + np.sum(der_r2 >= bnd_metrics["r2_log10"])) / (n_derange + 1))
    ablation_3 = {
        "n_derangements": n_derange,
        "null_r2_log10_mean": float(np.mean(der_r2)),
        "null_r2_log10_ci95": [float(np.percentile(der_r2, 2.5)), float(np.percentile(der_r2, 97.5))],
        "null_median_rel_error_mean": float(np.mean(der_mre)),
        "null_median_rel_error_ci95": [float(np.percentile(der_mre, 2.5)), float(np.percentile(der_mre, 97.5))],
        "p_value_r2_log10": p_der_r2,
        "passed": bool(p_der_r2 < 0.01 and float(np.mean(der_r2)) < 0.0),
    }

    # Honest empirical verdict
    all_ablations_passed = ablation_1["passed"] and ablation_2["passed"] and ablation_3["passed"]
    strong_cls = (
        cls_metrics["macro_f1"] >= 0.85
        and cls_metrics["balanced_accuracy"] >= 0.85
        and boot_cis["macro_f1_ci95"][0] >= 0.70
    )
    strong_bnd = bnd_metrics["median_rel_error"] <= 0.10 and bnd_metrics["r2_log10"] >= 0.95

    if leakage_audit["passed"] and all_ablations_passed and strong_cls and strong_bnd:
        verdict = "PASS"
    elif leakage_audit["passed"] and all_ablations_passed and cls_metrics["macro_f1"] >= 0.65:
        verdict = "REFINED"
    else:
        verdict = "REFUTED"

    runtime_s = time.perf_counter() - t0
    class_balance = {m: int(sum(1 for yt in y_true if yt == m)) for m in MECHANISMS}

    results: Dict[str, Any] = {
        "experiment_id": "exp35_chemistry_predictive_framework",
        "idea_id": "IDEA-038",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "dataset": {
            "path": str(dataset_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "count": n_items,
            "class_balance": class_balance,
        },
        "zero_leakage_audit": leakage_audit,
        "classification": cls_metrics,
        "boundary_metrics": bnd_metrics,
        "boundary_metrics_by_mechanism": bnd_by_mech,
        "bootstrap_ci95": {
            "n_bootstrap": n_boot,
            **boot_cis,
        },
        "ablations": {
            "ablation_1_label_permutation": ablation_1,
            "ablation_2_context_and_pc_ablation": ablation_2,
            "ablation_3_cross_pairing_derangements": ablation_3,
        },
        "predictions": predictions,
        "verdict": verdict,
        "runtime_s_observed": round(runtime_s, 4),
    }

    if fig_out is not None and not fast:
        generate_figure(results, fig_out)

    return results


def strip_volatile_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Remove wall-clock runtime before bit-for-bit determinism/parity comparisons."""
    cleaned = copy.deepcopy(payload)
    cleaned.pop("runtime_s_observed", None)
    return cleaned


def main() -> None:
    parser = argparse.ArgumentParser(
        description="EXP-35: Automated ECIT Predictive Framework over Curated Chemistry Queue."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3.0 s).")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--fig-out", type=Path, default=DEFAULT_FIG_OUT)
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Verify bit-for-bit parity (excluding runtime) against existing --json-out.",
    )
    args = parser.parse_args()

    results = run_experiment(
        dataset_path=args.dataset,
        seed=args.seed,
        fast=args.fast,
        fig_out=None if (args.fast or args.check_parity) else args.fig_out,
    )

    cls = results["classification"]
    bnd = results["boundary_metrics"]
    cis = results["bootstrap_ci95"]
    abl1 = results["ablations"]["ablation_1_label_permutation"]
    abl2 = results["ablations"]["ablation_2_context_and_pc_ablation"]
    abl3 = results["ablations"]["ablation_3_cross_pairing_derangements"]

    print("=" * 78)
    print(f"EXP-35 (IDEA-038) | mode={results['mode']} | N={results['dataset']['count']} | seed={args.seed}")
    print(f"Class balance        : {results['dataset']['class_balance']}")
    print(f"Zero-leakage audit   : passed={results['zero_leakage_audit']['passed']}")
    print(
        f"Mechanism Macro-F1   : {cls['macro_f1']:.4f} "
        f"(95% CI [{cis['macro_f1_ci95'][0]:.4f}, {cis['macro_f1_ci95'][1]:.4f}])"
    )
    print(
        f"Balanced Accuracy    : {cls['balanced_accuracy']:.4f} "
        f"(95% CI [{cis['balanced_accuracy_ci95'][0]:.4f}, {cis['balanced_accuracy_ci95'][1]:.4f}])"
    )
    print(
        f"Boundary dC MedRE    : {bnd['median_rel_error']*100:.4f}% "
        f"(MeanRE={bnd['mean_rel_error']*100:.4f}%, MaxRE={bnd['max_rel_error']*100:.4f}%)"
    )
    print(
        f"Boundary dC R^2_log10: {bnd['r2_log10']:.6f} "
        f"(95% CI [{cis['r2_log10_ci95'][0]:.6f}, {cis['r2_log10_ci95'][1]:.6f}], "
        f"ECIT S_log10={bnd['ecit_S_log10']:.6f})"
    )
    print(
        f"Ablation 1 (Perm {abl1['n_permutations']}x): "
        f"null Macro-F1={abl1['null_macro_f1_mean']:.4f}, "
        f"null BalAcc={abl1['null_balanced_acc_mean']:.4f}, "
        f"p={abl1['p_value_macro_f1']:.4f}, passed={abl1['passed']}"
    )
    print(
        f"Ablation 2 (Ctx+PC=0): "
        f"Macro-F1={abl2['macro_f1']:.4f} (ctx0-only={abl2['context_only_zero_macro_f1']:.4f}), "
        f"MedRE={abl2['median_rel_error']*100:.2f}%, R^2_log10={abl2['r2_log10']:.4f}, "
        f"PCP_FP@dmu=0={abl2['zero_driving_pcp_false_positives']}, passed={abl2['passed']}"
    )
    print(
        f"Ablation 3 (Der {abl3['n_derangements']}x): "
        f"null R^2_log10={abl3['null_r2_log10_mean']:.4f}, "
        f"null MedRE={abl3['null_median_rel_error_mean']*100:.1f}%, "
        f"p={abl3['p_value_r2_log10']:.4f}, passed={abl3['passed']}"
    )
    print(f"Runtime              : {results['runtime_s_observed']:.3f} s")
    print(f"VERDICT              : {results['verdict']}")
    print("=" * 78)

    if args.check_parity:
        if not args.json_out.exists():
            raise FileNotFoundError(f"Parity reference not found: {args.json_out}")
        ref = json.loads(args.json_out.read_text(encoding="utf-8"))
        ref_s = json.dumps(strip_volatile_fields(ref), sort_keys=True, indent=2)
        cur_s = json.dumps(strip_volatile_fields(results), sort_keys=True, indent=2)
        if ref_s != cur_s:
            raise AssertionError("Bit-for-bit parity check FAILED against outlet JSON!")
        print("[PARITY] Bit-for-bit parity against outlet JSON: PASS (0 diffs)")
        return

    if not args.fast:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        # Write deterministic canonical JSON (without volatile runtime_s_observed in canonical block,
        # or keep runtime_s_observed and strip only on parity check — here we store exact deterministic payload)
        canonical = strip_volatile_fields(results)
        args.json_out.write_text(json.dumps(canonical, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"[OUT] Wrote {args.json_out} and {args.fig_out}")


if __name__ == "__main__":
    main()
