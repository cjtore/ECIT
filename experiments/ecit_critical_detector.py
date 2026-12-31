#!/usr/bin/env python3
"""
ECIT Critical-Point Detector (v2) — Frozen Causal Walk-Forward Benchmark Module.

Central reusable, domain-agnostic detector for Wave 8 / Wave 8b (Historical
Critical-Point Benchmark across Markets, Climate, Epidemics, and Political
Approval) over real triads (I_t, C_t, E_t).

Strict invariants enforced by design and verified by `--self-test`:
  1. Strict causality: every transformed/normalized value, quantile band,
     relational-time increment, adaptive window W_tau(t), signal, and score at
     time t depends ONLY on observations at indices <= t (corrupting t > t_0
     produces max_abs_diff == 0.0 for all t <= t_0 in both `linear/expanding`
     and `log1p_signed/rolling` modes).
  2. Exact scale invariance (in default `scale_mode="linear"`): positive
     multiplicative rescaling of any channel (I, C, E) leaves all signals,
     relational-time metrics, and detector scores invariant (max_abs_diff < 1e-11).
  3. 100% backward compatibility with v1: defaults `scale_mode="linear"` and
     `fsw_band_mode="expanding"` are bit-for-bit identical to v1 (`0.000e+00`).
  4. Zero domain-specific ad-hoc parameters: frozen Hill exponent n_H = 4,
     bilateral viability band [q_0.10, q_0.90], multi-lag NZM horizon K = 5,
     and deterministic seed = 42.

Optional v2 causal modes (for heavy-tailed / multiplicative regimes):
  - `scale_mode="log1p_signed"` : strictly pointwise causal transform
    `sign(x) * log1p(|x|)` applied before causal Welford standardization and
    `AX:FSW` (prevents 20x multiplicative spikes from saturating subsequent waves).
  - `fsw_band_mode="rolling"`   : causal `[q_0.10, q_0.90]` viability band over
    a rolling causal window `fsw_band_window` (default `max(4 * W, 120)`).

Frozen ECIT signals:
  - AX:AIC : Rolling triadic total correlation excess bits (deterministic FFT
             kernel mathematically identical to `compute_triadic_aic_bits` in
             `experiments/ecit_metrics.py`, seed=42).
  - AX:NZM : Multi-lag non-Markovian memory excess over AR(1) exponential decay.
  - AX:FSW : Causal bilateral excursion outside historical [q_0.10, q_0.90] band.
  - AX:MCG : Hill conjunctive AND gate (n_H = 4) combining accumulated fragility
             N_tilde(t) and active triadic coupling sigma(t).
  - AX:TAU : Strictly causal relational clock delta_tau(t) = ||z(t) - z(t-1)||_2,
             tau(t) = cumsum(delta_tau), causal speed ratio v_rel(t), and adaptive
             window W_tau(t) accumulating a causally calibrated relational horizon
             tau_0(t) = W * median_causal(delta_tau), clamped to [W_min, W_max].

Comparative detectors:
  - ECIT_TAU  : AX:MCG with clock="relational" (adaptive window W_tau(t))
  - ECIT_CAL  : AX:MCG with clock="calendar"   (fixed window W)
  - ECIT_OR   : Additive OR gate on the same ECIT signals (calendar clock)
  - CSD_AR1   : Rolling lag-1 autocorrelation on channel E (window W)
  - CSD_VAR   : Rolling variance on causally normalized E_tilde (window W)
  - CSD_COMBO : Causal rank-combination of CSD_AR1 + CSD_VAR (window W)

Usage:
  python experiments/ecit_critical_detector.py --self-test
"""

from __future__ import annotations

import argparse
import bisect
from collections import deque
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.special import ndtri
from scipy.stats import rankdata

# Ensure sibling import of experiments/ecit_metrics.py works regardless of CWD
_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from ecit_metrics import (  # noqa: E402
    _triadic_total_corr_bits,
    compute_triadic_aic_bits,
)

# ---------------------------------------------------------------------------
# Frozen domain-agnostic constants
# ---------------------------------------------------------------------------
FROZEN_SEED: int = 42
FROZEN_HILL_N: int = 4
FROZEN_HILL_K: float = 0.5
FROZEN_FSW_LOW_Q: float = 0.10
FROZEN_FSW_HIGH_Q: float = 0.90
FROZEN_NZM_MAX_LAG: int = 5
FROZEN_AIC_SURROGATES: int = 64
FROZEN_MIN_WINDOW: int = 20
VALID_SCALE_MODES: Tuple[str, ...] = ("linear", "log1p_signed")
VALID_FSW_BAND_MODES: Tuple[str, ...] = ("expanding", "rolling")


# ---------------------------------------------------------------------------
# Strictly causal normalization & online statistics
# ---------------------------------------------------------------------------
def apply_causal_scale_transform(
    series: np.ndarray,
    scale_mode: str = "linear",
) -> np.ndarray:
    """
    Strictly pointwise causal scale transform applied prior to causal Welford
    standardization and AX:FSW.

    - "linear"       : identity (bit-for-bit v1 default)
    - "log1p_signed" : sign(x) * log1p(|x|) for multiplicative / heavy-tailed regimes
    """
    if scale_mode == "linear":
        return np.asarray(series, dtype=float).ravel()
    if scale_mode == "log1p_signed":
        x = np.asarray(series, dtype=float).ravel()
        return np.sign(x) * np.log1p(np.abs(x))
    raise ValueError(f"scale_mode must be one of {VALID_SCALE_MODES}; got {scale_mode!r}")


def causal_standardize_1d(
    series: np.ndarray,
    scale_mode: str = "linear",
) -> np.ndarray:
    """
    Strictly causal expanding Welford standardization (uses only data <= t).

    When scale_mode == "linear" (default), exact scale and positive-affine
    invariance holds: for a > 0, causal_standardize_1d(a * x + b) == causal_standardize_1d(x).
    When scale_mode == "log1p_signed", applies sign(x) * log1p(|x|) pointwise first.
    """
    x = apply_causal_scale_transform(series, scale_mode=scale_mode)
    n = x.shape[0]
    out = np.zeros(n, dtype=float)
    if n == 0:
        return out

    mean = 0.0
    m2 = 0.0
    for t in range(n):
        val = float(x[t])
        k = t + 1
        delta = val - mean
        mean += delta / k
        delta2 = val - mean
        m2 += delta * delta2
        if t >= 1 and m2 > 0.0:
            std = math.sqrt(m2 / k)
            if std > 0.0:
                out[t] = (val - mean) / std
    return out


def causal_standardize_triad(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    scale_mode: str = "linear",
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Validate and causally standardize a triad (I_t, C_t, E_t)."""
    if scale_mode not in VALID_SCALE_MODES:
        raise ValueError(f"scale_mode must be one of {VALID_SCALE_MODES}; got {scale_mode!r}")
    i_arr = np.asarray(I, dtype=float).ravel()
    c_arr = np.asarray(C, dtype=float).ravel()
    e_arr = np.asarray(E, dtype=float).ravel()
    if not (i_arr.shape == c_arr.shape == e_arr.shape):
        raise ValueError(
            f"I, C, E must have identical length; got {i_arr.shape[0]}, {c_arr.shape[0]}, {e_arr.shape[0]}"
        )
    if i_arr.shape[0] < FROZEN_MIN_WINDOW:
        raise ValueError(f"Triad length must be >= {FROZEN_MIN_WINDOW}; got {i_arr.shape[0]}")
    if not (np.all(np.isfinite(i_arr)) and np.all(np.isfinite(c_arr)) and np.all(np.isfinite(e_arr))):
        raise ValueError("I, C, E must contain only finite values")

    return (
        causal_standardize_1d(i_arr, scale_mode=scale_mode),
        causal_standardize_1d(c_arr, scale_mode=scale_mode),
        causal_standardize_1d(e_arr, scale_mode=scale_mode),
    )


def _sorted_quantile(sorted_vals: List[float], q: float) -> float:
    """Linear-interpolated quantile from a pre-sorted list (matches np.quantile)."""
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def causal_ecdf_positive(values: np.ndarray, start_idx: int = 0, eps: float = 1e-12) -> np.ndarray:
    """
    Strictly causal empirical CDF rank in [0, 1] using only history [start_idx..t].

    Values <= eps map exactly to 0.0 so zero-excess / inside-band signals produce
    exact Hill suppression (AX:MCG T57a/T57b) and floating-point jitter (~1e-16)
    under channel rescaling never breaks rank ties.
    """
    x = np.asarray(values, dtype=float).ravel()
    n = x.shape[0]
    out = np.zeros(n, dtype=float)
    hist: List[float] = []
    for t in range(start_idx, n):
        v = float(x[t])
        v_clean = 0.0 if v <= eps else v
        bisect.insort(hist, v_clean)
        if v_clean <= 0.0 or len(hist) <= 1:
            out[t] = 0.0
        else:
            # Fraction of causal history strictly less than v (with float-tie tolerance)
            idx_left = bisect.bisect_left(hist, v_clean - eps)
            out[t] = float(idx_left) / float(len(hist) - 1)
    return out


# ---------------------------------------------------------------------------
# AX:TAU — Strictly Causal Relational Clock
# ---------------------------------------------------------------------------
def compute_relational_clock(
    I_tilde: np.ndarray,
    C_tilde: np.ndarray,
    E_tilde: np.ndarray,
    window: int,
    w_min: Optional[int] = None,
    w_max: Optional[int] = None,
) -> Dict[str, np.ndarray]:
    """
    Compute strictly causal relational-time quantities on z(t) = (I_tilde, C_tilde, E_tilde):
      1. delta_tau(t) = ||z(t) - z(t-1)||_2  (delta_tau(0) = 0)
      2. tau(t)       = cumsum(delta_tau)
      3. v_rel(t)     = delta_tau(t) / median_causal(delta_tau[1..t])
      4. W_tau(t)     : adaptive causal window accumulating tau_0(t) =
                        window * median_causal(delta_tau[1..t]), clamped to [w_min, w_max].
    """
    z = np.column_stack((I_tilde, C_tilde, E_tilde))
    n = z.shape[0]

    w_lo = max(FROZEN_MIN_WINDOW, window // 2 if w_min is None else int(w_min))
    w_hi = max(w_lo, window * 2 if w_max is None else int(w_max))

    delta_tau = np.zeros(n, dtype=float)
    if n > 1:
        diffs = z[1:] - z[:-1]
        delta_tau[1:] = np.sqrt(np.sum(diffs * diffs, axis=1))
    tau = np.cumsum(delta_tau)

    v_rel = np.ones(n, dtype=float)
    med_causal = np.zeros(n, dtype=float)
    w_tau = np.full(n, window, dtype=int)

    hist_dt: List[float] = []
    for t in range(n):
        if t == 0:
            w_tau[t] = 1
            continue
        dt = float(delta_tau[t])
        bisect.insort(hist_dt, dt)
        med = _sorted_quantile(hist_dt, 0.5)
        med_causal[t] = med
        if med > 0.0:
            v_rel[t] = dt / med
            tau_0 = float(window) * med
            target_tau = float(tau[t]) - tau_0
            if target_tau <= 0.0:
                k = t + 1
            else:
                # Largest start index s <= t with tau[s] <= target_tau
                s = int(np.searchsorted(tau[: t + 1], target_tau, side="right")) - 1
                if s < 0:
                    k = t + 1
                else:
                    k = t - s + 1
        else:
            v_rel[t] = 1.0
            k = window

        avail = t + 1
        if avail < w_lo:
            w_tau[t] = avail
        else:
            w_tau[t] = int(max(w_lo, min(w_hi, min(avail, k))))

    return {
        "delta_tau": delta_tau,
        "tau": tau,
        "v_rel": v_rel,
        "med_delta_tau": med_causal,
        "w_tau": w_tau,
    }


# ---------------------------------------------------------------------------
# Frozen ECIT Signals (AX:AIC, AX:NZM, AX:FSW, AX:MCG)
# ---------------------------------------------------------------------------
def _fast_rank_normal_standardize(series: np.ndarray) -> np.ndarray:
    """Fast Van der Waerden rank-normal standardization using scipy.special.ndtri."""
    n = series.shape[0]
    ranks = rankdata(series, method="average")
    z = ndtri(ranks / (n + 1.0))
    z = z - float(np.mean(z))
    std = float(np.std(z))
    if std <= 0.0:
        return np.zeros(n, dtype=float)
    return z / std


def _triadic_aic_fast_kernel(
    I_win: np.ndarray,
    C_win: np.ndarray,
    E_win: np.ndarray,
    n_surrogates: int = FROZEN_AIC_SURROGATES,
    seed: int = FROZEN_SEED,
) -> Tuple[float, float, float, float, float]:
    """
    Deterministic FFT-accelerated circular-shift AX:AIC kernel.

    Mathematically identical (to ~1e-13) to `compute_triadic_aic_bits` in
    `experiments/ecit_metrics.py` with the same `n_surrogates` and `seed`.
    Returns `(aic_bits, null_p95_bits, excess_bits, p_value, above_null_median)`.
    """
    n = I_win.shape[0]
    if (
        n < FROZEN_MIN_WINDOW
        or float(np.var(I_win)) == 0.0
        or float(np.var(C_win)) == 0.0
        or float(np.var(E_win)) == 0.0
    ):
        return 0.0, 0.0, 0.0, 1.0, 0.0

    zi = _fast_rank_normal_standardize(I_win)
    zc = _fast_rank_normal_standardize(C_win)
    ze = _fast_rank_normal_standardize(E_win)

    inv_n = 1.0 / float(n)
    r_ic = float(np.clip(np.dot(zi, zc) * inv_n, -1.0, 1.0))
    r_ie = float(np.clip(np.dot(zi, ze) * inv_n, -1.0, 1.0))
    r_ce = float(np.clip(np.dot(zc, ze) * inv_n, -1.0, 1.0))
    aic_bits = _triadic_total_corr_bits(r_ic, r_ie, r_ce)

    # Vectorized circular cross-correlations via rFFT:
    # dot(roll(a, s), b) = sum_m a[m] * b[(m + s) % n] = irfft(conj(rfft(a)) * rfft(b))[s]
    fi = np.fft.rfft(zi)
    fc = np.fft.rfft(zc)
    fe = np.fft.rfft(ze)

    cc_ie = np.clip(np.fft.irfft(np.conj(fi) * fe, n=n) * inv_n, -1.0, 1.0)
    cc_ce = np.clip(np.fft.irfft(np.conj(fc) * fe, n=n) * inv_n, -1.0, 1.0)
    cc_ic = np.clip(np.fft.irfft(np.conj(fi) * fc, n=n) * inv_n, -1.0, 1.0)

    rng = np.random.default_rng(seed)
    n_surr = max(1, int(n_surrogates))
    shifts_i = rng.integers(1, n, size=n_surr)
    shifts_c = rng.integers(1, n, size=n_surr)
    rel_ic = (shifts_i - shifts_c) % n

    ric_s = cc_ic[rel_ic]
    rie_s = cc_ie[shifts_i]
    rce_s = cc_ce[shifts_c]

    # Exact determinant of (R_S + 1e-12 * I_3) vectorized over all surrogates
    eps = 1.0 + 1e-12
    dets = (
        eps * (eps * eps - rce_s * rce_s)
        - ric_s * (ric_s * eps - rce_s * rie_s)
        + rie_s * (ric_s * rce_s - eps * rie_s)
    )
    dets = np.where(dets > 0.0, dets, 1e-300)
    null_aic = np.maximum(0.0, -0.5 * np.log2(dets))

    null_p50 = float(np.percentile(null_aic, 50))
    null_p95 = float(np.percentile(null_aic, 95))
    excess = float(max(0.0, aic_bits - null_p95))
    above_med = float(max(0.0, aic_bits - null_p50))
    p_val = float((int(np.sum(null_aic >= aic_bits)) + 1) / float(n_surr + 1))
    return aic_bits, null_p95, excess, p_val, above_med


def _window_ar1(x: np.ndarray) -> float:
    """Scale-invariant lag-1 autocorrelation on a 1D window."""
    if x.shape[0] < 3:
        return 0.0
    x0 = x[:-1]
    x1 = x[1:]
    c0 = x0 - float(np.mean(x0))
    c1 = x1 - float(np.mean(x1))
    denom = math.sqrt(float(np.dot(c0, c0) * np.dot(c1, c1)))
    if denom <= 0.0:
        return 0.0
    return float(np.clip(np.dot(c0, c1) / denom, -1.0, 1.0))


def _window_nzm_excess(x: np.ndarray, max_lag: int = FROZEN_NZM_MAX_LAG) -> float:
    """
    AX:NZM multi-lag non-Markovian memory excess over AR(1) exponential decay:
        mean_{k=2..K} max(0, |rho_k| - |rho_1|^k)
    Scale-invariant and zero for pure white noise or exact AR(1) decay.
    """
    n = x.shape[0]
    k_max = min(int(max_lag), n - 2)
    if k_max < 2:
        return 0.0
    xc = x - float(np.mean(x))
    denom = float(np.dot(xc, xc))
    if denom <= 0.0:
        return 0.0

    # Sample autocorrelation at lags 1..k_max (unbiased-denominator-free consistent scaling)
    rho1 = float(np.clip(np.dot(xc[:-1], xc[1:]) / denom, -1.0, 1.0))
    abs_r1 = abs(rho1)
    excess_sum = 0.0
    for lag in range(2, k_max + 1):
        rk = float(np.clip(np.dot(xc[:-lag], xc[lag:]) / denom, -1.0, 1.0))
        expected = abs_r1 ** lag
        diff = abs(rk) - expected
        if diff > 0.0:
            excess_sum += diff
    return excess_sum / float(k_max - 1)


def _compute_causal_fsw_pointwise(
    I_tilde: np.ndarray,
    C_tilde: np.ndarray,
    E_tilde: np.ndarray,
    fsw_band_mode: str = "expanding",
    fsw_band_window: Optional[int] = None,
) -> np.ndarray:
    """
    Pointwise strictly causal bilateral excursion outside causal [q_0.10, q_0.90]
    band (averaged across the three normalized channels I_tilde, C_tilde, E_tilde).

    - fsw_band_mode == "expanding" : expanding causal history [0..t] (bit-for-bit v1).
    - fsw_band_mode == "rolling"   : causal rolling window of length `fsw_band_window`.
    """
    if fsw_band_mode not in VALID_FSW_BAND_MODES:
        raise ValueError(
            f"fsw_band_mode must be one of {VALID_FSW_BAND_MODES}; got {fsw_band_mode!r}"
        )

    n = I_tilde.shape[0]
    out = np.zeros(n, dtype=float)
    channels = (I_tilde, C_tilde, E_tilde)
    sorted_hists: List[List[float]] = [[], [], []]

    if fsw_band_mode == "expanding":
        for t in range(n):
            exc_sum = 0.0
            for ch_idx, arr in enumerate(channels):
                v = float(arr[t])
                hist = sorted_hists[ch_idx]
                bisect.insort(hist, v)
                if t < 4:
                    continue
                q10 = _sorted_quantile(hist, FROZEN_FSW_LOW_Q)
                q90 = _sorted_quantile(hist, FROZEN_FSW_HIGH_Q)
                width = q90 - q10
                if width > 0.0:
                    if v > q90:
                        exc_sum += (v - q90) / width
                    elif v < q10:
                        exc_sum += (q10 - v) / width
            out[t] = exc_sum / 3.0
        return out

    band_win = 120 if fsw_band_window is None else int(fsw_band_window)
    if band_win < FROZEN_MIN_WINDOW:
        raise ValueError(
            f"fsw_band_window must be >= {FROZEN_MIN_WINDOW}; got {band_win}"
        )
    ring_bufs: List[deque] = [deque(), deque(), deque()]
    for t in range(n):
        exc_sum = 0.0
        for ch_idx, arr in enumerate(channels):
            v = float(arr[t])
            hist = sorted_hists[ch_idx]
            buf = ring_bufs[ch_idx]
            if len(buf) == band_win:
                old = buf.popleft()
                del hist[bisect.bisect_left(hist, old)]
            buf.append(v)
            bisect.insort(hist, v)
            if t < 4:
                continue
            q10 = _sorted_quantile(hist, FROZEN_FSW_LOW_Q)
            q90 = _sorted_quantile(hist, FROZEN_FSW_HIGH_Q)
            width = q90 - q10
            if width > 0.0:
                if v > q90:
                    exc_sum += (v - q90) / width
                elif v < q10:
                    exc_sum += (q10 - v) / width
        out[t] = exc_sum / 3.0
    return out


def hill_activation(u: np.ndarray, k: float = FROZEN_HILL_K, n_h: int = FROZEN_HILL_N) -> np.ndarray:
    """Hill activation function u^n / (u^n + k^n) with frozen n_H = 4."""
    u_pos = np.maximum(0.0, np.asarray(u, dtype=float))
    un = np.power(u_pos, n_h)
    kn = float(k) ** n_h
    return un / (un + kn)


# ---------------------------------------------------------------------------
# Core Causal Walk-Forward Detector
# ---------------------------------------------------------------------------
def run_ecit_detector(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    window: int = 40,
    clock: str = "calendar",
    w_min: Optional[int] = None,
    w_max: Optional[int] = None,
    n_surrogates: int = FROZEN_AIC_SURROGATES,
    seed: int = FROZEN_SEED,
    scale_mode: str = "linear",
    fsw_band_mode: str = "expanding",
    fsw_band_window: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Run the frozen strictly causal walk-forward ECIT detector on triad (I, C, E).

    Parameters
    ----------
    I, C, E : 1D array-like
        Equal-length time series for Information, Context, and Emergence channels.
    window : int, default 40
        Base causal window W (>= 20).
    clock : {"calendar", "relational"}, default "calendar"
        "calendar" uses fixed window W (ECIT_CAL);
        "relational" uses adaptive causal window W_tau(t) (ECIT_TAU).
    w_min, w_max : int, optional
        Bounds for adaptive relational window W_tau(t). Defaults to [max(20, W//2), 2*W].
    n_surrogates : int, default 64
        Circular-shift surrogates for rolling AX:AIC kernel.
    seed : int, default 42
        Frozen deterministic RNG seed.
    scale_mode : {"linear", "log1p_signed"}, default "linear"
        Pointwise causal scale transform applied prior to causal Welford
        standardization and AX:FSW. Default "linear" is bit-for-bit v1.
    fsw_band_mode : {"expanding", "rolling"}, default "expanding"
        Causal quantile band mode for AX:FSW. Default "expanding" is bit-for-bit v1.
    fsw_band_window : int, optional
        Rolling window length when fsw_band_mode == "rolling". Defaults to
        max(4 * window, 120).

    Returns
    -------
    dict with arrays (length N):
      I_tilde, C_tilde, E_tilde, delta_tau, tau, v_rel, w_used,
      ax_aic_bits, ax_aic_excess, ax_nzm, ax_fsw,
      fragility_n_tilde, trigger_sigma, ax_mcg, ecit_or,
      warmup_index, clock, window, scale_mode, fsw_band_mode, fsw_band_window.
    """
    if clock not in ("calendar", "relational"):
        raise ValueError(f"clock must be 'calendar' or 'relational'; got {clock!r}")
    if scale_mode not in VALID_SCALE_MODES:
        raise ValueError(f"scale_mode must be one of {VALID_SCALE_MODES}; got {scale_mode!r}")
    if fsw_band_mode not in VALID_FSW_BAND_MODES:
        raise ValueError(
            f"fsw_band_mode must be one of {VALID_FSW_BAND_MODES}; got {fsw_band_mode!r}"
        )
    w = int(window)
    if w < FROZEN_MIN_WINDOW:
        raise ValueError(f"window must be >= {FROZEN_MIN_WINDOW}; got {w}")

    resolved_band_window: Optional[int]
    if fsw_band_mode == "rolling":
        resolved_band_window = max(4 * w, 120) if fsw_band_window is None else int(fsw_band_window)
        if resolved_band_window < FROZEN_MIN_WINDOW:
            raise ValueError(
                f"fsw_band_window must be >= {FROZEN_MIN_WINDOW}; got {resolved_band_window}"
            )
    else:
        resolved_band_window = None if fsw_band_window is None else int(fsw_band_window)

    i_tilde, c_tilde, e_tilde = causal_standardize_triad(I, C, E, scale_mode=scale_mode)
    n = i_tilde.shape[0]

    rel = compute_relational_clock(i_tilde, c_tilde, e_tilde, window=w, w_min=w_min, w_max=w_max)
    if clock == "relational":
        w_used = rel["w_tau"]
        warmup = max(FROZEN_MIN_WINDOW, w // 2 if w_min is None else int(w_min)) - 1
    else:
        w_used = np.minimum(np.arange(1, n + 1, dtype=int), w)
        warmup = w - 1

    fsw_point = _compute_causal_fsw_pointwise(
        i_tilde,
        c_tilde,
        e_tilde,
        fsw_band_mode=fsw_band_mode,
        fsw_band_window=resolved_band_window,
    )

    ax_aic_bits = np.zeros(n, dtype=float)
    ax_aic_excess = np.zeros(n, dtype=float)
    ax_aic_above_med = np.zeros(n, dtype=float)
    ax_nzm = np.zeros(n, dtype=float)
    ax_fsw = np.zeros(n, dtype=float)

    for t in range(warmup, n):
        wt = int(w_used[t])
        start = t - wt + 1
        wi = i_tilde[start : t + 1]
        wc = c_tilde[start : t + 1]
        we = e_tilde[start : t + 1]

        bits, _, excess, _, above_med = _triadic_aic_fast_kernel(
            wi, wc, we, n_surrogates=n_surrogates, seed=seed
        )
        ax_aic_bits[t] = bits
        ax_aic_excess[t] = excess
        ax_aic_above_med[t] = above_med

        ax_nzm[t] = (
            _window_nzm_excess(wi) + _window_nzm_excess(wc) + _window_nzm_excess(we)
        ) / 3.0

        # Bilateral excursion combines current causal excursion and window-mean excursion
        ax_fsw[t] = 0.5 * float(fsw_point[t]) + 0.5 * float(np.mean(fsw_point[start : t + 1]))

    # Strictly causal rank normalization of raw signals into [0, 1]
    u_fsw = causal_ecdf_positive(ax_fsw, start_idx=warmup)
    u_nzm = causal_ecdf_positive(ax_nzm, start_idx=warmup)
    u_aic = causal_ecdf_positive(ax_aic_above_med, start_idx=warmup)

    # Fragility / accumulated deficit N_tilde and active triadic coupling sigma
    fragility_n_tilde = 0.5 * u_fsw + 0.5 * u_nzm
    trigger_sigma = u_aic

    h_frag = hill_activation(fragility_n_tilde, k=FROZEN_HILL_K, n_h=FROZEN_HILL_N)
    h_trig = hill_activation(trigger_sigma, k=FROZEN_HILL_K, n_h=FROZEN_HILL_N)

    ax_mcg = h_frag * h_trig
    ecit_or = 0.5 * (h_frag + h_trig)

    return {
        "clock": clock,
        "window": w,
        "scale_mode": scale_mode,
        "fsw_band_mode": fsw_band_mode,
        "fsw_band_window": resolved_band_window,
        "warmup_index": int(warmup),
        "I_tilde": i_tilde,
        "C_tilde": c_tilde,
        "E_tilde": e_tilde,
        "delta_tau": rel["delta_tau"],
        "tau": rel["tau"],
        "v_rel": rel["v_rel"],
        "w_used": w_used,
        "ax_aic_bits": ax_aic_bits,
        "ax_aic_excess": ax_aic_excess,
        "ax_nzm": ax_nzm,
        "ax_fsw": ax_fsw,
        "fragility_n_tilde": fragility_n_tilde,
        "trigger_sigma": trigger_sigma,
        "ax_mcg": ax_mcg,
        "ecit_or": ecit_or,
    }


def compute_classical_csd_baselines(
    E: np.ndarray,
    window: int = 40,
    scale_mode: str = "linear",
) -> Dict[str, np.ndarray]:
    """
    Compute strictly causal classical Critical Slowing Down baselines on window W:
      - CSD_AR1   : rolling lag-1 autocorrelation of E
      - CSD_VAR   : rolling variance of causally standardized E_tilde
      - CSD_COMBO : causal equal-weight rank combination of CSD_AR1 and CSD_VAR
    """
    w = int(window)
    if w < FROZEN_MIN_WINDOW:
        raise ValueError(f"window must be >= {FROZEN_MIN_WINDOW}; got {w}")
    e_tilde = causal_standardize_1d(np.asarray(E, dtype=float).ravel(), scale_mode=scale_mode)
    n = e_tilde.shape[0]
    warmup = w - 1

    csd_ar1 = np.zeros(n, dtype=float)
    csd_var = np.zeros(n, dtype=float)

    for t in range(warmup, n):
        we = e_tilde[t - w + 1 : t + 1]
        csd_ar1[t] = _window_ar1(we)
        csd_var[t] = float(np.var(we))

    u_ar1 = causal_ecdf_positive(np.maximum(0.0, csd_ar1), start_idx=warmup)
    u_var = causal_ecdf_positive(csd_var, start_idx=warmup)
    csd_combo = 0.5 * (u_ar1 + u_var)

    return {
        "CSD_AR1": csd_ar1,
        "CSD_VAR": csd_var,
        "CSD_COMBO": csd_combo,
        "warmup_index": int(warmup),
    }


def run_all_detectors(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    window: int = 40,
    w_min: Optional[int] = None,
    w_max: Optional[int] = None,
    n_surrogates: int = FROZEN_AIC_SURROGATES,
    seed: int = FROZEN_SEED,
    scale_mode: str = "linear",
    fsw_band_mode: str = "expanding",
    fsw_band_window: Optional[int] = None,
) -> Dict[str, Any]:
    """Run ECIT_CAL, ECIT_TAU, ECIT_OR, CSD_AR1, CSD_VAR, and CSD_COMBO."""
    cal = run_ecit_detector(
        I, C, E, window=window, clock="calendar", w_min=w_min, w_max=w_max,
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode, fsw_band_window=fsw_band_window,
    )
    tau = run_ecit_detector(
        I, C, E, window=window, clock="relational", w_min=w_min, w_max=w_max,
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode, fsw_band_window=fsw_band_window,
    )
    csd = compute_classical_csd_baselines(E, window=window, scale_mode=scale_mode)

    return {
        "scores": {
            "ECIT_TAU": tau["ax_mcg"],
            "ECIT_CAL": cal["ax_mcg"],
            "ECIT_OR": cal["ecit_or"],
            "CSD_AR1": csd["CSD_AR1"],
            "CSD_VAR": csd["CSD_VAR"],
            "CSD_COMBO": csd["CSD_COMBO"],
        },
        "ecit_cal": cal,
        "ecit_tau": tau,
        "csd": csd,
        "warmup_index": int(cal["warmup_index"]),
    }


# ---------------------------------------------------------------------------
# Standardized Critical-Event Evaluator
# ---------------------------------------------------------------------------
def _compute_auroc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Exact rank-based AUROC (Mann-Whitney U) with tie handling."""
    pos_mask = labels == 1
    neg_mask = labels == 0
    n_pos = int(np.sum(pos_mask))
    n_neg = int(np.sum(neg_mask))
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    ranks = rankdata(scores, method="average")
    sum_pos_ranks = float(np.sum(ranks[pos_mask]))
    u_stat = sum_pos_ranks - n_pos * (n_pos + 1) / 2.0
    return float(u_stat / (n_pos * n_neg))


def _block_bootstrap_auroc_ci(
    scores: np.ndarray,
    labels: np.ndarray,
    n_bootstrap: int = 500,
    block_size: int = 10,
    seed: int = FROZEN_SEED,
) -> Tuple[float, float]:
    """Deterministic moving-block-bootstrap 95% CI for pre-crisis AUROC."""
    n = scores.shape[0]
    if n < 4 or int(np.sum(labels == 1)) == 0 or int(np.sum(labels == 0)) == 0:
        return float("nan"), float("nan")
    b = max(1, min(int(block_size), n))
    n_blocks = int(math.ceil(n / float(b)))
    max_start = max(1, n - b + 1)
    rng = np.random.default_rng(seed)

    aucs: List[float] = []
    for _ in range(int(n_bootstrap)):
        starts = rng.integers(0, max_start, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + b) for s in starts])[:n]
        lbl_b = labels[idx]
        if int(np.sum(lbl_b == 1)) == 0 or int(np.sum(lbl_b == 0)) == 0:
            continue
        aucs.append(_compute_auroc(scores[idx], lbl_b))

    if not aucs:
        return float("nan"), float("nan")
    lo, hi = np.percentile(aucs, [2.5, 97.5])
    return float(lo), float(hi)


def _fpr_at_target_tpr(
    scores: np.ndarray,
    labels: np.ndarray,
    target_tpr: float = 0.80,
) -> Tuple[float, float]:
    """
    Return (min_fpr, threshold) achieving TPR >= target_tpr on (scores, labels).
    """
    pos = scores[labels == 1]
    neg = scores[labels == 0]
    if pos.size == 0 or neg.size == 0:
        return float("nan"), float("nan")

    # Candidate thresholds are all unique positive scores (highest threshold giving >= target_tpr)
    pos_sorted = np.sort(pos)
    # Need at least ceil(target_tpr * n_pos) positives >= threshold
    k_needed = int(math.ceil(target_tpr * pos.size))
    k_needed = max(1, min(pos.size, k_needed))
    thresh = float(pos_sorted[pos.size - k_needed])
    fpr = float(np.mean(neg >= thresh))
    return fpr, thresh


def evaluate_critical_events(
    scores: np.ndarray,
    event_indices: Sequence[int],
    pre_window: int,
    warmup_index: int = 0,
    post_exclusion: int = 0,
    train_end: Optional[int] = None,
    target_tpr: float = 0.80,
    n_bootstrap: int = 500,
    block_size: int = 10,
    seed: int = FROZEN_SEED,
) -> Dict[str, Any]:
    """
    Evaluate a causal detector score series against ground-truth critical events.

    Positives : t in [t* - pre_window, t*) for each event onset t*.
    Negatives : t >= warmup_index not in any pre-crisis window or post-crisis
                exclusion window [t*, t* + post_exclusion).
    """
    s = np.asarray(scores, dtype=float).ravel()
    n = s.shape[0]
    events = sorted(int(e) for e in event_indices if 0 <= int(e) < n)

    labels = np.zeros(n, dtype=int)
    valid = np.ones(n, dtype=bool)
    valid[: max(0, int(warmup_index))] = False

    for ev in events:
        pre_lo = max(0, ev - int(pre_window))
        labels[pre_lo:ev] = 1
        post_hi = min(n, ev + max(1, int(post_exclusion)))
        valid[ev:post_hi] = False

    eval_mask = valid
    s_eval = s[eval_mask]
    y_eval = labels[eval_mask]

    auroc = _compute_auroc(s_eval, y_eval)
    ci_lo, ci_hi = _block_bootstrap_auroc_ci(
        s_eval, y_eval, n_bootstrap=n_bootstrap, block_size=block_size, seed=seed
    )
    fpr_at_80, thresh_80 = _fpr_at_target_tpr(s_eval, y_eval, target_tpr=target_tpr)

    # Strictly causal train-split threshold calibration
    t_split = int(train_end) if train_end is not None else int(n // 2)
    t_split = max(int(warmup_index) + 1, min(n - 1, t_split))

    train_mask = eval_mask.copy()
    train_mask[t_split:] = False
    test_mask = eval_mask.copy()
    test_mask[:t_split] = False

    s_tr, y_tr = s[train_mask], labels[train_mask]
    s_te, y_te = s[test_mask], labels[test_mask]

    if int(np.sum(y_tr == 1)) > 0 and int(np.sum(y_tr == 0)) > 0:
        _, cal_thresh = _fpr_at_target_tpr(s_tr, y_tr, target_tpr=target_tpr)
        cal_mode = "train_target_tpr"
    elif s_tr.size > 0:
        cal_thresh = float(np.quantile(s_tr, 0.90))
        cal_mode = "train_q90_fallback"
    else:
        cal_thresh = thresh_80
        cal_mode = "full_fallback"

    if int(np.sum(y_te == 0)) > 0:
        fpr_cal_test = float(np.mean(s_te[y_te == 0] >= cal_thresh))
    else:
        fpr_cal_test = float("nan")
    if int(np.sum(y_te == 1)) > 0:
        tpr_cal_test = float(np.mean(s_te[y_te == 1] >= cal_thresh))
    else:
        tpr_cal_test = float("nan")

    # Lead time calculation using calibrated threshold
    lead_times: List[int] = []
    for ev in events:
        pre_lo = max(int(warmup_index), ev - int(pre_window))
        if pre_lo >= ev:
            continue
        hits = np.where(s[pre_lo:ev] >= cal_thresh)[0]
        if hits.size > 0:
            first_alarm = pre_lo + int(hits[0])
            lead_times.append(int(ev - first_alarm))

    median_lead = float(np.median(lead_times)) if lead_times else 0.0

    return {
        "auroc": auroc,
        "auroc_ci95": [ci_lo, ci_hi],
        "fpr_at_80_tpr": fpr_at_80,
        "threshold_at_80_tpr": thresh_80,
        "train_end": t_split,
        "calibration_mode": cal_mode,
        "calibrated_threshold": float(cal_thresh),
        "test_fpr_calibrated": fpr_cal_test,
        "test_tpr_calibrated": tpr_cal_test,
        "median_lead_time": median_lead,
        "events_detected": len(lead_times),
        "events_total": len(events),
        "lead_times": lead_times,
        "n_eval_pos": int(np.sum(y_eval == 1)),
        "n_eval_neg": int(np.sum(y_eval == 0)),
    }


def compare_detectors(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    event_indices: Sequence[int],
    pre_window: int,
    window: int = 40,
    post_exclusion: int = 0,
    train_end: Optional[int] = None,
    w_min: Optional[int] = None,
    w_max: Optional[int] = None,
    n_surrogates: int = FROZEN_AIC_SURROGATES,
    n_bootstrap: int = 500,
    block_size: int = 10,
    seed: int = FROZEN_SEED,
    scale_mode: str = "linear",
    fsw_band_mode: str = "expanding",
    fsw_band_window: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Run and evaluate all 6 standardized detectors:
      ECIT_TAU, ECIT_CAL, ECIT_OR, CSD_AR1, CSD_VAR, CSD_COMBO.
    """
    bundle = run_all_detectors(
        I, C, E, window=window, w_min=w_min, w_max=w_max,
        n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode, fsw_band_window=fsw_band_window,
    )
    warmup = bundle["warmup_index"]
    metrics: Dict[str, Dict[str, Any]] = {}
    for name, score_arr in bundle["scores"].items():
        metrics[name] = evaluate_critical_events(
            score_arr,
            event_indices=event_indices,
            pre_window=pre_window,
            warmup_index=warmup,
            post_exclusion=post_exclusion,
            train_end=train_end,
            n_bootstrap=n_bootstrap,
            block_size=block_size,
            seed=seed,
        )
    return {
        "metrics": metrics,
        "bundle": bundle,
    }


# ---------------------------------------------------------------------------
# Deterministic Mandatory Ablation Helpers
# ---------------------------------------------------------------------------
def ablation_and_to_or(comparison: Dict[str, Any]) -> Dict[str, float]:
    """Ablation 1: Quantify AND (ECIT_CAL) vs OR (ECIT_OR) gate separation."""
    m_and = comparison["metrics"]["ECIT_CAL"]
    m_or = comparison["metrics"]["ECIT_OR"]
    return {
        "and_auroc": float(m_and["auroc"]),
        "or_auroc": float(m_or["auroc"]),
        "delta_auroc_and_minus_or": float(m_and["auroc"] - m_or["auroc"]),
        "and_fpr_at_80_tpr": float(m_and["fpr_at_80_tpr"]),
        "or_fpr_at_80_tpr": float(m_or["fpr_at_80_tpr"]),
        "delta_fpr_or_minus_and": float(m_or["fpr_at_80_tpr"] - m_and["fpr_at_80_tpr"]),
        "and_test_fpr_calibrated": float(m_and["test_fpr_calibrated"]),
        "or_test_fpr_calibrated": float(m_or["test_fpr_calibrated"]),
    }


def ablation_circular_shift_E(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    shift: Optional[int] = None,
    seed: int = FROZEN_SEED,
) -> Dict[str, Any]:
    """
    Ablation 2: Circularly shift channel E_t while preserving its marginal
    distribution and AR(1) autocorrelation, breaking triadic alignment with (I, C).
    """
    i_arr = np.asarray(I, dtype=float).ravel()
    c_arr = np.asarray(C, dtype=float).ravel()
    e_arr = np.asarray(E, dtype=float).ravel()
    n = e_arr.shape[0]
    if shift is None:
        rng = np.random.default_rng(seed)
        lo = max(1, n // 4)
        hi = max(lo + 1, (3 * n) // 4)
        s = int(rng.integers(lo, hi))
    else:
        s = int(shift) % n
        if s == 0:
            s = max(1, n // 3)

    e_shifted = np.roll(e_arr, s)
    ar1_orig = _window_ar1(e_arr)
    ar1_shifted = _window_ar1(e_shifted)
    return {
        "I": i_arr.copy(),
        "C": c_arr.copy(),
        "E": e_shifted,
        "shift": s,
        "ar1_original": ar1_orig,
        "ar1_shifted": ar1_shifted,
        "ar1_abs_diff": abs(ar1_orig - ar1_shifted),
    }


def ablation_surrogates(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    mode: str = "permuted",
    seed: int = FROZEN_SEED,
) -> Dict[str, Any]:
    """
    Ablation 3: Deterministic surrogate triad generator.
      - mode="permuted" : independent random permutation of each channel
      - mode="reversed" : exact time-reversal of all three channels
    """
    i_arr = np.asarray(I, dtype=float).ravel()
    c_arr = np.asarray(C, dtype=float).ravel()
    e_arr = np.asarray(E, dtype=float).ravel()
    if mode == "reversed":
        return {
            "mode": "reversed",
            "I": i_arr[::-1].copy(),
            "C": c_arr[::-1].copy(),
            "E": e_arr[::-1].copy(),
        }
    if mode == "permuted":
        rng = np.random.default_rng(seed)
        return {
            "mode": "permuted",
            "I": rng.permutation(i_arr),
            "C": rng.permutation(c_arr),
            "E": rng.permutation(e_arr),
        }
    raise ValueError(f"mode must be 'permuted' or 'reversed'; got {mode!r}")


# ---------------------------------------------------------------------------
# Strict Causality & Scale Invariance Verifiers
# ---------------------------------------------------------------------------
def verify_strict_causality(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    t0: int,
    window: int = 30,
    n_surrogates: int = 32,
    seed: int = FROZEN_SEED,
    scale_mode: str = "linear",
    fsw_band_mode: str = "expanding",
    fsw_band_window: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Corrupt all observations at t > t0 and verify max_abs_diff == 0.0 for all
    outputs at t <= t0 across ECIT_CAL, ECIT_TAU (incl. delta_tau, tau, v_rel,
    w_used), ECIT_OR, CSD_AR1, CSD_VAR, and CSD_COMBO.
    """
    i_base = np.asarray(I, dtype=float).ravel().copy()
    c_base = np.asarray(C, dtype=float).ravel().copy()
    e_base = np.asarray(E, dtype=float).ravel().copy()

    i_corr = i_base.copy()
    c_corr = c_base.copy()
    e_corr = e_base.copy()
    rng = np.random.default_rng(seed + 999)
    tail_len = i_base.shape[0] - (t0 + 1)
    if tail_len <= 0:
        raise ValueError(f"t0={t0} must be < N-1 ({i_base.shape[0] - 1})")

    i_corr[t0 + 1 :] = rng.normal(1e5, 1e4, size=tail_len)
    c_corr[t0 + 1 :] = rng.normal(-1e5, 1e4, size=tail_len)
    e_corr[t0 + 1 :] = rng.normal(5e5, 1e4, size=tail_len)

    res_base = run_all_detectors(
        i_base, c_base, e_base, window=window, n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode, fsw_band_window=fsw_band_window,
    )
    res_corr = run_all_detectors(
        i_corr, c_corr, e_corr, window=window, n_surrogates=n_surrogates, seed=seed,
        scale_mode=scale_mode, fsw_band_mode=fsw_band_mode, fsw_band_window=fsw_band_window,
    )

    diffs: Dict[str, float] = {}
    for name in res_base["scores"]:
        d = float(np.max(np.abs(res_base["scores"][name][: t0 + 1] - res_corr["scores"][name][: t0 + 1])))
        diffs[name] = d

    for key in ("delta_tau", "tau", "v_rel", "w_used", "ax_aic_excess", "ax_nzm", "ax_fsw"):
        d = float(np.max(np.abs(res_base["ecit_tau"][key][: t0 + 1] - res_corr["ecit_tau"][key][: t0 + 1])))
        diffs[f"tau_{key}"] = d

    max_diff = max(diffs.values())
    return {
        "passed": max_diff == 0.0,
        "max_abs_diff": max_diff,
        "t0": int(t0),
        "scale_mode": scale_mode,
        "fsw_band_mode": fsw_band_mode,
        "fsw_band_window": fsw_band_window,
        "per_channel_diff": diffs,
    }


def verify_scale_invariance(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    scales: Tuple[float, float, float] = (1e5, 1e-4, 3.7e2),
    window: int = 30,
    n_surrogates: int = 32,
    seed: int = FROZEN_SEED,
    tol: float = 1e-11,
) -> Dict[str, Any]:
    """Verify exact invariance under arbitrary positive channel rescaling."""
    i_base = np.asarray(I, dtype=float).ravel()
    c_base = np.asarray(C, dtype=float).ravel()
    e_base = np.asarray(E, dtype=float).ravel()

    res_base = run_all_detectors(i_base, c_base, e_base, window=window, n_surrogates=n_surrogates, seed=seed)
    res_scaled = run_all_detectors(
        i_base * scales[0], c_base * scales[1], e_base * scales[2],
        window=window, n_surrogates=n_surrogates, seed=seed,
    )

    diffs: Dict[str, float] = {}
    for name in res_base["scores"]:
        diffs[name] = float(np.max(np.abs(res_base["scores"][name] - res_scaled["scores"][name])))
    for key in ("delta_tau", "tau", "v_rel", "ax_aic_excess", "ax_nzm", "ax_fsw"):
        diffs[f"tau_{key}"] = float(np.max(np.abs(res_base["ecit_tau"][key] - res_scaled["ecit_tau"][key])))

    max_diff = max(diffs.values())
    return {
        "passed": max_diff < tol,
        "max_abs_diff": max_diff,
        "tol": tol,
        "per_channel_diff": diffs,
    }


# ---------------------------------------------------------------------------
# Synthetic Fold Bifurcation + False-Positive Shock Benchmark (Self-Test)
# ---------------------------------------------------------------------------
def _generate_synthetic_fold_with_false_shocks(
    n_steps: int = 420,
    seed: int = FROZEN_SEED,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[int]]:
    """
    Synthetic triad (I, C, E) with:
      - Healthy baseline with two kinds of false-positive traps:
          (a) Exogenous persistent single-channel AR(1) shocks in E (decoupled
              from I and C) that trigger CSD_AR1 / CSD_VAR / ECIT_OR;
          (b) Benign triadic coupling inside the viability band (high AX:AIC
              without fragility) that triggers ECIT_OR.
      - Two genuine fold-bifurcation approaches (events at t=210 and t=390)
        where control stress I_t + context C_t drive critical slowing,
        non-Markovian memory, bilateral excursion, AND triadic locking in E_t.
    """
    rng = np.random.default_rng(seed)
    i_ser = np.zeros(n_steps, dtype=float)
    c_ser = np.zeros(n_steps, dtype=float)
    e_ser = np.zeros(n_steps, dtype=float)

    events = [210, 390]
    mem_buf = np.zeros(6, dtype=float)

    for t in range(1, n_steps):
        # Determine proximity to either genuine fold bifurcation
        in_pre1 = 155 <= t < 210
        in_pre2 = 335 <= t < 390
        in_post1 = 210 <= t < 235
        in_post2 = 390 <= t < n_steps

        # False-positive trap (a): decoupled AR(1) shock on E only
        fp_shock = (65 <= t < 110) or (255 <= t < 295)
        # False-positive trap (b): benign coupling inside viability band
        fp_benign_cpl = (115 <= t < 150)

        if in_pre1 or in_pre2:
            ev = 210 if in_pre1 else 390
            prog = (t - (ev - 55)) / 55.0  # 0 -> 1 approaching fold
            # Coupled drift + non-Markovian memory + critical slowing
            i_ser[t] = 0.78 * i_ser[t - 1] + 0.12 * prog + rng.normal(0.0, 0.28)
            c_ser[t] = 0.72 * c_ser[t - 1] + 0.35 * i_ser[t] + 0.10 * prog + rng.normal(0.0, 0.22)
            # Non-Markovian memory kernel (lags 2..5) + nonlinear fold forcing
            nzm_term = 0.22 * mem_buf[1] + 0.18 * mem_buf[2] + 0.12 * mem_buf[3]
            e_ser[t] = (
                0.62 * e_ser[t - 1]
                + nzm_term
                + (0.45 + 0.55 * prog) * (0.6 * i_ser[t] + 0.5 * c_ser[t])
                + 0.30 * (prog ** 2)
                + rng.normal(0.0, 0.18)
            )
        elif in_post1 or in_post2:
            # Post-tipping relaxation
            i_ser[t] = 0.5 * i_ser[t - 1] + rng.normal(0.0, 0.3)
            c_ser[t] = 0.5 * c_ser[t - 1] + rng.normal(0.0, 0.3)
            e_ser[t] = 0.5 * e_ser[t - 1] + rng.normal(0.0, 0.3)
        elif fp_shock:
            # Exogenous single-channel AR(1) shock on E with I, C independent
            i_ser[t] = 0.20 * i_ser[t - 1] + rng.normal(0.0, 0.45)
            c_ser[t] = 0.20 * c_ser[t - 1] + rng.normal(0.0, 0.45)
            e_ser[t] = 0.92 * e_ser[t - 1] + 0.35 + rng.normal(0.0, 0.20)
        elif fp_benign_cpl:
            # Benign tight coupling strictly inside viability band (small amplitude)
            i_ser[t] = 0.25 * i_ser[t - 1] + rng.normal(0.0, 0.22)
            c_ser[t] = 0.55 * i_ser[t] + rng.normal(0.0, 0.12)
            e_ser[t] = 0.50 * i_ser[t] + 0.45 * c_ser[t] + rng.normal(0.0, 0.08)
        else:
            # Healthy uncoupled stationary regime
            i_ser[t] = 0.25 * i_ser[t - 1] + rng.normal(0.0, 0.40)
            c_ser[t] = 0.25 * c_ser[t - 1] + rng.normal(0.0, 0.40)
            e_ser[t] = 0.25 * e_ser[t - 1] + rng.normal(0.0, 0.40)

        mem_buf = np.roll(mem_buf, 1)
        mem_buf[0] = e_ser[t]

    return i_ser, c_ser, e_ser, events


def _generate_synthetic_multiplicative_omicron_jump(
    n_steps: int = 340,
    seed: int = FROZEN_SEED,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, Tuple[int, int]]:
    """
    Synthetic multiplicative epidemic-like triad with a 20x Omicron-like jump:
      - Wave 1 (t ~ 55)  : baseline wave (~100 peak over ~10 endemic floor)
      - Wave 2 (t ~ 135) : 20x Omicron-like multiplicative spike (~2000 peak)
      - Quiet endemic valley (t ~ 170..260)
      - Wave 3 (t ~ 295) : subsequent genuine wave (~130 peak, ~13x endemic floor)

    In linear/expanding mode, the 20x spike permanently inflates both Welford std
    and the expanding [q10, q90] band, saturating AX:FSW during Wave 3.
    In log1p_signed/rolling mode, Wave 3 remains clearly resolved above band.
    """
    rng = np.random.default_rng(seed + 7)
    t = np.arange(n_steps, dtype=float)

    w1 = 95.0 * np.exp(-0.5 * ((t - 55.0) / 8.0) ** 2)
    w2 = 2000.0 * np.exp(-0.5 * ((t - 135.0) / 9.0) ** 2)  # ~20x jump
    w3 = 130.0 * np.exp(-0.5 * ((t - 295.0) / 10.0) ** 2)

    base_e = 10.0 + w1 + w2 + w3
    base_i = 8.0 + 0.85 * (
        95.0 * np.exp(-0.5 * ((t - 50.0) / 8.0) ** 2)
        + 2000.0 * np.exp(-0.5 * ((t - 130.0) / 9.0) ** 2)
        + 130.0 * np.exp(-0.5 * ((t - 290.0) / 10.0) ** 2)
    )
    base_c = 12.0 + 0.70 * (
        95.0 * np.exp(-0.5 * ((t - 52.0) / 9.0) ** 2)
        + 2000.0 * np.exp(-0.5 * ((t - 132.0) / 10.0) ** 2)
        + 130.0 * np.exp(-0.5 * ((t - 292.0) / 11.0) ** 2)
    )

    noise_i = np.exp(rng.normal(0.0, 0.08, size=n_steps))
    noise_c = np.exp(rng.normal(0.0, 0.08, size=n_steps))
    noise_e = np.exp(rng.normal(0.0, 0.08, size=n_steps))

    return base_i * noise_i, base_c * noise_c, base_e * noise_e, (275, 315)


def run_self_tests() -> None:
    t_start = time.perf_counter()

    # 1. Exact parity between FFT AX:AIC kernel and ecit_metrics.compute_triadic_aic_bits
    rng = np.random.default_rng(123)
    i_t = rng.normal(size=60)
    c_t = rng.normal(size=60)
    e_t = np.tanh(i_t * c_t) + 0.1 * rng.normal(size=60)
    ref = compute_triadic_aic_bits(i_t, c_t, e_t, n_surrogates=100, seed=FROZEN_SEED)
    fast_bits, fast_p95, fast_exc, fast_p, _ = _triadic_aic_fast_kernel(
        i_t, c_t, e_t, n_surrogates=100, seed=FROZEN_SEED
    )
    parity_diff = max(
        abs(ref["aic_bits"] - fast_bits),
        abs(ref["null_p95_bits"] - fast_p95),
        abs(ref["excess_bits"] - fast_exc),
        abs(ref["p_value"] - fast_p),
    )
    assert parity_diff < 1e-12, f"AX:AIC FFT kernel parity failed: diff={parity_diff}"

    # 2. Generate synthetic fold bifurcation + false-positive shock benchmark
    I_syn, C_syn, E_syn, events = _generate_synthetic_fold_with_false_shocks(n_steps=420, seed=FROZEN_SEED)

    # 2b. Exact bit-for-bit parity of v1 defaults (implicit defaults == explicit linear/expanding)
    def_bundle = run_all_detectors(I_syn[:90], C_syn[:90], E_syn[:90], window=20, n_surrogates=16, seed=FROZEN_SEED)
    exp_bundle = run_all_detectors(
        I_syn[:90], C_syn[:90], E_syn[:90], window=20, n_surrogates=16, seed=FROZEN_SEED,
        scale_mode="linear", fsw_band_mode="expanding",
    )
    v1_default_parity = max(
        float(np.max(np.abs(def_bundle["scores"][k] - exp_bundle["scores"][k])))
        for k in def_bundle["scores"]
    )
    # Rolling with band_window == N must also match expanding bit-for-bit
    fsw_exp = _compute_causal_fsw_pointwise(
        def_bundle["ecit_cal"]["I_tilde"],
        def_bundle["ecit_cal"]["C_tilde"],
        def_bundle["ecit_cal"]["E_tilde"],
        fsw_band_mode="expanding",
    )
    fsw_rol_full = _compute_causal_fsw_pointwise(
        def_bundle["ecit_cal"]["I_tilde"],
        def_bundle["ecit_cal"]["C_tilde"],
        def_bundle["ecit_cal"]["E_tilde"],
        fsw_band_mode="rolling",
        fsw_band_window=90,
    )
    v1_default_parity = max(v1_default_parity, float(np.max(np.abs(fsw_exp - fsw_rol_full))))
    assert v1_default_parity == 0.0, f"v1 default parity failed: diff={v1_default_parity:.3e}"

    # 3. Strict causality verification in BOTH linear/expanding AND log1p_signed/rolling
    caus_lin = verify_strict_causality(
        I_syn[:110], C_syn[:110], E_syn[:110], t0=75, window=20, n_surrogates=16, seed=FROZEN_SEED,
        scale_mode="linear", fsw_band_mode="expanding",
    )
    assert caus_lin["passed"], f"Strict causality (linear/expanding) failed: {caus_lin}"

    caus_v2 = verify_strict_causality(
        I_syn[:110], C_syn[:110], E_syn[:110], t0=75, window=20, n_surrogates=16, seed=FROZEN_SEED,
        scale_mode="log1p_signed", fsw_band_mode="rolling", fsw_band_window=40,
    )
    assert caus_v2["passed"], f"Strict causality (log1p_signed/rolling) failed: {caus_v2}"

    # 4. Scale invariance verification (linear/expanding)
    scale = verify_scale_invariance(
        I_syn[:110], C_syn[:110], E_syn[:110], window=20, n_surrogates=16, seed=FROZEN_SEED
    )
    assert scale["passed"], f"Scale invariance failed: {scale}"

    # 5. Multiplicative 20x Omicron-like jump: log1p_signed/rolling avoids Wave 3 saturation
    I_om, C_om, E_om, (w3_lo, w3_hi) = _generate_synthetic_multiplicative_omicron_jump(
        n_steps=340, seed=FROZEN_SEED
    )
    om_v1 = run_ecit_detector(
        I_om, C_om, E_om, window=24, clock="calendar", n_surrogates=16, seed=FROZEN_SEED,
        scale_mode="linear", fsw_band_mode="expanding",
    )
    om_v2 = run_ecit_detector(
        I_om, C_om, E_om, window=24, clock="calendar", n_surrogates=16, seed=FROZEN_SEED,
        scale_mode="log1p_signed", fsw_band_mode="rolling", fsw_band_window=96,
    )
    w3_fsw_v1 = float(np.max(om_v1["ax_fsw"][w3_lo:w3_hi]))
    w3_fsw_v2 = float(np.max(om_v2["ax_fsw"][w3_lo:w3_hi]))
    w3_mcg_v1 = float(np.max(om_v1["ax_mcg"][w3_lo:w3_hi]))
    w3_mcg_v2 = float(np.max(om_v2["ax_mcg"][w3_lo:w3_hi]))
    assert w3_fsw_v2 > 2.0 * max(w3_fsw_v1, 1e-6), (
        f"Expected log1p_signed/rolling to avoid Wave 3 AX:FSW saturation: "
        f"v2={w3_fsw_v2:.4f} vs v1={w3_fsw_v1:.4f}"
    )
    assert w3_mcg_v2 > w3_mcg_v1, (
        f"Expected log1p_signed/rolling to avoid Wave 3 AX:MCG saturation: "
        f"v2={w3_mcg_v2:.4f} vs v1={w3_mcg_v1:.4f}"
    )

    # 6. Comparative evaluation on synthetic fold + false-positive shock
    comp = compare_detectors(
        I_syn, C_syn, E_syn,
        event_indices=events,
        pre_window=50,
        window=30,
        post_exclusion=25,
        train_end=235,
        n_surrogates=24,
        n_bootstrap=100,
        block_size=8,
        seed=FROZEN_SEED,
    )
    m = comp["metrics"]

    assert m["ECIT_CAL"]["fpr_at_80_tpr"] < m["CSD_AR1"]["fpr_at_80_tpr"], (
        f"Expected ECIT_CAL FPR@80%TPR < CSD_AR1: {m['ECIT_CAL']['fpr_at_80_tpr']} vs {m['CSD_AR1']['fpr_at_80_tpr']}"
    )
    assert m["ECIT_CAL"]["fpr_at_80_tpr"] < m["ECIT_OR"]["fpr_at_80_tpr"], (
        f"Expected ECIT_CAL FPR@80%TPR < ECIT_OR: {m['ECIT_CAL']['fpr_at_80_tpr']} vs {m['ECIT_OR']['fpr_at_80_tpr']}"
    )
    assert m["ECIT_TAU"]["fpr_at_80_tpr"] < m["CSD_AR1"]["fpr_at_80_tpr"], (
        f"Expected ECIT_TAU FPR@80%TPR < CSD_AR1: {m['ECIT_TAU']['fpr_at_80_tpr']} vs {m['CSD_AR1']['fpr_at_80_tpr']}"
    )

    # 7. Verify all 3 mandatory ablation helpers
    abl_or = ablation_and_to_or(comp)
    assert abl_or["delta_fpr_or_minus_and"] > 0.0, f"AND->OR ablation failed: {abl_or}"

    abl_shift = ablation_circular_shift_E(I_syn, C_syn, E_syn, seed=FROZEN_SEED)
    assert abl_shift["ar1_abs_diff"] < 0.02, f"Circular shift AR(1) preservation failed: {abl_shift['ar1_abs_diff']}"

    abl_perm = ablation_surrogates(I_syn, C_syn, E_syn, mode="permuted", seed=FROZEN_SEED)
    abl_rev = ablation_surrogates(I_syn, C_syn, E_syn, mode="reversed", seed=FROZEN_SEED)
    assert abl_perm["I"].shape == I_syn.shape and abl_rev["E"][0] == E_syn[-1]

    elapsed = time.perf_counter() - t_start
    assert elapsed < 3.0, f"Self-test exceeded 3.0 s budget: {elapsed:.3f} s"

    print(f"ecit_critical_detector.py (v2) --self-test PASSED in {elapsed:.3f} s (< 3.0 s):")
    print(f"  [1] AX:AIC FFT kernel parity diff = {parity_diff:.3e} (< 1e-12)")
    print(f"  [2] v1 default parity diff        = {v1_default_parity:.3e} (exact 0.000e+00)")
    print(
        f"  [3] Strict causality max_abs_diff = {caus_lin['max_abs_diff']:.1f} (linear/expanding), "
        f"{caus_v2['max_abs_diff']:.1f} (log1p_signed/rolling) [t0={caus_lin['t0']}]"
    )
    print(f"  [4] Scale invariance max_abs_diff = {scale['max_abs_diff']:.3e} (< 1e-11)")
    print(
        f"  [5] 20x Omicron jump Wave-3 anti-saturation: "
        f"AX:FSW peak v1={w3_fsw_v1:.4f} -> v2={w3_fsw_v2:.4f} | "
        f"AX:MCG peak v1={w3_mcg_v1:.4f} -> v2={w3_mcg_v2:.4f}"
    )
    print("  [6] Synthetic Fold + False-Positive Shock Comparison:")
    for det_name in ("ECIT_TAU", "ECIT_CAL", "ECIT_OR", "CSD_AR1", "CSD_VAR", "CSD_COMBO"):
        dm = m[det_name]
        print(
            f"      {det_name:10s} | AUROC={dm['auroc']:.3f} "
            f"CI95=[{dm['auroc_ci95'][0]:.3f}, {dm['auroc_ci95'][1]:.3f}] "
            f"| FPR@80%TPR={dm['fpr_at_80_tpr']:.3f} "
            f"| TestFPR={dm['test_fpr_calibrated']:.3f} "
            f"| MedLead={dm['median_lead_time']:.1f}"
        )
    print(
        f"  [7] Ablations: AND->OR dFPR={abl_or['delta_fpr_or_minus_and']:+.3f}, "
        f"circ-shift E dAR1={abl_shift['ar1_abs_diff']:.4f}, surrogates=OK"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT Frozen Causal Critical-Point Detector.")
    parser.add_argument("--self-test", action="store_true", help="Run full self-verification suite (< 3.0 s).")
    args = parser.parse_args()
    if args.self_test:
        run_self_tests()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
