#!/usr/bin/env python3
"""
Shared dimensionless, non-tautological metrics for ECIT experiments.

Replaces the legacy 1D variance-ratio proxy `compute_aic_bits_1d` (which was
tautologically >= log2(3) by AM-GM and unit-dependent) with a rank-normal
triadic total correlation estimator calibrated against a circular-shift null
distribution:

    I_ICE = -0.5 * log2(det(R_S + 1e-12 * I_3))   [bits]

where R_S is the 3x3 correlation matrix of Van der Waerden rank-normal scores
of (I, C, E). Rank-normal transformation guarantees exact invariance to SI
units and arbitrary strictly increasing monotone transformations. Circular
shifts preserve each channel's autocorrelation spectrum while breaking
cross-channel temporal alignment.
"""

from __future__ import annotations

import math
from typing import Any, Dict

import numpy as np
from scipy.stats import norm, rankdata


def _rank_normal_standardize(series: np.ndarray) -> np.ndarray:
    """Transform a 1D array to zero-mean, unit-variance rank-normal scores."""
    n = series.shape[0]
    ranks = rankdata(series, method="average")
    quantiles = ranks / (n + 1.0)
    z = norm.ppf(quantiles)
    z = z - float(np.mean(z))
    std = float(np.std(z))
    if std <= 0.0:
        return np.zeros(n, dtype=float)
    return z / std


def _triadic_total_corr_bits(r_ic: float, r_ie: float, r_ce: float) -> float:
    """Compute -0.5 * log2(det(R_S + 1e-12 * I_3)) in bits (clamped >= 0)."""
    r_mat = np.array(
        [
            [1.0, r_ic, r_ie],
            [r_ic, 1.0, r_ce],
            [r_ie, r_ce, 1.0],
        ],
        dtype=float,
    )
    det = float(np.linalg.det(r_mat + 1e-12 * np.eye(3, dtype=float)))
    if det <= 0.0:
        det = 1e-300
    val = -0.5 * math.log2(det)
    return float(max(0.0, val))


def compute_triadic_aic_bits(
    I: np.ndarray,
    C: np.ndarray,
    E: np.ndarray,
    n_surrogates: int = 200,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Compute dimensionless, non-tautological AX:AIC triadic total correlation
    in bits with circular-shift surrogate null calibration.

    Parameters
    ----------
    I, C, E : array-like
        1D time series of equal length N >= 20 representing Information (I),
        Context (C), and Emergence (E) channels.
    n_surrogates : int, default 200
        Number of independent circular-shift surrogates on I and C.
    seed : int, default 42
        Fixed RNG seed for reproducible surrogate null calibration.

    Returns
    -------
    dict
        Keys: aic_bits, null_p95_bits, excess_bits, p_value, min_pair_corr,
        r_ie, r_ce, r_ic, r_ie_null_p95, r_ce_null_p95, significant,
        triadic_coupled, n_samples, n_surrogates.
    """
    i_arr = np.asarray(I, dtype=float).ravel()
    c_arr = np.asarray(C, dtype=float).ravel()
    e_arr = np.asarray(E, dtype=float).ravel()

    if not (i_arr.shape == c_arr.shape == e_arr.shape):
        raise ValueError(
            f"I, C, E must have identical length; got {i_arr.shape[0]}, {c_arr.shape[0]}, {e_arr.shape[0]}"
        )
    n = int(i_arr.shape[0])
    if n < 20:
        raise ValueError(f"Common series length N must be >= 20; got N={n}")
    if not (np.all(np.isfinite(i_arr)) and np.all(np.isfinite(c_arr)) and np.all(np.isfinite(e_arr))):
        raise ValueError("I, C, E must contain only finite values")

    # Zero-variance guard
    if float(np.var(i_arr)) == 0.0 or float(np.var(c_arr)) == 0.0 or float(np.var(e_arr)) == 0.0:
        return {
            "aic_bits": 0.0,
            "null_p95_bits": 0.0,
            "excess_bits": 0.0,
            "p_value": 1.0,
            "min_pair_corr": 0.0,
            "r_ie": 0.0,
            "r_ce": 0.0,
            "r_ic": 0.0,
            "r_ie_null_p95": 0.0,
            "r_ce_null_p95": 0.0,
            "significant": False,
            "triadic_coupled": False,
            "n_samples": n,
            "n_surrogates": int(n_surrogates),
        }

    zi = _rank_normal_standardize(i_arr)
    zc = _rank_normal_standardize(c_arr)
    ze = _rank_normal_standardize(e_arr)

    inv_n = 1.0 / float(n)
    r_ic = float(np.clip(np.dot(zi, zc) * inv_n, -1.0, 1.0))
    r_ie = float(np.clip(np.dot(zi, ze) * inv_n, -1.0, 1.0))
    r_ce = float(np.clip(np.dot(zc, ze) * inv_n, -1.0, 1.0))

    aic_bits = _triadic_total_corr_bits(r_ic, r_ie, r_ce)
    min_pair_corr = float(min(abs(r_ie), abs(r_ce)))

    # Circular-shift null distribution (independent random shifts on I and C)
    rng = np.random.default_rng(seed)
    n_surr = max(1, int(n_surrogates))
    shifts_i = rng.integers(1, n, size=n_surr)
    shifts_c = rng.integers(1, n, size=n_surr)

    null_aic = np.empty(n_surr, dtype=float)
    null_abs_rie = np.empty(n_surr, dtype=float)
    null_abs_rce = np.empty(n_surr, dtype=float)

    for k in range(n_surr):
        zi_s = np.roll(zi, int(shifts_i[k]))
        zc_s = np.roll(zc, int(shifts_c[k]))
        ric_k = float(np.clip(np.dot(zi_s, zc_s) * inv_n, -1.0, 1.0))
        rie_k = float(np.clip(np.dot(zi_s, ze) * inv_n, -1.0, 1.0))
        rce_k = float(np.clip(np.dot(zc_s, ze) * inv_n, -1.0, 1.0))
        null_aic[k] = _triadic_total_corr_bits(ric_k, rie_k, rce_k)
        null_abs_rie[k] = abs(rie_k)
        null_abs_rce[k] = abs(rce_k)

    null_p95_bits = float(np.percentile(null_aic, 95))
    excess_bits = float(max(0.0, aic_bits - null_p95_bits))
    p_value = float((int(np.sum(null_aic >= aic_bits)) + 1) / float(n_surr + 1))

    r_ie_null_p95 = float(np.percentile(null_abs_rie, 95))
    r_ce_null_p95 = float(np.percentile(null_abs_rce, 95))

    significant = bool(p_value < 0.05 and excess_bits > 0.0)
    triadic_coupled = bool(
        (p_value < 0.05) and (abs(r_ie) > r_ie_null_p95) and (abs(r_ce) > r_ce_null_p95)
    )

    return {
        "aic_bits": aic_bits,
        "null_p95_bits": null_p95_bits,
        "excess_bits": excess_bits,
        "p_value": p_value,
        "min_pair_corr": min_pair_corr,
        "r_ie": r_ie,
        "r_ce": r_ce,
        "r_ic": r_ic,
        "r_ie_null_p95": r_ie_null_p95,
        "r_ce_null_p95": r_ce_null_p95,
        "significant": significant,
        "triadic_coupled": triadic_coupled,
        "n_samples": n,
        "n_surrogates": n_surr,
    }


def _run_self_tests() -> None:
    rng = np.random.default_rng(123)
    n = 600

    # Test 0: Zero-variance guard
    const = np.ones(n, dtype=float)
    x_var = rng.normal(size=n)
    res_zero = compute_triadic_aic_bits(const, x_var, x_var, n_surrogates=200, seed=42)
    assert res_zero["aic_bits"] == 0.0 and res_zero["significant"] is False and res_zero["triadic_coupled"] is False, (
        f"Zero-variance guard failed: {res_zero}"
    )

    # Test 1: Exact invariance under SI unit scaling (I * 1e6, C * 1e-3 -> diff < 1e-12)
    i_pos = rng.uniform(0.1, 2.0, size=n)
    c_pos = rng.uniform(0.1, 2.0, size=n)
    e_cpl = np.tanh(i_pos * c_pos)
    res_base = compute_triadic_aic_bits(i_pos, c_pos, e_cpl, n_surrogates=200, seed=42)
    res_scaled = compute_triadic_aic_bits(i_pos * 1e6, c_pos * 1e-3, e_cpl, n_surrogates=200, seed=42)
    diff = abs(res_base["aic_bits"] - res_scaled["aic_bits"])
    assert diff < 1e-12, f"Unit invariance failed: diff={diff}"
    assert abs(res_base["excess_bits"] - res_scaled["excess_bits"]) < 1e-12, "Excess bits unit invariance failed"

    # Test 2: Independent null control (3 incommensurate sinusoids + independent noise check)
    t = np.linspace(0.0, 100.0, n)
    s1 = np.sin(2.0 * math.pi * t / 1.0)
    s2 = np.sin(2.0 * math.pi * t / math.sqrt(2.0))
    s3 = np.sin(2.0 * math.pi * t / math.pi)
    res_sin = compute_triadic_aic_bits(s1, s2, s3, n_surrogates=200, seed=42)
    assert res_sin["excess_bits"] == 0.0 and res_sin["triadic_coupled"] is False, (
        f"Independent incommensurate sinusoids failed null control: {res_sin}"
    )

    n1 = rng.normal(size=n)
    n2 = rng.normal(size=n)
    n3 = rng.normal(size=n)
    res_noise = compute_triadic_aic_bits(n1, n2, n3, n_surrogates=200, seed=42)
    assert res_noise["excess_bits"] == 0.0 and res_noise["triadic_coupled"] is False, (
        f"Independent Gaussian noise failed null control: {res_noise}"
    )

    # Test 3: True coupled control (E = tanh(I * C) -> excess_bits > 0.5, triadic_coupled == True)
    assert res_base["excess_bits"] > 0.5 and res_base["triadic_coupled"] is True, (
        f"Coupled control failed: {res_base}"
    )

    print("ecit_metrics.py self-tests PASSED:")
    print(f"  [1] Unit invariance diff       = {diff:.3e} (< 1e-12)")
    print(
        f"  [2a] Incommensurate sinusoids  = aic={res_sin['aic_bits']:.4f}, "
        f"null_p95={res_sin['null_p95_bits']:.4f}, excess={res_sin['excess_bits']:.4f}, "
        f"triadic_coupled={res_sin['triadic_coupled']}"
    )
    print(
        f"  [2b] Independent noise         = aic={res_noise['aic_bits']:.4f}, "
        f"null_p95={res_noise['null_p95_bits']:.4f}, excess={res_noise['excess_bits']:.4f}, "
        f"triadic_coupled={res_noise['triadic_coupled']}"
    )
    print(
        f"  [3] Coupled E=tanh(I*C)        = aic={res_base['aic_bits']:.4f}, "
        f"null_p95={res_base['null_p95_bits']:.4f}, excess={res_base['excess_bits']:.4f}, "
        f"p={res_base['p_value']:.4f}, min_pair_corr={res_base['min_pair_corr']:.4f}, "
        f"triadic_coupled={res_base['triadic_coupled']}"
    )


if __name__ == "__main__":
    _run_self_tests()
