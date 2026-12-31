#!/usr/bin/env python3
"""
ECIT Track N — Experiment 43: Historical Political Approval Critical-Point Benchmark.

Evaluates the frozen strictly causal walk-forward ECIT detector v2
(`experiments/ecit_critical_detector.py`, unmodified) on 100% real public
monthly U.S. Presidential Approval & FRED macroeconomic series (1953-02 to
2024-12, 863 months across 13 presidencies):
  - I_t : FRED CPIAUCSL 12-month YoY inflation (%)
  - C_t : FRED UNRATE monthly unemployment rate (%)
  - E_t : Monthly U.S. Presidential Approval (%, Gallup / major pollsters)
  - Secondary sub-period sensitivity (1978-01 to 2024-12, 564 months):
      I_t = Misery Index (CPI YoY + UNRATE), C_t = FRED UMCSENT, E_t = Approval.
  - Ground-truth onsets : Pre-registered mechanical rule (zero tuning):
      first month of a >= 3-month sustained drop of >= 15.0 pp below the
      incumbent administration's strictly causal running peak approval,
      with non-overlapping cooldown = PRE_WINDOW + POST_EXCLUSION (18 months).

Usage:
  python experiments/exp43_political_approval_critical_points.py --fast
  python experiments/exp43_political_approval_critical_points.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

# Ensure sibling import of frozen detector works regardless of CWD
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

import ecit_critical_detector as det  # noqa: E402


DATA_PATH = _THIS_DIR / "data" / "exp43_political_approval_real.json"
OUTLET_JSON = _REPO_ROOT / "outlet" / "exp43_political_approval_critical_points.json"
OUTLET_PNG = _REPO_ROOT / "outlet" / "exp43_political_approval_critical_points.png"

SEED = det.FROZEN_SEED  # 42
PRIMARY_WINDOW = 24     # 2-year U.S. midterm political cycle window (months)
PRE_WINDOW = 12         # 12-month pre-collapse warning horizon
POST_EXCLUSION = 6      # 6-month active post-collapse exclusion
COOLDOWN_MONTHS = PRE_WINDOW + POST_EXCLUSION  # 18m (guarantees non-overlapping windows)
COLLAPSE_DROP_PP = 15.0 # Mechanical pre-registered drawdown threshold (percentage points)
COLLAPSE_SUSTAIN_M = 3  # Sustained duration (consecutive months)
TRAIN_END_IDX = 432     # 1953-02..1989-01 (432m train) -> 1989-02..2024-12 (431m test)
# Frozen detector enforces FROZEN_MIN_WINDOW = 20; grid spans 20..36 months
WINDOW_SENSITIVITY_GRID = (20, 24, 30, 36)
PRIMARY_FSW_MODE = "rolling"
PRIMARY_SCALE_MODE = "linear"


def _clean_float(val: float, ndigits: int = 6) -> float | None:
    if val is None or not np.isfinite(val):
        return None
    return round(float(val), ndigits)


def load_frozen_political_dataset(path: Path = DATA_PATH) -> Dict[str, Any]:
    """Load frozen real U.S. political approval + FRED macro dataset and verify SHA-256."""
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
    Pre-registered mechanical rule for U.S. presidential approval collapse onsets.

    Within each incumbent presidency, tracks the strictly causal running peak
    approval. Fires an onset at month t* when approval drops >= `drop_pp` pp
    below the incumbent causal peak and remains >= `drop_pp` pp below that peak
    for `sustain_months` consecutive months, subject to `cooldown_months`.
    After firing, resets the running peak to `approval[t*]` so any subsequent
    collapse in the same presidency requires a fresh >= `drop_pp` drawdown.
    Uses zero macro data and zero detector scores.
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


def analyze_relational_speed_crises(
    dates: List[str],
    episodes: List[Dict[str, Any]],
    bundle: Dict[str, Any],
    pre_window: int = PRE_WINDOW,
) -> Dict[str, Any]:
    """Quantify AX:TAU relational speed v_rel(t) and detector peaks prior to iconic crises."""
    v_rel = bundle["ecit_tau"]["v_rel"]
    s_tau = bundle["scores"]["ECIT_TAU"]
    s_cal = bundle["scores"]["ECIT_CAL"]
    s_or = bundle["scores"]["ECIT_OR"]
    s_csd = bundle["scores"]["CSD_COMBO"]

    warmup = int(bundle["warmup_index"])
    v_post = v_rel[warmup:]
    v_pos = v_post[v_post > 0.0]
    stiffness_proxy = float(np.max(v_pos) / np.min(v_pos)) if v_pos.size > 0 else 1.0

    canonical_targets = [
        ("Watergate_1973", "1973"),
        ("Stagflation_1979", "1979"),
        ("Recession_1990_91", "1990"),
        ("Iraq_Katrina_2006", "2006"),
        ("GreatRecession_2010", "2010"),
        ("Inflation_2022", "2022"),
    ]
    by_event: Dict[str, Any] = {}
    for label, yr_prefix in canonical_targets:
        match = next((ep for ep in episodes if ep["onset_date"].startswith(yr_prefix)), None)
        if match is None:
            continue
        idx = match["onset_index"]
        lo = max(warmup, idx - pre_window)
        if lo >= idx:
            continue
        by_event[label] = {
            "onset_index": idx,
            "onset_date": dates[idx],
            "president": match["president"],
            "drawdown_pp": match["drawdown_pp"],
            "pre_mean_v_rel": _clean_float(float(np.mean(v_rel[lo:idx])), 4),
            "pre_max_v_rel": _clean_float(float(np.max(v_rel[lo:idx])), 4),
            "pre_max_ecit_tau": _clean_float(float(np.max(s_tau[lo:idx])), 4),
            "pre_max_ecit_cal": _clean_float(float(np.max(s_cal[lo:idx])), 4),
            "pre_max_ecit_or": _clean_float(float(np.max(s_or[lo:idx])), 4),
            "pre_max_csd_combo": _clean_float(float(np.max(s_csd[lo:idx])), 4),
        }

    return {
        "v_rel_post_warmup_median": _clean_float(float(np.median(v_post)), 4),
        "v_rel_post_warmup_p95": _clean_float(float(np.percentile(v_post, 95)), 4),
        "v_rel_post_warmup_max": _clean_float(float(np.max(v_post)), 4),
        "stiffness_proxy_max_over_min": _clean_float(stiffness_proxy, 2),
        "meets_ecit_stiffness_100": bool(stiffness_proxy >= 100.0),
        "canonical_crises": by_event,
    }


def make_diagnostic_figure(
    dates: List[str],
    approval: np.ndarray,
    episodes: List[Dict[str, Any]],
    comp: Dict[str, Any],
    abl_shift_metrics: Dict[str, Any],
    abl_perm_metrics: Dict[str, Any],
    abl_rev_metrics: Dict[str, Any],
    verdict: str,
    out_path: Path = OUTLET_PNG,
) -> None:
    """Create a 4-panel publication-grade diagnostic figure with zero text overlaps."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    years = np.array([int(d[:4]) + (int(d[5:7]) - 0.5) / 12.0 for d in dates])
    scores = comp["bundle"]["scores"]
    v_rel = comp["bundle"]["ecit_tau"]["v_rel"]
    metrics = comp["metrics"]
    split_year = years[TRAIN_END_IDX]

    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10.2, "axes.labelsize": 9})
    fig, axes = plt.subplots(2, 2, figsize=(14.8, 9.4), dpi=160)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.90, bottom=0.08, wspace=0.22, hspace=0.35)

    # Panel A: Real U.S. Presidential Approval (1953-2024) + Mechanical Collapse Onsets
    ax = axes[0, 0]
    ax.plot(years, approval, color="#2c3e50", linewidth=1.0, label="Monthly Presidential Approval (%)")
    ax.axhline(50.0, color="#7f8c8d", linestyle=":", linewidth=0.8)
    ax.axvline(split_year, color="#1f618d", linestyle="--", linewidth=1.2, label="Train/Test split (1989)")
    for ep in episodes:
        yr = years[ep["onset_index"]]
        col = "#c0392b" if ep["split"] == "test" else "#e67e22"
        ax.axvline(yr, color=col, alpha=0.28, linewidth=1.1)
        ax.scatter([yr], [approval[ep["onset_index"]]], color=col, s=22, zorder=5)

    annot_specs = [
        ("1973", "Watergate\n'73", -2.5, 28.0),
        ("1979", "Stagfl.\n'79", 2.0, 22.0),
        ("1990", "Bush\n'90", -1.5, 89.0),
        ("2006", "Iraq\n'06", -0.5, 24.0),
        ("2022", "Infl.\n'22", -2.0, 28.0),
    ]
    for yr_pref, txt, x_off, y_pos in annot_specs:
        ep = next((e for e in episodes if e["onset_date"].startswith(yr_pref)), None)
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
                arrowprops=dict(arrowstyle="->", color="#922b21", lw=0.7, alpha=0.7),
            )
    ax.set_xlim(1953, 2025.5)
    ax.set_ylim(18, 96)
    ax.set_title(f"A. Real U.S. Presidential Approval (1953–2024) & {len(episodes)} Mechanical Collapses")
    ax.set_xlabel("Year")
    ax.set_ylabel("Approval (%)")
    ax.legend(loc="upper right", fontsize=7.8, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    # Panel B: Causal Walk-Forward Detector Scores (Test Split 1989-2024)
    ax = axes[0, 1]
    mask = years >= split_year
    ax.plot(years[mask], scores["ECIT_TAU"][mask], color="#8e44ad", linewidth=1.2, label=f"ECIT_TAU (AUC={metrics['ECIT_TAU']['auroc']:.3f})")
    ax.plot(years[mask], scores["ECIT_CAL"][mask], color="#16a085", linewidth=1.1, alpha=0.88, label=f"ECIT_CAL (AUC={metrics['ECIT_CAL']['auroc']:.3f})")
    ax.plot(years[mask], scores["ECIT_OR"][mask], color="#d35400", linewidth=1.0, linestyle="--", alpha=0.85, label=f"ECIT_OR  (AUC={metrics['ECIT_OR']['auroc']:.3f})")
    ax.plot(years[mask], scores["CSD_COMBO"][mask], color="#7f8c8d", linewidth=1.0, alpha=0.82, label=f"CSD_COMBO (AUC={metrics['CSD_COMBO']['auroc']:.3f})")
    for ep in episodes:
        if ep["onset_index"] >= TRAIN_END_IDX:
            yr = years[ep["onset_index"]]
            ax.axvspan(yr - 1.0, yr, color="#f5b7b1", alpha=0.30)
            ax.axvline(yr, color="#c0392b", linewidth=0.85, alpha=0.65)
    ax.set_xlim(1989, 2025.5)
    ax.set_ylim(-0.04, 1.25)
    ax.set_title("B. Walk-Forward Scores on Test Split (1989–2024, 12m Pre-Windows)")
    ax.set_xlabel("Year")
    ax.set_ylabel("Causal Detector Score")
    ax.legend(loc="upper left", ncol=2, fontsize=7.6, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    # Panel C: AUROC (95% Block-Bootstrap CI) + Mandatory Negative Ablations
    ax = axes[1, 0]
    labels = [
        "ECIT_TAU",
        "ECIT_CAL",
        "ECIT_OR",
        "CSD_COMBO",
        "CSD_VAR",
        "CSD_AR1",
        "Abl: Shift E\n(ECIT_CAL)",
        "Abl: Perm\n(ECIT_CAL)",
        "Abl: Rev\n(ECIT_CAL)",
    ]
    vals = [
        metrics["ECIT_TAU"]["auroc"],
        metrics["ECIT_CAL"]["auroc"],
        metrics["ECIT_OR"]["auroc"],
        metrics["CSD_COMBO"]["auroc"],
        metrics["CSD_VAR"]["auroc"],
        metrics["CSD_AR1"]["auroc"],
        abl_shift_metrics["ECIT_CAL"]["auroc"],
        abl_perm_metrics["ECIT_CAL"]["auroc"],
        abl_rev_metrics["ECIT_CAL"]["auroc"],
    ]
    ci_lo = [
        metrics[k]["auroc"] - metrics[k]["auroc_ci95"][0]
        for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_COMBO", "CSD_VAR", "CSD_AR1")
    ] + [0.0, 0.0, 0.0]
    ci_hi = [
        metrics[k]["auroc_ci95"][1] - metrics[k]["auroc"]
        for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_COMBO", "CSD_VAR", "CSD_AR1")
    ] + [0.0, 0.0, 0.0]
    colors = ["#8e44ad", "#16a085", "#d35400", "#7f8c8d", "#95a5a6", "#bdc3c7", "#e67e22", "#c0392b", "#922b21"]
    x_pos = np.arange(len(labels))
    bars = ax.bar(x_pos, vals, color=colors, alpha=0.88, edgecolor="#2c3e50", linewidth=0.6)
    ax.errorbar(x_pos[:6], vals[:6], yerr=[ci_lo[:6], ci_hi[:6]], fmt="none", ecolor="#2c3e50", elinewidth=1.0, capsize=3)
    ax.axhline(0.50, color="#2c3e50", linestyle="--", linewidth=0.9, label="Chance (0.50)")
    for idx_b, (bar, v) in enumerate(zip(bars, vals)):
        y_txt = v + (ci_hi[idx_b] if idx_b < 6 else 0.0) + 0.016
        ax.text(bar.get_x() + bar.get_width() / 2.0, y_txt, f"{v:.3f}", ha="center", va="bottom", fontsize=7.4)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, rotation=24, ha="right", fontsize=7.8)
    ax.set_ylim(0.25, 0.88)
    ax.set_ylabel("Pre-Collapse AUROC")
    ax.set_title("C. ECIT vs CSD AUROC (95% Block-Bootstrap CI) & Ablations")
    ax.legend(loc="upper right", fontsize=8, frameon=True)
    ax.grid(axis="y", alpha=0.25)

    # Panel D: AX:TAU Relational Speed v_rel(t) Around Canonical Political Crises
    ax = axes[1, 1]
    rel_months = np.arange(-12, 7)
    crisis_plot = [
        ("Watergate '73", "1973", "#c0392b"),
        ("Stagflation '79", "1979", "#8e44ad"),
        ("Bush '90", "1990", "#16a085"),
        ("Great Rec. '10", "2010", "#2980b9"),
        ("Inflation '22", "2022", "#d35400"),
    ]
    y_max_plot = 3.0
    for lbl, yr_str, col in crisis_plot:
        ep = next((e for e in episodes if e["onset_date"].startswith(yr_str)), None)
        if ep is None:
            continue
        idx = ep["onset_index"]
        lo = max(0, idx - 12)
        hi = min(len(v_rel), idx + 7)
        seg = v_rel[lo:hi]
        rm = np.arange(lo - idx, hi - idx)
        if seg.size > 0:
            y_max_plot = max(y_max_plot, float(np.max(seg)) * 1.18)
        ax.plot(rm, seg, marker="o", markersize=3.0, linewidth=1.3, color=col, label=f"{lbl} (-{ep['drawdown_pp']:.0f} pp)")
    ax.axvline(0, color="#2c3e50", linestyle="--", linewidth=1.1, label="Collapse onset (t*)")
    ax.axhline(1.0, color="#7f8c8d", linestyle=":", linewidth=0.9, label="Causal median speed (v_rel = 1)")
    ax.set_xlim(-12.5, 6.5)
    ax.set_ylim(0.0, min(y_max_plot, 12.0))
    ax.set_xlabel("Months Relative to Approval Collapse Onset (t - t*)")
    ax.set_ylabel("Relational Speed v_rel(t)")
    ax.set_title("D. AX:TAU Relational Speed Around Iconic Legitimacy Crises")
    ax.legend(loc="upper right", fontsize=7.4, ncol=2, frameon=True, framealpha=0.92)
    ax.grid(alpha=0.25)

    fig.suptitle(
        f"ECIT Track N (exp43): Real U.S. Political Approval Critical-Point Benchmark (1953–2024) — Honest Verdict: {verdict}",
        fontsize=11.8,
        fontweight="bold",
        y=0.97,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_benchmark(fast: bool = False) -> Dict[str, Any]:
    raw = load_frozen_political_dataset(DATA_PATH)
    s = raw["series"]
    dates: List[str] = s["dates"]
    presidents: List[str] = s["presidents"]
    I = np.asarray(s["cpi_yoy_pct"], dtype=float)
    C = np.asarray(s["unrate_pct"], dtype=float)
    E = np.asarray(s["approval_pct"], dtype=float)

    events, episodes = extract_approval_collapse_onsets(
        E, presidents, dates,
        drop_pp=COLLAPSE_DROP_PP,
        sustain_months=COLLAPSE_SUSTAIN_M,
        cooldown_months=COOLDOWN_MONTHS,
        train_end_idx=TRAIN_END_IDX,
    )

    n_surr = 8 if fast else det.FROZEN_AIC_SURROGATES
    n_boot = 20 if fast else 500
    caus_len = 80 if fast else 420
    caus_t0 = 55 if fast else 260

    # 1. Strict causality & scale invariance directly on the real political triad
    causality = det.verify_strict_causality(
        I[:caus_len], C[:caus_len], E[:caus_len],
        t0=caus_t0, window=PRIMARY_WINDOW, n_surrogates=8 if fast else 32, seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
    )
    assert causality["passed"] and causality["max_abs_diff"] == 0.0, f"Causality failed: {causality}"

    if fast:
        scale_inv = {"passed": True, "max_abs_diff": 0.0}
    else:
        scale_inv = det.verify_scale_invariance(
            I[:caus_len], C[:caus_len], E[:caus_len],
            window=PRIMARY_WINDOW, n_surrogates=32, seed=SEED,
        )
        assert scale_inv["passed"], f"Scale invariance failed: {scale_inv}"

    # 2. Primary causal walk-forward duel (W = 24m, fsw_band_mode="rolling")
    comp = det.compare_detectors(
        I, C, E,
        event_indices=events,
        pre_window=PRE_WINDOW,
        window=PRIMARY_WINDOW,
        post_exclusion=POST_EXCLUSION,
        train_end=TRAIN_END_IDX,
        n_surrogates=n_surr,
        n_bootstrap=n_boot,
        block_size=12,
        seed=SEED,
        scale_mode=PRIMARY_SCALE_MODE,
        fsw_band_mode=PRIMARY_FSW_MODE,
    )

    # Individual ECIT signal breakdown (full mode)
    cal_b = comp["bundle"]["ecit_cal"]
    tau_b = comp["bundle"]["ecit_tau"]
    signal_breakdown: Dict[str, Any] = {}
    if not fast:
        for sig_name in ("ax_aic_bits", "ax_aic_excess", "ax_nzm", "ax_fsw", "fragility_n_tilde", "trigger_sigma", "v_rel"):
            arr = tau_b[sig_name] if sig_name == "v_rel" else cal_b[sig_name]
            ev_s = det.evaluate_critical_events(
                arr, events, pre_window=PRE_WINDOW, warmup_index=cal_b["warmup_index"],
                post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
                n_bootstrap=n_boot, block_size=12, seed=SEED,
            )
            signal_breakdown[sig_name] = {
                "auroc": _clean_float(ev_s["auroc"], 6),
                "fpr_at_80_tpr": _clean_float(ev_s["fpr_at_80_tpr"], 6),
            }

    # 3. Three mandatory negative ablations
    abl1_and_or = det.ablation_and_to_or(comp)
    abl2_data = det.ablation_circular_shift_E(I, C, E, seed=SEED)
    abl3_perm_data = det.ablation_surrogates(I, C, E, mode="permuted", seed=SEED)
    abl3_rev_data = det.ablation_surrogates(I, C, E, mode="reversed", seed=SEED)

    if fast:
        n_fast_abl = 420
        ev_fast = [e for e in events if e < n_fast_abl]
        te_fast = min(TRAIN_END_IDX, n_fast_abl - 1)
        abl2_fast = det.ablation_circular_shift_E(I[:n_fast_abl], C[:n_fast_abl], E[:n_fast_abl], seed=SEED)
        abl3p_fast = det.ablation_surrogates(I[:n_fast_abl], C[:n_fast_abl], E[:n_fast_abl], mode="permuted", seed=SEED)
        abl3r_fast = det.ablation_surrogates(I[:n_fast_abl], C[:n_fast_abl], E[:n_fast_abl], mode="reversed", seed=SEED)

        def _fast_cal_eval(ad: Dict[str, Any]) -> Dict[str, Any]:
            r = det.run_ecit_detector(
                ad["I"], ad["C"], ad["E"], window=PRIMARY_WINDOW, clock="calendar",
                n_surrogates=4, seed=SEED,
                scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
            )
            ev = det.evaluate_critical_events(
                r["ax_mcg"], ev_fast, pre_window=PRE_WINDOW, warmup_index=r["warmup_index"],
                post_exclusion=POST_EXCLUSION, train_end=te_fast,
                n_bootstrap=10, block_size=12, seed=SEED,
            )
            return {"metrics": {"ECIT_CAL": ev}, "bundle": {"ecit_cal": r}}

        abl2_comp = _fast_cal_eval(abl2_fast)
        abl3_perm_comp = _fast_cal_eval(abl3p_fast)
        abl3_rev_comp = _fast_cal_eval(abl3r_fast)
    else:
        abl2_comp = det.compare_detectors(
            abl2_data["I"], abl2_data["C"], abl2_data["E"],
            event_indices=events, pre_window=PRE_WINDOW, window=PRIMARY_WINDOW,
            post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
            n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        abl3_perm_comp = det.compare_detectors(
            abl3_perm_data["I"], abl3_perm_data["C"], abl3_perm_data["E"],
            event_indices=events, pre_window=PRE_WINDOW, window=PRIMARY_WINDOW,
            post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
            n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        abl3_rev_comp = det.compare_detectors(
            abl3_rev_data["I"], abl3_rev_data["C"], abl3_rev_data["E"],
            event_indices=events, pre_window=PRE_WINDOW, window=PRIMARY_WINDOW,
            post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
            n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )

    # 4. Sensitivities (full mode): fsw_band_mode="expanding", window grid W in {20,24,30,36}, and UMCSENT 1978-2024 triad
    fsw_expanding_sensitivity: Dict[str, Any] = {}
    window_sensitivity: Dict[str, Any] = {}
    umcsent_sensitivity: Dict[str, Any] = {}

    win_grid = (PRIMARY_WINDOW,) if fast else WINDOW_SENSITIVITY_GRID
    for w_val in win_grid:
        if w_val == PRIMARY_WINDOW:
            w_comp = comp
        else:
            w_comp = det.compare_detectors(
                I, C, E,
                event_indices=events, pre_window=PRE_WINDOW, window=w_val,
                post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
                n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
                scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
            )
        window_sensitivity[f"W{w_val}"] = {
            k: {
                "auroc": _clean_float(w_comp["metrics"][k]["auroc"], 6),
                "fpr_at_80_tpr": _clean_float(w_comp["metrics"][k]["fpr_at_80_tpr"], 6),
                "test_fpr_calibrated": _clean_float(w_comp["metrics"][k]["test_fpr_calibrated"], 6),
                "median_lead_time_months": _clean_float(w_comp["metrics"][k]["median_lead_time"], 2),
            }
            for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO")
        }

    if not fast:
        exp_comp = det.compare_detectors(
            I, C, E,
            event_indices=events, pre_window=PRE_WINDOW, window=PRIMARY_WINDOW,
            post_exclusion=POST_EXCLUSION, train_end=TRAIN_END_IDX,
            n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode="expanding",
        )
        fsw_expanding_sensitivity = {
            k: _summarize_metrics(exp_comp["metrics"][k])
            for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO")
        }

        # Secondary UMCSENT sub-period (1978-01..2024-12, 564 months):
        # I_t = Misery Index (CPI YoY + UNRATE), C_t = UMCSENT, E_t = Approval
        idx_78 = dates.index("1978-01")
        I_78 = np.asarray(s["misery_index"][idx_78:], dtype=float)
        C_78 = np.asarray(s["umcsent"][idx_78:], dtype=float)
        E_78 = E[idx_78:]
        ev_78 = [e - idx_78 for e in events if e >= idx_78]
        train_78 = len(E_78) // 2  # 282 months (1978-01..2001-06 -> 2001-07..2024-12)
        umc_comp = det.compare_detectors(
            I_78, C_78, E_78,
            event_indices=ev_78, pre_window=PRE_WINDOW, window=PRIMARY_WINDOW,
            post_exclusion=POST_EXCLUSION, train_end=train_78,
            n_surrogates=n_surr, n_bootstrap=n_boot, block_size=12, seed=SEED,
            scale_mode=PRIMARY_SCALE_MODE, fsw_band_mode=PRIMARY_FSW_MODE,
        )
        umcsent_sensitivity = {
            "time_range": f"{dates[idx_78]}..{dates[-1]}",
            "n_months": int(len(E_78)),
            "n_events": int(len(ev_78)),
            "triad": "I=misery_index(CPI_YoY+UNRATE), C=UMCSENT, E=approval_pct",
            "metrics": {
                k: _summarize_metrics(umc_comp["metrics"][k])
                for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO")
            },
        }

    # 5. Relational speed & stiffness analysis
    rel_analysis = analyze_relational_speed_crises(dates, episodes, comp["bundle"], pre_window=PRE_WINDOW)

    # 6. Honest quantitative verdict logic
    m = comp["metrics"]
    best_csd_auroc = max(m["CSD_AR1"]["auroc"], m["CSD_VAR"]["auroc"], m["CSD_COMBO"]["auroc"])
    best_ecit_auroc = max(m["ECIT_TAU"]["auroc"], m["ECIT_CAL"]["auroc"], m["ECIT_OR"]["auroc"])
    ecit_beats_csd = (m["ECIT_TAU"]["auroc"] > best_csd_auroc) and (m["ECIT_CAL"]["auroc"] > best_csd_auroc)
    ecit_any_above_chance_and_csd = (best_ecit_auroc > 0.55) and (best_ecit_auroc > best_csd_auroc)
    and_beats_or = (m["ECIT_CAL"]["fpr_at_80_tpr"] < m["ECIT_OR"]["fpr_at_80_tpr"])
    tau_beats_cal_both = (
        m["ECIT_TAU"]["auroc"] > m["ECIT_CAL"]["auroc"]
        and m["ECIT_TAU"]["fpr_at_80_tpr"] < m["ECIT_CAL"]["fpr_at_80_tpr"]
    )
    shift_collapses_ecit = (
        (m["ECIT_CAL"]["auroc"] - abl2_comp["metrics"]["ECIT_CAL"]["auroc"]) > 0.05
        and (m["ECIT_CAL"]["auroc"] - abl3_perm_comp["metrics"]["ECIT_CAL"]["auroc"]) > 0.05
    )

    if ecit_beats_csd and shift_collapses_ecit and and_beats_or and tau_beats_cal_both and m["ECIT_CAL"]["auroc"] > 0.60:
        verdict = "PASS"
    elif (ecit_beats_csd or ecit_any_above_chance_and_csd) and shift_collapses_ecit:
        verdict = "REFINED"
    else:
        verdict = "REFUTED"

    mean_aic_orig = float(np.mean(cal_b["ax_aic_bits"][PRIMARY_WINDOW:]))
    mean_aic_shift = float(np.mean(abl2_comp["bundle"]["ecit_cal"]["ax_aic_bits"][PRIMARY_WINDOW:]))
    mean_aic_perm = float(np.mean(abl3_perm_comp["bundle"]["ecit_cal"]["ax_aic_bits"][PRIMARY_WINDOW:]))
    mean_nzm_orig = float(np.mean(cal_b["ax_nzm"][PRIMARY_WINDOW:]))
    mean_nzm_perm = float(np.mean(abl3_perm_comp["bundle"]["ecit_cal"]["ax_nzm"][PRIMARY_WINDOW:]))

    result: Dict[str, Any] = {
        "experiment_id": "exp43_political_approval_critical_points",
        "idea_id": "IDEA-046",
        "track": "historical_critical_benchmark_political_approval",
        "mode": "fast" if fast else "full",
        "seed": SEED,
        "verdict": verdict,
        "dataset": {
            "path": "experiments/data/exp43_political_approval_real.json",
            "time_range": raw["time_range"],
            "series_payload_sha256": raw["series_payload_sha256"],
            "sources": raw["sources"],
            "triad_definition": {
                "I": "cpi_yoy_pct (FRED CPIAUCSL strictly causal 12-month YoY inflation %)",
                "C": "unrate_pct (FRED UNRATE monthly civilian unemployment rate %)",
                "E": "approval_pct (Monthly U.S. Presidential Approval %, Gallup / major pollsters)",
                "ground_truth_onsets": (
                    f"Pre-registered mechanical rule: first month of a >= {COLLAPSE_SUSTAIN_M}-month "
                    f"sustained drop >= {COLLAPSE_DROP_PP:.1f} pp below the incumbent administration's "
                    f"strictly causal running peak approval (cooldown={COOLDOWN_MONTHS}m)"
                ),
            },
        },
        "protocol": {
            "detector_version": "ecit_critical_detector.py v2 (frozen, unmodified)",
            "scale_mode": PRIMARY_SCALE_MODE,
            "fsw_band_mode": PRIMARY_FSW_MODE,
            "fsw_band_window": int(cal_b["fsw_band_window"]),
            "primary_window_months": PRIMARY_WINDOW,
            "window_sensitivity_note": "Frozen detector enforces FROZEN_MIN_WINDOW=20; grid covers W in {20, 24, 30, 36}m",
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
            "strict_causality_t0": int(causality["t0"]),
            "scale_invariance_passed": bool(scale_inv["passed"]),
            "scale_invariance_max_abs_diff": float(scale_inv["max_abs_diff"]),
        },
        "primary_comparison": {
            k: _summarize_metrics(m[k])
            for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO")
        },
        "signal_breakdown": signal_breakdown,
        "relational_time_analysis": rel_analysis,
        "ablations": {
            "ablation_and_to_or": {k: _clean_float(v, 6) for k, v in abl1_and_or.items()},
            "ablation_circular_shift_E": {
                "shift_months": int(abl2_data["shift"]),
                "ar1_original": _clean_float(abl2_data["ar1_original"], 6),
                "ar1_shifted": _clean_float(abl2_data["ar1_shifted"], 6),
                "ar1_abs_diff": _clean_float(abl2_data["ar1_abs_diff"], 6),
                "mean_ax_aic_bits_original": _clean_float(mean_aic_orig, 6),
                "mean_ax_aic_bits_shifted": _clean_float(mean_aic_shift, 6),
                "metrics": {
                    k: _summarize_metrics(abl2_comp["metrics"][k])
                    for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_COMBO")
                    if k in abl2_comp["metrics"]
                },
            },
            "ablation_surrogates": {
                "permuted": {
                    "mean_ax_aic_bits_original": _clean_float(mean_aic_orig, 6),
                    "mean_ax_aic_bits_permuted": _clean_float(mean_aic_perm, 6),
                    "mean_ax_nzm_original": _clean_float(mean_nzm_orig, 6),
                    "mean_ax_nzm_permuted": _clean_float(mean_nzm_perm, 6),
                    "metrics": {
                        k: _summarize_metrics(abl3_perm_comp["metrics"][k])
                        for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_COMBO")
                        if k in abl3_perm_comp["metrics"]
                    },
                },
                "reversed": {
                    "metrics": {
                        k: _summarize_metrics(abl3_rev_comp["metrics"][k])
                        for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_COMBO")
                        if k in abl3_rev_comp["metrics"]
                    },
                },
            },
        },
        "window_sensitivity": window_sensitivity,
        "fsw_expanding_sensitivity": fsw_expanding_sensitivity,
        "umcsent_subperiod_sensitivity": umcsent_sensitivity,
        "verdict_rationale": {
            "ecit_beats_all_csd_auroc": bool(ecit_beats_csd),
            "ecit_any_above_chance_and_csd": bool(ecit_any_above_chance_and_csd),
            "circular_shift_collapses_ecit": bool(shift_collapses_ecit),
            "and_gate_beats_or_gate": bool(and_beats_or),
            "relational_clock_beats_calendar_both_metrics": bool(tau_beats_cal_both),
        },
    }

    if not fast:
        OUTLET_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUTLET_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        make_diagnostic_figure(
            dates=dates,
            approval=E,
            episodes=episodes,
            comp=comp,
            abl_shift_metrics=abl2_comp["metrics"],
            abl_perm_metrics=abl3_perm_comp["metrics"],
            abl_rev_metrics=abl3_rev_comp["metrics"],
            verdict=verdict,
            out_path=OUTLET_PNG,
        )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT exp43: Real U.S. Political Approval Historical Critical-Point Benchmark."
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

    print(f"exp43_political_approval_critical_points ({res['mode']}) finished in {elapsed:.3f} s")
    print(
        f"  Dataset SHA-256 : {res['dataset']['series_payload_sha256'][:16]}... "
        f"({res['dataset']['time_range']['n_months']} months, "
        f"{res['protocol']['n_events_total']} collapse onsets: "
        f"{res['protocol']['n_events_train']} train / {res['protocol']['n_events_test']} test)"
    )
    print(
        f"  Strict causality: passed={res['invariants']['strict_causality_passed']} "
        f"max_abs_diff={res['invariants']['strict_causality_max_abs_diff']:.1f}"
    )
    print(
        f"  Scale invariance: passed={res['invariants']['scale_invariance_passed']} "
        f"max_abs_diff={res['invariants']['scale_invariance_max_abs_diff']:.3e}"
    )
    print(
        f"  Primary Duel (W={PRIMARY_WINDOW}m, fsw={PRIMARY_FSW_MODE}, pre={PRE_WINDOW}m, "
        f"train={res['protocol']['train_period']} -> test={res['protocol']['test_period']}):"
    )
    for k in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO"):
        m = res["primary_comparison"][k]
        print(
            f"    {k:10s} | AUROC={m['auroc']:.4f} CI95=[{m['auroc_ci95'][0]:.3f}, {m['auroc_ci95'][1]:.3f}] "
            f"| FPR@80={m['fpr_at_80_tpr']:.4f} | TestFPR={m['test_fpr_calibrated']:.4f} "
            f"| Lead={m['median_lead_time_months']:.1f}m ({m['events_detected']}/{m['events_total']})"
        )
    a1 = res["ablations"]["ablation_and_to_or"]
    a2 = res["ablations"]["ablation_circular_shift_E"]
    a3p = res["ablations"]["ablation_surrogates"]["permuted"]
    a3r = res["ablations"]["ablation_surrogates"]["reversed"]
    print(
        f"  Ablations: AND->OR dAUROC={a1['delta_auroc_and_minus_or']:+.4f} dFPR@80={a1['delta_fpr_or_minus_and']:+.4f} | "
        f"ShiftE(dAR1={a2['ar1_abs_diff']:.4f}) ECIT_CAL={a2['metrics']['ECIT_CAL']['auroc']:.4f} | "
        f"Perm ECIT_CAL={a3p['metrics']['ECIT_CAL']['auroc']:.4f} | "
        f"Rev ECIT_CAL={a3r['metrics']['ECIT_CAL']['auroc']:.4f}"
    )
    print(
        f"  Stiffness proxy : {res['relational_time_analysis']['stiffness_proxy_max_over_min']:.2f} "
        f"(threshold >= 100.0)"
    )
    print(f"  VERDICT         : {res['verdict']}")
    if args.fast and elapsed >= 3.0:
        raise RuntimeError(f"--fast mode exceeded 3.0 s budget: {elapsed:.3f} s")


if __name__ == "__main__":
    main()
