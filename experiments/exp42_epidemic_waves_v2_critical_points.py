#!/usr/bin/env python3
"""
ECIT Track M — exp42 (IDEA-045): Historical Critical-Point Benchmark in Real Epidemics v2
(OWID Leading/Contemporaneous Observables + log1p_signed + FSW Rolling Band).

Multi-country walk-forward causal benchmark on real daily COVID-19 time series
from Our World in Data (OWID: USA, FRA, ITA, ISR; 2020-2022) using the FROZEN
`experiments/ecit_critical_detector.py` (v2) module with zero domain-specific tuning.

Epidemiological leading/contemporaneous causal triad (I_t, C_t, E_t) — ZERO
lagging hospitalizations and ZERO reactive OxCGRT stringency_index:
  - I_t : positive_rate (leading test-positivity signal)
  - C_t : new_tests_smoothed_per_thousand (testing effort context)
  - E_t : new_cases_smoothed_per_million (causally 7-day trailing smoothed incidence)

Detectors compared (strictly causal):
  - ECIT_TAU        : AX:MCG under adaptive relational clock AX:TAU (log1p_signed + rolling FSW)
  - ECIT_CAL        : AX:MCG under fixed calendar window W (log1p_signed + rolling FSW)
  - ECIT_OR         : Additive OR gate ablation on ECIT signals (log1p_signed + rolling FSW)
  - ECIT_CAL_linear : Direct v1 control — AX:MCG calendar under linear + expanding FSW
  - CSD_AR1         : Rolling lag-1 autocorrelation on E_t (log1p_signed)
  - CSD_VAR         : Rolling variance on causally standardized E_tilde (log1p_signed)
  - CSD_COMBO       : Causal rank-combination of CSD_AR1 + CSD_VAR (log1p_signed)
  - R_t             : Strictly causal effective reproduction number (Cori-style 5-day serial ratio)

Usage:
  python experiments/exp42_epidemic_waves_v2_critical_points.py --fast
  python experiments/exp42_epidemic_waves_v2_critical_points.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

# Ensure sibling import of frozen experiments/ecit_critical_detector.py (v2)
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from ecit_critical_detector import (  # noqa: E402
    FROZEN_SEED,
    ablation_and_to_or,
    ablation_circular_shift_E,
    ablation_surrogates,
    compare_detectors,
    evaluate_critical_events,
    run_ecit_detector,
    verify_scale_invariance,
    verify_strict_causality,
)

# ---------------------------------------------------------------------------
# Pre-registered, country-uniform constants (zero per-country tuning)
# ---------------------------------------------------------------------------
DATA_PATH = _THIS_DIR / "data" / "exp42_epidemic_waves_v2_real.json"
OUTLET_DIR = _REPO_ROOT / "outlet"
OUT_JSON = OUTLET_DIR / "exp42_epidemic_waves_v2_critical_points.json"
OUT_PNG = OUTLET_DIR / "exp42_epidemic_waves_v2_critical_points.png"

BASE_WINDOW = 28          # 4 weeks base causal window
PRE_WINDOW = 21           # 3 weeks pre-wave positive horizon
POST_EXCLUSION = 21       # 3 weeks post-onset active-wave exclusion
SERIAL_INTERVAL = 5       # Classical COVID-19 serial interval (days) for causal R_t
RT_AVG_WINDOW = 7         # Trailing 7-day numerator/denominator smoothing for causal R_t

# v2 detector modes (from IDEA-045)
V2_SCALE_MODE = "log1p_signed"
V2_FSW_BAND_MODE = "rolling"

# Pre-registered mechanical wave-onset criteria (identical to exp41, uniform across countries)
ONSET_MIN_IDX = 60
ONSET_MIN_SEP = 60
ONSET_GROWTH_THRESH = math.log(1.25)  # +25% weekly growth
ONSET_SUSTAIN_DAYS = 7
ONSET_MIN_PEAK_RATIO = 1.5
ONSET_MIN_PEAK_ABS = 25.0
ONSET_PEAK_HORIZON = 45

DETECTOR_ORDER = (
    "ECIT_TAU",
    "ECIT_CAL",
    "ECIT_OR",
    "ECIT_CAL_linear",
    "CSD_AR1",
    "CSD_VAR",
    "CSD_COMBO",
    "R_t",
)


# ---------------------------------------------------------------------------
# Data Loading & Integrity Verification
# ---------------------------------------------------------------------------
def load_frozen_dataset(path: Path = DATA_PATH) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Frozen OWID v2 dataset not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    canonical = json.dumps(payload["series"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    actual_sha = hashlib.sha256(canonical).hexdigest()
    expected_sha = payload["series_sha256"]
    if actual_sha != expected_sha:
        raise RuntimeError(
            f"Dataset SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
        )
    return payload


def build_country_triad(country_rec: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Construct strictly leading/contemporaneous causal triad (I_t, C_t, E_t) from
    frozen OWID daily series (zero lagging hospitalizations, zero reactive stringency):
      - I_t : positive_rate
      - C_t : new_tests_smoothed_per_thousand
      - E_t : new_cases_smoothed_per_million
    """
    I_t = np.asarray(country_rec["positive_rate"], dtype=float)
    C_t = np.asarray(country_rec["new_tests_smoothed_per_thousand"], dtype=float)
    E_t = np.asarray(country_rec["new_cases_smoothed_per_million"], dtype=float)
    return I_t, C_t, E_t


# ---------------------------------------------------------------------------
# Pre-registered Mechanical Wave Onset & Inter-Wave Valley Labeling
# ---------------------------------------------------------------------------
def detect_wave_onsets(cases: np.ndarray) -> List[int]:
    """
    Pre-registered, country-uniform mechanical wave onset criterion on E_t:
      - Weekly log-growth g_t = ln((E_t + 1) / (E_{t-7} + 1))
      - Sustained g_t >= ln(1.25) for 7 consecutive days
      - Wave reaches peak >= max(25.0, 1.5 * E_{t*}) within 45 days
      - Minimum inter-onset separation of 60 days; t* >= 60.
    """
    n = cases.shape[0]
    g = np.zeros(n, dtype=float)
    for t in range(7, n):
        g[t] = math.log((float(cases[t]) + 1.0) / (float(cases[t - 7]) + 1.0))

    onsets: List[int] = []
    t = max(ONSET_MIN_IDX, 7)
    while t <= n - ONSET_SUSTAIN_DAYS:
        if bool(np.all(g[t : t + ONSET_SUSTAIN_DAYS] >= ONSET_GROWTH_THRESH)):
            peak = float(np.max(cases[t : min(n, t + ONSET_PEAK_HORIZON)]))
            base = float(cases[t])
            if peak >= ONSET_MIN_PEAK_ABS and peak >= ONSET_MIN_PEAK_RATIO * max(base, 1.0):
                if not onsets or (t - onsets[-1]) >= ONSET_MIN_SEP:
                    onsets.append(int(t))
                    t += ONSET_MIN_SEP
                    continue
        t += 1
    return onsets


def identify_interwave_valleys(
    cases: np.ndarray,
    event_indices: Sequence[int],
    warmup_index: int,
    pre_window: int = PRE_WINDOW,
    post_exclusion: int = POST_EXCLUSION,
) -> np.ndarray:
    """
    Boolean mask of negative-control inter-wave valley days:
    days >= warmup_index outside all [t* - pre_window, t* + post_exclusion) windows
    where weekly incidence is non-accelerating (g_t <= 0.05).
    """
    n = cases.shape[0]
    mask = np.ones(n, dtype=bool)
    mask[: max(7, int(warmup_index))] = False
    for ev in event_indices:
        lo = max(0, int(ev) - int(pre_window))
        hi = min(n, int(ev) + int(post_exclusion))
        mask[lo:hi] = False
    for t in range(7, n):
        if mask[t]:
            g_t = math.log((float(cases[t]) + 1.0) / (float(cases[t - 7]) + 1.0))
            if g_t > 0.05:
                mask[t] = False
    return mask


# ---------------------------------------------------------------------------
# Strictly Causal Classical Effective Reproduction Number R_t
# ---------------------------------------------------------------------------
def compute_causal_rt(
    cases: np.ndarray,
    serial_interval: int = SERIAL_INTERVAL,
    avg_window: int = RT_AVG_WINDOW,
    eps: float = 1e-3,
) -> np.ndarray:
    """
    Strictly causal Cori-style effective reproduction number R_t:
      R_t = sum_{k=0..avg_window-1} E_{t-k} / (sum_{k=0..avg_window-1} E_{t-k-Tg} + eps)
    Uses ONLY observations at indices <= t.
    """
    e = np.maximum(0.0, np.asarray(cases, dtype=float).ravel())
    n = e.shape[0]
    rt = np.ones(n, dtype=float)
    min_t = serial_interval + avg_window - 1
    for t in range(min_t, n):
        num = float(np.sum(e[t - avg_window + 1 : t + 1]))
        den = float(np.sum(e[t - serial_interval - avg_window + 1 : t - serial_interval + 1]))
        rt[t] = num / (den + eps)
    return rt


def verify_rt_strict_causality(cases: np.ndarray, t0: int, seed: int = FROZEN_SEED) -> float:
    base = compute_causal_rt(cases)
    corr = cases.copy()
    rng = np.random.default_rng(seed + 777)
    corr[t0 + 1 :] = rng.uniform(1e4, 1e5, size=cases.shape[0] - (t0 + 1))
    rt_corr = compute_causal_rt(corr)
    return float(np.max(np.abs(base[: t0 + 1] - rt_corr[: t0 + 1])))


# ---------------------------------------------------------------------------
# Relational Velocity v_rel(t) Diagnostics at Wave Onsets vs Inter-Wave Valleys
# ---------------------------------------------------------------------------
def compute_vrel_diagnostics(
    v_rel: np.ndarray,
    event_indices: Sequence[int],
    valley_mask: np.ndarray,
    warmup_index: int,
    pre_window: int = PRE_WINDOW,
) -> Dict[str, Any]:
    valid_v = v_rel[warmup_index:]
    pre_vals: List[float] = []
    onset_vals: List[float] = []
    for ev in event_indices:
        lo = max(warmup_index, int(ev) - pre_window)
        if lo < ev:
            pre_vals.extend(v_rel[lo:ev].tolist())
        on_lo = max(warmup_index, int(ev) - 3)
        onset_vals.append(float(np.mean(v_rel[on_lo : ev + 1])))

    valley_vals = v_rel[valley_mask]
    med_all = float(np.median(valid_v)) if valid_v.size else 1.0
    p05 = float(np.percentile(valid_v, 5)) if valid_v.size else 1.0
    p95 = float(np.percentile(valid_v, 95)) if valid_v.size else 1.0
    max_v = float(np.max(valid_v)) if valid_v.size else 1.0
    stiffness_ratio = max_v / max(p05, 1e-6)

    return {
        "v_rel_pre_wave_median": float(np.median(pre_vals)) if pre_vals else float("nan"),
        "v_rel_pre_wave_mean": float(np.mean(pre_vals)) if pre_vals else float("nan"),
        "v_rel_onset_mean": float(np.mean(onset_vals)) if onset_vals else float("nan"),
        "v_rel_valley_median": float(np.median(valley_vals)) if valley_vals.size else float("nan"),
        "v_rel_valley_mean": float(np.mean(valley_vals)) if valley_vals.size else float("nan"),
        "v_rel_p05": p05,
        "v_rel_p50": med_all,
        "v_rel_p95": p95,
        "v_rel_max": max_v,
        "stiffness_ratio_max_over_p05": float(stiffness_ratio),
        "per_wave_onset_v_rel": [round(x, 4) for x in onset_vals],
    }


# ---------------------------------------------------------------------------
# Country-Level & Aggregate Evaluation
# ---------------------------------------------------------------------------
def evaluate_country(
    iso: str,
    rec: Dict[str, Any],
    window: int,
    n_surrogates: int,
    n_bootstrap: int,
    run_ablations: bool = True,
    seed: int = FROZEN_SEED,
) -> Dict[str, Any]:
    I_t, C_t, E_t = build_country_triad(rec)
    dates = rec["dates"]
    n = E_t.shape[0]
    onsets = detect_wave_onsets(E_t)
    train_end = n // 2

    # Primary v2 run: scale_mode="log1p_signed", fsw_band_mode="rolling"
    comp = compare_detectors(
        I_t, C_t, E_t,
        event_indices=onsets,
        pre_window=PRE_WINDOW,
        window=window,
        post_exclusion=POST_EXCLUSION,
        train_end=train_end,
        n_surrogates=n_surrogates,
        n_bootstrap=n_bootstrap,
        block_size=10,
        seed=seed,
        scale_mode=V2_SCALE_MODE,
        fsw_band_mode=V2_FSW_BAND_MODE,
    )
    bundle = comp["bundle"]
    warmup = int(bundle["warmup_index"])
    valley_mask = identify_interwave_valleys(E_t, onsets, warmup_index=warmup)

    # Direct v1 control: ECIT_CAL under linear + expanding FSW on the exact same leading triad
    cal_lin = run_ecit_detector(
        I_t, C_t, E_t,
        window=window,
        clock="calendar",
        n_surrogates=n_surrogates,
        seed=seed,
        scale_mode="linear",
        fsw_band_mode="expanding",
    )
    cal_lin_metrics = evaluate_critical_events(
        cal_lin["ax_mcg"],
        event_indices=onsets,
        pre_window=PRE_WINDOW,
        warmup_index=warmup,
        post_exclusion=POST_EXCLUSION,
        train_end=train_end,
        n_bootstrap=n_bootstrap,
        block_size=10,
        seed=seed,
    )

    # Strictly causal R_t baseline
    rt_scores = compute_causal_rt(E_t)
    rt_metrics = evaluate_critical_events(
        rt_scores,
        event_indices=onsets,
        pre_window=PRE_WINDOW,
        warmup_index=warmup,
        post_exclusion=POST_EXCLUSION,
        train_end=train_end,
        n_bootstrap=n_bootstrap,
        block_size=10,
        seed=seed,
    )

    all_scores: Dict[str, np.ndarray] = dict(bundle["scores"])
    all_scores["ECIT_CAL_linear"] = cal_lin["ax_mcg"]
    all_scores["R_t"] = rt_scores

    all_metrics: Dict[str, Dict[str, Any]] = dict(comp["metrics"])
    all_metrics["ECIT_CAL_linear"] = cal_lin_metrics
    all_metrics["R_t"] = rt_metrics

    # Inter-wave valley negative-control FPR under train-calibrated threshold
    for det_name, sc in all_scores.items():
        cal_thr = float(all_metrics[det_name]["calibrated_threshold"])
        if int(np.sum(valley_mask)) > 0:
            valley_fpr = float(np.mean(sc[valley_mask] >= cal_thr))
        else:
            valley_fpr = float("nan")
        all_metrics[det_name]["valley_fpr_calibrated"] = valley_fpr

    vrel_diag = compute_vrel_diagnostics(
        bundle["ecit_tau"]["v_rel"], onsets, valley_mask, warmup_index=warmup
    )

    ablations: Dict[str, Any] = {}
    if run_ablations:
        # Ablation 1: AND -> OR (v2 mode)
        abl_or = ablation_and_to_or(comp)

        # Ablation 2: Circular shift of E_t preserving marginal AR(1) (v2 mode)
        sh = ablation_circular_shift_E(I_t, C_t, E_t, seed=seed)
        comp_sh = compare_detectors(
            sh["I"], sh["C"], sh["E"],
            event_indices=onsets,
            pre_window=PRE_WINDOW,
            window=window,
            post_exclusion=POST_EXCLUSION,
            train_end=train_end,
            n_surrogates=n_surrogates,
            n_bootstrap=max(50, n_bootstrap // 2),
            block_size=10,
            seed=seed,
            scale_mode=V2_SCALE_MODE,
            fsw_band_mode=V2_FSW_BAND_MODE,
        )
        abl_shift = {
            "shift": int(sh["shift"]),
            "ar1_original": float(sh["ar1_original"]),
            "ar1_shifted": float(sh["ar1_shifted"]),
            "ar1_abs_diff": float(sh["ar1_abs_diff"]),
            "ecit_tau_auroc_orig": float(all_metrics["ECIT_TAU"]["auroc"]),
            "ecit_tau_auroc_shifted": float(comp_sh["metrics"]["ECIT_TAU"]["auroc"]),
            "ecit_tau_delta_auroc": float(
                comp_sh["metrics"]["ECIT_TAU"]["auroc"] - all_metrics["ECIT_TAU"]["auroc"]
            ),
            "ecit_cal_auroc_orig": float(all_metrics["ECIT_CAL"]["auroc"]),
            "ecit_cal_auroc_shifted": float(comp_sh["metrics"]["ECIT_CAL"]["auroc"]),
            "ecit_cal_delta_auroc": float(
                comp_sh["metrics"]["ECIT_CAL"]["auroc"] - all_metrics["ECIT_CAL"]["auroc"]
            ),
            "ecit_cal_fpr80_shifted": float(comp_sh["metrics"]["ECIT_CAL"]["fpr_at_80_tpr"]),
        }

        # Ablation 3: Permuted and time-reversed surrogates (v2 mode)
        surr_out: Dict[str, Any] = {}
        for mode in ("permuted", "reversed"):
            sg = ablation_surrogates(I_t, C_t, E_t, mode=mode, seed=seed)
            comp_sg = compare_detectors(
                sg["I"], sg["C"], sg["E"],
                event_indices=onsets,
                pre_window=PRE_WINDOW,
                window=window,
                post_exclusion=POST_EXCLUSION,
                train_end=train_end,
                n_surrogates=n_surrogates,
                n_bootstrap=max(50, n_bootstrap // 2),
                block_size=10,
                seed=seed,
                scale_mode=V2_SCALE_MODE,
                fsw_band_mode=V2_FSW_BAND_MODE,
            )
            surr_out[mode] = {
                "ecit_tau_auroc": float(comp_sg["metrics"]["ECIT_TAU"]["auroc"]),
                "ecit_cal_auroc": float(comp_sg["metrics"]["ECIT_CAL"]["auroc"]),
                "ecit_tau_fpr80": float(comp_sg["metrics"]["ECIT_TAU"]["fpr_at_80_tpr"]),
                "ecit_cal_fpr80": float(comp_sg["metrics"]["ECIT_CAL"]["fpr_at_80_tpr"]),
            }

        # Critical temporal-asymmetry diagnostic (real - reversed > 0 confirms pre-onset asymmetry)
        surr_out["temporal_asymmetry_check"] = {
            "tau_real_minus_reversed": float(
                all_metrics["ECIT_TAU"]["auroc"] - surr_out["reversed"]["ecit_tau_auroc"]
            ),
            "cal_real_minus_reversed": float(
                all_metrics["ECIT_CAL"]["auroc"] - surr_out["reversed"]["ecit_cal_auroc"]
            ),
            "tau_real_exceeds_reversed": bool(
                all_metrics["ECIT_TAU"]["auroc"] > surr_out["reversed"]["ecit_tau_auroc"]
            ),
            "cal_real_exceeds_reversed": bool(
                all_metrics["ECIT_CAL"]["auroc"] > surr_out["reversed"]["ecit_cal_auroc"]
            ),
        }

        ablations = {
            "ablation_and_to_or": abl_or,
            "ablation_circular_shift_E": abl_shift,
            "ablation_surrogates": surr_out,
        }

    return {
        "iso_code": iso,
        "location": rec["location"],
        "start_date": dates[0],
        "end_date": dates[-1],
        "n_days": int(n),
        "train_end_index": int(train_end),
        "train_end_date": dates[train_end],
        "wave_onsets": [
            {
                "index": int(idx),
                "date": dates[idx],
                "cases_per_million": round(float(E_t[idx]), 3),
                "positive_rate": round(float(I_t[idx]), 5),
                "peak_45d_cases_per_million": round(
                    float(np.max(E_t[idx : min(n, idx + ONSET_PEAK_HORIZON)])), 3
                ),
            }
            for idx in onsets
        ],
        "n_waves": len(onsets),
        "n_valley_days": int(np.sum(valley_mask)),
        "metrics": all_metrics,
        "v_rel_diagnostics": vrel_diag,
        "ablations": ablations,
        "_plot_cache": {
            "dates": dates,
            "I": I_t,
            "C": C_t,
            "E": E_t,
            "onsets": onsets,
            "valley_mask": valley_mask,
            "scores": all_scores,
            "v_rel": bundle["ecit_tau"]["v_rel"],
            "w_tau": bundle["ecit_tau"]["w_used"],
            "warmup": warmup,
        },
    }


def aggregate_metrics(country_results: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    agg: Dict[str, Dict[str, float]] = {}
    isos = list(country_results.keys())
    for det in DETECTOR_ORDER:
        aurocs = [country_results[c]["metrics"][det]["auroc"] for c in isos]
        ci_los = [country_results[c]["metrics"][det]["auroc_ci95"][0] for c in isos]
        ci_his = [country_results[c]["metrics"][det]["auroc_ci95"][1] for c in isos]
        fpr80s = [country_results[c]["metrics"][det]["fpr_at_80_tpr"] for c in isos]
        tfprs = [country_results[c]["metrics"][det]["test_fpr_calibrated"] for c in isos]
        ttprs = [country_results[c]["metrics"][det]["test_tpr_calibrated"] for c in isos]
        vfprs = [country_results[c]["metrics"][det]["valley_fpr_calibrated"] for c in isos]
        leads = [country_results[c]["metrics"][det]["median_lead_time"] for c in isos]
        all_leads = [
            lt
            for c in isos
            for lt in country_results[c]["metrics"][det]["lead_times"]
        ]
        ev_det = sum(country_results[c]["metrics"][det]["events_detected"] for c in isos)
        ev_tot = sum(country_results[c]["metrics"][det]["events_total"] for c in isos)
        agg[det] = {
            "mean_auroc": float(np.nanmean(aurocs)),
            "mean_auroc_ci95_lo": float(np.nanmean(ci_los)),
            "mean_auroc_ci95_hi": float(np.nanmean(ci_his)),
            "mean_fpr_at_80_tpr": float(np.nanmean(fpr80s)),
            "mean_test_fpr_calibrated": float(np.nanmean(tfprs)),
            "mean_test_tpr_calibrated": float(np.nanmean(ttprs)),
            "mean_valley_fpr_calibrated": float(np.nanmean(vfprs)),
            "mean_country_median_lead_time": float(np.nanmean(leads)),
            "pooled_median_lead_time": float(np.median(all_leads)) if all_leads else 0.0,
            "events_detected_total": int(ev_det),
            "events_total": int(ev_tot),
        }
    return agg


def aggregate_ablations(
    country_results: Dict[str, Dict[str, Any]],
    agg_metrics: Dict[str, Dict[str, float]],
) -> Dict[str, Any]:
    isos = list(country_results.keys())
    or_list = [country_results[c]["ablations"]["ablation_and_to_or"] for c in isos]
    sh_list = [country_results[c]["ablations"]["ablation_circular_shift_E"] for c in isos]
    sg_list = [country_results[c]["ablations"]["ablation_surrogates"] for c in isos]

    rev_tau = float(np.mean([x["reversed"]["ecit_tau_auroc"] for x in sg_list]))
    rev_cal = float(np.mean([x["reversed"]["ecit_cal_auroc"] for x in sg_list]))
    real_tau = float(agg_metrics["ECIT_TAU"]["mean_auroc"])
    real_cal = float(agg_metrics["ECIT_CAL"]["mean_auroc"])

    return {
        "ablation_and_to_or": {
            "mean_and_auroc": float(np.mean([x["and_auroc"] for x in or_list])),
            "mean_or_auroc": float(np.mean([x["or_auroc"] for x in or_list])),
            "mean_delta_auroc_and_minus_or": float(
                np.mean([x["delta_auroc_and_minus_or"] for x in or_list])
            ),
            "mean_and_fpr_at_80_tpr": float(np.mean([x["and_fpr_at_80_tpr"] for x in or_list])),
            "mean_or_fpr_at_80_tpr": float(np.mean([x["or_fpr_at_80_tpr"] for x in or_list])),
            "mean_delta_fpr_or_minus_and": float(
                np.mean([x["delta_fpr_or_minus_and"] for x in or_list])
            ),
            "mean_and_test_fpr_calibrated": float(
                np.nanmean([x["and_test_fpr_calibrated"] for x in or_list])
            ),
            "mean_or_test_fpr_calibrated": float(
                np.nanmean([x["or_test_fpr_calibrated"] for x in or_list])
            ),
        },
        "ablation_circular_shift_E": {
            "max_ar1_abs_diff": float(np.max([x["ar1_abs_diff"] for x in sh_list])),
            "mean_ecit_tau_auroc_orig": float(np.mean([x["ecit_tau_auroc_orig"] for x in sh_list])),
            "mean_ecit_tau_auroc_shifted": float(
                np.mean([x["ecit_tau_auroc_shifted"] for x in sh_list])
            ),
            "mean_ecit_tau_delta_auroc": float(
                np.mean([x["ecit_tau_delta_auroc"] for x in sh_list])
            ),
            "mean_ecit_cal_auroc_orig": float(np.mean([x["ecit_cal_auroc_orig"] for x in sh_list])),
            "mean_ecit_cal_auroc_shifted": float(
                np.mean([x["ecit_cal_auroc_shifted"] for x in sh_list])
            ),
            "mean_ecit_cal_delta_auroc": float(
                np.mean([x["ecit_cal_delta_auroc"] for x in sh_list])
            ),
        },
        "ablation_surrogates": {
            "permuted_mean_ecit_tau_auroc": float(
                np.mean([x["permuted"]["ecit_tau_auroc"] for x in sg_list])
            ),
            "permuted_mean_ecit_cal_auroc": float(
                np.mean([x["permuted"]["ecit_cal_auroc"] for x in sg_list])
            ),
            "reversed_mean_ecit_tau_auroc": rev_tau,
            "reversed_mean_ecit_cal_auroc": rev_cal,
            "temporal_asymmetry_tau_real_minus_reversed": float(real_tau - rev_tau),
            "temporal_asymmetry_cal_real_minus_reversed": float(real_cal - rev_cal),
            "temporal_asymmetry_tau_real_gt_reversed": bool(real_tau > rev_tau),
            "temporal_asymmetry_cal_real_gt_reversed": bool(real_cal > rev_cal),
            "countries_tau_real_gt_reversed": int(
                sum(1 for x in sg_list if x["temporal_asymmetry_check"]["tau_real_exceeds_reversed"])
            ),
            "countries_cal_real_gt_reversed": int(
                sum(1 for x in sg_list if x["temporal_asymmetry_check"]["cal_real_exceeds_reversed"])
            ),
            "exp41_reference_tau_real_minus_reversed": -0.094607,
            "exp41_reference_cal_real_minus_reversed": -0.072748,
        },
        "v2_vs_v1_control": {
            "ecit_cal_v2_log1p_rolling_auroc": float(agg_metrics["ECIT_CAL"]["mean_auroc"]),
            "ecit_cal_v1_linear_expanding_auroc": float(agg_metrics["ECIT_CAL_linear"]["mean_auroc"]),
            "delta_auroc_v2_minus_v1": float(
                agg_metrics["ECIT_CAL"]["mean_auroc"] - agg_metrics["ECIT_CAL_linear"]["mean_auroc"]
            ),
            "ecit_cal_v2_fpr_at_80_tpr": float(agg_metrics["ECIT_CAL"]["mean_fpr_at_80_tpr"]),
            "ecit_cal_v1_fpr_at_80_tpr": float(agg_metrics["ECIT_CAL_linear"]["mean_fpr_at_80_tpr"]),
            "delta_fpr80_v2_minus_v1": float(
                agg_metrics["ECIT_CAL"]["mean_fpr_at_80_tpr"]
                - agg_metrics["ECIT_CAL_linear"]["mean_fpr_at_80_tpr"]
            ),
        },
    }


def determine_honest_verdict(
    agg: Dict[str, Dict[str, float]],
    agg_abl: Dict[str, Any],
) -> Tuple[str, str]:
    """
    Objective, pre-registered honest verdict rule (identical rigor to exp41, no inflation):
      - PASS    : Best ECIT v2 (TAU or CAL) beats CSD_COMBO/CSD_AR1 AND R_t on mean_auroc,
                  beats best CSD on FPR@80%TPR, beats or matches ECIT_OR, degrades under
                  circular shift, AND restores forward temporal asymmetry (real > reversed).
      - REFINED : ECIT v2 shows genuine above-chance signal (AUROC > 0.55) AND improves
                  materially on at least one major axis (beating CSD on AUROC or FPR@80%TPR,
                  or overturning exp41's linear saturation / temporal-asymmetry inversion)
                  while still losing to R_t or failing some ablation axis.
      - REFUTED : ECIT_TAU and ECIT_CAL fail to beat chance (<= 0.55) or underperform both
                  CSD and R_t on AUROC and FPR@80%TPR without restoring pre-onset signal.
    """
    ecit_best_auc = max(agg["ECIT_TAU"]["mean_auroc"], agg["ECIT_CAL"]["mean_auroc"])
    ecit_best_fpr = min(
        agg["ECIT_TAU"]["mean_fpr_at_80_tpr"], agg["ECIT_CAL"]["mean_fpr_at_80_tpr"]
    )
    csd_best_auc = max(
        agg["CSD_AR1"]["mean_auroc"],
        agg["CSD_VAR"]["mean_auroc"],
        agg["CSD_COMBO"]["mean_auroc"],
    )
    csd_best_fpr = min(
        agg["CSD_AR1"]["mean_fpr_at_80_tpr"],
        agg["CSD_VAR"]["mean_fpr_at_80_tpr"],
        agg["CSD_COMBO"]["mean_fpr_at_80_tpr"],
    )
    rt_auc = agg["R_t"]["mean_auroc"]
    or_auc = agg["ECIT_OR"]["mean_auroc"]
    or_fpr = agg["ECIT_OR"]["mean_fpr_at_80_tpr"]
    v1_auc = agg["ECIT_CAL_linear"]["mean_auroc"]

    surr = agg_abl["ablation_surrogates"]
    asym_ok = bool(
        surr["temporal_asymmetry_tau_real_gt_reversed"]
        or surr["temporal_asymmetry_cal_real_gt_reversed"]
    )
    shift_drop = (
        agg_abl["ablation_circular_shift_E"]["mean_ecit_cal_delta_auroc"] < -0.02
        or agg_abl["ablation_circular_shift_E"]["mean_ecit_tau_delta_auroc"] < -0.02
    )

    if (
        ecit_best_auc > csd_best_auc
        and ecit_best_auc > rt_auc
        and ecit_best_fpr < csd_best_fpr
        and (ecit_best_auc >= or_auc or ecit_best_fpr <= or_fpr)
        and shift_drop
        and asym_ok
    ):
        return (
            "PASS",
            f"ECIT v2 (log1p_signed + rolling FSW on leading OWID observables) outperformed all CSD "
            f"baselines and causal R_t on aggregate pre-wave AUROC ({ecit_best_auc:.3f} vs CSD={csd_best_auc:.3f}, "
            f"R_t={rt_auc:.3f}) and FPR@80%TPR ({ecit_best_fpr:.3f} vs CSD={csd_best_fpr:.3f}), "
            f"restored forward temporal asymmetry (real > reversed), and collapsed under circular shift.",
        )

    if ecit_best_auc > 0.55 and (
        ecit_best_auc > csd_best_auc
        or ecit_best_fpr < csd_best_fpr
        or (asym_ok and ecit_best_auc > v1_auc + 0.02)
    ):
        return (
            "REFINED",
            f"Mixed empirical result on leading OWID observables (log1p_signed + rolling FSW): "
            f"best ECIT v2 AUROC={ecit_best_auc:.3f} (TAU={agg['ECIT_TAU']['mean_auroc']:.3f}, "
            f"CAL={agg['ECIT_CAL']['mean_auroc']:.3f}) vs ECIT_CAL_linear={v1_auc:.3f}, "
            f"best CSD={csd_best_auc:.3f}, R_t={rt_auc:.3f}; best ECIT FPR@80%TPR={ecit_best_fpr:.3f} "
            f"vs CSD={csd_best_fpr:.3f}; temporal asymmetry (real - reversed): "
            f"TAU={surr['temporal_asymmetry_tau_real_minus_reversed']:+.3f}, "
            f"CAL={surr['temporal_asymmetry_cal_real_minus_reversed']:+.3f}. "
            f"Leading observables and/or log1p+rolling partially improve over exp41, but domain-specific "
            f"epidemic growth (R_t) and/or ablation axes still expose structural boundaries.",
        )

    return (
        "REFUTED",
        f"Frozen ECIT v2 (log1p_signed + rolling FSW) on leading OWID observables failed to achieve "
        f"robust pre-wave early warning (ECIT_TAU AUROC={agg['ECIT_TAU']['mean_auroc']:.3f}, "
        f"ECIT_CAL AUROC={agg['ECIT_CAL']['mean_auroc']:.3f}, ECIT_CAL_linear={v1_auc:.3f}, "
        f"vs best CSD={csd_best_auc:.3f}, R_t={rt_auc:.3f}; best ECIT FPR@80%TPR={ecit_best_fpr:.3f} "
        f"vs best CSD={csd_best_fpr:.3f}, R_t={agg['R_t']['mean_fpr_at_80_tpr']:.3f}). "
        f"Temporal asymmetry (real - reversed): TAU={surr['temporal_asymmetry_tau_real_minus_reversed']:+.3f}, "
        f"CAL={surr['temporal_asymmetry_cal_real_minus_reversed']:+.3f} "
        f"(vs exp41 TAU=-0.095, CAL=-0.073).",
    )


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure
# ---------------------------------------------------------------------------
def generate_figure(
    country_results: Dict[str, Dict[str, Any]],
    agg: Dict[str, Dict[str, float]],
    agg_abl: Dict[str, Any],
    verdict: str,
    out_path: Path = OUT_PNG,
) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.labelsize": 9.2,
        "xtick.labelsize": 8.2,
        "ytick.labelsize": 8.2,
        "legend.fontsize": 7.6,
    })

    fig, axes = plt.subplots(2, 2, figsize=(15.4, 10.0), dpi=150)
    fig.subplots_adjust(left=0.06, right=0.965, top=0.90, bottom=0.09, wspace=0.26, hspace=0.36)

    # Panel A: Representative country timeline (highest ECIT_CAL AUROC country)
    ax_a = axes[0, 0]
    rep_iso = max(
        country_results.keys(),
        key=lambda c: country_results[c]["metrics"]["ECIT_CAL"]["auroc"],
    )
    pc = country_results[rep_iso]["_plot_cache"]
    n_days = len(pc["E"])
    x_days = np.arange(n_days)

    ax_a.plot(
        x_days, np.log1p(pc["E"]), color="#1f77b4", lw=1.35, label="log1p(Incidence E_t)"
    )
    ax_a.set_ylabel("log1p(New cases / M)", color="#1f77b4")
    ax_a.tick_params(axis="y", labelcolor="#1f77b4")

    for idx_i, ev in enumerate(pc["onsets"]):
        ax_a.axvspan(
            max(0, ev - PRE_WINDOW), ev, color="#ff7f0e", alpha=0.18,
            label="Pre-wave (21d)" if idx_i == 0 else None,
        )
        ax_a.axvline(
            ev, color="#d62728", ls="--", lw=0.85, alpha=0.75,
            label="Wave onset t*" if idx_i == 0 else None,
        )

    ax_a2 = ax_a.twinx()
    ax_a2.plot(x_days, pc["scores"]["ECIT_TAU"], color="#2ca02c", lw=1.15, alpha=0.9, label="ECIT_TAU (v2)")
    ax_a2.plot(x_days, pc["scores"]["ECIT_CAL"], color="#9467bd", lw=1.0, ls=":", alpha=0.9, label="ECIT_CAL (v2)")
    ax_a2.set_ylabel("ECIT v2 score [0, 1]", color="#2ca02c")
    ax_a2.set_ylim(-0.02, 1.08)
    ax_a2.tick_params(axis="y", labelcolor="#2ca02c")

    tick_pos = np.linspace(0, n_days - 1, 6, dtype=int)
    ax_a.set_xticks(tick_pos)
    ax_a.set_xticklabels([pc["dates"][i][:7] for i in tick_pos], rotation=20, ha="right")
    ax_a.set_title(
        f"(A) {rep_iso} ({n_days}d, Best ECIT_CAL Country) — log1p Incidence & Frozen v2 Scores"
    )
    ax_a.grid(alpha=0.25)

    h1, l1 = ax_a.get_legend_handles_labels()
    h2, l2 = ax_a2.get_legend_handles_labels()
    ax_a.legend(h1 + h2, l1 + l2, loc="upper left", ncol=2, frameon=True, framealpha=0.88)

    # Panel B: Aggregate AUROC (with mean 95% CI) & FPR@80%TPR across all 8 detectors
    ax_b = axes[0, 1]
    dets = list(DETECTOR_ORDER)
    short_labels = [
        "ECIT_TAU\n(v2)",
        "ECIT_CAL\n(v2)",
        "ECIT_OR\n(v2)",
        "ECIT_CAL\n(v1 lin)",
        "CSD_AR1",
        "CSD_VAR",
        "CSD_COMBO",
        "R_t",
    ]
    x_pos = np.arange(len(dets))
    width = 0.36
    aucs = [agg[d]["mean_auroc"] for d in dets]
    auc_lo = [max(0.0, agg[d]["mean_auroc"] - agg[d]["mean_auroc_ci95_lo"]) for d in dets]
    auc_hi = [max(0.0, agg[d]["mean_auroc_ci95_hi"] - agg[d]["mean_auroc"]) for d in dets]
    fprs = [agg[d]["mean_fpr_at_80_tpr"] for d in dets]

    bars1 = ax_b.bar(
        x_pos - width / 2, aucs, width, yerr=[auc_lo, auc_hi], capsize=2.8,
        color="#2b6cb0", alpha=0.88, label="Mean AUROC (95% CI)",
    )
    bars2 = ax_b.bar(
        x_pos + width / 2, fprs, width,
        color="#dd6b20", alpha=0.85, label="Mean FPR @ 80% TPR",
    )
    ax_b.axhline(0.5, color="#718096", ls="--", lw=0.9, label="Chance (0.50)")
    ax_b.set_xticks(x_pos)
    ax_b.set_xticklabels(short_labels, fontsize=7.6)
    ax_b.set_ylim(0.0, 1.18)
    ax_b.set_ylabel("Metric value")
    total_waves = sum(country_results[c]["n_waves"] for c in country_results)
    ax_b.set_title(f"(B) Aggregate Walk-Forward Duel (4 Countries, {total_waves} Waves)")
    ax_b.grid(axis="y", alpha=0.25)
    ax_b.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.88)

    for b, eh in zip(bars1, auc_hi):
        h = b.get_height()
        ax_b.text(
            b.get_x() + b.get_width() / 2, min(1.13, h + eh + 0.025), f"{h:.2f}",
            ha="center", va="bottom", fontsize=7.2, color="#1a365d",
        )
    for b in bars2:
        h = b.get_height()
        ax_b.text(
            b.get_x() + b.get_width() / 2, min(1.13, h + 0.02), f"{h:.2f}",
            ha="center", va="bottom", fontsize=7.2, color="#7b341e",
        )

    # Panel C: Per-country AUROC breakdown (ECIT_TAU, ECIT_CAL, ECIT_CAL_linear, CSD_COMBO, R_t)
    ax_c = axes[1, 0]
    isos = list(country_results.keys())
    focus_dets = ("ECIT_TAU", "ECIT_CAL", "ECIT_CAL_linear", "CSD_COMBO", "R_t")
    focus_lbls = ("ECIT_TAU (v2)", "ECIT_CAL (v2)", "ECIT_CAL (v1)", "CSD_COMBO", "R_t")
    colors_c = ("#2ca02c", "#9467bd", "#a0aec0", "#e377c2", "#1f77b4")
    x_c = np.arange(len(isos))
    w_c = 0.15
    for i, (d, lbl, col) in enumerate(zip(focus_dets, focus_lbls, colors_c)):
        vals = [country_results[c]["metrics"][d]["auroc"] for c in isos]
        offset = (i - (len(focus_dets) - 1) / 2.0) * w_c
        ax_c.bar(x_c + offset, vals, w_c, color=col, alpha=0.88, label=lbl)
    ax_c.axhline(0.5, color="#718096", ls="--", lw=0.9)
    ax_c.set_xticks(x_c)
    ax_c.set_xticklabels([f"{c}\n({country_results[c]['n_waves']} waves)" for c in isos])
    ax_c.set_ylim(0.0, 1.12)
    ax_c.set_ylabel("Pre-wave AUROC")
    ax_c.set_title("(C) Per-Country Pre-Wave AUROC (v2 vs v1 Linear vs CSD vs R_t)")
    ax_c.grid(axis="y", alpha=0.25)
    ax_c.legend(loc="upper right", ncol=3, frameon=True, framealpha=0.88)

    # Panel D: Mandatory Negative Ablations + Temporal Asymmetry Test vs exp41
    ax_d = axes[1, 1]
    abl_labels = [
        "ECIT_TAU\n(v2 Real)",
        "ECIT_CAL\n(v2 Real)",
        "ECIT_CAL\n(v1 Lin)",
        "ECIT_OR\n(AND->OR)",
        "Shift E\n(CAL)",
        "Permuted\n(CAL)",
        "Reversed\n(CAL)",
    ]
    abl_vals = [
        agg["ECIT_TAU"]["mean_auroc"],
        agg["ECIT_CAL"]["mean_auroc"],
        agg["ECIT_CAL_linear"]["mean_auroc"],
        agg_abl["ablation_and_to_or"]["mean_or_auroc"],
        agg_abl["ablation_circular_shift_E"]["mean_ecit_cal_auroc_shifted"],
        agg_abl["ablation_surrogates"]["permuted_mean_ecit_cal_auroc"],
        agg_abl["ablation_surrogates"]["reversed_mean_ecit_cal_auroc"],
    ]
    abl_cols = ["#2ca02c", "#9467bd", "#a0aec0", "#dd6b20", "#718096", "#e53e3e", "#9b2c2c"]
    x_d = np.arange(len(abl_labels))
    bars_d = ax_d.bar(x_d, abl_vals, 0.56, color=abl_cols, alpha=0.88)
    ax_d.axhline(0.5, color="#4a5568", ls="--", lw=0.9)
    ax_d.set_xticks(x_d)
    ax_d.set_xticklabels(abl_labels, fontsize=7.6)
    ax_d.set_ylim(0.0, 1.12)
    ax_d.set_ylabel("Mean AUROC across 4 countries")
    ax_d.set_title("(D) Mandatory Ablations & Temporal Asymmetry Test (Real vs Reversed)")
    ax_d.grid(axis="y", alpha=0.25)

    for b in bars_d:
        h = b.get_height()
        ax_d.text(
            b.get_x() + b.get_width() / 2, h + 0.02, f"{h:.3f}",
            ha="center", va="bottom", fontsize=7.4,
            bbox=dict(facecolor="white", edgecolor="none", pad=0.5, alpha=0.85),
        )

    surr = agg_abl["ablation_surrogates"]
    asym_tau = surr["temporal_asymmetry_tau_real_minus_reversed"]
    asym_cal = surr["temporal_asymmetry_cal_real_minus_reversed"]
    ax_d.text(
        0.98, 0.96,
        f"Real - Reversed (exp42):\n"
        f"  TAU: {asym_tau:+.3f} (exp41: -0.095)\n"
        f"  CAL: {asym_cal:+.3f} (exp41: -0.073)",
        transform=ax_d.transAxes, ha="right", va="top", fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#edf2f7", edgecolor="#cbd5e0", alpha=0.92),
    )

    fig.suptitle(
        f"ECIT exp42 (IDEA-045): Real Epidemics v2 Leading Observables (log1p_signed + FSW rolling) — Verdict: {verdict}",
        fontsize=11.8, fontweight="bold", y=0.965,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main Runner
# ---------------------------------------------------------------------------
def _strip_plot_cache(country_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    clean: Dict[str, Any] = {}
    for iso, rec in country_results.items():
        clean[iso] = {k: v for k, v in rec.items() if k != "_plot_cache"}
    return clean


def _sanitize_floats(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _sanitize_floats(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_floats(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 6)
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    return obj


def run_benchmark(fast: bool = False, write_outputs: bool = True) -> Dict[str, Any]:
    t0 = time.perf_counter()
    dataset = load_frozen_dataset(DATA_PATH)
    countries = dataset["countries"]

    if fast:
        active_countries = [c for c in ("USA", "ISR") if c in countries]
        max_days = 150
        n_surr = 8
        n_boot = 16
        sens_windows = (BASE_WINDOW,)
        caus_len = 52
        caus_t0 = 36
        caus_surr = 8
    else:
        active_countries = list(countries)
        max_days = None
        n_surr = 64
        n_boot = 300
        sens_windows = (21, 28, 35, 42)
        caus_len = 240
        caus_t0 = 150
        caus_surr = 32

    def _slice_rec(rec: Dict[str, Any]) -> Dict[str, Any]:
        if max_days is None or rec["n_days"] <= max_days:
            return rec
        sl = dict(rec)
        sl["dates"] = rec["dates"][:max_days]
        sl["n_days"] = max_days
        sl["end_date"] = sl["dates"][-1]
        for field in dataset["fields"]:
            sl[field] = rec[field][:max_days]
        return sl

    # 1. Verify strict causality in BOTH log1p_signed/rolling AND linear/expanding + R_t
    causality_checks: Dict[str, Any] = {}
    scale_checks: Dict[str, Any] = {}
    for iso in active_countries:
        rec_use = _slice_rec(dataset["series"][iso])
        I_t, C_t, E_t = build_country_triad(rec_use)
        c_v2 = verify_strict_causality(
            I_t[:caus_len], C_t[:caus_len], E_t[:caus_len],
            t0=caus_t0, window=BASE_WINDOW, n_surrogates=caus_surr, seed=FROZEN_SEED,
            scale_mode=V2_SCALE_MODE, fsw_band_mode=V2_FSW_BAND_MODE,
        )
        c_lin = verify_strict_causality(
            I_t[:caus_len], C_t[:caus_len], E_t[:caus_len],
            t0=caus_t0, window=BASE_WINDOW, n_surrogates=caus_surr, seed=FROZEN_SEED,
            scale_mode="linear", fsw_band_mode="expanding",
        )
        rt_diff = verify_rt_strict_causality(E_t[:caus_len], t0=caus_t0, seed=FROZEN_SEED)
        passed = bool(c_v2["passed"] and c_lin["passed"] and rt_diff == 0.0)
        causality_checks[iso] = {
            "passed": passed,
            "log1p_rolling_max_abs_diff": c_v2["max_abs_diff"],
            "linear_expanding_max_abs_diff": c_lin["max_abs_diff"],
            "rt_max_abs_diff": rt_diff,
            "t0": caus_t0,
        }
        if not passed:
            raise RuntimeError(f"Strict causality violation on {iso}: {causality_checks[iso]}")

        if not fast or iso == active_countries[0]:
            s_res = verify_scale_invariance(
                I_t[:caus_len], C_t[:caus_len], E_t[:caus_len],
                window=BASE_WINDOW, n_surrogates=caus_surr, seed=FROZEN_SEED,
            )
            scale_checks[iso] = s_res
            if not s_res["passed"]:
                raise RuntimeError(f"Scale invariance violation on {iso}: {s_res}")

    # 2. Main benchmark + 3 mandatory negative ablations per country
    country_results: Dict[str, Dict[str, Any]] = {}
    for iso in active_countries:
        rec_use = _slice_rec(dataset["series"][iso])
        country_results[iso] = evaluate_country(
            iso,
            rec_use,
            window=BASE_WINDOW,
            n_surrogates=n_surr,
            n_bootstrap=n_boot,
            run_ablations=True,
            seed=FROZEN_SEED,
        )

    agg_metrics = aggregate_metrics(country_results)
    agg_abl = aggregate_ablations(country_results, agg_metrics)

    # 3. Window sensitivity sweep (offline, deterministic)
    window_sensitivity: Dict[str, Any] = {}
    for w in sens_windows:
        if w == BASE_WINDOW:
            w_agg = agg_metrics
        else:
            sub_res: Dict[str, Dict[str, Any]] = {}
            for iso in active_countries:
                rec_use = _slice_rec(dataset["series"][iso])
                sub_res[iso] = evaluate_country(
                    iso,
                    rec_use,
                    window=w,
                    n_surrogates=max(16, n_surr // 2),
                    n_bootstrap=max(40, n_boot // 3),
                    run_ablations=False,
                    seed=FROZEN_SEED,
                )
            w_agg = aggregate_metrics(sub_res)
        window_sensitivity[f"W={w}"] = {
            det: {
                "mean_auroc": w_agg[det]["mean_auroc"],
                "mean_fpr_at_80_tpr": w_agg[det]["mean_fpr_at_80_tpr"],
                "mean_test_fpr_calibrated": w_agg[det]["mean_test_fpr_calibrated"],
                "pooled_median_lead_time": w_agg[det]["pooled_median_lead_time"],
            }
            for det in DETECTOR_ORDER
        }

    verdict, verdict_rationale = determine_honest_verdict(agg_metrics, agg_abl)

    # Deterministic payload (no timestamps or runtime durations inside hashed JSON)
    result_payload = _sanitize_floats({
        "experiment_id": "exp42_epidemic_waves_v2_critical_points",
        "idea_id": "IDEA-045",
        "seed": FROZEN_SEED,
        "mode": "fast" if fast else "full",
        "dataset": {
            "path": "experiments/data/exp42_epidemic_waves_v2_real.json",
            "source": dataset["source"],
            "source_url": dataset["source_url"],
            "download_date_utc": dataset["download_date_utc"],
            "series_sha256": dataset["series_sha256"],
            "countries": countries,
        },
        "protocol": {
            "triad": {
                "I_t": "positive_rate",
                "C_t": "new_tests_smoothed_per_thousand",
                "E_t": "new_cases_smoothed_per_million",
            },
            "v2_scale_mode": V2_SCALE_MODE,
            "v2_fsw_band_mode": V2_FSW_BAND_MODE,
            "v1_control_detector": "ECIT_CAL_linear (linear + expanding)",
            "base_window_days": BASE_WINDOW,
            "pre_window_days": PRE_WINDOW,
            "post_exclusion_days": POST_EXCLUSION,
            "onset_rule": {
                "weekly_log_growth_thresh": ONSET_GROWTH_THRESH,
                "sustain_days": ONSET_SUSTAIN_DAYS,
                "min_peak_ratio": ONSET_MIN_PEAK_RATIO,
                "min_peak_abs": ONSET_MIN_PEAK_ABS,
                "min_separation_days": ONSET_MIN_SEP,
            },
            "n_surrogates": n_surr,
            "n_bootstrap": n_boot,
        },
        "strict_causality_checks": causality_checks,
        "scale_invariance_checks": {
            iso: {
                "passed": scale_checks[iso]["passed"],
                "max_abs_diff": scale_checks[iso]["max_abs_diff"],
            }
            for iso in scale_checks
        },
        "aggregate_metrics": agg_metrics,
        "aggregate_ablations": agg_abl,
        "window_sensitivity": window_sensitivity,
        "per_country": _strip_plot_cache(country_results),
        "verdict": verdict,
        "verdict_rationale": verdict_rationale,
    })

    if write_outputs and not fast:
        OUTLET_DIR.mkdir(parents=True, exist_ok=True)
        json_text = json.dumps(result_payload, indent=2, sort_keys=True) + "\n"
        OUT_JSON.write_text(json_text, encoding="utf-8", newline="\n")
        generate_figure(country_results, agg_metrics, agg_abl, verdict, out_path=OUT_PNG)

    elapsed = time.perf_counter() - t0
    out_sha = hashlib.sha256(
        (json.dumps(result_payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    ).hexdigest()

    print(
        f"exp42_epidemic_waves_v2_critical_points ({'FAST' if fast else 'FULL'}) "
        f"completed in {elapsed:.3f} s | JSON SHA-256={out_sha[:16]}..."
    )
    print(
        "Strict causality (log1p+rolling & linear+expanding & R_t): "
        + ", ".join(
            f"{iso}=0.0(OK)" if causality_checks[iso]["passed"] else f"{iso}=FAIL"
            for iso in active_countries
        )
    )
    total_waves = sum(country_results[c]["n_waves"] for c in active_countries)
    print(
        f"\nAggregate Walk-Forward Duel ({len(active_countries)} countries, "
        f"{total_waves} real COVID-19 waves, v2=log1p_signed+rolling):"
    )
    print(
        f"  {'Detector':15s} | {'AUROC':>6s} {'[CI95]':>15s} | {'FPR@80%':>7s} | "
        f"{'TestFPR':>7s} | {'ValFPR':>7s} | {'MedLead':>7s} | {'Det/Tot':>7s}"
    )
    for det in DETECTOR_ORDER:
        m = agg_metrics[det]
        print(
            f"  {det:15s} | {m['mean_auroc']:6.3f} "
            f"[{m['mean_auroc_ci95_lo']:.3f}, {m['mean_auroc_ci95_hi']:.3f}] | "
            f"{m['mean_fpr_at_80_tpr']:7.3f} | "
            f"{m['mean_test_fpr_calibrated']:7.3f} | "
            f"{m['mean_valley_fpr_calibrated']:7.3f} | "
            f"{m['pooled_median_lead_time']:6.1f}d | "
            f"{m['events_detected_total']:3d}/{m['events_total']:<3d}"
        )

    print(f"\nMandatory Negative Ablations ({len(active_countries)}-country mean, v2 mode):")
    a1 = agg_abl["ablation_and_to_or"]
    a2 = agg_abl["ablation_circular_shift_E"]
    a3 = agg_abl["ablation_surrogates"]
    v2v1 = agg_abl["v2_vs_v1_control"]
    print(
        f"  [1] AND->OR     : ECIT_CAL AUROC={a1['mean_and_auroc']:.3f} vs ECIT_OR={a1['mean_or_auroc']:.3f} "
        f"(dAUROC={a1['mean_delta_auroc_and_minus_or']:+.3f}); "
        f"FPR@80%={a1['mean_and_fpr_at_80_tpr']:.3f} vs {a1['mean_or_fpr_at_80_tpr']:.3f} "
        f"(dFPR_OR-AND={a1['mean_delta_fpr_or_minus_and']:+.3f})"
    )
    print(
        f"  [2] Shift E     : max|dAR1|={a2['max_ar1_abs_diff']:.4f}; "
        f"ECIT_TAU AUROC {a2['mean_ecit_tau_auroc_orig']:.3f}->{a2['mean_ecit_tau_auroc_shifted']:.3f} "
        f"({a2['mean_ecit_tau_delta_auroc']:+.3f}); "
        f"ECIT_CAL {a2['mean_ecit_cal_auroc_orig']:.3f}->{a2['mean_ecit_cal_auroc_shifted']:.3f} "
        f"({a2['mean_ecit_cal_delta_auroc']:+.3f})"
    )
    print(
        f"  [3] Surrogates  : Permuted TAU={a3['permuted_mean_ecit_tau_auroc']:.3f}, "
        f"CAL={a3['permuted_mean_ecit_cal_auroc']:.3f} | "
        f"Reversed TAU={a3['reversed_mean_ecit_tau_auroc']:.3f}, "
        f"CAL={a3['reversed_mean_ecit_cal_auroc']:.3f}"
    )
    print(
        f"  [Asymmetry]     : Real - Reversed => TAU={a3['temporal_asymmetry_tau_real_minus_reversed']:+.3f} "
        f"(real>rev: {a3['temporal_asymmetry_tau_real_gt_reversed']}), "
        f"CAL={a3['temporal_asymmetry_cal_real_minus_reversed']:+.3f} "
        f"(real>rev: {a3['temporal_asymmetry_cal_real_gt_reversed']}) "
        f"[exp41 ref: TAU=-0.095, CAL=-0.073]"
    )
    print(
        f"  [v2 vs v1 ctrl] : ECIT_CAL(log1p+roll)={v2v1['ecit_cal_v2_log1p_rolling_auroc']:.3f} vs "
        f"ECIT_CAL_linear={v2v1['ecit_cal_v1_linear_expanding_auroc']:.3f} "
        f"(dAUROC={v2v1['delta_auroc_v2_minus_v1']:+.3f}, dFPR80={v2v1['delta_fpr80_v2_minus_v1']:+.3f})"
    )

    print(f"\nHonest Verdict: {verdict}")
    print(f"Rationale: {verdict_rationale}")
    return result_payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT exp42: Real Multi-Country Epidemic Waves v2 (Leading Observables) Benchmark."
    )
    parser.add_argument("--fast", action="store_true", help="Fast deterministic CI mode (< 3.0 s).")
    args = parser.parse_args()
    run_benchmark(fast=args.fast, write_outputs=not args.fast)


if __name__ == "__main__":
    main()
