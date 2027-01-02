#!/usr/bin/env python3
"""
ECIT Wave 9C — Experiment 49 (IDEA-052):
Schmitt Hysteresis and Sticky Agenda in Dynamic C_min(t) on Real U.S. Political
Approval (1985-2024) vs exp47 Zero-Hysteresis, Sticky-EMA, and Fair CSD Baselines.

Tests whether human agenda inertia — modeled causally via Schmitt trigger
hysteresis (Delta_schmitt, D_min) and, in parallel, continuous exponential
salience memory (Sticky-EMA) — eliminates the severe chattering observed in
exp47 (140/457 regime switches) over the EXACT frozen 1985-2024 real dataset
(`experiments/data/exp47_dynamic_cmin_political_real.json`), rescues AX:NZM and
AX:AIC continuity, and closes the gap to fair CSD baselines, while keeping the
frozen detector `experiments/ecit_critical_detector.py` 100% unmodified and
enforcing strict causality (`max_abs_diff == 0.0` across multiple cutoffs t_0).

Pre-registered primary configurations (fixed a priori, zero test optimization):
  - Schmitt Hysteresis primary : D_min = 6 months, Delta_schmitt = 0.75 bits
  - Sticky-EMA primary         : lambda = 0.85

Mandatory negative ablations:
  1. Multi-cutoff strict causality verification (t_0 in {60, 150, 240, 360})
  2. Random Sticky Control (200 seeds matching exact switch count & D_min)
  3. Circular Shift of E_t (Shifted Approval Decoy preserving AR(1))
  4. Static Single-Channel Controls (each of the 7 fixed channels + exp43 pair)

Usage:
  python experiments/exp49_hysteresis_cmin_political_real.py --fast
  python experiments/exp49_hysteresis_cmin_political_real.py
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

# Ensure sibling import of frozen detector works regardless of CWD
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import ecit_critical_detector as det  # noqa: E402


DATA_PATH = _THIS_DIR / "data" / "exp47_dynamic_cmin_political_real.json"
OUTLET_JSON = _REPO_ROOT / "outlet" / "exp49_hysteresis_cmin_political_real.json"
OUTLET_PNG = _REPO_ROOT / "outlet" / "exp49_hysteresis_cmin_political_real.png"

SEED = det.FROZEN_SEED  # 42
PRIMARY_WINDOW = 24
PRE_WINDOW = 12
POST_EXCLUSION = 6
COOLDOWN_MONTHS = PRE_WINDOW + POST_EXCLUSION  # 18
COLLAPSE_DROP_PP = 15.0
COLLAPSE_SUSTAIN_M = 3
TRAIN_END_IDX = 240  # 1985-01..2004-12 (240m) vs 2005-01..2024-12 (240m)
PRIMARY_FSW_MODE = "rolling"
PRIMARY_SCALE_MODE = "linear"

# Pre-registered primary hyperparameters (fixed a priori, never tuned on test)
PRIMARY_D_MIN = 6
PRIMARY_DELTA_SCHMITT = 0.75
PRIMARY_EMA_LAMBDA = 0.85

# Sensitivity grids (diagnostic only, not headline)
D_MIN_GRID: Tuple[int, ...] = (0, 3, 6, 12, 18)
DELTA_GRID: Tuple[float, ...] = (0.0, 0.25, 0.50, 0.75, 1.0, 1.5)
EMA_LAMBDA_GRID: Tuple[float, ...] = (0.70, 0.85, 0.92)

CHANNEL_LABELS: Dict[str, str] = {
    "cpi_yoy_pct": "CPI",
    "unrate_pct": "UNRATE",
    "umcsent": "UMCSENT",
    "dspic96_yoy_pct": "DSPIC96",
    "usepuindxm": "EPU",
    "gpr": "GPR",
    "incumbent_party_months": "PARTY_M",
}


def _clean_float(val: float | None, ndigits: int = 6) -> float | None:
    if val is None or not np.isfinite(val):
        return None
    return round(float(val), ndigits)


def load_frozen_dataset(path: Path = DATA_PATH) -> Dict[str, Any]:
    """Load frozen exp47 1985-2024 real political dataset and verify SHA-256."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    series = raw["series"]
    canonical = json.dumps(series, sort_keys=True, separators=(",", ":")).encode("utf-8")
    actual_sha = hashlib.sha256(canonical).hexdigest()
    expected_sha = raw["series_payload_sha256"]
    if actual_sha != expected_sha:
        raise ValueError(
            f"Dataset SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
        )
    return raw


def extract_approval_collapse_onsets(
    approval: np.ndarray,
    presidents: List[str],
    dates: List[str],
    drop_pp: float = COLLAPSE_DROP_PP,
    sustain_months: int = COLLAPSE_SUSTAIN_M,
    cooldown_months: int = COOLDOWN_MONTHS,
    train_end_idx: int = TRAIN_END_IDX,
) -> Tuple[List[int], List[Dict[str, Any]]]:
    """Exact pre-registered mechanical collapse onset rule from exp43/exp47."""
    n = int(approval.shape[0])
    events: List[int] = []
    episodes: List[Dict[str, Any]] = []
    cur_pres: str | None = None
    peak = -1e9
    last_ev = -10000

    for t in range(n):
        if presidents[t] != cur_pres:
            cur_pres = presidents[t]
            peak = float(approval[t])
        val = float(approval[t])
        if val > peak:
            peak = val
        dd = peak - val
        if dd >= drop_pp and (t - last_ev) >= cooldown_months:
            if t + sustain_months <= n and all(
                (peak - float(approval[t + k])) >= drop_pp for k in range(sustain_months)
            ):
                events.append(t)
                episodes.append(
                    {
                        "onset_index": int(t),
                        "onset_date": dates[t],
                        "president": cur_pres,
                        "incumbent_causal_peak_pct": round(peak, 2),
                        "onset_approval_pct": round(val, 2),
                        "drawdown_pp": round(dd, 2),
                        "split": "train" if t < train_end_idx else "test",
                    }
                )
                last_ev = t
                peak = val

    return events, episodes


def _pair_mi_with_target_bits(r_ab: float, r_ae: float, r_be: float) -> float:
    """
    Exact Gaussian-copula mutual information I((c_a, c_b); E) in bits
    (identical to exp47).
    """
    eps = 1e-12
    denom = max(eps, 1.0 - r_ab * r_ab + eps)
    d_diag = 1.0 + eps
    det3 = (
        d_diag * (d_diag * d_diag - r_be * r_be)
        - r_ab * (r_ab * d_diag - r_be * r_ae)
        + r_ae * (r_ab * r_be - d_diag * r_ae)
    )
    ratio = max(1e-300, det3 / denom)
    if ratio >= 1.0:
        return 0.0
    return float(max(0.0, -0.5 * math.log2(ratio)))


def compute_causal_pair_salience(
    pool_matrix: np.ndarray,
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    scale_mode: str = PRIMARY_SCALE_MODE,
) -> Dict[str, Any]:
    """
    Strictly causal preprocessing and 21-pair MI salience matrix S[t, p] in bits.
    Every entry S[t, p] uses ONLY observations <= t.
    """
    X_raw = np.asarray(pool_matrix, dtype=float)
    e_raw = np.asarray(E, dtype=float).ravel()
    n, n_ch = X_raw.shape
    if e_raw.shape[0] != n:
        raise ValueError(f"Length mismatch: pool has {n} rows, E has {e_raw.shape[0]}")
    if n_ch < 2:
        raise ValueError("Contextual pool C must have at least 2 channels")

    X_tilde = np.zeros_like(X_raw, dtype=float)
    for k in range(n_ch):
        X_tilde[:, k] = det.causal_standardize_1d(X_raw[:, k], scale_mode=scale_mode)
    e_tilde = det.causal_standardize_1d(e_raw, scale_mode=scale_mode)

    pairs: List[Tuple[int, int]] = list(itertools.combinations(range(n_ch), 2))
    n_pairs = len(pairs)
    salience_bits = np.zeros((n, n_pairs), dtype=float)

    warmup = int(window) - 1
    inv_w = 1.0 / float(window)

    for t in range(warmup, n):
        start = t - window + 1
        ze = det._fast_rank_normal_standardize(e_tilde[start : t + 1])
        e_var_pos = float(np.var(e_tilde[start : t + 1])) > 0.0
        z_ch = [
            det._fast_rank_normal_standardize(X_tilde[start : t + 1, k])
            for k in range(n_ch)
        ]
        ch_var_pos = [
            float(np.var(X_tilde[start : t + 1, k])) > 0.0
            for k in range(n_ch)
        ]
        r_ce = [
            float(np.clip(np.dot(z_ch[k], ze) * inv_w, -1.0, 1.0))
            if (e_var_pos and ch_var_pos[k])
            else 0.0
            for k in range(n_ch)
        ]
        for p_idx, (a, b) in enumerate(pairs):
            if e_var_pos and ch_var_pos[a] and ch_var_pos[b]:
                r_ab = float(np.clip(np.dot(z_ch[a], z_ch[b]) * inv_w, -1.0, 1.0))
                salience_bits[t, p_idx] = _pair_mi_with_target_bits(r_ab, r_ce[a], r_ce[b])
            else:
                salience_bits[t, p_idx] = 0.0

    return {
        "X_tilde": X_tilde,
        "e_tilde": e_tilde,
        "pairs": pairs,
        "salience_bits": salience_bits,
        "warmup_index": warmup,
    }


def select_hysteresis_cmin_from_salience(
    sal_bundle: Dict[str, Any],
    channel_names: Sequence[str],
    d_min: int = PRIMARY_D_MIN,
    delta_schmitt: float = PRIMARY_DELTA_SCHMITT,
) -> Dict[str, Any]:
    """
    Strictly causal Schmitt-hysteresis C_min(t) pair selector.

    Rules:
      - For t < warmup: fixed baseline pair (0, 1) (matches exp47).
      - At t == warmup: initialize active pair to maximizing pair (deterministic
        lexicographical tie-breaking) with dwell = 1.
      - For t > warmup: retain active pair c*(t-1) unless BOTH:
          (a) dwell >= d_min (active pair held for at least d_min consecutive months), AND
          (b) max_{j != c*(t-1)} S[t, j] > S[t, c*(t-1)] + delta_schmitt + 1e-15.
        When switching, switch to the highest-salience challenger j* and reset dwell = 1.
        When (d_min == 0, delta_schmitt == 0.0), this reproduces exp47 bit-for-bit.
    """
    X_tilde: np.ndarray = sal_bundle["X_tilde"]
    pairs: List[Tuple[int, int]] = sal_bundle["pairs"]
    salience_bits: np.ndarray = sal_bundle["salience_bits"]
    warmup: int = int(sal_bundle["warmup_index"])
    n = X_tilde.shape[0]
    n_pairs = len(pairs)

    selected_pair_indices = np.zeros(n, dtype=int)
    selected_pairs: List[Tuple[int, int]] = [(0, 1)] * n
    selected_mi_bits = np.zeros(n, dtype=float)
    I_hyst = np.zeros(n, dtype=float)
    C_hyst = np.zeros(n, dtype=float)

    cur_pidx = 0
    dwell = 0
    switches = 0
    switch_indices: List[int] = []
    dwell_lengths: List[int] = []

    for t in range(n):
        if t < warmup:
            cur_pidx = 0
            best_mi = 0.0
        elif t == warmup:
            row = salience_bits[t]
            best_p = 0
            best_mi = -1.0
            for p_idx in range(n_pairs):
                v = float(row[p_idx])
                if v > best_mi + 1e-15:
                    best_mi = v
                    best_p = p_idx
            cur_pidx = best_p
            dwell = 1
        else:
            row = salience_bits[t]
            cur_score = float(row[cur_pidx])
            # Best challenger j != cur_pidx (deterministic lexicographical tie-break)
            best_ch = -1
            best_ch_score = -1.0
            for p_idx in range(n_pairs):
                if p_idx == cur_pidx:
                    continue
                v = float(row[p_idx])
                if v > best_ch_score + 1e-15:
                    best_ch_score = v
                    best_ch = p_idx

            if (
                best_ch >= 0
                and dwell >= int(d_min)
                and best_ch_score > cur_score + float(delta_schmitt) + 1e-15
            ):
                dwell_lengths.append(dwell)
                cur_pidx = best_ch
                dwell = 1
                switches += 1
                switch_indices.append(t)
                best_mi = best_ch_score
            else:
                dwell += 1
                best_mi = cur_score

        a_star, b_star = pairs[cur_pidx]
        selected_pair_indices[t] = cur_pidx
        selected_pairs[t] = (a_star, b_star)
        selected_mi_bits[t] = max(0.0, best_mi)
        I_hyst[t] = X_tilde[t, a_star]
        C_hyst[t] = X_tilde[t, b_star]

    if n > warmup and dwell > 0:
        dwell_lengths.append(dwell)

    selected_pair_labels = [
        f"{CHANNEL_LABELS.get(channel_names[a], channel_names[a])}+"
        f"{CHANNEL_LABELS.get(channel_names[b], channel_names[b])}"
        for a, b in selected_pairs
    ]

    return {
        "I_hyst": I_hyst,
        "C_hyst": C_hyst,
        "selected_pair_indices": selected_pair_indices,
        "selected_pairs": selected_pairs,
        "selected_pair_labels": selected_pair_labels,
        "selected_mi_bits": selected_mi_bits,
        "warmup_index": warmup,
        "d_min": int(d_min),
        "delta_schmitt": float(delta_schmitt),
        "n_switches": int(switches),
        "switch_indices": switch_indices,
        "dwell_lengths": dwell_lengths,
    }


def select_sticky_ema_from_salience(
    sal_bundle: Dict[str, Any],
    lam: float = PRIMARY_EMA_LAMBDA,
) -> Dict[str, Any]:
    """
    Strictly causal continuous Sticky-EMA comparator over the exact same 21-pair
    MI salience scores S[t, p]:
      - Softmax weights p(t) = softmax(S[t, :]) (zero extra temperature tuning)
      - Exponential moving average: w(t) = lam * w(t-1) + (1 - lam) * p(t)
      - Causal convex combination of the 7 standardized channels:
          I_ema[t] = sum_{p=(a,b)} w_p(t) * X_tilde[t, a]
          C_ema[t] = sum_{p=(a,b)} w_p(t) * X_tilde[t, b]
    """
    X_tilde: np.ndarray = sal_bundle["X_tilde"]
    pairs: List[Tuple[int, int]] = sal_bundle["pairs"]
    salience_bits: np.ndarray = sal_bundle["salience_bits"]
    warmup: int = int(sal_bundle["warmup_index"])
    n = X_tilde.shape[0]
    n_pairs = len(pairs)

    a_idx = np.array([a for a, _ in pairs], dtype=int)
    b_idx = np.array([b for _, b in pairs], dtype=int)

    weights = np.zeros((n, n_pairs), dtype=float)
    I_ema = np.zeros(n, dtype=float)
    C_ema = np.zeros(n, dtype=float)
    eff_mi_bits = np.zeros(n, dtype=float)

    w_cur = np.zeros(n_pairs, dtype=float)
    w_cur[0] = 1.0  # matches exp47 warmup (0, 1)

    for t in range(n):
        if t < warmup:
            w_cur = np.zeros(n_pairs, dtype=float)
            w_cur[0] = 1.0
        else:
            row = salience_bits[t]
            shifted = row - float(np.max(row))
            exps = np.exp(shifted)
            p_t = exps / float(np.sum(exps))
            if t == warmup:
                w_cur = p_t
            else:
                w_cur = float(lam) * w_cur + (1.0 - float(lam)) * p_t
                # Re-normalize defensively to exact simplex sum == 1.0
                w_cur = w_cur / float(np.sum(w_cur))

        weights[t] = w_cur
        I_ema[t] = float(np.dot(w_cur, X_tilde[t, a_idx]))
        C_ema[t] = float(np.dot(w_cur, X_tilde[t, b_idx]))
        eff_mi_bits[t] = float(np.dot(w_cur, salience_bits[t]))

    # Effective weight turnover (mean L1 step size post-warmup)
    if n > warmup + 1:
        mean_l1_step = float(
            np.mean(np.sum(np.abs(weights[warmup + 1 :] - weights[warmup:-1]), axis=1))
        )
    else:
        mean_l1_step = 0.0

    return {
        "I_ema": I_ema,
        "C_ema": C_ema,
        "weights": weights,
        "eff_mi_bits": eff_mi_bits,
        "lambda": float(lam),
        "warmup_index": warmup,
        "mean_l1_weight_step": mean_l1_step,
    }


def compute_multivariate_csd_baselines(
    pool_matrix: np.ndarray,
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    scale_mode: str = PRIMARY_SCALE_MODE,
) -> Dict[str, np.ndarray]:
    """Strictly causal fair multivariate CSD baselines (identical to exp47)."""
    X_raw = np.asarray(pool_matrix, dtype=float)
    e_raw = np.asarray(E, dtype=float).ravel()
    full_raw = np.column_stack((X_raw, e_raw))
    n, d = full_raw.shape

    Z = np.zeros((n, d), dtype=float)
    for j in range(d):
        Z[:, j] = det.causal_standardize_1d(full_raw[:, j], scale_mode=scale_mode)

    warmup = int(window) - 1
    max_var = np.zeros(n, dtype=float)
    pca1_var = np.zeros(n, dtype=float)
    pca1_ar1 = np.zeros(n, dtype=float)

    for t in range(warmup, n):
        win = Z[t - window + 1 : t + 1, :]
        max_var[t] = float(np.max(np.var(win, axis=0)))

        prefix = Z[: t + 1, :]
        centered = prefix - np.mean(prefix, axis=0, keepdims=True)
        cov = (centered.T @ centered) / float(t + 1)
        _, eigvecs = np.linalg.eigh(cov)
        v1 = eigvecs[:, -1]
        max_idx = int(np.argmax(np.abs(v1)))
        if v1[max_idx] < 0.0:
            v1 = -v1
        proj = win @ v1
        pca1_var[t] = float(np.var(proj))
        pca1_ar1[t] = det._window_ar1(proj)

    return {
        "Multivar_Max_CSD_VAR": max_var,
        "PCA1_CSD_VAR": pca1_var,
        "PCA1_CSD_AR1": pca1_ar1,
        "warmup_index": warmup,
    }


def run_frozen_triad(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    n_surrogates: int = det.FROZEN_AIC_SURROGATES,
    seed: int = SEED,
    scale_mode: str = PRIMARY_SCALE_MODE,
    fsw_band_mode: str = PRIMARY_FSW_MODE,
) -> Dict[str, Any]:
    """Run unmodified frozen ECIT detector (TAU and CAL) on a triad."""
    tau = det.run_ecit_detector(
        I, C, E,
        window=window, clock="relational",
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode,
    )
    cal = det.run_ecit_detector(
        I, C, E,
        window=window, clock="calendar",
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode,
    )
    return {"tau": tau, "cal": cal, "warmup_index": int(cal["warmup_index"])}


def verify_strict_causality_multi_cutoff(
    pool_matrix: np.ndarray,
    channel_names: Sequence[str],
    E: np.ndarray,
    cutoffs: Sequence[int],
    d_min: int = PRIMARY_D_MIN,
    delta_schmitt: float = PRIMARY_DELTA_SCHMITT,
    ema_lambda: float = PRIMARY_EMA_LAMBDA,
    window: int = PRIMARY_WINDOW,
    n_surrogates: int = 16,
    seed: int = SEED,
) -> Dict[str, Any]:
    """
    Corrupt EVERY contextual channel + E for all t > t0 across multiple cutoffs t0
    and assert max_abs_diff == 0.0 and 0 pair mismatches for all t <= t0 across
    Schmitt hysteresis, Sticky-EMA, detector scores, and multivariate CSD baselines.
    """
    base_sal = compute_causal_pair_salience(pool_matrix, E, window=window)
    base_hyst = select_hysteresis_cmin_from_salience(
        base_sal, channel_names, d_min=d_min, delta_schmitt=delta_schmitt
    )
    base_ema = select_sticky_ema_from_salience(base_sal, lam=ema_lambda)
    base_hyst_det = run_frozen_triad(
        base_hyst["I_hyst"], base_hyst["C_hyst"], E,
        window=window, n_surrogates=n_surrogates, seed=seed,
    )
    base_ema_det = run_frozen_triad(
        base_ema["I_ema"], base_ema["C_ema"], E,
        window=window, n_surrogates=n_surrogates, seed=seed,
    )
    base_mv = compute_multivariate_csd_baselines(pool_matrix, E, window=window)

    per_cutoff: List[Dict[str, Any]] = []
    overall_max_diff = 0.0
    overall_pair_mismatches = 0

    for t0 in cutoffs:
        corrupted_pool = np.array(pool_matrix, dtype=float, copy=True)
        corrupted_E = np.array(E, dtype=float, copy=True)
        _, n_ch = corrupted_pool.shape
        for k in range(n_ch):
            sign = 1.0 if (k % 2 == 0) else -1.0
            corrupted_pool[t0 + 1 :, k] += sign * (1e5 + 1e3 * k)
        corrupted_E[t0 + 1 :] -= 1e5

        pert_sal = compute_causal_pair_salience(corrupted_pool, corrupted_E, window=window)
        pert_hyst = select_hysteresis_cmin_from_salience(
            pert_sal, channel_names, d_min=d_min, delta_schmitt=delta_schmitt
        )
        pert_ema = select_sticky_ema_from_salience(pert_sal, lam=ema_lambda)
        pert_hyst_det = run_frozen_triad(
            pert_hyst["I_hyst"], pert_hyst["C_hyst"], corrupted_E,
            window=window, n_surrogates=n_surrogates, seed=seed,
        )
        pert_ema_det = run_frozen_triad(
            pert_ema["I_ema"], pert_ema["C_ema"], corrupted_E,
            window=window, n_surrogates=n_surrogates, seed=seed,
        )
        pert_mv = compute_multivariate_csd_baselines(corrupted_pool, corrupted_E, window=window)

        c_diff = 0.0
        for a, b in (
            (base_hyst["I_hyst"], pert_hyst["I_hyst"]),
            (base_hyst["C_hyst"], pert_hyst["C_hyst"]),
            (base_hyst["selected_mi_bits"], pert_hyst["selected_mi_bits"]),
            (base_ema["I_ema"], pert_ema["I_ema"]),
            (base_ema["C_ema"], pert_ema["C_ema"]),
            (base_ema["weights"], pert_ema["weights"]),
            (base_hyst_det["tau"]["ax_mcg"], pert_hyst_det["tau"]["ax_mcg"]),
            (base_hyst_det["cal"]["ax_mcg"], pert_hyst_det["cal"]["ax_mcg"]),
            (base_ema_det["tau"]["ax_mcg"], pert_ema_det["tau"]["ax_mcg"]),
            (base_ema_det["cal"]["ax_mcg"], pert_ema_det["cal"]["ax_mcg"]),
            (base_mv["Multivar_Max_CSD_VAR"], pert_mv["Multivar_Max_CSD_VAR"]),
            (base_mv["PCA1_CSD_VAR"], pert_mv["PCA1_CSD_VAR"]),
        ):
            d = float(np.max(np.abs(a[: t0 + 1] - b[: t0 + 1])))
            c_diff = max(c_diff, d)

        pair_mm = sum(
            1
            for x, y in zip(
                base_hyst["selected_pairs"][: t0 + 1],
                pert_hyst["selected_pairs"][: t0 + 1],
            )
            if x != y
        )
        overall_max_diff = max(overall_max_diff, c_diff)
        overall_pair_mismatches += pair_mm
        per_cutoff.append(
            {
                "t0": int(t0),
                "passed": bool(c_diff == 0.0 and pair_mm == 0),
                "max_abs_diff": float(c_diff),
                "pair_mismatch_count": int(pair_mm),
            }
        )

    return {
        "passed": bool(overall_max_diff == 0.0 and overall_pair_mismatches == 0),
        "max_abs_diff": float(overall_max_diff),
        "pair_mismatch_count": int(overall_pair_mismatches),
        "cutoffs_tested": [int(c) for c in cutoffs],
        "per_cutoff": per_cutoff,
    }


def _summarize_metrics(m: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "auroc": _clean_float(m["auroc"], 6),
        "auroc_ci95": [_clean_float(m["auroc_ci95"][0], 6), _clean_float(m["auroc_ci95"][1], 6)],
        "fpr_at_80_tpr": _clean_float(m["fpr_at_80_tpr"], 6),
        "threshold_at_80_tpr": _clean_float(m["threshold_at_80_tpr"], 6),
        "train_end": int(m["train_end"]),
        "calibration_mode": str(m["calibration_mode"]),
        "calibrated_threshold": _clean_float(m["calibrated_threshold"], 6),
        "test_fpr_calibrated": _clean_float(m["test_fpr_calibrated"], 6),
        "test_tpr_calibrated": _clean_float(m["test_tpr_calibrated"], 6),
        "median_lead_time_months": _clean_float(m["median_lead_time"], 2),
        "events_detected": int(m["events_detected"]),
        "events_total": int(m["events_total"]),
        "n_eval_pos": int(m["n_eval_pos"]),
        "n_eval_neg": int(m["n_eval_neg"]),
    }


def _build_eval_labels(
    n: int,
    events: Sequence[int],
    warmup_index: int,
    pre_window: int = PRE_WINDOW,
    post_exclusion: int = POST_EXCLUSION,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build exact evaluation mask and binary labels matching ecit_critical_detector."""
    labels = np.full(n, -1, dtype=int)
    labels[warmup_index:] = 0
    for ev in events:
        if 0 <= ev < n:
            post_hi = min(n, ev + post_exclusion)
            labels[ev:post_hi] = -1
    for ev in events:
        if 0 <= ev < n:
            pre_lo = max(warmup_index, ev - pre_window)
            for idx in range(pre_lo, ev):
                if labels[idx] != -1:
                    labels[idx] = 1
    valid = labels >= 0
    return valid, labels


def paired_block_bootstrap_auroc_diff(
    score_a: np.ndarray,
    score_b: np.ndarray,
    events: Sequence[int],
    warmup_index: int,
    n_bootstrap: int = 500,
    block_size: int = 12,
    seed: int = SEED,
) -> Dict[str, Any]:
    """
    Paired moving-block bootstrap for delta_AUROC = AUROC(A) - AUROC(B) on exact
    evaluation indices, returning point estimate, 95% CI, and one-sided p-value
    P(delta <= 0).
    """
    valid, labels = _build_eval_labels(score_a.shape[0], events, warmup_index)
    sa = score_a[valid]
    sb = score_b[valid]
    yl = labels[valid]

    obs_a = det._compute_auroc(sa, yl)
    obs_b = det._compute_auroc(sb, yl)
    obs_diff = float(obs_a - obs_b)

    m = yl.shape[0]
    b = max(1, min(int(block_size), m))
    n_blocks = int(math.ceil(m / float(b)))
    max_start = max(1, m - b + 1)
    rng = np.random.default_rng(seed)

    diffs: List[float] = []
    for _ in range(int(n_bootstrap)):
        starts = rng.integers(0, max_start, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:m]
        yb = yl[idx]
        if int(np.sum(yb == 1)) == 0 or int(np.sum(yb == 0)) == 0:
            continue
        diffs.append(det._compute_auroc(sa[idx], yb) - det._compute_auroc(sb[idx], yb))

    if not diffs:
        return {
            "delta_auroc": _clean_float(obs_diff, 6),
            "ci95": [None, None],
            "p_value_one_sided_gt0": None,
            "n_valid_bootstraps": 0,
        }
    arr = np.asarray(diffs, dtype=float)
    lo, hi = np.percentile(arr, [2.5, 97.5])
    # One-sided test of H1: AUROC(A) > AUROC(B)
    p_val = float((int(np.sum(arr <= 0.0)) + 1) / float(arr.size + 1))
    return {
        "delta_auroc": _clean_float(obs_diff, 6),
        "ci95": [_clean_float(float(lo), 6), _clean_float(float(hi), 6)],
        "p_value_one_sided_gt0": _clean_float(p_val, 6),
        "n_valid_bootstraps": int(arr.size),
    }


def evaluate_half_split_auroc(
    scores: np.ndarray,
    events: Sequence[int],
    warmup_index: int,
    split_idx: int = TRAIN_END_IDX,
) -> Dict[str, Any]:
    """Evaluate strictly causal score AUROC separately on first half (1985-2004) vs second half (2005-2024)."""
    valid, labels = _build_eval_labels(scores.shape[0], events, warmup_index)
    idx_all = np.arange(scores.shape[0])
    m1 = valid & (idx_all < split_idx)
    m2 = valid & (idx_all >= split_idx)
    auc1 = det._compute_auroc(scores[m1], labels[m1]) if int(np.sum(labels[m1] == 1)) > 0 else float("nan")
    auc2 = det._compute_auroc(scores[m2], labels[m2]) if int(np.sum(labels[m2] == 1)) > 0 else float("nan")
    return {
        "first_half_1985_2004_auroc": _clean_float(auc1, 6),
        "second_half_2005_2024_auroc": _clean_float(auc2, 6),
        "half_gap_abs": _clean_float(abs(auc1 - auc2), 6) if (np.isfinite(auc1) and np.isfinite(auc2)) else None,
        "n_pos_first_half": int(np.sum(labels[m1] == 1)),
        "n_pos_second_half": int(np.sum(labels[m2] == 1)),
    }


def run_random_sticky_control(
    sal_bundle: Dict[str, Any],
    E: np.ndarray,
    events: Sequence[int],
    n_switches_target: int,
    d_min: int,
    n_seeds: int = 200,
    window: int = PRIMARY_WINDOW,
    n_surrogates: int = det.FROZEN_AIC_SURROGATES,
    seed: int = SEED,
) -> Dict[str, Any]:
    """
    Ablation 1 — Random Sticky Control:
    Generate `n_seeds` random pair trajectories with the EXACT same switch count
    `n_switches_target` and minimum dwell `d_min` as the primary Schmitt selector,
    choosing active pairs uniformly at random (no immediate repeat) without
    looking at salience. Run the frozen detector (TAU) on every trajectory.
    """
    X_tilde: np.ndarray = sal_bundle["X_tilde"]
    pairs: List[Tuple[int, int]] = sal_bundle["pairs"]
    warmup: int = int(sal_bundle["warmup_index"])
    n = X_tilde.shape[0]
    n_pairs = len(pairs)
    n_post = n - warmup
    valid, labels = _build_eval_labels(n, events, warmup)

    rng = np.random.default_rng(seed + 9001)
    tau_aurocs: List[float] = []
    nzm_aurocs: List[float] = []
    aic_aurocs: List[float] = []
    fsw_aurocs: List[float] = []

    k_sw = max(0, int(n_switches_target))
    eff_dmin = max(1, int(d_min))

    for s_idx in range(int(n_seeds)):
        # Sample k_sw switch offsets in [eff_dmin, n_post - eff_dmin] with min spacing eff_dmin
        # Stars-and-bars exact uniform sampling over valid compositions of n_post into (k_sw + 1) parts >= eff_dmin
        n_segs = k_sw + 1
        slack = n_post - n_segs * eff_dmin
        if slack < 0 or k_sw == 0:
            seg_lengths = [n_post]
        else:
            # Choose k_sw dividers in [0..slack] with replacement, sort, take differences
            cuts = np.sort(rng.integers(0, slack + 1, size=k_sw))
            prev = 0
            seg_lengths = []
            for c in cuts:
                seg_lengths.append(eff_dmin + int(c - prev))
                prev = int(c)
            seg_lengths.append(eff_dmin + int(slack - prev))

        # Assign uniformly random non-repeating pairs to each segment
        I_rand = np.zeros(n, dtype=float)
        C_rand = np.zeros(n, dtype=float)
        # Warmup uses (0, 1) just like exp47/exp49
        I_rand[:warmup] = X_tilde[:warmup, 0]
        C_rand[:warmup] = X_tilde[:warmup, 1]

        pos = warmup
        prev_p = -1
        for seg_len in seg_lengths:
            if prev_p < 0:
                p_idx = int(rng.integers(0, n_pairs))
            else:
                p_idx = int(rng.integers(0, n_pairs - 1))
                if p_idx >= prev_p:
                    p_idx += 1
            prev_p = p_idx
            a, b = pairs[p_idx]
            end_pos = min(n, pos + seg_len)
            I_rand[pos:end_pos] = X_tilde[pos:end_pos, a]
            C_rand[pos:end_pos] = X_tilde[pos:end_pos, b]
            pos = end_pos

        res_tau = det.run_ecit_detector(
            I_rand, C_rand, E,
            window=window, clock="relational",
            n_surrogates=n_surrogates, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        tau_aurocs.append(det._compute_auroc(res_tau["ax_mcg"][valid], labels[valid]))
        nzm_aurocs.append(det._compute_auroc(res_tau["ax_nzm"][valid], labels[valid]))
        aic_aurocs.append(det._compute_auroc(res_tau["ax_aic_bits"][valid], labels[valid]))
        fsw_aurocs.append(det._compute_auroc(res_tau["ax_fsw"][valid], labels[valid]))

    arr_tau = np.asarray(tau_aurocs, dtype=float)
    arr_nzm = np.asarray(nzm_aurocs, dtype=float)
    arr_aic = np.asarray(aic_aurocs, dtype=float)
    arr_fsw = np.asarray(fsw_aurocs, dtype=float)

    return {
        "n_seeds": int(n_seeds),
        "matched_switches": int(k_sw),
        "matched_d_min": int(d_min),
        "tau_auroc_mean": _clean_float(float(np.mean(arr_tau)), 6),
        "tau_auroc_std": _clean_float(float(np.std(arr_tau)), 6),
        "tau_auroc_median": _clean_float(float(np.median(arr_tau)), 6),
        "tau_auroc_p05": _clean_float(float(np.percentile(arr_tau, 5)), 6),
        "tau_auroc_p95": _clean_float(float(np.percentile(arr_tau, 95)), 6),
        "ax_nzm_mean": _clean_float(float(np.mean(arr_nzm)), 6),
        "ax_aic_bits_mean": _clean_float(float(np.mean(arr_aic)), 6),
        "ax_fsw_mean": _clean_float(float(np.mean(arr_fsw)), 6),
        "_raw_tau_aurocs": arr_tau,
    }


def make_diagnostic_figure(
    dates: List[str],
    approval: np.ndarray,
    episodes: List[Dict[str, Any]],
    exp47_sel: Dict[str, Any],
    hyst_sel: Dict[str, Any],
    grid_rows: List[Dict[str, Any]],
    metrics: Dict[str, Dict[str, Any]],
    rand_ctrl: Dict[str, Any],
    shift_tau_auc: float,
    best_static_ch_name: str,
    best_static_ch_auc: float,
    half_stability: Dict[str, Dict[str, Any]],
    verdict: str,
    out_path: Path = OUTLET_PNG,
) -> None:
    """Generate 4-panel publication-grade diagnostic figure with zero text overlaps."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    years = np.array([int(d[:4]) + (int(d[5:7]) - 0.5) / 12.0 for d in dates])
    split_year = years[TRAIN_END_IDX]
    warmup = int(hyst_sel["warmup_index"])

    plt.rcParams.update({"font.size": 8.6, "axes.titlesize": 9.8, "axes.labelsize": 8.6})
    fig, axes = plt.subplots(2, 2, figsize=(15.6, 10.0), dpi=160)
    fig.subplots_adjust(left=0.06, right=0.97, top=0.90, bottom=0.09, wspace=0.24, hspace=0.38)

    # ------------------------------------------------------------------
    # Panel A: 1985-2024 Timeline — Schmitt Primary vs exp47 Chattering
    # ------------------------------------------------------------------
    ax = axes[0, 0]
    ax.plot(years, approval, color="#1b2631", linewidth=1.25, label="Presidential Approval (%)")
    ax.axvline(split_year, color="#1f618d", linestyle="--", linewidth=1.1, label="Half Split (2005)")
    for ep in episodes:
        yr = years[ep["onset_index"]]
        col = "#c0392b" if ep["split"] == "test" else "#d35400"
        ax.axvline(yr, color=col, alpha=0.25, linewidth=1.0)
        ax.scatter([yr], [approval[ep["onset_index"]]], color=col, s=22, zorder=5)

    # Bottom two strips: lower = exp47 (140 switches), upper = Schmitt primary
    all_labels_union = Counter(hyst_sel["selected_pair_labels"][warmup:]) + Counter(
        exp47_sel["selected_pair_labels"][warmup:]
    )
    top_pairs = [p for p, _ in all_labels_union.most_common(6)]
    palette = ["#8e44ad", "#16a085", "#2980b9", "#e67e22", "#c0392b", "#27ae60", "#bdc3c7"]
    p2i = {p: i for i, p in enumerate(top_pairs)}

    lbl_47 = exp47_sel["selected_pair_labels"]
    lbl_hy = hyst_sel["selected_pair_labels"]
    for t in range(warmup, len(years) - 1):
        c47 = palette[p2i.get(lbl_47[t], 6)]
        chy = palette[p2i.get(lbl_hy[t], 6)]
        ax.axvspan(years[t], years[t + 1], ymin=0.00, ymax=0.08, color=c47, alpha=0.88, lw=0)
        ax.axvspan(years[t], years[t + 1], ymin=0.10, ymax=0.18, color=chy, alpha=0.92, lw=0)

    ax.text(1985.4, 17.5, f"exp47 ({exp47_sel['n_switches']} sw)", fontsize=6.9, color="#1b2631",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", alpha=0.82, edgecolor="none"))
    ax.text(1985.4, 25.5, f"Schmitt ({hyst_sel['n_switches']} sw)", fontsize=6.9, color="#1b2631",
            bbox=dict(boxstyle="round,pad=0.15", facecolor="white", alpha=0.82, edgecolor="none"))

    handles, _ = ax.get_legend_handles_labels()
    for i, p in enumerate(top_pairs[:4]):
        handles.append(Patch(facecolor=palette[i], label=p))
    handles.append(Patch(facecolor=palette[6], label="Other pairs"))

    ax.set_xlim(1985, 2025.5)
    ax.set_ylim(12, 98)
    ax.set_title("A. Active C_min(t) Regime: Schmitt (D=6, Δ=0.75) vs exp47 Chattering")
    ax.set_xlabel("Year")
    ax.set_ylabel("Approval (%)")
    ax.legend(handles=handles, loc="upper right", ncol=2, fontsize=6.7, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    # ------------------------------------------------------------------
    # Panel B: Sensitivity Surface (D_min, Delta_schmitt) Heatmap + Switches
    # ------------------------------------------------------------------
    ax = axes[0, 1]
    mat_auc = np.zeros((len(D_MIN_GRID), len(DELTA_GRID)), dtype=float)
    mat_sw = np.zeros((len(D_MIN_GRID), len(DELTA_GRID)), dtype=int)
    mat_nzm = np.zeros((len(D_MIN_GRID), len(DELTA_GRID)), dtype=float)
    for r in grid_rows:
        i = D_MIN_GRID.index(r["d_min"])
        j = DELTA_GRID.index(r["delta_schmitt"])
        mat_auc[i, j] = r["ECIT_HystCmin_TAU_auroc"]
        mat_sw[i, j] = r["n_switches"]
        mat_nzm[i, j] = r["ax_nzm_auroc"]

    im = ax.imshow(mat_auc, aspect="auto", cmap="viridis", vmin=0.45, vmax=0.80, origin="lower")
    cbar = fig.colorbar(im, ax=ax, pad=0.02, fraction=0.046)
    cbar.set_label("HystCmin_TAU AUROC", fontsize=8.0)

    for i in range(len(D_MIN_GRID)):
        for j in range(len(DELTA_GRID)):
            v_auc = mat_auc[i, j]
            v_sw = mat_sw[i, j]
            v_nzm = mat_nzm[i, j]
            txt_col = "white" if v_auc < 0.64 else "#111111"
            ax.text(
                j, i, f"{v_auc:.3f}\n{v_sw}sw\nnzm:{v_nzm:.2f}",
                ha="center", va="center", fontsize=6.5, color=txt_col, fontweight="bold"
                if (D_MIN_GRID[i] == PRIMARY_D_MIN and DELTA_GRID[j] == PRIMARY_DELTA_SCHMITT)
                else "normal",
            )
    # Highlight primary pre-registered cell
    pi = D_MIN_GRID.index(PRIMARY_D_MIN)
    pj = DELTA_GRID.index(PRIMARY_DELTA_SCHMITT)
    rect = plt.Rectangle((pj - 0.48, pi - 0.48), 0.96, 0.96, fill=False, edgecolor="#e74c3c", linewidth=2.2)
    ax.add_patch(rect)

    ax.set_xticks(range(len(DELTA_GRID)))
    ax.set_xticklabels([f"{d:.2f}" for d in DELTA_GRID])
    ax.set_yticks(range(len(D_MIN_GRID)))
    ax.set_yticklabels([str(d) for d in D_MIN_GRID])
    ax.set_xlabel("Schmitt Margin Δ_schmitt (bits)")
    ax.set_ylabel("Minimum Dwell D_min (months)")
    ax.set_title("B. Sensitivity Surface: AUROC, Switches & ax_nzm (Red = Primary)")

    # ------------------------------------------------------------------
    # Panel C: AUROC & TestFPR Comparison vs Baselines & Ablations
    # ------------------------------------------------------------------
    ax = axes[1, 0]
    items = [
        ("exp47\n(0-Hyst)", metrics["exp47_DynCmin_TAU"]["auroc"],
         metrics["exp47_DynCmin_TAU"]["auroc_ci95"], metrics["exp47_DynCmin_TAU"]["test_fpr_calibrated"], "#95a5a6"),
        ("Schmitt\nTAU*", metrics["ECIT_HystCmin_TAU"]["auroc"],
         metrics["ECIT_HystCmin_TAU"]["auroc_ci95"], metrics["ECIT_HystCmin_TAU"]["test_fpr_calibrated"], "#8e44ad"),
        ("StickyEMA\nTAU*", metrics["ECIT_StickyEMA_TAU"]["auroc"],
         metrics["ECIT_StickyEMA_TAU"]["auroc_ci95"], metrics["ECIT_StickyEMA_TAU"]["test_fpr_calibrated"], "#16a085"),
        ("MV_Max\nCSD_VAR", metrics["Multivar_Max_CSD_VAR"]["auroc"],
         metrics["Multivar_Max_CSD_VAR"]["auroc_ci95"], metrics["Multivar_Max_CSD_VAR"]["test_fpr_calibrated"], "#2980b9"),
        ("PCA1\nCSD_VAR", metrics["PCA1_CSD_VAR"]["auroc"],
         metrics["PCA1_CSD_VAR"]["auroc_ci95"], metrics["PCA1_CSD_VAR"]["test_fpr_calibrated"], "#5499c7"),
        ("Univ\nCSD_VAR", metrics["CSD_VAR"]["auroc"],
         metrics["CSD_VAR"]["auroc_ci95"], metrics["CSD_VAR"]["test_fpr_calibrated"], "#34495e"),
        ("Abl:Rand\nSticky", rand_ctrl["tau_auroc_mean"],
         [rand_ctrl["tau_auroc_mean"] - rand_ctrl["tau_auroc_std"],
          rand_ctrl["tau_auroc_mean"] + rand_ctrl["tau_auroc_std"]], None, "#e67e22"),
        ("Abl:Shift\nE_t", shift_tau_auc, None, None, "#c0392b"),
        (f"Best1Ch\n({best_static_ch_name})", best_static_ch_auc, None, None, "#7f8c8d"),
    ]
    x_pos = np.arange(len(items))
    vals = [it[1] for it in items]
    cols = [it[4] for it in items]
    bars = ax.bar(x_pos, vals, color=cols, alpha=0.88, edgecolor="#2c3e50", linewidth=0.6)

    for idx_b, it in enumerate(items):
        v = it[1]
        ci = it[2]
        tfpr = it[3]
        top_y = v
        if ci is not None and ci[0] is not None and ci[1] is not None:
            lo_err = max(0.0, v - ci[0])
            hi_err = max(0.0, ci[1] - v)
            ax.errorbar([idx_b], [v], yerr=[[lo_err], [hi_err]], fmt="none", ecolor="#2c3e50", elinewidth=0.9, capsize=2.5)
            top_y = v + hi_err
        lbl_str = f"{v:.3f}" if tfpr is None else f"{v:.3f}\nFPR:{tfpr:.2f}"
        ax.text(idx_b, min(1.02, top_y + 0.015), lbl_str, ha="center", va="bottom", fontsize=6.5)

    ax.axhline(0.50, color="#2c3e50", linestyle="--", linewidth=0.9, label="Chance (0.50)")
    ax.set_xticks(x_pos)
    ax.set_xticklabels([it[0] for it in items], fontsize=7.2)
    ax.set_ylim(0.25, 1.12)
    ax.set_ylabel("Pre-Collapse AUROC")
    ax.set_title("C. Primary Benchmark, Baselines & Ablations (*Pre-Registered)")
    ax.legend(loc="upper left", fontsize=7.5, frameon=True)
    ax.grid(axis="y", alpha=0.25)

    # ------------------------------------------------------------------
    # Panel D: AX:TAU vs AX:CAL & First-Half vs Second-Half Stability
    # ------------------------------------------------------------------
    ax = axes[1, 1]
    groups = [
        ("exp47\n0-Hyst", metrics["exp47_DynCmin_TAU"]["auroc"], metrics["exp47_DynCmin_CAL"]["auroc"],
         half_stability["exp47_DynCmin_TAU"]["first_half_1985_2004_auroc"],
         half_stability["exp47_DynCmin_TAU"]["second_half_2005_2024_auroc"]),
        ("Schmitt\n(D=6,Δ=.75)", metrics["ECIT_HystCmin_TAU"]["auroc"], metrics["ECIT_HystCmin_CAL"]["auroc"],
         half_stability["ECIT_HystCmin_TAU"]["first_half_1985_2004_auroc"],
         half_stability["ECIT_HystCmin_TAU"]["second_half_2005_2024_auroc"]),
        ("StickyEMA\n(λ=0.85)", metrics["ECIT_StickyEMA_TAU"]["auroc"], metrics["ECIT_StickyEMA_CAL"]["auroc"],
         half_stability["ECIT_StickyEMA_TAU"]["first_half_1985_2004_auroc"],
         half_stability["ECIT_StickyEMA_TAU"]["second_half_2005_2024_auroc"]),
        ("MV_Max\nCSD_VAR", metrics["Multivar_Max_CSD_VAR"]["auroc"], None,
         half_stability["Multivar_Max_CSD_VAR"]["first_half_1985_2004_auroc"],
         half_stability["Multivar_Max_CSD_VAR"]["second_half_2005_2024_auroc"]),
        ("Univ\nCSD_VAR", metrics["CSD_VAR"]["auroc"], None,
         half_stability["CSD_VAR"]["first_half_1985_2004_auroc"],
         half_stability["CSD_VAR"]["second_half_2005_2024_auroc"]),
    ]
    xg = np.arange(len(groups))
    w_bar = 0.20

    tau_v = [g[1] for g in groups]
    cal_v = [g[2] if g[2] is not None else 0.0 for g in groups]
    h1_v = [g[3] if g[3] is not None else 0.0 for g in groups]
    h2_v = [g[4] if g[4] is not None else 0.0 for g in groups]

    b1 = ax.bar(xg - 1.5 * w_bar, tau_v, width=w_bar, color="#8e44ad", alpha=0.88, label="Full TAU (or CSD)")
    b2 = ax.bar(xg[:3] - 0.5 * w_bar, cal_v[:3], width=w_bar, color="#af7ac5", alpha=0.85, label="Full CAL")
    b3 = ax.bar(xg + 0.5 * w_bar, h1_v, width=w_bar, color="#2980b9", alpha=0.85, label="1st Half (1985–2004)")
    b4 = ax.bar(xg + 1.5 * w_bar, h2_v, width=w_bar, color="#16a085", alpha=0.85, label="2nd Half (2005–2024)")

    for bars_grp in (b1, b2, b3, b4):
        for bar in bars_grp:
            h = bar.get_height()
            if h > 0.01:
                ax.text(bar.get_x() + bar.get_width() / 2.0, h + 0.012, f"{h:.2f}",
                        ha="center", va="bottom", fontsize=6.2, rotation=90)

    ax.axhline(0.50, color="#2c3e50", linestyle="--", linewidth=0.9)
    ax.set_xticks(xg)
    ax.set_xticklabels([g[0] for g in groups], fontsize=7.6)
    ax.set_ylim(0.25, 1.08)
    ax.set_ylabel("AUROC")
    ax.set_title("D. Relational Clock (TAU vs CAL) & Half-Period Stability")
    ax.legend(loc="upper left", ncol=2, fontsize=7.1, frameon=True, framealpha=0.92)
    ax.grid(axis="y", alpha=0.25)

    fig.suptitle(
        f"ECIT Wave 9C (exp49 / IDEA-052): Schmitt Hysteresis & Sticky-EMA in Dynamic C_min(t) (1985–2024) — Verdict: {verdict}",
        fontsize=11.3,
        fontweight="bold",
        y=0.965,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_benchmark(fast: bool = False) -> Dict[str, Any]:
    raw = load_frozen_dataset(DATA_PATH)
    s = raw["series"]
    dates: List[str] = s["dates"]
    presidents: List[str] = s["presidents"]
    channel_names: List[str] = list(raw["context_pool_channels"])
    E = np.asarray(s["approval_pct"], dtype=float)
    pool_matrix = np.column_stack([np.asarray(s[ch], dtype=float) for ch in channel_names])

    if fast:
        # Compact offline prefix for reliable < 1.8 s CI gate
        n_use = 96
        dates = dates[:n_use]
        presidents = presidents[:n_use]
        E = E[:n_use]
        pool_matrix = pool_matrix[:n_use, :]

    events, episodes = extract_approval_collapse_onsets(
        E, presidents, dates,
        drop_pp=COLLAPSE_DROP_PP,
        sustain_months=COLLAPSE_SUSTAIN_M,
        cooldown_months=COOLDOWN_MONTHS,
        train_end_idx=min(TRAIN_END_IDX, E.shape[0] - 1),
    )

    n_surr = 2 if fast else det.FROZEN_AIC_SURROGATES
    n_boot = 8 if fast else 500
    n_rand_seeds = 2 if fast else 200
    caus_cutoffs = (32,) if fast else (60, 150, 240, 360)
    caus_len = 44 if fast else E.shape[0]

    # 1. Multi-cutoff strict causality verification
    causality = verify_strict_causality_multi_cutoff(
        pool_matrix[:caus_len],
        channel_names,
        E[:caus_len],
        cutoffs=caus_cutoffs,
        d_min=PRIMARY_D_MIN,
        delta_schmitt=PRIMARY_DELTA_SCHMITT,
        ema_lambda=PRIMARY_EMA_LAMBDA,
        window=PRIMARY_WINDOW,
        n_surrogates=2 if fast else 16,
        seed=SEED,
    )
    assert causality["passed"], f"Strict causality failed: {causality}"

    # 2. Precompute strictly causal 21-pair MI salience matrix (shared by exp47, Schmitt, Sticky-EMA)
    sal_bundle = compute_causal_pair_salience(
        pool_matrix, E, window=PRIMARY_WINDOW, scale_mode=PRIMARY_SCALE_MODE
    )
    warmup = int(sal_bundle["warmup_index"])
    train_end_eff = min(TRAIN_END_IDX, E.shape[0] - 1)

    # Cache frozen detector runs keyed by exact pair trajectory tuple to avoid redundant compute
    _det_cache: Dict[Tuple[int, ...], Dict[str, Any]] = {}

    def _run_cached_hyst(sel_obj: Dict[str, Any]) -> Dict[str, Any]:
        key = tuple(int(x) for x in sel_obj["selected_pair_indices"])
        if key not in _det_cache:
            _det_cache[key] = run_frozen_triad(
                sel_obj["I_hyst"], sel_obj["C_hyst"], E,
                window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
                scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
            )
        return _det_cache[key]

    # 3. Baseline exp47 zero-hysteresis (D_min=0, Delta=0.0) & Primary Schmitt (D_min=6, Delta=0.75)
    exp47_sel = select_hysteresis_cmin_from_salience(sal_bundle, channel_names, d_min=0, delta_schmitt=0.0)
    exp47_det = _run_cached_hyst(exp47_sel)

    hyst_sel = select_hysteresis_cmin_from_salience(
        sal_bundle, channel_names, d_min=PRIMARY_D_MIN, delta_schmitt=PRIMARY_DELTA_SCHMITT
    )
    hyst_det = _run_cached_hyst(hyst_sel)

    # 4. Sticky-EMA comparator (lambda in {0.70, 0.85, 0.92}; primary = 0.85)
    ema_sweep: Dict[str, Dict[str, Any]] = {}
    ema_primary_sel: Dict[str, Any] = {}
    ema_primary_det: Dict[str, Any] = {}
    lambdas_to_run = (PRIMARY_EMA_LAMBDA,) if fast else EMA_LAMBDA_GRID
    valid_mask, eval_labels = _build_eval_labels(E.shape[0], events, warmup)

    for lam in lambdas_to_run:
        e_sel = select_sticky_ema_from_salience(sal_bundle, lam=lam)
        e_det = run_frozen_triad(
            e_sel["I_ema"], e_sel["C_ema"], E,
            window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        ev_tau = det.evaluate_critical_events(
            e_det["tau"]["ax_mcg"], event_indices=events, pre_window=PRE_WINDOW,
            warmup_index=warmup, post_exclusion=POST_EXCLUSION, train_end=train_end_eff,
            n_bootstrap=n_boot, block_size=12, seed=SEED,
        )
        ev_cal = det.evaluate_critical_events(
            e_det["cal"]["ax_mcg"], event_indices=events, pre_window=PRE_WINDOW,
            warmup_index=warmup, post_exclusion=POST_EXCLUSION, train_end=train_end_eff,
            n_bootstrap=n_boot, block_size=12, seed=SEED,
        )
        ema_sweep[f"lambda_{lam:.2f}"] = {
            "lambda": float(lam),
            "mean_l1_weight_step": _clean_float(e_sel["mean_l1_weight_step"], 6),
            "ECIT_StickyEMA_TAU": _summarize_metrics(ev_tau),
            "ECIT_StickyEMA_CAL": _summarize_metrics(ev_cal),
            "ax_nzm_auroc": _clean_float(det._compute_auroc(e_det["tau"]["ax_nzm"][valid_mask], eval_labels[valid_mask]), 6),
            "ax_aic_bits_auroc": _clean_float(det._compute_auroc(e_det["tau"]["ax_aic_bits"][valid_mask], eval_labels[valid_mask]), 6),
            "ax_fsw_auroc": _clean_float(det._compute_auroc(e_det["tau"]["ax_fsw"][valid_mask], eval_labels[valid_mask]), 6),
        }
        if abs(lam - PRIMARY_EMA_LAMBDA) < 1e-9:
            ema_primary_sel = e_sel
            ema_primary_det = e_det

    # 5. Fair CSD baselines (exact match with exp47)
    mv_bundle = compute_multivariate_csd_baselines(
        pool_matrix, E, window=PRIMARY_WINDOW, scale_mode=PRIMARY_SCALE_MODE
    )
    univ_csd = det.compute_classical_csd_baselines(
        E, window=PRIMARY_WINDOW, scale_mode=PRIMARY_SCALE_MODE
    )

    score_map: Dict[str, np.ndarray] = {
        "exp47_DynCmin_TAU": exp47_det["tau"]["ax_mcg"],
        "exp47_DynCmin_CAL": exp47_det["cal"]["ax_mcg"],
        "ECIT_HystCmin_TAU": hyst_det["tau"]["ax_mcg"],
        "ECIT_HystCmin_CAL": hyst_det["cal"]["ax_mcg"],
        "ECIT_HystCmin_OR": hyst_det["cal"]["ecit_or"],
        "ECIT_StickyEMA_TAU": ema_primary_det["tau"]["ax_mcg"],
        "ECIT_StickyEMA_CAL": ema_primary_det["cal"]["ax_mcg"],
        "Multivar_Max_CSD_VAR": mv_bundle["Multivar_Max_CSD_VAR"],
        "PCA1_CSD_VAR": mv_bundle["PCA1_CSD_VAR"],
        "CSD_VAR": univ_csd["CSD_VAR"],
    }
    metrics: Dict[str, Dict[str, Any]] = {}
    for name, arr in score_map.items():
        metrics[name] = det.evaluate_critical_events(
            arr, event_indices=events, pre_window=PRE_WINDOW,
            warmup_index=warmup, post_exclusion=POST_EXCLUSION,
            train_end=train_end_eff, n_bootstrap=n_boot, block_size=12, seed=SEED,
        )

    # Signal breakdown for primary Schmitt vs exp47 vs Sticky-EMA
    def _sig_breakdown(bundle: Dict[str, Any]) -> Dict[str, Any]:
        out_s: Dict[str, Any] = {}
        for clk_name, clk_key in (("tau", "tau"), ("cal", "cal")):
            b = bundle[clk_key]
            out_s[clk_name] = {
                sig_k: _clean_float(det._compute_auroc(b[sig_k][valid_mask], eval_labels[valid_mask]), 6)
                for sig_k in ("ax_nzm", "ax_aic_bits", "ax_aic_excess", "ax_fsw", "fragility_n_tilde", "trigger_sigma", "v_rel")
            }
        return out_s

    signal_breakdown = {
        "exp47_zero_hysteresis": _sig_breakdown(exp47_det),
        "schmitt_primary": _sig_breakdown(hyst_det),
        "sticky_ema_primary": _sig_breakdown(ema_primary_det),
    }

    # 6. Sensitivity Surface (D_min x Delta_schmitt) — full grid in full mode, 4 corners in --fast
    grid_rows: List[Dict[str, Any]] = []
    d_grid = (0, PRIMARY_D_MIN) if fast else D_MIN_GRID
    delta_grid = (0.0, PRIMARY_DELTA_SCHMITT) if fast else DELTA_GRID
    for d_val in d_grid:
        for del_val in delta_grid:
            g_sel = select_hysteresis_cmin_from_salience(
                sal_bundle, channel_names, d_min=d_val, delta_schmitt=del_val
            )
            g_det = _run_cached_hyst(g_sel)
            g_tau_ev = det.evaluate_critical_events(
                g_det["tau"]["ax_mcg"], event_indices=events, pre_window=PRE_WINDOW,
                warmup_index=warmup, post_exclusion=POST_EXCLUSION, train_end=train_end_eff,
                n_bootstrap=10, block_size=12, seed=SEED,
            )
            g_cal_ev = det.evaluate_critical_events(
                g_det["cal"]["ax_mcg"], event_indices=events, pre_window=PRE_WINDOW,
                warmup_index=warmup, post_exclusion=POST_EXCLUSION, train_end=train_end_eff,
                n_bootstrap=10, block_size=12, seed=SEED,
            )
            sw_red = (
                (exp47_sel["n_switches"] - g_sel["n_switches"]) / float(max(1, exp47_sel["n_switches"]))
            )
            grid_rows.append(
                {
                    "d_min": int(d_val),
                    "delta_schmitt": float(del_val),
                    "n_switches": int(g_sel["n_switches"]),
                    "switch_reduction_frac": _clean_float(sw_red, 6),
                    "n_unique_pairs": int(len(set(g_sel["selected_pair_labels"][warmup:]))),
                    "ax_nzm_auroc": _clean_float(det._compute_auroc(g_det["tau"]["ax_nzm"][valid_mask], eval_labels[valid_mask]), 6),
                    "ax_aic_bits_auroc": _clean_float(det._compute_auroc(g_det["tau"]["ax_aic_bits"][valid_mask], eval_labels[valid_mask]), 6),
                    "ax_fsw_auroc": _clean_float(det._compute_auroc(g_det["tau"]["ax_fsw"][valid_mask], eval_labels[valid_mask]), 6),
                    "ECIT_HystCmin_TAU_auroc": _clean_float(g_tau_ev["auroc"], 6),
                    "ECIT_HystCmin_CAL_auroc": _clean_float(g_cal_ev["auroc"], 6),
                    "test_fpr_calibrated_tau": _clean_float(g_tau_ev["test_fpr_calibrated"], 6),
                }
            )

    # 7. Two-Half Temporal Stability (1985-2004 vs 2005-2024)
    half_stability: Dict[str, Dict[str, Any]] = {}
    for k in (
        "exp47_DynCmin_TAU",
        "ECIT_HystCmin_TAU",
        "ECIT_HystCmin_CAL",
        "ECIT_StickyEMA_TAU",
        "Multivar_Max_CSD_VAR",
        "PCA1_CSD_VAR",
        "CSD_VAR",
    ):
        half_stability[k] = evaluate_half_split_auroc(
            score_map[k], events=events, warmup_index=warmup, split_idx=train_end_eff
        )

    # Paired moving-block bootstrap comparisons vs exp47
    boot_schmitt_vs_exp47 = paired_block_bootstrap_auroc_diff(
        score_map["ECIT_HystCmin_TAU"], score_map["exp47_DynCmin_TAU"],
        events=events, warmup_index=warmup, n_bootstrap=n_boot, block_size=12, seed=SEED,
    )
    boot_ema_vs_exp47 = paired_block_bootstrap_auroc_diff(
        score_map["ECIT_StickyEMA_TAU"], score_map["exp47_DynCmin_TAU"],
        events=events, warmup_index=warmup, n_bootstrap=n_boot, block_size=12, seed=SEED + 1,
    )

    # 8. Mandatory Ablations
    # Ablation 1: Random Sticky Control (200 seeds matching exact switch count & D_min)
    rand_ctrl = run_random_sticky_control(
        sal_bundle, E, events=events,
        n_switches_target=hyst_sel["n_switches"],
        d_min=PRIMARY_D_MIN,
        n_seeds=n_rand_seeds,
        window=PRIMARY_WINDOW,
        n_surrogates=n_surr,
        seed=SEED,
    )
    hyst_tau_auc = float(metrics["ECIT_HystCmin_TAU"]["auroc"])
    rand_raw = rand_ctrl.pop("_raw_tau_aurocs")
    rand_p_val = float((int(np.sum(rand_raw >= hyst_tau_auc)) + 1) / float(rand_raw.size + 1))
    rand_ctrl["schmitt_primary_tau_auroc"] = _clean_float(hyst_tau_auc, 6)
    rand_ctrl["delta_schmitt_minus_random_mean"] = _clean_float(
        hyst_tau_auc - float(rand_ctrl["tau_auroc_mean"]), 6
    )
    rand_ctrl["empirical_p_value_schmitt_gt_random"] = _clean_float(rand_p_val, 6)

    # Ablation 2: Circular Shift of E_t (Shifted Approval Decoy)
    rng_shift = np.random.default_rng(SEED)
    n_tot = E.shape[0]
    shift = int(rng_shift.integers(n_tot // 4, (3 * n_tot) // 4))
    E_shifted = np.roll(E, shift)
    ar1_orig = det._window_ar1(E)
    ar1_shift = det._window_ar1(E_shifted)

    sal_shift = compute_causal_pair_salience(pool_matrix, E_shifted, window=PRIMARY_WINDOW)
    hyst_shift_sel = select_hysteresis_cmin_from_salience(
        sal_shift, channel_names, d_min=PRIMARY_D_MIN, delta_schmitt=PRIMARY_DELTA_SCHMITT
    )
    hyst_shift_det = run_frozen_triad(
        hyst_shift_sel["I_hyst"], hyst_shift_sel["C_hyst"], E_shifted,
        window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
    )
    ema_shift_sel = select_sticky_ema_from_salience(sal_shift, lam=PRIMARY_EMA_LAMBDA)
    ema_shift_det = run_frozen_triad(
        ema_shift_sel["I_ema"], ema_shift_sel["C_ema"], E_shifted,
        window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
    )
    shift_hyst_tau_auc = det._compute_auroc(hyst_shift_det["tau"]["ax_mcg"][valid_mask], eval_labels[valid_mask])
    shift_hyst_cal_auc = det._compute_auroc(hyst_shift_det["cal"]["ax_mcg"][valid_mask], eval_labels[valid_mask])
    shift_ema_tau_auc = det._compute_auroc(ema_shift_det["tau"]["ax_mcg"][valid_mask], eval_labels[valid_mask])

    ablation_shifted_E = {
        "shift_months": int(shift),
        "ar1_original": _clean_float(ar1_orig, 6),
        "ar1_shifted": _clean_float(ar1_shift, 6),
        "ar1_abs_diff": _clean_float(abs(ar1_orig - ar1_shift), 6),
        "schmitt_switches_shifted": int(hyst_shift_sel["n_switches"]),
        "schmitt_tau_auroc_original": _clean_float(hyst_tau_auc, 6),
        "schmitt_tau_auroc_shifted": _clean_float(shift_hyst_tau_auc, 6),
        "schmitt_cal_auroc_shifted": _clean_float(shift_hyst_cal_auc, 6),
        "sticky_ema_tau_auroc_shifted": _clean_float(shift_ema_tau_auc, 6),
        "delta_schmitt_orig_minus_shifted": _clean_float(hyst_tau_auc - shift_hyst_tau_auc, 6),
    }

    # Ablation 3: Static Single-Channel Controls (all 7 individual channels via causal (c_k, diff(c_k), E))
    # plus static exp43 (CPI, UNRATE, E)
    static_single_channels: Dict[str, Dict[str, Any]] = {}
    X_tilde = sal_bundle["X_tilde"]
    ch_indices_eval = (0, 1) if fast else tuple(range(len(channel_names)))
    for k in ch_indices_eval:
        ch_name = channel_names[k]
        lbl = CHANNEL_LABELS.get(ch_name, ch_name)
        ch_level = X_tilde[:, k]
        ch_diff = np.zeros_like(ch_level)
        ch_diff[1:] = ch_level[1:] - ch_level[:-1]
        st_det = run_frozen_triad(
            ch_level, ch_diff, E,
            window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        auc_tau = det._compute_auroc(st_det["tau"]["ax_mcg"][valid_mask], eval_labels[valid_mask])
        auc_cal = det._compute_auroc(st_det["cal"]["ax_mcg"][valid_mask], eval_labels[valid_mask])
        static_single_channels[lbl] = {
            "channel_key": ch_name,
            "triad_form": f"({lbl}, diff({lbl}), E_t)",
            "ECIT_Static1Ch_TAU_auroc": _clean_float(auc_tau, 6),
            "ECIT_Static1Ch_CAL_auroc": _clean_float(auc_cal, 6),
            "ax_nzm_auroc": _clean_float(det._compute_auroc(st_det["tau"]["ax_nzm"][valid_mask], eval_labels[valid_mask]), 6),
            "ax_aic_bits_auroc": _clean_float(det._compute_auroc(st_det["tau"]["ax_aic_bits"][valid_mask], eval_labels[valid_mask]), 6),
            "ax_fsw_auroc": _clean_float(det._compute_auroc(st_det["tau"]["ax_fsw"][valid_mask], eval_labels[valid_mask]), 6),
        }

    # Also evaluate static exp43 (CPI, UNRATE, E) for direct continuity
    st_43_det = run_frozen_triad(
        pool_matrix[:, 0], pool_matrix[:, 1], E,
        window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
    )
    static_exp43_tau_auc = det._compute_auroc(st_43_det["tau"]["ax_mcg"][valid_mask], eval_labels[valid_mask])
    static_exp43_cal_auc = det._compute_auroc(st_43_det["cal"]["ax_mcg"][valid_mask], eval_labels[valid_mask])

    best_single_ch_lbl = max(
        static_single_channels.keys(),
        key=lambda c: float(static_single_channels[c]["ECIT_Static1Ch_TAU_auroc"]),
    )
    best_single_ch_auc = float(static_single_channels[best_single_ch_lbl]["ECIT_Static1Ch_TAU_auroc"])

    # 9. Pre-registered Honest Verdict Logic (evaluated strictly on primary D_min=6, Delta=0.75)
    exp47_tau_auc = float(metrics["exp47_DynCmin_TAU"]["auroc"])
    hyst_cal_auc = float(metrics["ECIT_HystCmin_CAL"]["auroc"])
    ema_tau_auc = float(metrics["ECIT_StickyEMA_TAU"]["auroc"])
    mv_max_auc = float(metrics["Multivar_Max_CSD_VAR"]["auroc"])
    csd_var_auc = float(metrics["CSD_VAR"]["auroc"])

    sw_exp47 = int(exp47_sel["n_switches"])
    sw_hyst = int(hyst_sel["n_switches"])
    sw_reduction_frac = (sw_exp47 - sw_hyst) / float(max(1, sw_exp47))

    nzm_exp47 = float(signal_breakdown["exp47_zero_hysteresis"]["tau"]["ax_nzm"])
    aic_exp47 = float(signal_breakdown["exp47_zero_hysteresis"]["tau"]["ax_aic_bits"])
    nzm_hyst = float(signal_breakdown["schmitt_primary"]["tau"]["ax_nzm"])
    aic_hyst = float(signal_breakdown["schmitt_primary"]["tau"]["ax_aic_bits"])

    delta_hyst_vs_exp47 = hyst_tau_auc - exp47_tau_auc
    delta_ema_vs_exp47 = ema_tau_auc - exp47_tau_auc
    p_boot_hyst = boot_schmitt_vs_exp47["p_value_one_sided_gt0"]
    p_boot_ok = (p_boot_hyst is not None) and (p_boot_hyst < 0.05)

    reduces_switches_70pct = sw_reduction_frac >= 0.70
    recovers_nzm_and_aic = (nzm_hyst > max(0.50, nzm_exp47 + 0.05)) and (aic_hyst > max(0.50, aic_exp47 + 0.05))
    beats_random_sticky = (hyst_tau_auc > float(rand_ctrl["tau_auroc_mean"])) and (rand_p_val < 0.05)
    beats_random_sticky_mean = hyst_tau_auc > float(rand_ctrl["tau_auroc_mean"])
    beats_shifted_E = (hyst_tau_auc - shift_hyst_tau_auc) > 0.05
    tau_beats_cal = hyst_tau_auc > hyst_cal_auc
    reaches_mv_csd = hyst_tau_auc >= mv_max_auc

    # Fraction of gap to Multivar_Max_CSD_VAR closed by Schmitt hysteresis
    gap_exp47_to_mv = mv_max_auc - exp47_tau_auc
    gap_closed_frac = (delta_hyst_vs_exp47 / gap_exp47_to_mv) if gap_exp47_to_mv > 1e-9 else 0.0

    if (
        reduces_switches_70pct
        and recovers_nzm_and_aic
        and (delta_hyst_vs_exp47 >= 0.08)
        and p_boot_ok
        and beats_random_sticky
        and beats_shifted_E
        and reaches_mv_csd
    ):
        verdict = "PASS"
    elif (
        ((delta_hyst_vs_exp47 >= 0.05) or recovers_nzm_and_aic)
        and beats_random_sticky_mean
        and beats_shifted_E
        and tau_beats_cal
    ):
        verdict = "REFINED"
    else:
        verdict = "REFUTED"

    # Regime trajectory summary for primary Schmitt
    post_hyst_labels = hyst_sel["selected_pair_labels"][warmup:]
    hyst_regime_segments: List[Dict[str, Any]] = []
    if post_hyst_labels:
        seg_start = warmup
        cur_lbl = hyst_sel["selected_pair_labels"][warmup]
        for t in range(warmup + 1, E.shape[0]):
            if hyst_sel["selected_pair_labels"][t] != cur_lbl:
                hyst_regime_segments.append(
                    {
                        "pair": cur_lbl,
                        "start_date": dates[seg_start],
                        "end_date": dates[t - 1],
                        "months": int(t - seg_start),
                    }
                )
                seg_start = t
                cur_lbl = hyst_sel["selected_pair_labels"][t]
        hyst_regime_segments.append(
            {
                "pair": cur_lbl,
                "start_date": dates[seg_start],
                "end_date": dates[-1],
                "months": int(E.shape[0] - seg_start),
            }
        )

    result: Dict[str, Any] = {
        "experiment_id": "exp49_hysteresis_cmin_political_real",
        "idea_id": "IDEA-052",
        "track": "wave9c_hysteresis_cmin_political_real",
        "mode": "fast" if fast else "full",
        "seed": SEED,
        "verdict": verdict,
        "lean_anchors": [
            "CompositionalICE.lean#L320",
            "NonMarkovianMemory.lean#L99",
            "RelationalTime.lean#L80",
            "InformationalConsistency.lean#L63",
            "FECSubstitution.lean#L136",
            "MixedConjunctiveGate.lean#L169",
        ],
        "dataset": {
            "path": "experiments/data/exp47_dynamic_cmin_political_real.json",
            "time_range": {
                "start": dates[0],
                "end": dates[-1],
                "n_months": int(E.shape[0]),
                "n_context_channels": len(channel_names),
            },
            "context_pool_channels": channel_names,
            "series_payload_sha256": raw["series_payload_sha256"],
        },
        "protocol": {
            "detector_version": "ecit_critical_detector.py v2 (frozen, unmodified)",
            "scale_mode": PRIMARY_SCALE_MODE,
            "fsw_band_mode": PRIMARY_FSW_MODE,
            "primary_window_months": PRIMARY_WINDOW,
            "pre_window_months": PRE_WINDOW,
            "post_exclusion_months": POST_EXCLUSION,
            "cooldown_months": COOLDOWN_MONTHS,
            "train_end_index": int(train_end_eff),
            "preregistered_schmitt_primary": {
                "d_min_months": PRIMARY_D_MIN,
                "delta_schmitt_bits": PRIMARY_DELTA_SCHMITT,
            },
            "preregistered_sticky_ema_primary": {
                "lambda": PRIMARY_EMA_LAMBDA,
            },
            "n_events_total": len(events),
            "n_events_train": sum(1 for e in events if e < train_end_eff),
            "n_events_test": sum(1 for e in events if e >= train_end_eff),
            "collapse_episodes": episodes,
        },
        "invariants": {
            "strict_causality_passed": bool(causality["passed"]),
            "strict_causality_max_abs_diff": float(causality["max_abs_diff"]),
            "strict_causality_pair_mismatches": int(causality["pair_mismatch_count"]),
            "strict_causality_cutoffs": causality["cutoffs_tested"],
            "strict_causality_per_cutoff": causality["per_cutoff"],
            "exp47_zero_hysteresis_reproduction": {
                "n_switches": int(sw_exp47),
                "n_post_warmup_months": int(E.shape[0] - warmup),
                "exp47_DynCmin_TAU_auroc": _clean_float(exp47_tau_auc, 6),
                "exp47_DynCmin_CAL_auroc": _clean_float(float(metrics["exp47_DynCmin_CAL"]["auroc"]), 6),
            },
        },
        "primary_comparison": {
            k: _summarize_metrics(metrics[k])
            for k in (
                "exp47_DynCmin_TAU",
                "exp47_DynCmin_CAL",
                "ECIT_HystCmin_TAU",
                "ECIT_HystCmin_CAL",
                "ECIT_HystCmin_OR",
                "ECIT_StickyEMA_TAU",
                "ECIT_StickyEMA_CAL",
                "Multivar_Max_CSD_VAR",
                "PCA1_CSD_VAR",
                "CSD_VAR",
            )
        },
        "signal_breakdown": signal_breakdown,
        "schmitt_regime_dynamics": {
            "d_min": PRIMARY_D_MIN,
            "delta_schmitt": PRIMARY_DELTA_SCHMITT,
            "n_switches_exp47": int(sw_exp47),
            "n_switches_schmitt": int(sw_hyst),
            "switch_reduction_frac": _clean_float(sw_reduction_frac, 6),
            "dwell_lengths_months": [int(x) for x in hyst_sel["dwell_lengths"]],
            "regime_segments": hyst_regime_segments,
        },
        "sticky_ema_comparison": ema_sweep,
        "sensitivity_surface": grid_rows,
        "half_period_stability": half_stability,
        "bootstrap_vs_exp47": {
            "schmitt_primary_vs_exp47": boot_schmitt_vs_exp47,
            "sticky_ema_primary_vs_exp47": boot_ema_vs_exp47,
        },
        "ablations": {
            "ablation_1_random_sticky_control": rand_ctrl,
            "ablation_2_circular_shift_E": ablation_shifted_E,
            "ablation_3_static_single_channel": {
                "channels": static_single_channels,
                "best_single_channel": best_single_ch_lbl,
                "best_single_channel_tau_auroc": _clean_float(best_single_ch_auc, 6),
                "static_exp43_cpi_unrate_tau_auroc": _clean_float(static_exp43_tau_auc, 6),
                "static_exp43_cpi_unrate_cal_auroc": _clean_float(static_exp43_cal_auc, 6),
            },
        },
        "verdict_rationale": {
            "exp47_tau_auroc": _clean_float(exp47_tau_auc, 6),
            "schmitt_primary_tau_auroc": _clean_float(hyst_tau_auc, 6),
            "schmitt_primary_cal_auroc": _clean_float(hyst_cal_auc, 6),
            "sticky_ema_primary_tau_auroc": _clean_float(ema_tau_auc, 6),
            "multivar_max_csd_var_auroc": _clean_float(mv_max_auc, 6),
            "csd_var_auroc": _clean_float(csd_var_auc, 6),
            "delta_schmitt_vs_exp47": _clean_float(delta_hyst_vs_exp47, 6),
            "delta_sticky_ema_vs_exp47": _clean_float(delta_ema_vs_exp47, 6),
            "gap_to_multivar_csd_closed_frac": _clean_float(gap_closed_frac, 6),
            "switch_reduction_frac": _clean_float(sw_reduction_frac, 6),
            "reduces_switches_70pct": bool(reduces_switches_70pct),
            "recovers_nzm_and_aic": bool(recovers_nzm_and_aic),
            "bootstrap_p_lt_005": bool(p_boot_ok),
            "beats_random_sticky_p005": bool(beats_random_sticky),
            "beats_random_sticky_mean": bool(beats_random_sticky_mean),
            "beats_shifted_E_by_005": bool(beats_shifted_E),
            "tau_beats_cal": bool(tau_beats_cal),
            "reaches_multivar_csd": bool(reaches_mv_csd),
        },
    }

    if not fast:
        OUTLET_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUTLET_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        make_diagnostic_figure(
            dates=dates,
            approval=E,
            episodes=episodes,
            exp47_sel=exp47_sel,
            hyst_sel=hyst_sel,
            grid_rows=grid_rows,
            metrics=metrics,
            rand_ctrl=rand_ctrl,
            shift_tau_auc=shift_hyst_tau_auc,
            best_static_ch_name=best_single_ch_lbl,
            best_static_ch_auc=best_single_ch_auc,
            half_stability=half_stability,
            verdict=verdict,
            out_path=OUTLET_PNG,
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Wave 9C (exp49 / IDEA-052): Schmitt Hysteresis & Sticky-EMA in Dynamic C_min(t)."
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Run fast offline verification mode (< 3.0 s) without overwriting outlet artifacts.",
    )
    args = parser.parse_args()

    t0 = time.perf_counter()
    res = run_benchmark(fast=args.fast)
    elapsed = time.perf_counter() - t0

    print(f"exp49_hysteresis_cmin_political_real ({res['mode']}) finished in {elapsed:.3f} s")
    inv = res["invariants"]
    print(
        f"  Strict causality: passed={inv['strict_causality_passed']} "
        f"max_abs_diff={inv['strict_causality_max_abs_diff']:.1f} "
        f"pair_mismatches={inv['strict_causality_pair_mismatches']} "
        f"cutoffs={inv['strict_causality_cutoffs']}"
    )
    rep47 = inv["exp47_zero_hysteresis_reproduction"]
    reg = res["schmitt_regime_dynamics"]
    print(
        f"  Switches        : exp47={rep47['n_switches']}/{rep47['n_post_warmup_months']} -> "
        f"Schmitt(D=6,Delta=0.75)={reg['n_switches_schmitt']} "
        f"(reduction={100.0 * reg['switch_reduction_frac']:.1f}%)"
    )
    print("  Primary Comparison (W=24m, fsw=rolling):")
    for k in (
        "exp47_DynCmin_TAU",
        "ECIT_HystCmin_TAU",
        "ECIT_HystCmin_CAL",
        "ECIT_StickyEMA_TAU",
        "ECIT_StickyEMA_CAL",
        "Multivar_Max_CSD_VAR",
        "PCA1_CSD_VAR",
        "CSD_VAR",
    ):
        m = res["primary_comparison"][k]
        print(
            f"    {k:21s} | AUROC={m['auroc']:.4f} CI95=[{m['auroc_ci95'][0]:.3f}, {m['auroc_ci95'][1]:.3f}] "
            f"| FPR@80={m['fpr_at_80_tpr']:.4f} | TestFPR={m['test_fpr_calibrated']:.4f}"
        )
    a1 = res["ablations"]["ablation_1_random_sticky_control"]
    a2 = res["ablations"]["ablation_2_circular_shift_E"]
    a3 = res["ablations"]["ablation_3_static_single_channel"]
    print(
        f"  Ablations       : RandSticky({a1['n_seeds']}s) mean={a1['tau_auroc_mean']:.4f}±{a1['tau_auroc_std']:.4f} "
        f"(p={a1['empirical_p_value_schmitt_gt_random']:.4f}) | "
        f"ShiftE={a2['schmitt_tau_auroc_shifted']:.4f} | "
        f"Best1Ch({a3['best_single_channel']})={a3['best_single_channel_tau_auroc']:.4f} | "
        f"Static43={a3['static_exp43_cpi_unrate_tau_auroc']:.4f}"
    )
    print(f"  VERDICT         : {res['verdict']}")
    if args.fast and elapsed >= 3.0:
        raise RuntimeError(f"--fast mode exceeded 3.0 s budget: {elapsed:.3f} s")


if __name__ == "__main__":
    main()
