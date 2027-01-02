#!/usr/bin/env python3
"""
ECIT Wave 9C — Experiment 47 (IDEA-050):
Real Empirical Validation of Dynamic C_min(t) in U.S. Political Approval vs
Static exp43 Control and Fair Multivariate Baselines.

Evaluates a strictly causal dynamic C_min(t) subset selector over a 7-channel
real public contextual pool C aligned monthly with U.S. Presidential Approval
(1985-01..2024-12, 480 months):
  Pool C:
    1. cpi_yoy_pct            : FRED CPIAUCSL 12-month YoY inflation (%)
    2. unrate_pct             : FRED UNRATE monthly unemployment rate (%)
    3. umcsent                : FRED UMCSENT consumer sentiment index
    4. dspic96_yoy_pct        : FRED DSPIC96 real disposable income 12m YoY (%)
    5. usepuindxm             : FRED USEPUINDXM Economic Policy Uncertainty (BBD)
    6. gpr                    : Caldara-Iacoviello Geopolitical Risk (GPR) index
    7. incumbent_party_months : Deterministic White House party tenure (months)
  Target E_t:
    - approval_pct            : Monthly U.S. Presidential Approval (%)

At each month t (strictly using data <= t), the selector evaluates all 21 pairs
(c_a, c_b) in C on the causal window [t - W + 1, t] by exact rank-normal
multivariate mutual information I((c_a, c_b); E_t) (removing pure (c_a, c_b)
collinearity) and feeds the active triad (c_a*(t), c_b*(t), E_t) into the
UNMODIFIED frozen detector `experiments/ecit_critical_detector.py` v2
(`fsw_band_mode="rolling"`, `scale_mode="linear"`, `seed=42`).

Fair benchmark duel against:
  1. Static control exp43 (fixed CPI + UNRATE over the exact same 1985-2024 window)
  2. Fair multivariate CSD baselines on the exact same pool C union {E} (strictly
     causal up to t): Multivar_Max_CSD_VAR, PCA1_CSD_VAR, PCA1_CSD_AR1
  3. Univariate CSD baselines on E_t: CSD_AR1, CSD_VAR, CSD_COMBO

Mandatory negative ablations:
  1. AND -> OR on dynamic C_min(t) (ECIT_DynCmin_CAL vs ECIT_DynCmin_OR)
  2. Circular shift of E_t (approval) preserving AR(1) prior to dynamic selection
  3. Permuted and time-reversed surrogates over the full pool C and E_t

Usage:
  python experiments/exp47_dynamic_cmin_political_real.py --fast
  python experiments/exp47_dynamic_cmin_political_real.py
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
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np

# Ensure sibling import of frozen detector works regardless of CWD
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import ecit_critical_detector as det  # noqa: E402


DATA_PATH = _THIS_DIR / "data" / "exp47_dynamic_cmin_political_real.json"
OUTLET_JSON = _REPO_ROOT / "outlet" / "exp47_dynamic_cmin_political_real.json"
OUTLET_PNG = _REPO_ROOT / "outlet" / "exp47_dynamic_cmin_political_real.png"

SEED = det.FROZEN_SEED  # 42
PRIMARY_WINDOW = 24     # 2-year U.S. midterm political cycle window (matches exp43)
PRE_WINDOW = 12         # 12-month pre-collapse warning horizon (matches exp43)
POST_EXCLUSION = 6      # 6-month active post-collapse exclusion (matches exp43)
COOLDOWN_MONTHS = PRE_WINDOW + POST_EXCLUSION  # 18m non-overlapping
COLLAPSE_DROP_PP = 15.0 # Pre-registered mechanical drawdown rule (matches exp43)
COLLAPSE_SUSTAIN_M = 3  # Sustained duration (consecutive months, matches exp43)
TRAIN_END_IDX = 240     # 1985-01..2004-12 (240m train) -> 2005-01..2024-12 (240m test)
PRIMARY_FSW_MODE = "rolling"
PRIMARY_SCALE_MODE = "linear"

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


def load_frozen_dynamic_dataset(path: Path = DATA_PATH) -> Dict[str, Any]:
    """Load frozen 1985-2024 real U.S. political + 7-channel contextual pool and verify SHA-256."""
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
    """
    Exact pre-registered mechanical rule from exp43 (zero tuning, zero macro/score input).
    """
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
    Exact Gaussian-copula mutual information I((c_a, c_b); E) in bits:
        I((c_a, c_b); E) = I_triadic(c_a, c_b, E) - I(c_a; c_b)
                         = -0.5 * log2( det(R_{a,b,E}) / (1 - r_ab^2) ).
    Removes pure (c_a, c_b) collinearity so the selector maximizes causal
    coupling WITH E_t rather than macro-macro co-movement.
    """
    eps = 1e-12
    denom = max(eps, 1.0 - r_ab * r_ab + eps)
    # Determinant of 3x3 correlation matrix with tiny diagonal regularization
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


def select_dynamic_cmin_triad(
    pool_matrix: np.ndarray,
    channel_names: Sequence[str],
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    scale_mode: str = PRIMARY_SCALE_MODE,
) -> Dict[str, Any]:
    """
    Strictly causal dynamic C_min(t) subset selector.

    For each month t (using ONLY observations <= t):
      1. Causally standardize every channel c_k in C and E_t via
         `det.causal_standardize_1d`.
      2. For t < window - 1 (warmup), keep the exp43 baseline pair (0, 1).
      3. For t >= window - 1, on the strictly causal window [t - window + 1, t],
         apply Van der Waerden rank-normal standardization (`det._fast_rank_normal_standardize`)
         to each channel and E_t, compute I((c_a, c_b); E_t) for all pairs (a < b),
         and select the maximizing pair (a*(t), b*(t)) with deterministic
         lexicographical tie-breaking.
      4. Emit I_dyn[t] = c_tilde[a*(t), t], C_dyn[t] = c_tilde[b*(t), t].
    """
    X_raw = np.asarray(pool_matrix, dtype=float)
    e_raw = np.asarray(E, dtype=float).ravel()
    n, n_ch = X_raw.shape
    if e_raw.shape[0] != n:
        raise ValueError(f"Length mismatch: pool has {n} rows, E has {e_raw.shape[0]}")
    if n_ch < 2:
        raise ValueError("Contextual pool C must have at least 2 channels")

    # Strictly causal standardization of every channel independently
    X_tilde = np.zeros_like(X_raw, dtype=float)
    for k in range(n_ch):
        X_tilde[:, k] = det.causal_standardize_1d(X_raw[:, k], scale_mode=scale_mode)
    e_tilde = det.causal_standardize_1d(e_raw, scale_mode=scale_mode)

    pairs: List[Tuple[int, int]] = list(itertools.combinations(range(n_ch), 2))
    selected_pairs: List[Tuple[int, int]] = [(0, 1)] * n
    selected_mi_bits = np.zeros(n, dtype=float)
    I_dyn = np.zeros(n, dtype=float)
    C_dyn = np.zeros(n, dtype=float)

    warmup = int(window) - 1
    inv_w = 1.0 / float(window)

    for t in range(n):
        if t < warmup:
            a_star, b_star = 0, 1
            best_mi = 0.0
        else:
            start = t - window + 1
            # Rank-normal standardize E and each channel on strictly causal window [start..t]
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
                float(np.clip(np.dot(z_ch[k], ze) * inv_w, -1.0, 1.0)) if (e_var_pos and ch_var_pos[k]) else 0.0
                for k in range(n_ch)
            ]

            a_star, b_star = pairs[0]
            best_mi = -1.0
            for a, b in pairs:
                if e_var_pos and ch_var_pos[a] and ch_var_pos[b]:
                    r_ab = float(np.clip(np.dot(z_ch[a], z_ch[b]) * inv_w, -1.0, 1.0))
                    mi = _pair_mi_with_target_bits(r_ab, r_ce[a], r_ce[b])
                else:
                    mi = 0.0
                if mi > best_mi + 1e-15:
                    best_mi = mi
                    a_star, b_star = a, b
            if best_mi < 0.0:
                best_mi = 0.0

        selected_pairs[t] = (a_star, b_star)
        selected_mi_bits[t] = best_mi
        I_dyn[t] = X_tilde[t, a_star]
        C_dyn[t] = X_tilde[t, b_star]

    selected_pair_labels = [
        f"{CHANNEL_LABELS.get(channel_names[a], channel_names[a])}+"
        f"{CHANNEL_LABELS.get(channel_names[b], channel_names[b])}"
        for a, b in selected_pairs
    ]

    return {
        "I_dyn": I_dyn,
        "C_dyn": C_dyn,
        "X_tilde": X_tilde,
        "e_tilde": e_tilde,
        "selected_pairs": selected_pairs,
        "selected_pair_labels": selected_pair_labels,
        "selected_mi_bits": selected_mi_bits,
        "warmup_index": warmup,
    }


def compute_multivariate_csd_baselines(
    pool_matrix: np.ndarray,
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    scale_mode: str = PRIMARY_SCALE_MODE,
) -> Dict[str, np.ndarray]:
    """
    Strictly causal fair multivariate CSD baselines computed on the exact same
    system C union {E} (all 7 contextual channels + approval E_t):
      - Multivar_Max_CSD_VAR : max_j Var(X_tilde[t-W+1:t+1, j])
      - PCA1_CSD_VAR         : Var(PC1_t(X_tilde[t-W+1:t+1])) where PC1_t is
                               the leading eigenvector of Cov(X_tilde[0:t+1])
      - PCA1_CSD_AR1         : AR(1) of PC1_t(X_tilde[t-W+1:t+1])
    """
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
        # 1. Max rolling variance across all D causally standardized channels
        max_var[t] = float(np.max(np.var(win, axis=0)))

        # 2. Strictly causal PCA1 estimated ONLY on prefix [0..t]
        prefix = Z[: t + 1, :]
        centered = prefix - np.mean(prefix, axis=0, keepdims=True)
        cov = (centered.T @ centered) / float(t + 1)
        eigvals, eigvecs = np.linalg.eigh(cov)
        v1 = eigvecs[:, -1]
        # Deterministic sign canonicalization (largest-magnitude entry positive)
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


def run_dynamic_ecit_pipeline(
    pool_matrix: np.ndarray,
    channel_names: Sequence[str],
    E: np.ndarray,
    window: int = PRIMARY_WINDOW,
    n_surrogates: int = det.FROZEN_AIC_SURROGATES,
    seed: int = SEED,
    scale_mode: str = PRIMARY_SCALE_MODE,
    fsw_band_mode: str = PRIMARY_FSW_MODE,
) -> Dict[str, Any]:
    """Run strictly causal dynamic C_min(t) selector + frozen ECIT detector (TAU, CAL, OR)."""
    sel = select_dynamic_cmin_triad(
        pool_matrix, channel_names, E, window=window, scale_mode=scale_mode
    )
    tau = det.run_ecit_detector(
        sel["I_dyn"], sel["C_dyn"], E,
        window=window, clock="relational",
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode,
    )
    cal = det.run_ecit_detector(
        sel["I_dyn"], sel["C_dyn"], E,
        window=window, clock="calendar",
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode,
    )
    return {
        "selection": sel,
        "ecit_tau": tau,
        "ecit_cal": cal,
        "scores": {
            "ECIT_DynCmin_TAU": tau["ax_mcg"],
            "ECIT_DynCmin_CAL": cal["ax_mcg"],
            "ECIT_DynCmin_OR": cal["ecit_or"],
        },
        "warmup_index": int(cal["warmup_index"]),
    }


def verify_dynamic_cmin_strict_causality(
    pool_matrix: np.ndarray,
    channel_names: Sequence[str],
    E: np.ndarray,
    t0: int,
    window: int = PRIMARY_WINDOW,
    n_surrogates: int = 16,
    seed: int = SEED,
) -> Dict[str, Any]:
    """
    Corrupt EVERY column of pool_matrix and E for all t > t0 with adversarial
    spikes and assert max_abs_diff == 0.0 for all t <= t0 across all scores,
    baselines, AND exact identity of selected_pairs[:t0+1].
    """
    base_dyn = run_dynamic_ecit_pipeline(
        pool_matrix, channel_names, E, window=window, n_surrogates=n_surrogates, seed=seed
    )
    base_mv = compute_multivariate_csd_baselines(pool_matrix, E, window=window)

    corrupted_pool = np.array(pool_matrix, dtype=float, copy=True)
    corrupted_E = np.array(E, dtype=float, copy=True)
    n, n_ch = corrupted_pool.shape
    for k in range(n_ch):
        sign = 1.0 if (k % 2 == 0) else -1.0
        corrupted_pool[t0 + 1 :, k] += sign * (1e5 + 1e3 * k)
    corrupted_E[t0 + 1 :] -= 1e5

    pert_dyn = run_dynamic_ecit_pipeline(
        corrupted_pool, channel_names, corrupted_E, window=window, n_surrogates=n_surrogates, seed=seed
    )
    pert_mv = compute_multivariate_csd_baselines(corrupted_pool, corrupted_E, window=window)

    max_diff = 0.0
    for key in ("ECIT_DynCmin_TAU", "ECIT_DynCmin_CAL", "ECIT_DynCmin_OR"):
        d = float(np.max(np.abs(base_dyn["scores"][key][: t0 + 1] - pert_dyn["scores"][key][: t0 + 1])))
        max_diff = max(max_diff, d)
    for key in ("I_dyn", "C_dyn", "selected_mi_bits"):
        d = float(np.max(np.abs(base_dyn["selection"][key][: t0 + 1] - pert_dyn["selection"][key][: t0 + 1])))
        max_diff = max(max_diff, d)
    for key in ("Multivar_Max_CSD_VAR", "PCA1_CSD_VAR", "PCA1_CSD_AR1"):
        d = float(np.max(np.abs(base_mv[key][: t0 + 1] - pert_mv[key][: t0 + 1])))
        max_diff = max(max_diff, d)

    pair_mismatches = sum(
        1
        for a, b in zip(
            base_dyn["selection"]["selected_pairs"][: t0 + 1],
            pert_dyn["selection"]["selected_pairs"][: t0 + 1],
        )
        if a != b
    )

    return {
        "passed": bool(max_diff == 0.0 and pair_mismatches == 0),
        "max_abs_diff": float(max_diff),
        "pair_mismatch_count": int(pair_mismatches),
        "t0": int(t0),
        "n_corrupted_channels": int(n_ch + 1),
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


def evaluate_score_dict(
    score_map: Dict[str, np.ndarray],
    events: Sequence[int],
    warmup_index: int,
    train_end: int,
    n_bootstrap: int,
    seed: int = SEED,
) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for name, arr in score_map.items():
        out[name] = det.evaluate_critical_events(
            arr,
            event_indices=events,
            pre_window=PRE_WINDOW,
            warmup_index=warmup_index,
            post_exclusion=POST_EXCLUSION,
            train_end=train_end,
            n_bootstrap=n_bootstrap,
            block_size=12,
            seed=seed,
        )
    return out


def analyze_cmin_rotation(
    dates: List[str],
    episodes: List[Dict[str, Any]],
    dyn_bundle: Dict[str, Any],
    channel_names: Sequence[str],
    pre_window: int = PRE_WINDOW,
) -> Dict[str, Any]:
    """Build the C_min(t) rotation map overall and before each historical collapse."""
    sel = dyn_bundle["selection"]
    pair_labels: List[str] = sel["selected_pair_labels"]
    mi_bits: np.ndarray = sel["selected_mi_bits"]
    warmup = int(dyn_bundle["warmup_index"])
    v_rel = dyn_bundle["ecit_tau"]["v_rel"]

    post_labels = pair_labels[warmup:]
    pair_counts = Counter(post_labels)
    total_post = len(post_labels)
    switches = sum(1 for i in range(1, total_post) if post_labels[i] != post_labels[i - 1])

    channel_counts: Counter[str] = Counter()
    for a, b in sel["selected_pairs"][warmup:]:
        channel_counts[CHANNEL_LABELS.get(channel_names[a], channel_names[a])] += 1
        channel_counts[CHANNEL_LABELS.get(channel_names[b], channel_names[b])] += 1

    v_post = v_rel[warmup:]
    v_pos = v_post[v_post > 0.0]
    stiffness_proxy = float(np.max(v_pos) / np.min(v_pos)) if v_pos.size > 0 else 1.0

    by_episode: List[Dict[str, Any]] = []
    for ep in episodes:
        idx = ep["onset_index"]
        lo = max(warmup, idx - pre_window)
        if lo >= idx:
            by_episode.append(
                {
                    "onset_date": ep["onset_date"],
                    "president": ep["president"],
                    "drawdown_pp": ep["drawdown_pp"],
                    "split": ep["split"],
                    "note": "pre-window inside warmup",
                }
            )
            continue
        win_pairs = pair_labels[lo:idx]
        win_counts = Counter(win_pairs).most_common(3)
        by_episode.append(
            {
                "onset_index": int(idx),
                "onset_date": ep["onset_date"],
                "president": ep["president"],
                "drawdown_pp": ep["drawdown_pp"],
                "split": ep["split"],
                "dominant_pair": win_counts[0][0],
                "dominant_pair_share": round(win_counts[0][1] / float(len(win_pairs)), 4),
                "top_pairs_12m": [[p, int(c)] for p, c in win_counts],
                "onset_pair": pair_labels[idx],
                "pre_mean_mi_bits": _clean_float(float(np.mean(mi_bits[lo:idx])), 4),
                "pre_max_v_rel": _clean_float(float(np.max(v_rel[lo:idx])), 4),
                "pre_max_dyn_tau": _clean_float(float(np.max(dyn_bundle["scores"]["ECIT_DynCmin_TAU"][lo:idx])), 4),
                "pre_max_dyn_cal": _clean_float(float(np.max(dyn_bundle["scores"]["ECIT_DynCmin_CAL"][lo:idx])), 4),
            }
        )

    return {
        "n_post_warmup_months": int(total_post),
        "n_unique_pairs_used": int(len(pair_counts)),
        "n_pair_switches": int(switches),
        "switch_rate_per_month": _clean_float(switches / float(max(1, total_post - 1)), 6),
        "top_pairs_overall": [
            {"pair": p, "months": int(c), "share": round(c / float(total_post), 4)}
            for p, c in pair_counts.most_common(8)
        ],
        "channel_participation_months": {
            ch: int(cnt) for ch, cnt in channel_counts.most_common()
        },
        "stiffness_proxy_max_over_min": _clean_float(stiffness_proxy, 2),
        "meets_ecit_stiffness_100": bool(stiffness_proxy >= 100.0),
        "pre_collapse_rotation_map": by_episode,
    }


def make_diagnostic_figure(
    dates: List[str],
    approval: np.ndarray,
    episodes: List[Dict[str, Any]],
    dyn_bundle: Dict[str, Any],
    metrics: Dict[str, Dict[str, Any]],
    abl_shift_auc: float,
    abl_perm_auc: float,
    abl_rev_auc: float,
    rotation: Dict[str, Any],
    verdict: str,
    out_path: Path = OUTLET_PNG,
) -> None:
    """Generate 4-panel publication-grade diagnostic figure with zero text overlaps."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    years = np.array([int(d[:4]) + (int(d[5:7]) - 0.5) / 12.0 for d in dates])
    split_year = years[TRAIN_END_IDX]
    warmup = int(dyn_bundle["warmup_index"])

    plt.rcParams.update({"font.size": 8.8, "axes.titlesize": 10.0, "axes.labelsize": 8.8})
    fig, axes = plt.subplots(2, 2, figsize=(15.2, 9.6), dpi=160)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.90, bottom=0.09, wspace=0.22, hspace=0.38)

    # Panel A: Approval + C_min(t) Active Pair Rotation Timeline (Top 6 pairs + Other)
    ax = axes[0, 0]
    ax.plot(years, approval, color="#1b2631", linewidth=1.2, label="Presidential Approval (%)")
    ax.axvline(split_year, color="#1f618d", linestyle="--", linewidth=1.1, label="Train/Test (2005)")
    for ep in episodes:
        yr = years[ep["onset_index"]]
        col = "#c0392b" if ep["split"] == "test" else "#d35400"
        ax.axvline(yr, color=col, alpha=0.28, linewidth=1.0)
        ax.scatter([yr], [approval[ep["onset_index"]]], color=col, s=24, zorder=5)

    # Color strip at bottom showing active C_min(t) regime
    top_pairs = [x["pair"] for x in rotation["top_pairs_overall"][:5]]
    palette = ["#8e44ad", "#16a085", "#2980b9", "#e67e22", "#c0392b", "#bdc3c7"]
    pair_to_idx = {p: i for i, p in enumerate(top_pairs)}
    pair_labels = dyn_bundle["selection"]["selected_pair_labels"]
    for t in range(warmup, len(years) - 1):
        ci = pair_to_idx.get(pair_labels[t], 5)
        ax.axvspan(years[t], years[t + 1], ymin=0.0, ymax=0.11, color=palette[ci], alpha=0.85, lw=0)

    # Legend patches for top pairs
    from matplotlib.patches import Patch
    handles, lbls = ax.get_legend_handles_labels()
    for i, p in enumerate(top_pairs):
        handles.append(Patch(facecolor=palette[i], label=p))
    handles.append(Patch(facecolor=palette[5], label="Other pairs"))

    key_annots = [
        ("1992-04", "Bush '92", -1.2, 86.0),
        ("2006-11", "Iraq '06", 0.5, 25.0),
        ("2010-01", "Rec. '10", 1.2, 74.0),
        ("2022-04", "Infl. '22", -2.2, 26.0),
    ]
    for d_str, txt, x_off, y_pos in key_annots:
        ep = next((e for e in episodes if e["onset_date"] == d_str), None)
        if ep is not None:
            yr = years[ep["onset_index"]]
            ax.annotate(
                txt,
                xy=(yr, approval[ep["onset_index"]]),
                xytext=(yr + x_off, y_pos),
                fontsize=7.3,
                ha="center",
                color="#922b21",
                fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="#922b21", lw=0.7, alpha=0.75),
            )
    ax.set_xlim(1985, 2025.5)
    ax.set_ylim(14, 96)
    ax.set_title("A. Real Approval (1985–2024), Collapses & Active C_min(t) Rotation Band")
    ax.set_xlabel("Year")
    ax.set_ylabel("Approval (%)")
    ax.legend(handles=handles, loc="upper right", ncol=2, fontsize=6.8, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    # Panel B: Walk-Forward Scores on Test Split (2005-2024)
    ax = axes[0, 1]
    mask = years >= split_year
    ax.plot(years[mask], dyn_bundle["scores"]["ECIT_DynCmin_TAU"][mask], color="#8e44ad", linewidth=1.3,
            label=f"DynCmin_TAU ({metrics['ECIT_DynCmin_TAU']['auroc']:.3f})")
    ax.plot(years[mask], dyn_bundle["scores"]["ECIT_DynCmin_CAL"][mask], color="#16a085", linewidth=1.1,
            label=f"DynCmin_CAL ({metrics['ECIT_DynCmin_CAL']['auroc']:.3f})")
    ax.plot(years[mask], dyn_bundle["scores"]["ECIT_DynCmin_OR"][mask], color="#d35400", linewidth=1.0,
            linestyle="--", alpha=0.85, label=f"DynCmin_OR ({metrics['ECIT_DynCmin_OR']['auroc']:.3f})")
    # Normalize Multivar_Max_CSD_VAR and CSD_VAR to [0, 1] on test plot only for visual overlay
    ax.set_xlim(2005, 2025.5)
    ax.set_ylim(-0.04, 1.25)
    for ep in episodes:
        if ep["onset_index"] >= TRAIN_END_IDX:
            yr = years[ep["onset_index"]]
            ax.axvspan(yr - 1.0, yr, color="#f5b7b1", alpha=0.35)
            ax.axvline(yr, color="#c0392b", linewidth=0.9, alpha=0.75)
    ax.set_title("B. Dynamic C_min(t) Walk-Forward Scores (Test Split 2005–2024)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Causal Detector Score")
    ax.legend(loc="upper left", ncol=2, fontsize=7.4, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    # Panel C: Fair Multivariate Duel AUROC (95% Block-Bootstrap CI) + Ablations
    ax = axes[1, 0]
    bar_keys = [
        ("ECIT_DynCmin_TAU", "Dyn_TAU", "#8e44ad"),
        ("ECIT_DynCmin_CAL", "Dyn_CAL", "#16a085"),
        ("ECIT_DynCmin_OR", "Dyn_OR", "#d35400"),
        ("ECIT_Static_TAU", "Stat_TAU", "#af7ac5"),
        ("ECIT_Static_CAL", "Stat_CAL", "#76d7c4"),
        ("Multivar_Max_CSD_VAR", "MV_MaxVAR", "#2980b9"),
        ("PCA1_CSD_VAR", "PCA1_VAR", "#5499c7"),
        ("PCA1_CSD_AR1", "PCA1_AR1", "#85c1e9"),
        ("CSD_VAR", "Univ_VAR", "#34495e"),
    ]
    labels = [b[1] for b in bar_keys] + ["Abl:ShiftE", "Abl:Perm", "Abl:Rev"]
    vals = [metrics[b[0]]["auroc"] for b in bar_keys] + [abl_shift_auc, abl_perm_auc, abl_rev_auc]
    ci_lo = [metrics[b[0]]["auroc"] - metrics[b[0]]["auroc_ci95"][0] for b in bar_keys] + [0.0, 0.0, 0.0]
    ci_hi = [metrics[b[0]]["auroc_ci95"][1] - metrics[b[0]]["auroc"] for b in bar_keys] + [0.0, 0.0, 0.0]
    colors = [b[2] for b in bar_keys] + ["#e67e22", "#c0392b", "#922b21"]

    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, vals, color=colors, alpha=0.88, edgecolor="#2c3e50", linewidth=0.6)
    ax.errorbar(x_pos[:len(bar_keys)], vals[:len(bar_keys)], yerr=[ci_lo[:len(bar_keys)], ci_hi[:len(bar_keys)]],
                fmt="none", ecolor="#2c3e50", elinewidth=0.9, capsize=2.5)
    ax.axhline(0.50, color="#2c3e50", linestyle="--", linewidth=0.9, label="Chance (0.50)")
    for idx_b, (bar, v) in enumerate(zip(bars, vals)):
        y_txt = v + (ci_hi[idx_b] if idx_b < len(bar_keys) else 0.0) + 0.015
        ax.text(bar.get_x() + bar.get_width() / 2.0, y_txt, f"{v:.3f}", ha="center", va="bottom", fontsize=6.9)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=7.5)
    ax.set_ylim(0.20, 1.02)
    ax.set_ylabel("Pre-Collapse AUROC")
    ax.set_title("C. Fair Multivariate Duel (AUROC, 95% CI) & Negative Ablations (CAL)")
    ax.legend(loc="upper right", fontsize=7.6, frameon=True)
    ax.grid(axis="y", alpha=0.25)

    # Panel D: Channel Participation in Active C_min(t) + Selected MI Bits Trajectory
    ax = axes[1, 1]
    ch_part = rotation["channel_participation_months"]
    ch_names_plot = list(ch_part.keys())
    ch_vals_plot = [ch_part[k] for k in ch_names_plot]
    y_ch = np.arange(len(ch_names_plot))
    bars_h = ax.barh(y_ch, ch_vals_plot, color="#2e86c1", alpha=0.85, edgecolor="#1b4f72", linewidth=0.6)
    for bar, v in zip(bars_h, ch_vals_plot):
        ax.text(v + 3.0, bar.get_y() + bar.get_height() / 2.0, f"{v}m", va="center", ha="left", fontsize=7.8)
    ax.set_yticks(y_ch)
    ax.set_yticklabels(ch_names_plot, fontsize=8.2)
    ax.invert_yaxis()
    ax.set_xlim(0, max(ch_vals_plot) * 1.18 if ch_vals_plot else 100)
    ax.set_xlabel("Active Months in Selected C_min(t) Pair (1987–2024)")
    ax.set_title(
        f"D. Contextual Channel Participation ({rotation['n_unique_pairs_used']}/21 Pairs, "
        f"{rotation['n_pair_switches']} Switches)"
    )
    ax.grid(axis="x", alpha=0.25)

    fig.suptitle(
        f"ECIT Wave 9C (exp47 / IDEA-050): Dynamic C_min(t) vs Static exp43 & Multivariate CSD (1985–2024) — Verdict: {verdict}",
        fontsize=11.4,
        fontweight="bold",
        y=0.97,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_benchmark(fast: bool = False) -> Dict[str, Any]:
    raw = load_frozen_dynamic_dataset(DATA_PATH)
    s = raw["series"]
    dates: List[str] = s["dates"]
    presidents: List[str] = s["presidents"]
    channel_names: List[str] = list(raw["context_pool_channels"])
    E = np.asarray(s["approval_pct"], dtype=float)
    pool_matrix = np.column_stack([np.asarray(s[ch], dtype=float) for ch in channel_names])

    if fast:
        # Use 320-month prefix (1985-01..2011-08: 5 train + 2 test events) in --fast for reliable < 2.0 s CI budget
        n_use = 320
        dates = dates[:n_use]
        presidents = presidents[:n_use]
        E = E[:n_use]
        pool_matrix = pool_matrix[:n_use, :]

    events, episodes = extract_approval_collapse_onsets(
        E, presidents, dates,
        drop_pp=COLLAPSE_DROP_PP,
        sustain_months=COLLAPSE_SUSTAIN_M,
        cooldown_months=COOLDOWN_MONTHS,
        train_end_idx=TRAIN_END_IDX,
    )

    n_surr = 2 if fast else det.FROZEN_AIC_SURROGATES
    n_boot = 10 if fast else 500
    caus_len = 50 if fast else 300
    caus_t0 = 35 if fast else 200

    # 1. Strict causality verification (corrupting ALL 7 pool channels + E for t > t0)
    causality = verify_dynamic_cmin_strict_causality(
        pool_matrix[:caus_len],
        channel_names,
        E[:caus_len],
        t0=caus_t0,
        window=PRIMARY_WINDOW,
        n_surrogates=4 if fast else 16,
        seed=SEED,
    )
    assert causality["passed"], f"Strict causality failed: {causality}"

    # 2. Primary Dynamic C_min(t) detector
    dyn_bundle = run_dynamic_ecit_pipeline(
        pool_matrix, channel_names, E,
        window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
    )

    # 3. Static Control exp43 (fixed CPI + UNRATE) + Univariate CSD on exact same period
    n_eff = E.shape[0]
    static_bundle = det.run_all_detectors(
        np.asarray(s["cpi_yoy_pct"][:n_eff], dtype=float),
        np.asarray(s["unrate_pct"][:n_eff], dtype=float),
        E,
        window=PRIMARY_WINDOW,
        n_surrogates=n_surr,
        seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE,
        fsw_band_mode=PRIMARY_FSW_MODE,
    )

    # 4. Fair Multivariate CSD baselines on exact same pool C union {E}
    mv_bundle = compute_multivariate_csd_baselines(
        pool_matrix, E, window=PRIMARY_WINDOW, scale_mode=PRIMARY_SCALE_MODE
    )

    all_scores: Dict[str, np.ndarray] = {
        "ECIT_DynCmin_TAU": dyn_bundle["scores"]["ECIT_DynCmin_TAU"],
        "ECIT_DynCmin_CAL": dyn_bundle["scores"]["ECIT_DynCmin_CAL"],
        "ECIT_DynCmin_OR": dyn_bundle["scores"]["ECIT_DynCmin_OR"],
        "ECIT_Static_TAU": static_bundle["scores"]["ECIT_TAU"],
        "ECIT_Static_CAL": static_bundle["scores"]["ECIT_CAL"],
        "ECIT_Static_OR": static_bundle["scores"]["ECIT_OR"],
        "Multivar_Max_CSD_VAR": mv_bundle["Multivar_Max_CSD_VAR"],
        "PCA1_CSD_VAR": mv_bundle["PCA1_CSD_VAR"],
        "PCA1_CSD_AR1": mv_bundle["PCA1_CSD_AR1"],
        "CSD_AR1": static_bundle["scores"]["CSD_AR1"],
        "CSD_VAR": static_bundle["scores"]["CSD_VAR"],
        "CSD_COMBO": static_bundle["scores"]["CSD_COMBO"],
    }
    warmup = int(dyn_bundle["warmup_index"])
    metrics = evaluate_score_dict(
        all_scores, events=events, warmup_index=warmup,
        train_end=TRAIN_END_IDX, n_bootstrap=n_boot, seed=SEED,
    )

    # Individual dynamic signal breakdown (full mode)
    signal_breakdown: Dict[str, Any] = {}
    if not fast:
        cal_b = dyn_bundle["ecit_cal"]
        tau_b = dyn_bundle["ecit_tau"]
        sig_map = {
            "selected_mi_bits": dyn_bundle["selection"]["selected_mi_bits"],
            "ax_aic_bits": cal_b["ax_aic_bits"],
            "ax_aic_excess": cal_b["ax_aic_excess"],
            "ax_nzm": cal_b["ax_nzm"],
            "ax_fsw": cal_b["ax_fsw"],
            "fragility_n_tilde": cal_b["fragility_n_tilde"],
            "trigger_sigma": cal_b["trigger_sigma"],
            "v_rel": tau_b["v_rel"],
        }
        sig_evals = evaluate_score_dict(
            sig_map, events=events, warmup_index=warmup,
            train_end=TRAIN_END_IDX, n_bootstrap=n_boot, seed=SEED,
        )
        for k, ev_s in sig_evals.items():
            signal_breakdown[k] = {
                "auroc": _clean_float(ev_s["auroc"], 6),
                "fpr_at_80_tpr": _clean_float(ev_s["fpr_at_80_tpr"], 6),
            }

    # 5. C_min(t) Rotation Map
    rotation = analyze_cmin_rotation(dates, episodes, dyn_bundle, channel_names, pre_window=PRE_WINDOW)

    # 6. Three Mandatory Negative Ablations on Dynamic C_min(t)
    # Ablation 1: AND -> OR
    abl1_and_or = {
        "auroc_dyn_cal_and": _clean_float(metrics["ECIT_DynCmin_CAL"]["auroc"], 6),
        "auroc_dyn_or": _clean_float(metrics["ECIT_DynCmin_OR"]["auroc"], 6),
        "delta_auroc_and_minus_or": _clean_float(
            metrics["ECIT_DynCmin_CAL"]["auroc"] - metrics["ECIT_DynCmin_OR"]["auroc"], 6
        ),
        "fpr80_dyn_cal_and": _clean_float(metrics["ECIT_DynCmin_CAL"]["fpr_at_80_tpr"], 6),
        "fpr80_dyn_or": _clean_float(metrics["ECIT_DynCmin_OR"]["fpr_at_80_tpr"], 6),
        "delta_fpr_or_minus_and": _clean_float(
            metrics["ECIT_DynCmin_OR"]["fpr_at_80_tpr"] - metrics["ECIT_DynCmin_CAL"]["fpr_at_80_tpr"], 6
        ),
    }

    # Ablation 2: Circular shift of E_t preserving marginal AR(1)
    rng_shift = np.random.default_rng(SEED)
    n_tot = E.shape[0]
    shift = int(rng_shift.integers(n_tot // 4, (3 * n_tot) // 4))
    E_shifted = np.roll(E, shift)
    ar1_orig = det._window_ar1(E)
    ar1_shift = det._window_ar1(E_shifted)

    # Ablation 3: Permuted and time-reversed surrogates over full pool C and E_t
    rng_perm = np.random.default_rng(SEED + 101)
    perm_idx = rng_perm.permutation(n_tot)
    pool_perm = pool_matrix[perm_idx, :]
    E_perm = E[perm_idx]

    pool_rev = pool_matrix[::-1, :].copy()
    E_rev = E[::-1].copy()

    def _run_ablation(p_mat: np.ndarray, e_arr: np.ndarray) -> Dict[str, Any]:
        if fast:
            # Fast mode evaluates calendar mode on 100-month prefix with n_surr=2 for <2s CI budget
            n_f = 100
            ev_f = [e for e in events if e < n_f]
            te_f = min(TRAIN_END_IDX, n_f - 1)
            sel_a = select_dynamic_cmin_triad(p_mat[:n_f], channel_names, e_arr[:n_f], window=PRIMARY_WINDOW)
            cal_a = det.run_ecit_detector(
                sel_a["I_dyn"], sel_a["C_dyn"], e_arr[:n_f],
                window=PRIMARY_WINDOW, clock="calendar",
                n_surrogates=2, seed=SEED,
                scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
            )
            ev_a = evaluate_score_dict(
                {"ECIT_DynCmin_CAL": cal_a["ax_mcg"], "ECIT_DynCmin_OR": cal_a["ecit_or"]},
                events=ev_f, warmup_index=warmup, train_end=te_f,
                n_bootstrap=10, seed=SEED,
            )
            return {
                "mean_selected_mi_bits": float(np.mean(sel_a["selected_mi_bits"][warmup:])),
                "mean_ax_aic_bits": float(np.mean(cal_a["ax_aic_bits"][warmup:])),
                "metrics": ev_a,
            }
        b_a = run_dynamic_ecit_pipeline(
            p_mat, channel_names, e_arr,
            window=PRIMARY_WINDOW, n_surrogates=n_surr, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        ev_a = evaluate_score_dict(
            b_a["scores"], events=events, warmup_index=warmup,
            train_end=TRAIN_END_IDX, n_bootstrap=n_boot, seed=SEED,
        )
        return {
            "mean_selected_mi_bits": float(np.mean(b_a["selection"]["selected_mi_bits"][warmup:])),
            "mean_ax_aic_bits": float(np.mean(b_a["ecit_cal"]["ax_aic_bits"][warmup:])),
            "metrics": ev_a,
        }

    abl2_res = _run_ablation(pool_matrix, E_shifted)
    abl3_perm_res = _run_ablation(pool_perm, E_perm)
    abl3_rev_res = _run_ablation(pool_rev, E_rev)

    mean_mi_orig = float(np.mean(dyn_bundle["selection"]["selected_mi_bits"][warmup:]))
    mean_aic_orig = float(np.mean(dyn_bundle["ecit_cal"]["ax_aic_bits"][warmup:]))

    # 7. Honest quantitative verdict logic
    dyn_tau_auc = float(metrics["ECIT_DynCmin_TAU"]["auroc"])
    dyn_cal_auc = float(metrics["ECIT_DynCmin_CAL"]["auroc"])
    best_dyn_auc = max(dyn_tau_auc, dyn_cal_auc)

    static_best_auc = max(
        float(metrics["ECIT_Static_TAU"]["auroc"]),
        float(metrics["ECIT_Static_CAL"]["auroc"]),
    )
    mv_best_auc = max(
        float(metrics["Multivar_Max_CSD_VAR"]["auroc"]),
        float(metrics["PCA1_CSD_VAR"]["auroc"]),
        float(metrics["PCA1_CSD_AR1"]["auroc"]),
    )
    univ_best_auc = max(
        float(metrics["CSD_VAR"]["auroc"]),
        float(metrics["CSD_COMBO"]["auroc"]),
        float(metrics["CSD_AR1"]["auroc"]),
    )
    all_baselines_best_auc = max(mv_best_auc, univ_best_auc)

    dyn_beats_static = best_dyn_auc > static_best_auc
    dyn_beats_mv_csd = best_dyn_auc > mv_best_auc
    dyn_beats_all_baselines = best_dyn_auc > all_baselines_best_auc
    and_beats_or = float(metrics["ECIT_DynCmin_CAL"]["fpr_at_80_tpr"]) < float(metrics["ECIT_DynCmin_OR"]["fpr_at_80_tpr"])
    shift_collapses_mi = (mean_mi_orig - abl2_res["mean_selected_mi_bits"]) > 0.05
    shift_collapses_auroc = (dyn_cal_auc - float(abl2_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"])) > 0.05
    real_beats_reversed = dyn_cal_auc > float(abl3_rev_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"])
    real_beats_permuted = (dyn_cal_auc - float(abl3_perm_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"])) > 0.05

    if (
        dyn_beats_all_baselines
        and dyn_beats_static
        and best_dyn_auc > 0.60
        and and_beats_or
        and shift_collapses_auroc
        and real_beats_reversed
        and real_beats_permuted
    ):
        verdict = "PASS"
    elif (
        dyn_beats_static
        and dyn_beats_mv_csd
        and best_dyn_auc > 0.60
        and (shift_collapses_auroc or shift_collapses_mi)
        and real_beats_reversed
    ):
        verdict = "REFINED"
    else:
        verdict = "REFUTED"

    result: Dict[str, Any] = {
        "experiment_id": "exp47_dynamic_cmin_political_real",
        "idea_id": "IDEA-050",
        "track": "wave9c_dynamic_cmin_political_real",
        "mode": "fast" if fast else "full",
        "seed": SEED,
        "verdict": verdict,
        "lean_anchors": [
            "CompositionalICE.lean#L320",
            "RelationalTime.lean#L80",
            "InformationalConsistency.lean#L63",
            "FECSubstitution.lean#L136",
            "MixedConjunctiveGate.lean#L169",
        ],
        "dataset": {
            "path": "experiments/data/exp47_dynamic_cmin_political_real.json",
            "time_range": raw["time_range"],
            "context_pool_channels": channel_names,
            "series_payload_sha256": raw["series_payload_sha256"],
            "sources": raw["sources"],
        },
        "protocol": {
            "detector_version": "ecit_critical_detector.py v2 (frozen, unmodified)",
            "selector_rule": (
                "Strictly causal dynamic C_min(t) pair selector maximizing rank-normal "
                "multivariate mutual information I((c_a, c_b); E_t) on [t - W + 1, t] "
                "over all 21 pairs in 7-channel contextual pool C"
            ),
            "scale_mode": PRIMARY_SCALE_MODE,
            "fsw_band_mode": PRIMARY_FSW_MODE,
            "primary_window_months": PRIMARY_WINDOW,
            "pre_window_months": PRE_WINDOW,
            "post_exclusion_months": POST_EXCLUSION,
            "cooldown_months": COOLDOWN_MONTHS,
            "train_end_index": TRAIN_END_IDX,
            "train_period": f"{dates[0]}..{dates[TRAIN_END_IDX - 1]}",
            "test_period": f"{dates[TRAIN_END_IDX]}..{dates[-1]}",
            "n_events_total": len(events),
            "n_events_train": sum(1 for e in events if e < TRAIN_END_IDX),
            "n_events_test": sum(1 for e in events if e >= TRAIN_END_IDX),
            "collapse_episodes": episodes,
        },
        "invariants": {
            "strict_causality_passed": bool(causality["passed"]),
            "strict_causality_max_abs_diff": float(causality["max_abs_diff"]),
            "strict_causality_pair_mismatches": int(causality["pair_mismatch_count"]),
            "strict_causality_t0": int(causality["t0"]),
            "strict_causality_corrupted_channels": int(causality["n_corrupted_channels"]),
        },
        "primary_comparison": {
            k: _summarize_metrics(metrics[k])
            for k in (
                "ECIT_DynCmin_TAU",
                "ECIT_DynCmin_CAL",
                "ECIT_DynCmin_OR",
                "ECIT_Static_TAU",
                "ECIT_Static_CAL",
                "ECIT_Static_OR",
                "Multivar_Max_CSD_VAR",
                "PCA1_CSD_VAR",
                "PCA1_CSD_AR1",
                "CSD_AR1",
                "CSD_VAR",
                "CSD_COMBO",
            )
        },
        "signal_breakdown": signal_breakdown,
        "cmin_rotation_analysis": rotation,
        "ablations": {
            "ablation_and_to_or": abl1_and_or,
            "ablation_circular_shift_E": {
                "shift_months": int(shift),
                "ar1_original": _clean_float(ar1_orig, 6),
                "ar1_shifted": _clean_float(ar1_shift, 6),
                "ar1_abs_diff": _clean_float(abs(ar1_orig - ar1_shift), 6),
                "mean_selected_mi_bits_original": _clean_float(mean_mi_orig, 6),
                "mean_selected_mi_bits_shifted": _clean_float(abl2_res["mean_selected_mi_bits"], 6),
                "mean_ax_aic_bits_original": _clean_float(mean_aic_orig, 6),
                "mean_ax_aic_bits_shifted": _clean_float(abl2_res["mean_ax_aic_bits"], 6),
                "metrics": {
                    k: _summarize_metrics(v) for k, v in abl2_res["metrics"].items()
                },
            },
            "ablation_surrogates": {
                "permuted": {
                    "mean_selected_mi_bits_original": _clean_float(mean_mi_orig, 6),
                    "mean_selected_mi_bits_permuted": _clean_float(abl3_perm_res["mean_selected_mi_bits"], 6),
                    "mean_ax_aic_bits_original": _clean_float(mean_aic_orig, 6),
                    "mean_ax_aic_bits_permuted": _clean_float(abl3_perm_res["mean_ax_aic_bits"], 6),
                    "metrics": {
                        k: _summarize_metrics(v) for k, v in abl3_perm_res["metrics"].items()
                    },
                },
                "reversed": {
                    "mean_selected_mi_bits_original": _clean_float(mean_mi_orig, 6),
                    "mean_selected_mi_bits_reversed": _clean_float(abl3_rev_res["mean_selected_mi_bits"], 6),
                    "mean_ax_aic_bits_original": _clean_float(mean_aic_orig, 6),
                    "mean_ax_aic_bits_reversed": _clean_float(abl3_rev_res["mean_ax_aic_bits"], 6),
                    "metrics": {
                        k: _summarize_metrics(v) for k, v in abl3_rev_res["metrics"].items()
                    },
                },
            },
        },
        "verdict_rationale": {
            "best_dyn_auroc": _clean_float(best_dyn_auc, 6),
            "best_static_auroc": _clean_float(static_best_auc, 6),
            "best_multivar_csd_auroc": _clean_float(mv_best_auc, 6),
            "best_univar_csd_auroc": _clean_float(univ_best_auc, 6),
            "dyn_beats_static_exp43": bool(dyn_beats_static),
            "dyn_beats_multivar_csd": bool(dyn_beats_mv_csd),
            "dyn_beats_all_baselines": bool(dyn_beats_all_baselines),
            "and_beats_or_fpr80": bool(and_beats_or),
            "shift_collapses_selected_mi": bool(shift_collapses_mi),
            "shift_collapses_auroc": bool(shift_collapses_auroc),
            "real_beats_reversed": bool(real_beats_reversed),
            "real_beats_permuted": bool(real_beats_permuted),
        },
    }

    if not fast:
        OUTLET_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUTLET_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        make_diagnostic_figure(
            dates=dates,
            approval=E,
            episodes=episodes,
            dyn_bundle=dyn_bundle,
            metrics=metrics,
            abl_shift_auc=float(abl2_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"]),
            abl_perm_auc=float(abl3_perm_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"]),
            abl_rev_auc=float(abl3_rev_res["metrics"]["ECIT_DynCmin_CAL"]["auroc"]),
            rotation=rotation,
            verdict=verdict,
            out_path=OUTLET_PNG,
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Wave 9C (exp47 / IDEA-050): Dynamic C_min(t) Political Real Benchmark."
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

    print(f"exp47_dynamic_cmin_political_real ({res['mode']}) finished in {elapsed:.3f} s")
    print(
        f"  Dataset SHA-256 : {res['dataset']['series_payload_sha256'][:16]}... "
        f"({res['dataset']['time_range']['n_months']}m, 7 context channels, "
        f"{res['protocol']['n_events_total']} collapse onsets: "
        f"{res['protocol']['n_events_train']} train / {res['protocol']['n_events_test']} test)"
    )
    print(
        f"  Strict causality: passed={res['invariants']['strict_causality_passed']} "
        f"max_abs_diff={res['invariants']['strict_causality_max_abs_diff']:.1f} "
        f"pair_mismatches={res['invariants']['strict_causality_pair_mismatches']}"
    )
    print("  Fair Multivariate Duel (W=24m, fsw=rolling, 1985-01..2024-12):")
    for k in (
        "ECIT_DynCmin_TAU",
        "ECIT_DynCmin_CAL",
        "ECIT_DynCmin_OR",
        "ECIT_Static_TAU",
        "ECIT_Static_CAL",
        "Multivar_Max_CSD_VAR",
        "PCA1_CSD_VAR",
        "PCA1_CSD_AR1",
        "CSD_VAR",
        "CSD_COMBO",
    ):
        m = res["primary_comparison"][k]
        print(
            f"    {k:21s} | AUROC={m['auroc']:.4f} CI95=[{m['auroc_ci95'][0]:.3f}, {m['auroc_ci95'][1]:.3f}] "
            f"| FPR@80={m['fpr_at_80_tpr']:.4f} | TestFPR={m['test_fpr_calibrated']:.4f} "
            f"| Lead={m['median_lead_time_months']:.1f}m ({m['events_detected']}/{m['events_total']})"
        )
    a1 = res["ablations"]["ablation_and_to_or"]
    a2 = res["ablations"]["ablation_circular_shift_E"]
    a3p = res["ablations"]["ablation_surrogates"]["permuted"]
    a3r = res["ablations"]["ablation_surrogates"]["reversed"]
    print(
        f"  Ablations: AND->OR dAUROC={a1['delta_auroc_and_minus_or']:+.4f} dFPR@80={a1['delta_fpr_or_minus_and']:+.4f} | "
        f"ShiftE(MI {a2['mean_selected_mi_bits_original']:.3f}->{a2['mean_selected_mi_bits_shifted']:.3f}, "
        f"AIC {a2['mean_ax_aic_bits_original']:.3f}->{a2['mean_ax_aic_bits_shifted']:.3f}) "
        f"CAL={a2['metrics']['ECIT_DynCmin_CAL']['auroc']:.4f} | "
        f"Perm CAL={a3p['metrics']['ECIT_DynCmin_CAL']['auroc']:.4f} | "
        f"Rev CAL={a3r['metrics']['ECIT_DynCmin_CAL']['auroc']:.4f}"
    )
    print(
        f"  Rotation Map    : {res['cmin_rotation_analysis']['n_unique_pairs_used']}/21 pairs, "
        f"{res['cmin_rotation_analysis']['n_pair_switches']} switches, "
        f"stiffness={res['cmin_rotation_analysis']['stiffness_proxy_max_over_min']:.2f}"
    )
    print(f"  VERDICT         : {res['verdict']}")
    if args.fast and elapsed >= 3.0:
        raise RuntimeError(f"--fast mode exceeded 3.0 s budget: {elapsed:.3f} s")


if __name__ == "__main__":
    main()
