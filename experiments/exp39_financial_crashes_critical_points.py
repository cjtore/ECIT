#!/usr/bin/env python3
"""
EXP-39 (IDEA-042, Track J): Historical Critical-Point Benchmark in Real
Financial Markets (S&P 500 + VIX + BAA10Y Credit Spread, 1997-2025) —
ECIT_TAU vs ECIT_CAL vs ECIT_OR vs Classical CSD Baselines.

Strictly imports the frozen, domain-agnostic causal walk-forward detector
`experiments/ecit_critical_detector.py` WITHOUT modifying it and WITHOUT
tuning thresholds or windows on test events.

Real Historical Triad (100% offline replay from frozen dataset
`experiments/data/exp39_financial_crashes_real.json`, exact inner join on
7,236 common trading days from 1997-01-02 to 2025-12-31):
  - I_t : Moody's Baa Corporate Bond Yield minus 10Y Treasury (FRED BAA10Y)
  - C_t : CBOE Volatility Index implied volatility (FRED VIXCLS)
  - E_t : Strictly causal S&P 500 running drawdown from historical peak
          (max_{s <= t} P_s - P_t) / max_{s <= t} P_s  (Yahoo Finance ^GSPC)

Pre-specified Historical Crisis Onsets (zero tuning):
  - Dot-com 2000-2001 : 2001-03-12 (first S&P 500 close >= 20% below 2000 peak)
  - GFC / Lehman 2008 : 2008-09-15 (Lehman Brothers collapse)
  - COVID-19 2020     : 2020-03-12 (first S&P 500 close >= 20% below Feb 2020 peak)
  - Bear 2022         : 2022-06-13 (first S&P 500 close >= 20% below Jan 2022 peak)

Pre-specified False-Alarm / Non-Crash Stress Control Windows (negative class):
  - 2011 Eurozone / US Debt Ceiling : 2011-07-01 .. 2011-12-31
  - 2015 China / Oil Correction     : 2015-08-01 .. 2016-02-29
  - 2018 Volmageddon & Q4 Selloff   : 2018-02-01 .. 2018-12-31

Mandatory Verification & Negative Ablations:
  0. Strict causality verification (`verify_strict_causality`, max_abs_diff == 0.0)
  1. AND -> OR gate ablation (`ablation_and_to_or`)
  2. Circular shift of E_t preserving marginal AR(1) (`ablation_circular_shift_E`)
  3. Permuted & time-reversed surrogates (`ablation_surrogates`)
  4. Window sensitivity analysis: 0.75*W, W, 1.25*W (45, 60, 75 trading days)

Usage:
  python experiments/exp39_financial_crashes_critical_points.py --fast
  python experiments/exp39_financial_crashes_critical_points.py
  python experiments/exp39_financial_crashes_critical_points.py --check-parity
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Ensure sibling import of frozen ecit_critical_detector.py works regardless of CWD
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ecit_critical_detector import (  # noqa: E402
    FROZEN_SEED,
    ablation_and_to_or,
    ablation_circular_shift_E,
    ablation_surrogates,
    compare_detectors,
    verify_strict_causality,
)

REPO_ROOT = SCRIPT_DIR.parent
DATA_PATH = SCRIPT_DIR / "data" / "exp39_financial_crashes_real.json"
DEFAULT_JSON_OUT = REPO_ROOT / "outlet" / "exp39_financial_crashes_critical_points.json"
DEFAULT_FIG_OUT = REPO_ROOT / "outlet" / "exp39_financial_crashes_critical_points.png"

# Pre-specified historical crisis onset dates (zero tuning)
CRISIS_EVENTS: List[Tuple[str, str]] = [
    ("Dot-com 2000-2001", "2001-03-12"),
    ("GFC / Lehman 2008", "2008-09-15"),
    ("COVID-19 2020", "2020-03-12"),
    ("Bear 2022", "2022-06-13"),
]

# Pre-specified historical non-crash stress / false-alarm control periods (negative class)
FALSE_ALARM_WINDOWS: List[Tuple[str, str, str]] = [
    ("2011 Debt/Eurozone", "2011-07-01", "2011-12-31"),
    ("2015 China/Oil", "2015-08-01", "2016-02-29"),
    ("2018 Volmageddon/Q4", "2018-02-01", "2018-12-31"),
]

CALM_CONTROL_WINDOWS: List[Tuple[str, str, str]] = [
    ("2013-2014 Calm Bull", "2013-01-02", "2014-12-31"),
    ("2017 Calm Bull", "2017-01-03", "2017-12-29"),
]

TRAIN_SPLIT_DATE = "2010-01-04"
DETECTOR_ORDER = ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _clean_float(val: Any) -> Any:
    """Convert numpy scalars and NaN/Inf cleanly for JSON serialization."""
    if isinstance(val, (np.floating, float)):
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, list):
        return [_clean_float(x) for x in val]
    if isinstance(val, dict):
        return {k: _clean_float(v) for k, v in val.items()}
    return val


def strip_volatile_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Remove wall-clock runtime fields before deterministic SHA-256 parity check."""
    clean = copy.deepcopy(payload)
    clean.pop("runtime_s_observed", None)
    return clean


def canonical_payload_sha256(payload: Dict[str, Any]) -> str:
    clean = strip_volatile_fields(payload)
    raw = json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_frozen_market_dataset(path: Path = DATA_PATH) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Frozen real market dataset not found: {path}")
    raw_bytes = path.read_bytes()
    file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    data = json.loads(raw_bytes.decode("utf-8"))

    series = data["series"]
    canonical_series = json.dumps(series, separators=(",", ":"), sort_keys=True).encode("utf-8")
    computed_series_sha = hashlib.sha256(canonical_series).hexdigest()
    expected_series_sha = data.get("series_sha256")
    if expected_series_sha and computed_series_sha != expected_series_sha:
        raise ValueError(
            f"Dataset integrity check failed: expected {expected_series_sha}, got {computed_series_sha}"
        )

    return {
        "meta": {k: v for k, v in data.items() if k != "series"},
        "file_sha256": file_sha256,
        "series_sha256_verified": computed_series_sha,
        "dates": list(series["dates"]),
        "sp500_close": np.asarray(series["sp500_close"], dtype=float),
        "vix_close": np.asarray(series["vix_close"], dtype=float),
        "baa10y_spread": np.asarray(series["baa10y_spread"], dtype=float),
        "t10y2y_spread": np.asarray(series["t10y2y_spread"], dtype=float),
    }


def build_causal_triad(
    sp500_close: np.ndarray,
    vix_close: np.ndarray,
    baa10y_spread: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Build strictly causal market triad (I_t, C_t, E_t):
      I_t : BAA10Y credit spread (Moody's Baa - 10Y Treasury)
      C_t : VIX implied volatility (VIXCLS)
      E_t : Strictly causal S&P 500 running drawdown (peak_t - P_t) / peak_t
    """
    running_peak = np.maximum.accumulate(sp500_close)
    drawdown = (running_peak - sp500_close) / np.maximum(running_peak, 1e-12)
    return baa10y_spread.copy(), vix_close.copy(), drawdown


def resolve_date_index(dates: List[str], target_date: str) -> int:
    """Return first index i with dates[i] >= target_date."""
    for i, dt in enumerate(dates):
        if dt >= target_date:
            return i
    return len(dates) - 1


def compute_false_alarm_episode_rates(
    dates: List[str],
    scores_dict: Dict[str, np.ndarray],
    metrics_dict: Dict[str, Dict[str, Any]],
    windows: List[Tuple[str, str, str]],
) -> Dict[str, Dict[str, Any]]:
    """Compute fraction of trading days above train-calibrated threshold in each control period."""
    out: Dict[str, Dict[str, Any]] = {}
    for label, d_start, d_end in windows:
        mask = np.array([(d_start <= dt <= d_end) for dt in dates], dtype=bool)
        n_days = int(np.sum(mask))
        rates: Dict[str, Optional[float]] = {}
        for det in DETECTOR_ORDER:
            thresh = metrics_dict[det]["calibrated_threshold"]
            if n_days == 0 or thresh is None or math.isnan(float(thresh)):
                rates[det] = None
            else:
                rates[det] = float(np.mean(scores_dict[det][mask] >= float(thresh)))
        out[label] = {
            "start_date": d_start,
            "end_date": d_end,
            "n_trading_days": n_days,
            "alarm_rate": rates,
        }
    return out


def compute_relational_velocity_analysis(
    dates: List[str],
    ecit_tau: Dict[str, Any],
    event_meta: List[Dict[str, Any]],
    pre_window: int,
    warmup_index: int,
) -> Dict[str, Any]:
    """Analyze relational speed v_rel(t) and adaptive window W_tau(t) across crises vs calm."""
    v_rel = np.asarray(ecit_tau["v_rel"], dtype=float)
    w_used = np.asarray(ecit_tau["w_used"], dtype=float)
    n = v_rel.shape[0]

    valid_mask = np.zeros(n, dtype=bool)
    valid_mask[warmup_index:] = True

    crisis_mask = np.zeros(n, dtype=bool)
    per_crisis: List[Dict[str, Any]] = []
    for ev in event_meta:
        idx = int(ev["index"])
        lo = max(warmup_index, idx - pre_window)
        hi = idx
        crisis_mask[lo:hi] = True
        v_seg = v_rel[lo:hi]
        w_seg = w_used[lo:hi]
        per_crisis.append({
            "name": ev["name"],
            "onset_date": ev["date"],
            "pre_start_date": dates[lo],
            "v_rel_mean": float(np.mean(v_seg)) if v_seg.size else 0.0,
            "v_rel_p95": float(np.percentile(v_seg, 95)) if v_seg.size else 0.0,
            "v_rel_max": float(np.max(v_seg)) if v_seg.size else 0.0,
            "w_tau_mean": float(np.mean(w_seg)) if w_seg.size else 0.0,
            "w_tau_min": int(np.min(w_seg)) if w_seg.size else 0,
        })

    calm_mask = valid_mask & (~crisis_mask)
    v_calm = v_rel[calm_mask]
    v_all = v_rel[valid_mask]
    pos_v = v_all[v_all > 0.0]
    med_v = float(np.median(pos_v)) if pos_v.size else 1.0
    max_v = float(np.max(pos_v)) if pos_v.size else 1.0
    p05_v = float(np.percentile(pos_v, 5)) if pos_v.size else 1.0
    p95_v = float(np.percentile(pos_v, 95)) if pos_v.size else 1.0

    return {
        "calm_v_rel_mean": float(np.mean(v_calm)) if v_calm.size else 0.0,
        "calm_v_rel_median": float(np.median(v_calm)) if v_calm.size else 0.0,
        "calm_w_tau_mean": float(np.mean(w_used[calm_mask])) if np.any(calm_mask) else 0.0,
        "global_v_rel_max": max_v,
        "global_v_rel_median": med_v,
        "v_rel_max_to_median_ratio": float(max_v / med_v) if med_v > 0 else 0.0,
        "v_rel_p95_to_p05_ratio": float(p95_v / p05_v) if p05_v > 0 else 0.0,
        "per_crisis": per_crisis,
    }


def compute_honest_verdict(
    metrics: Dict[str, Dict[str, Any]],
    causality_passed: bool,
    abl_or: Dict[str, float],
    abl_shift_metrics: Dict[str, Dict[str, Any]],
    abl_perm_metrics: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Pre-specified, transparent, zero-cherry-picking verdict rule:
      - PASS    : Strict causality passes AND best ECIT (ECIT_TAU or ECIT_CAL)
                  strictly beats best classical CSD (CSD_AR1, CSD_VAR, CSD_COMBO)
                  on BOTH AUROC and FPR@80%TPR, AND ablations confirm degradation.
      - REFINED : Strict causality passes AND ECIT beats classical CSD on at least
                  one primary metric (AUROC, FPR@80%TPR, calibrated Test FPR, or
                  median lead time) while losing on another (or ECIT_OR/CSD wins
                  in specific metrics), requiring domain-scope refinement.
      - REFUTED : Strict causality fails OR classical CSD dominates ECIT on all
                  primary discrimination/FPR metrics OR ECIT fails to beat random
                  surrogates (AUROC <= 0.55).
    """
    ecit_best_auroc_name = max(("ECIT_TAU", "ECIT_CAL"), key=lambda k: metrics[k]["auroc"])
    ecit_best_auroc = float(metrics[ecit_best_auroc_name]["auroc"])
    ecit_best_fpr_name = min(("ECIT_TAU", "ECIT_CAL"), key=lambda k: metrics[k]["fpr_at_80_tpr"])
    ecit_best_fpr = float(metrics[ecit_best_fpr_name]["fpr_at_80_tpr"])
    ecit_best_test_fpr = min(
        float(metrics["ECIT_TAU"]["test_fpr_calibrated"]),
        float(metrics["ECIT_CAL"]["test_fpr_calibrated"]),
    )

    csd_best_auroc_name = max(("CSD_AR1", "CSD_VAR", "CSD_COMBO"), key=lambda k: metrics[k]["auroc"])
    csd_best_auroc = float(metrics[csd_best_auroc_name]["auroc"])
    csd_best_fpr_name = min(("CSD_AR1", "CSD_VAR", "CSD_COMBO"), key=lambda k: metrics[k]["fpr_at_80_tpr"])
    csd_best_fpr = float(metrics[csd_best_fpr_name]["fpr_at_80_tpr"])
    csd_best_test_fpr = min(
        float(metrics["CSD_AR1"]["test_fpr_calibrated"]),
        float(metrics["CSD_VAR"]["test_fpr_calibrated"]),
        float(metrics["CSD_COMBO"]["test_fpr_calibrated"]),
    )

    tau_beats_cal_auroc = float(metrics["ECIT_TAU"]["auroc"]) > float(metrics["ECIT_CAL"]["auroc"])
    tau_beats_cal_fpr = float(metrics["ECIT_TAU"]["fpr_at_80_tpr"]) < float(metrics["ECIT_CAL"]["fpr_at_80_tpr"])
    tau_beats_cal_lead = float(metrics["ECIT_TAU"]["median_lead_time"]) > float(metrics["ECIT_CAL"]["median_lead_time"])

    beats_csd_auroc = ecit_best_auroc > csd_best_auroc
    beats_csd_fpr80 = ecit_best_fpr < csd_best_fpr
    beats_csd_test_fpr = ecit_best_test_fpr < csd_best_test_fpr

    shift_drop = float(metrics["ECIT_CAL"]["auroc"]) - float(abl_shift_metrics["ECIT_CAL"]["auroc"])
    perm_drop = float(metrics["ECIT_CAL"]["auroc"]) - float(abl_perm_metrics["ECIT_CAL"]["auroc"])
    ablation_confirms = (
        (abl_or["delta_fpr_or_minus_and"] > 0.0 or abl_or["delta_auroc_and_minus_or"] > 0.0)
        and (shift_drop > 0.05)
        and (perm_drop > 0.05)
    )

    if (not causality_passed) or (ecit_best_auroc <= 0.55) or (
        (not beats_csd_auroc) and (not beats_csd_fpr80) and (not beats_csd_test_fpr)
    ):
        verdict = "REFUTED"
    elif beats_csd_auroc and beats_csd_fpr80 and ablation_confirms:
        verdict = "PASS"
    else:
        verdict = "REFINED"

    return {
        "verdict": verdict,
        "causality_passed": bool(causality_passed),
        "best_ecit_auroc_detector": ecit_best_auroc_name,
        "best_ecit_auroc": ecit_best_auroc,
        "best_csd_auroc_detector": csd_best_auroc_name,
        "best_csd_auroc": csd_best_auroc,
        "delta_auroc_ecit_minus_csd": ecit_best_auroc - csd_best_auroc,
        "best_ecit_fpr80_detector": ecit_best_fpr_name,
        "best_ecit_fpr80": ecit_best_fpr,
        "best_csd_fpr80_detector": csd_best_fpr_name,
        "best_csd_fpr80": csd_best_fpr,
        "delta_fpr80_csd_minus_ecit": csd_best_fpr - ecit_best_fpr,
        "best_ecit_test_fpr_calibrated": ecit_best_test_fpr,
        "best_csd_test_fpr_calibrated": csd_best_test_fpr,
        "tau_beats_cal_auroc": tau_beats_cal_auroc,
        "tau_beats_cal_fpr80": tau_beats_cal_fpr,
        "tau_beats_cal_lead": tau_beats_cal_lead,
        "ablation_confirms_ecit": ablation_confirms,
        "shift_auroc_drop_cal": shift_drop,
        "permuted_auroc_drop_cal": perm_drop,
    }


# ---------------------------------------------------------------------------
# Main Experiment Runner
# ---------------------------------------------------------------------------
def run_experiment(fast: bool = False, seed: int = FROZEN_SEED) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    t0 = time.perf_counter()
    ds = load_frozen_market_dataset(DATA_PATH)

    if fast:
        # Deterministic offline stride-25 replay across 1997-2025 (< 3.0 s)
        stride = 25
        dates = ds["dates"][::stride]
        spx = ds["sp500_close"][::stride]
        vix = ds["vix_close"][::stride]
        baa = ds["baa10y_spread"][::stride]
        window = 20
        pre_window = 4
        post_exclusion = 3
        n_surrogates = 16
        n_bootstrap = 50
        block_size = 3
        sens_windows = [20]
        caus_len = min(90, len(dates))
        caus_t0 = min(55, caus_len - 10)
    else:
        stride = 1
        dates = ds["dates"]
        spx = ds["sp500_close"]
        vix = ds["vix_close"]
        baa = ds["baa10y_spread"]
        window = 60
        pre_window = 60
        post_exclusion = 60
        n_surrogates = 64
        n_bootstrap = 500
        block_size = 20
        sens_windows = [45, 60, 75]  # 0.75*W, W, 1.25*W
        caus_len = 600
        caus_t0 = 350

    I_ser, C_ser, E_ser = build_causal_triad(spx, vix, baa)
    n_obs = len(dates)

    event_meta: List[Dict[str, Any]] = []
    event_indices: List[int] = []
    for name, tgt_date in CRISIS_EVENTS:
        idx = resolve_date_index(dates, tgt_date)
        event_indices.append(idx)
        event_meta.append({
            "name": name,
            "target_date": tgt_date,
            "date": dates[idx],
            "index": idx,
            "sp500_close": float(spx[idx]),
            "vix_close": float(vix[idx]),
            "baa10y_spread": float(baa[idx]),
            "drawdown": float(E_ser[idx]),
        })

    train_end = resolve_date_index(dates, TRAIN_SPLIT_DATE)

    # 0. Strict causality verification on real market triad
    causality = verify_strict_causality(
        I_ser[:caus_len],
        C_ser[:caus_len],
        E_ser[:caus_len],
        t0=caus_t0,
        window=min(window, 30),
        n_surrogates=min(n_surrogates, 32),
        seed=seed,
    )
    if not causality["passed"]:
        raise RuntimeError(f"Strict causality violated on real data: {causality}")

    # 1. Main comparison: ECIT_TAU vs ECIT_CAL vs ECIT_OR vs CSD_AR1 vs CSD_VAR vs CSD_COMBO
    comp = compare_detectors(
        I_ser,
        C_ser,
        E_ser,
        event_indices=event_indices,
        pre_window=pre_window,
        window=window,
        post_exclusion=post_exclusion,
        train_end=train_end,
        n_surrogates=n_surrogates,
        n_bootstrap=n_bootstrap,
        block_size=block_size,
        seed=seed,
    )

    # False-alarm episode breakdown (2011, 2015, 2018 + calm bull controls)
    fa_rates = compute_false_alarm_episode_rates(
        dates, comp["bundle"]["scores"], comp["metrics"], FALSE_ALARM_WINDOWS
    )
    calm_rates = compute_false_alarm_episode_rates(
        dates, comp["bundle"]["scores"], comp["metrics"], CALM_CONTROL_WINDOWS
    )

    # Relational clock velocity analysis per crisis
    v_rel_analysis = compute_relational_velocity_analysis(
        dates, comp["bundle"]["ecit_tau"], event_meta, pre_window=pre_window, warmup_index=comp["bundle"]["warmup_index"]
    )

    # 2. Mandatory Ablation 1: AND -> OR
    abl1_and_or = ablation_and_to_or(comp)

    # 3. Mandatory Ablation 2: Circular shift of E_t preserving marginal AR(1)
    shift_data = ablation_circular_shift_E(I_ser, C_ser, E_ser, seed=seed)
    comp_shift = compare_detectors(
        shift_data["I"],
        shift_data["C"],
        shift_data["E"],
        event_indices=event_indices,
        pre_window=pre_window,
        window=window,
        post_exclusion=post_exclusion,
        train_end=train_end,
        n_surrogates=n_surrogates,
        n_bootstrap=min(n_bootstrap, 200),
        block_size=block_size,
        seed=seed,
    )

    # 4. Mandatory Ablation 3: Permuted and Time-Reversed surrogates
    perm_data = ablation_surrogates(I_ser, C_ser, E_ser, mode="permuted", seed=seed)
    comp_perm = compare_detectors(
        perm_data["I"],
        perm_data["C"],
        perm_data["E"],
        event_indices=event_indices,
        pre_window=pre_window,
        window=window,
        post_exclusion=post_exclusion,
        train_end=train_end,
        n_surrogates=n_surrogates,
        n_bootstrap=min(n_bootstrap, 200),
        block_size=block_size,
        seed=seed,
    )

    rev_data = ablation_surrogates(I_ser, C_ser, E_ser, mode="reversed", seed=seed)
    # Reverse event indices consistently with time-reversed series
    rev_events = sorted((n_obs - 1) - idx for idx in event_indices)
    comp_rev = compare_detectors(
        rev_data["I"],
        rev_data["C"],
        rev_data["E"],
        event_indices=rev_events,
        pre_window=pre_window,
        window=window,
        post_exclusion=post_exclusion,
        train_end=train_end,
        n_surrogates=n_surrogates,
        n_bootstrap=min(n_bootstrap, 200),
        block_size=block_size,
        seed=seed,
    )

    # 5. Window sensitivity analysis: 0.75*W, W, 1.25*W
    window_sensitivity: Dict[str, Any] = {}
    for w_val in sens_windows:
        if w_val == window:
            m_w = comp["metrics"]
        else:
            c_w = compare_detectors(
                I_ser,
                C_ser,
                E_ser,
                event_indices=event_indices,
                pre_window=pre_window,
                window=w_val,
                post_exclusion=post_exclusion,
                train_end=train_end,
                n_surrogates=n_surrogates,
                n_bootstrap=min(n_bootstrap, 200),
                block_size=block_size,
                seed=seed,
            )
            m_w = c_w["metrics"]
        window_sensitivity[f"W={w_val}"] = {
            det: {
                "auroc": m_w[det]["auroc"],
                "fpr_at_80_tpr": m_w[det]["fpr_at_80_tpr"],
                "test_fpr_calibrated": m_w[det]["test_fpr_calibrated"],
                "median_lead_time": m_w[det]["median_lead_time"],
            }
            for det in DETECTOR_ORDER
        }

    verdict_info = compute_honest_verdict(
        comp["metrics"],
        causality_passed=causality["passed"],
        abl_or=abl1_and_or,
        abl_shift_metrics=comp_shift["metrics"],
        abl_perm_metrics=comp_perm["metrics"],
    )

    runtime_s = time.perf_counter() - t0

    payload: Dict[str, Any] = {
        "experiment_id": "exp39_financial_crashes_critical_points",
        "idea_id": "IDEA-042",
        "track": "historical_critical_benchmark_markets",
        "epistemic_level": "empirical_historical_benchmark",
        "mode": "fast" if fast else "full",
        "seed": seed,
        "stride": stride,
        "dataset": {
            "path": "experiments/data/exp39_financial_crashes_real.json",
            "file_sha256": ds["file_sha256"],
            "series_sha256": ds["series_sha256_verified"],
            "date_start": dates[0],
            "date_end": dates[-1],
            "n_rows_used": n_obs,
            "n_rows_total_frozen": ds["meta"]["n_rows"],
            "downloaded_utc": ds["meta"]["downloaded_utc"],
            "sources": ds["meta"]["sources"],
        },
        "triad_definition": {
            "I_t": "Moody's Baa corporate credit spread over 10Y Treasury (FRED BAA10Y)",
            "C_t": "CBOE VIX implied volatility (FRED VIXCLS)",
            "E_t": "Strictly causal S&P 500 running drawdown from historical peak (Yahoo ^GSPC)",
        },
        "protocol": {
            "detector_module": "experiments/ecit_critical_detector.py (frozen, unmodified)",
            "window": window,
            "pre_window": pre_window,
            "post_exclusion": post_exclusion,
            "train_split_date": dates[train_end],
            "train_end_index": train_end,
            "n_surrogates": n_surrogates,
            "n_bootstrap": n_bootstrap,
            "block_size": block_size,
            "sensitivity_windows": sens_windows,
        },
        "crisis_events": event_meta,
        "strict_causality": causality,
        "detector_metrics": comp["metrics"],
        "false_alarm_episode_rates": fa_rates,
        "calm_control_rates": calm_rates,
        "relational_velocity_analysis": v_rel_analysis,
        "ablations": {
            "ablation_1_and_to_or": abl1_and_or,
            "ablation_2_circular_shift_E": {
                "shift": shift_data["shift"],
                "ar1_original": shift_data["ar1_original"],
                "ar1_shifted": shift_data["ar1_shifted"],
                "ar1_abs_diff": shift_data["ar1_abs_diff"],
                "metrics": comp_shift["metrics"],
            },
            "ablation_3_surrogates": {
                "permuted": comp_perm["metrics"],
                "reversed": comp_rev["metrics"],
            },
        },
        "window_sensitivity": window_sensitivity,
        "verdict_summary": verdict_info,
        "runtime_s_observed": round(runtime_s, 4),
    }
    payload = _clean_float(payload)

    plot_ctx = {
        "dates": dates,
        "spx": spx,
        "vix": vix,
        "baa": baa,
        "drawdown": E_ser,
        "event_meta": event_meta,
        "train_end": train_end,
        "comp": comp,
        "comp_shift": comp_shift,
        "comp_perm": comp_perm,
        "comp_rev": comp_rev,
        "v_rel_analysis": v_rel_analysis,
        "window_sensitivity": window_sensitivity,
        "verdict_info": verdict_info,
    }
    return payload, plot_ctx


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure
# ---------------------------------------------------------------------------
def generate_figure(plot_ctx: Dict[str, Any], out_path: Path) -> None:
    dates_dt = [datetime.strptime(d, "%Y-%m-%d") for d in plot_ctx["dates"]]
    spx = plot_ctx["spx"]
    vix = plot_ctx["vix"]
    baa = plot_ctx["baa"]
    comp = plot_ctx["comp"]
    scores = comp["bundle"]["scores"]
    metrics = comp["metrics"]
    events = plot_ctx["event_meta"]
    train_dt = dates_dt[plot_ctx["train_end"]]

    plt.rcParams.update({
        "font.size": 9,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9,
        "legend.fontsize": 8,
    })

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.8), dpi=160)
    fig.subplots_adjust(hspace=0.34, wspace=0.26, top=0.91, bottom=0.07, left=0.06, right=0.95)

    verdict = plot_ctx["verdict_info"]["verdict"]
    fig.suptitle(
        f"EXP-39 (IDEA-042): Real Financial Markets Critical-Point Benchmark (1997-2025, N={len(dates_dt)}) — Verdict: {verdict}",
        fontsize=12.5,
        fontweight="bold",
        y=0.965,
    )

    # --- Panel A: Real Market Triad (S&P 500 log + VIX + BAA10Y) ---
    ax_a = axes[0, 0]
    ax_a_r = ax_a.twinx()

    # Shade false-alarm stress periods
    for idx_fa, (_, ds_fa, de_fa) in enumerate(FALSE_ALARM_WINDOWS):
        ax_a.axvspan(
            datetime.strptime(ds_fa, "%Y-%m-%d"),
            datetime.strptime(de_fa, "%Y-%m-%d"),
            color="#f59e0b",
            alpha=0.16,
            label="False-alarm stress (2011/15/18)" if idx_fa == 0 else None,
        )

    l1, = ax_a.plot(dates_dt, spx, color="#1d4ed8", lw=1.2, label="S&P 500 (log)")
    ax_a.set_yscale("log")
    ax_a.set_ylabel("S&P 500 Index (log)", color="#1d4ed8")
    ax_a.tick_params(axis="y", labelcolor="#1d4ed8")

    l2, = ax_a_r.plot(dates_dt, vix, color="#dc2626", lw=0.75, alpha=0.65, label="VIX (C_t)")
    l3, = ax_a_r.plot(dates_dt, baa * 10.0, color="#059669", lw=0.85, alpha=0.80, label="BAA10Y x10 (I_t)")
    ax_a_r.set_ylabel("VIX / BAA10Y x10", color="#374151")

    ax_a.axvline(train_dt, color="#4b5563", ls=":", lw=1.2, label="Train/Test split (2010)")
    for idx_ev, ev in enumerate(events):
        ev_dt = datetime.strptime(ev["date"], "%Y-%m-%d")
        ax_a.axvline(ev_dt, color="#991b1b", ls="--", lw=1.1, alpha=0.85)
        y_pos = float(np.min(spx)) * (1.12 if idx_ev % 2 == 0 else 1.48)
        ax_a.text(
            ev_dt,
            y_pos,
            ev["name"].split()[0],
            color="#991b1b",
            fontsize=7.5,
            fontweight="bold",
            ha="right",
            va="bottom",
            rotation=90,
            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", alpha=0.82, edgecolor="none"),
        )

    lines_a, labels_a = ax_a.get_legend_handles_labels()
    lines_ar, labels_ar = ax_a_r.get_legend_handles_labels()
    ax_a.legend(lines_a + lines_ar, labels_a + labels_ar, loc="upper left", ncol=2, frameon=True, framealpha=0.88)
    ax_a.set_title("A. Real Financial Triad (S&P 500, VIX, BAA10Y) & Historical Crises")
    ax_a.xaxis.set_major_locator(mdates.YearLocator(4))
    ax_a.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax_a.grid(True, alpha=0.22)

    # --- Panel B: Walk-Forward Detector Scores Over Time ---
    ax_b = axes[0, 1]
    for _, ds_fa, de_fa in FALSE_ALARM_WINDOWS:
        ax_b.axvspan(
            datetime.strptime(ds_fa, "%Y-%m-%d"),
            datetime.strptime(de_fa, "%Y-%m-%d"),
            color="#f59e0b",
            alpha=0.14,
        )
    ax_b.plot(dates_dt, scores["ECIT_TAU"], color="#7c3aed", lw=1.05, alpha=0.9, label="ECIT_TAU (AX:TAU)")
    ax_b.plot(dates_dt, scores["ECIT_CAL"], color="#2563eb", lw=0.85, alpha=0.75, label="ECIT_CAL (calendar)")
    ax_b.plot(dates_dt, scores["CSD_COMBO"], color="#6b7280", lw=0.75, alpha=0.55, label="CSD_COMBO")
    ax_b.axhline(
        metrics["ECIT_TAU"]["calibrated_threshold"],
        color="#7c3aed",
        ls="--",
        lw=0.9,
        alpha=0.75,
        label=f"ECIT_TAU train thresh ({metrics['ECIT_TAU']['calibrated_threshold']:.2f})",
    )
    ax_b.axvline(train_dt, color="#4b5563", ls=":", lw=1.2)
    for ev in events:
        ax_b.axvline(datetime.strptime(ev["date"], "%Y-%m-%d"), color="#991b1b", ls="--", lw=1.0, alpha=0.8)
    ax_b.set_ylim(-0.03, 1.08)
    ax_b.set_ylabel("Causal Detector Score")
    ax_b.set_title("B. Strictly Causal Walk-Forward Scores (Train < 2010, Test >= 2010)")
    ax_b.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.88)
    ax_b.xaxis.set_major_locator(mdates.YearLocator(4))
    ax_b.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax_b.grid(True, alpha=0.22)

    # --- Panel C: AUROC (CI95) & FPR@80%TPR Across Detectors & Ablations ---
    ax_c = axes[1, 0]
    bar_labels = [
        "ECIT\nTAU",
        "ECIT\nCAL",
        "ECIT\nOR",
        "CSD\nAR1",
        "CSD\nVAR",
        "CSD\nCOMBO",
        "Shift\nE (CAL)",
        "Perm\n(CAL)",
        "Rev\n(CAL)",
    ]
    aurocs = [metrics[k]["auroc"] for k in DETECTOR_ORDER] + [
        plot_ctx["comp_shift"]["metrics"]["ECIT_CAL"]["auroc"],
        plot_ctx["comp_perm"]["metrics"]["ECIT_CAL"]["auroc"],
        plot_ctx["comp_rev"]["metrics"]["ECIT_CAL"]["auroc"],
    ]
    ci_los = [metrics[k]["auroc_ci95"][0] for k in DETECTOR_ORDER] + [
        plot_ctx["comp_shift"]["metrics"]["ECIT_CAL"]["auroc_ci95"][0],
        plot_ctx["comp_perm"]["metrics"]["ECIT_CAL"]["auroc_ci95"][0],
        plot_ctx["comp_rev"]["metrics"]["ECIT_CAL"]["auroc_ci95"][0],
    ]
    ci_his = [metrics[k]["auroc_ci95"][1] for k in DETECTOR_ORDER] + [
        plot_ctx["comp_shift"]["metrics"]["ECIT_CAL"]["auroc_ci95"][1],
        plot_ctx["comp_perm"]["metrics"]["ECIT_CAL"]["auroc_ci95"][1],
        plot_ctx["comp_rev"]["metrics"]["ECIT_CAL"]["auroc_ci95"][1],
    ]
    fprs = [metrics[k]["fpr_at_80_tpr"] for k in DETECTOR_ORDER] + [
        plot_ctx["comp_shift"]["metrics"]["ECIT_CAL"]["fpr_at_80_tpr"],
        plot_ctx["comp_perm"]["metrics"]["ECIT_CAL"]["fpr_at_80_tpr"],
        plot_ctx["comp_rev"]["metrics"]["ECIT_CAL"]["fpr_at_80_tpr"],
    ]

    x_pos = np.arange(len(bar_labels))
    width = 0.38
    yerr_lo = [max(0.0, a - lo) for a, lo in zip(aurocs, ci_los)]
    yerr_hi = [max(0.0, hi - a) for a, hi in zip(aurocs, ci_his)]

    ax_c.bar(
        x_pos - width / 2,
        aurocs,
        width=width,
        yerr=[yerr_lo, yerr_hi],
        capsize=2.5,
        color="#2563eb",
        alpha=0.85,
        label="AUROC (95% block-boot CI)",
    )
    ax_c.bar(
        x_pos + width / 2,
        fprs,
        width=width,
        color="#ef4444",
        alpha=0.78,
        label="FPR @ 80% TPR (lower better)",
    )
    ax_c.axhline(0.5, color="#6b7280", ls="--", lw=0.9, label="Chance (0.50)")
    ax_c.axvline(5.5, color="#111827", ls=":", lw=1.0)
    ax_c.text(5.65, 1.03, "Ablations", fontsize=8, fontweight="bold", color="#374151")
    ax_c.set_xticks(x_pos)
    ax_c.set_xticklabels(bar_labels, fontsize=7.8)
    ax_c.set_ylim(0.0, 1.12)
    ax_c.set_ylabel("Score / Rate")
    ax_c.set_title("C. Detector Duel & Mandatory Negative Ablations")
    ax_c.legend(loc="lower left", frameon=True, framealpha=0.90)
    ax_c.grid(True, axis="y", alpha=0.22)

    # --- Panel D: Relational Velocity v_rel(t) by Crisis & Window Sensitivity ---
    ax_d = axes[1, 1]
    vr = plot_ctx["v_rel_analysis"]
    c_names = ["Calm\nBase"] + [c["name"].replace(" ", "\n", 1) for c in vr["per_crisis"]]
    v_means = [vr["calm_v_rel_mean"]] + [c["v_rel_mean"] for c in vr["per_crisis"]]
    v_p95s = [vr["calm_v_rel_median"]] + [c["v_rel_p95"] for c in vr["per_crisis"]]
    w_means = [vr["calm_w_tau_mean"]] + [c["w_tau_mean"] for c in vr["per_crisis"]]

    xd = np.arange(len(c_names))
    wd = 0.34
    b1 = ax_d.bar(xd - wd / 2, v_means, width=wd, color="#7c3aed", alpha=0.88, label="Mean v_rel (pre-crisis)")
    b2 = ax_d.bar(xd + wd / 2, v_p95s, width=wd, color="#c084fc", alpha=0.82, label="p95 v_rel (calm: median)")
    ax_d.set_ylabel("Relational Speed v_rel(t)", color="#5b21b6")
    ax_d.tick_params(axis="y", labelcolor="#5b21b6")
    ax_d.set_ylim(0, max(v_p95s + v_means) * 1.42 if max(v_p95s + v_means) > 0 else 10.0)
    ax_d.set_xticks(xd)
    ax_d.set_xticklabels(c_names, fontsize=8)
    ax_d.grid(True, axis="y", alpha=0.22)

    ax_d_r = ax_d.twinx()
    l_w, = ax_d_r.plot(xd, w_means, color="#059669", marker="o", lw=1.8, ms=5.5, label="Mean adaptive W_tau (days)")
    ax_d_r.set_ylabel("Adaptive Window W_tau (trading days)", color="#059669")
    ax_d_r.tick_params(axis="y", labelcolor="#059669")
    ax_d_r.set_ylim(0, max(w_means) * 1.35 if max(w_means) > 0 else 100)

    # Annotate window sensitivity summary cleanly in top-left box
    ws = plot_ctx["window_sensitivity"]
    sens_lines = ["Window Sensitivity (ECIT_TAU / CAL AUROC):"]
    for wk, wv in ws.items():
        sens_lines.append(
            f"  {wk}: TAU={wv['ECIT_TAU']['auroc']:.3f}, CAL={wv['ECIT_CAL']['auroc']:.3f}, CSD={wv['CSD_COMBO']['auroc']:.3f}"
        )
    ax_d.text(
        0.02,
        0.97,
        "\n".join(sens_lines),
        transform=ax_d.transAxes,
        fontsize=7.3,
        va="top",
        ha="left",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#d1d5db", alpha=0.92),
    )

    h1, lb1 = ax_d.get_legend_handles_labels()
    h2, lb2 = ax_d_r.get_legend_handles_labels()
    ax_d.legend(h1 + h2, lb1 + lb2, loc="upper right", frameon=True, framealpha=0.90)
    ax_d.set_title("D. Relational Velocity v_rel(t) & Adaptive Window W_tau(t) per Crisis")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def print_summary(payload: Dict[str, Any]) -> None:
    v = payload["verdict_summary"]
    m = payload["detector_metrics"]
    print(
        f"EXP-39 ({payload['mode']}) completed in {payload['runtime_s_observed']:.3f} s | "
        f"N={payload['dataset']['n_rows_used']} ({payload['dataset']['date_start']}..{payload['dataset']['date_end']})"
    )
    print(
        f"  Strict causality: passed={payload['strict_causality']['passed']} "
        f"(max_abs_diff={payload['strict_causality']['max_abs_diff']})"
    )
    print("  Detector comparison:")
    for det in DETECTOR_ORDER:
        dm = m[det]
        ci = dm["auroc_ci95"]
        print(
            f"    {det:10s} | AUROC={dm['auroc']:.4f} [{ci[0]:.4f}, {ci[1]:.4f}] "
            f"| FPR@80%TPR={dm['fpr_at_80_tpr']:.4f} "
            f"| TestFPR={dm['test_fpr_calibrated']:.4f} "
            f"| MedLead={dm['median_lead_time']:.1f}d "
            f"({dm['events_detected']}/{dm['events_total']})"
        )
    abl1 = payload["ablations"]["ablation_1_and_to_or"]
    abl2 = payload["ablations"]["ablation_2_circular_shift_E"]
    abl3 = payload["ablations"]["ablation_3_surrogates"]
    print(
        f"  Ablations: AND->OR dAUROC={abl1['delta_auroc_and_minus_or']:+.4f}, "
        f"dFPR@80={abl1['delta_fpr_or_minus_and']:+.4f} | "
        f"Shift-E CAL AUROC={abl2['metrics']['ECIT_CAL']['auroc']:.4f} (dAR1={abl2['ar1_abs_diff']:.5f}) | "
        f"Perm CAL AUROC={abl3['permuted']['ECIT_CAL']['auroc']:.4f} | "
        f"Rev CAL AUROC={abl3['reversed']['ECIT_CAL']['auroc']:.4f}"
    )
    print(f"  Honest Verdict: {v['verdict']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-39: Real Financial Markets Critical-Point Benchmark.")
    parser.add_argument("--fast", action="store_true", help="Fast offline smoke run (< 3.0 s).")
    parser.add_argument("--seed", type=int, default=FROZEN_SEED, help="Deterministic RNG seed (default: 42).")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT, help="Output JSON path (full mode).")
    parser.add_argument("--fig-out", type=Path, default=DEFAULT_FIG_OUT, help="Output PNG path (full mode).")
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Re-run full benchmark and assert bit-for-bit SHA-256 parity against saved outlet JSON.",
    )
    args = parser.parse_args()

    payload, plot_ctx = run_experiment(fast=args.fast, seed=args.seed)
    print_summary(payload)

    if args.fast:
        if payload["runtime_s_observed"] >= 3.0:
            print(f"ERROR: --fast exceeded 3.0 s budget ({payload['runtime_s_observed']:.3f} s)", file=sys.stderr)
            sys.exit(1)
        return

    if args.check_parity:
        if not args.json_out.exists():
            print(f"ERROR: parity reference JSON not found: {args.json_out}", file=sys.stderr)
            sys.exit(1)
        saved = json.loads(args.json_out.read_text(encoding="utf-8"))
        sha_saved = canonical_payload_sha256(saved)
        sha_fresh = canonical_payload_sha256(payload)
        print(f"  Parity check: saved={sha_saved} fresh={sha_fresh}")
        if sha_saved != sha_fresh:
            print("ERROR: bit-for-bit SHA-256 parity FAILED!", file=sys.stderr)
            sys.exit(1)
        print("  Bit-for-bit SHA-256 parity PASSED.")
        return

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    generate_figure(plot_ctx, args.fig_out)
    sha_out = canonical_payload_sha256(payload)
    print(f"  Saved JSON: {args.json_out} (canonical SHA-256: {sha_out})")
    print(f"  Saved PNG : {args.fig_out}")


if __name__ == "__main__":
    main()
