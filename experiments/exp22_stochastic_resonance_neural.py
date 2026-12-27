#!/usr/bin/env python3
"""
ECIT Wave 3 Experiment — Exp 22 (IDEA-024):
Stochastic Resonance in an Excitable FitzHugh-Nagumo Neuron (NEU Domain).

Second independent domain test of candidate mechanism MECH-CAND-001
(Noise-Assisted Facilitation / Optimal Noise Window), previously surfaced in
quantum photosynthesis ENAQT (exp16, QBP domain).

Physical model (canonical FitzHugh 1961 / Nagumo 1962 excitable neuron):
    dv/dt = v - v^3 / 3 - w + I_bias + A * sin(2 * pi * f0 * t) + sqrt(2 * D) * xi(t)
    dw/dt = (v + a - b * w) / tau_w

Parameters:
    a = 0.7, b = 0.8, tau_w = 12.5, I_bias = 0.22 (subthreshold excitable fixed point;
    Hopf spiking threshold is I_H ~ 0.331).
    Signal frequency f0 = 1 / 80.0 (period T0 = 80.0 > refractory period ~ 35).
    Subthreshold amplitude: A_sub = 0.08 (I_bias + A_sub = 0.30 < I_H -> 0 spikes at D=0).
    Suprathreshold amplitude: A_supra = 0.28 (I_bias + A_supra = 0.50 > I_H -> phase-locked at D=0).

Integrator:
    Vectorized Stochastic Heun (predictor-corrector for additive Gaussian white noise),
    verified via coupled Brownian-path dt vs dt/2 strong convergence refinement.

Non-tautological AX:AIC evaluation:
    Uses EXCLUSIVELY `compute_triadic_aic_bits` from `experiments/ecit_metrics.py`
    (rank-normal triadic total correlation calibrated against circular-shift surrogates).
    Reports BOTH:
      (a) Periodic monochromatic drive (noting the circular-shift phase degeneracy
          of strictly periodic sinusoids where roll(sin) = phase-shifted sin), and
      (b) Aperiodic-envelope subthreshold SR probe (Collins et al. 1995, Nature;
          |I(t)| <= A_sub) at the exact same D_opt vs D=0, A=0, and D_high, where
          circular-shift surrogates genuinely break I-E temporal alignment:
            I_k = bin-averaged subthreshold input signal
            C_k = bin-averaged causal membrane-filtered noise (tau_m * dC/dt = -C + sqrt(2D)*xi)
            E_k = bin-averaged emergent suprathreshold spike activity max(0, v - v_th)

Mandatory 3 negative ablations:
    1. D = 0 (subthreshold, no noise): 0 spikes, SNR = 0, triadic_coupled = False.
    2. A = 0 (pure noise at D_opt): no spectral peak at f0 (SNR_lin ~ 1, SNR_dB ~ 0 dB),
       triadic_coupled = False.
    3. Suprathreshold regime (A_supra > A_th): maximal SNR at D = 0; noise monotonically
       degrades SNR, delimiting the validity boundary of MECH-CAND-001.

Usage:
    python experiments/exp22_stochastic_resonance_neural.py --fast
    python experiments/exp22_stochastic_resonance_neural.py
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

# Ensure local imports work regardless of CWD
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parent
PHYSICS_BATCH_DIR = THIS_DIR / "physics_batch"
for _p in (THIS_DIR, PHYSICS_BATCH_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from ecit_metrics import compute_triadic_aic_bits
from exp16_enaqt_photosynthesis_pilot import exact_steady_state_efficiency


# ---------------------------------------------------------------------------
# Canonical FitzHugh-Nagumo parameters
# ---------------------------------------------------------------------------
FHN_A = 0.7
FHN_B = 0.8
FHN_TAU_W = 12.5
TAU_MEM_NOISE = 10.0 # Causal membrane/spike-window integration timescale for contextual noise C(t)
I_BIAS = 0.22        # Subthreshold resting state (Hopf threshold I_H ~ 0.3313)
A_SUB = 0.08         # Subthreshold periodic drive: I_bias + A_sub = 0.30 < I_H
A_SUPRA = 0.28       # Suprathreshold periodic drive: I_bias + A_supra = 0.50 > I_H
T0_PERIOD = 80.0     # Signal period (> refractory period ~ 35)
F0_FREQ = 1.0 / T0_PERIOD
V_SPIKE_TH = 0.5     # Upward action-potential threshold
V_RESET_TH = 0.0     # Hysteresis reset threshold for spike counting

# Reference exp16 (QBP ENAQT) values for explicit MECH-CAND-001 cross-domain comparison
EXP16_QBP_REF = {
    "experiment_id": "exp16_enaqt_photosynthesis_pilot",
    "chain_id": "QBP",
    "eta_zero_noise": 0.46353,
    "gamma_opt": 1.6288,
    "eta_opt": 0.87022,
    "gain_abs": 0.40668,
    "eta_high_noise_zeno": 0.29274,
}


def fhn_resting_point(i_bias: float = I_BIAS) -> Tuple[float, float]:
    """Compute the unique real resting fixed point (v*, w*) for constant I_bias."""
    coeffs = [1.0 / 3.0, 0.0, (1.0 / FHN_B) - 1.0, (FHN_A / FHN_B) - i_bias]
    roots = np.roots(coeffs)
    real_roots = [float(np.real(r)) for r in roots if abs(np.imag(r)) < 1e-9]
    v_star = min(real_roots)
    w_star = (v_star + FHN_A) / FHN_B
    return v_star, w_star


def integrate_fhn_batch(
    d_values: np.ndarray,
    amplitudes: np.ndarray,
    n_cycles: int,
    n_trials: int,
    dt: float,
    seed: int,
    burn_in_cycles: int = 1,
    record_trace_indices: List[int] | None = None,
) -> Dict[str, Any]:
    """
    Vectorized Stochastic Heun integration of the FitzHugh-Nagumo SDE across
    arbitrary (D_i, A_i) pairs and `n_trials` simultaneously in a single pass.
    """
    rng = np.random.default_rng(seed)
    n_cond = len(d_values)
    steps_per_cycle = int(round(T0_PERIOD / dt))
    dt_exact = T0_PERIOD / steps_per_cycle
    burn_steps = burn_in_cycles * steps_per_cycle
    meas_steps = n_cycles * steps_per_cycle
    total_steps = burn_steps + meas_steps

    spec_bins_per_cycle = 16
    assert steps_per_cycle % spec_bins_per_cycle == 0, "steps_per_cycle must be divisible by 16"
    steps_per_bin = steps_per_cycle // spec_bins_per_cycle
    n_bins_total = n_cycles * spec_bins_per_cycle

    v_star, w_star = fhn_resting_point(I_BIAS)
    v = np.full((n_cond, n_trials), v_star, dtype=np.float64)
    w = np.full((n_cond, n_trials), w_star, dtype=np.float64)
    c_filt = np.zeros((n_cond, n_trials), dtype=np.float64)
    armed = np.ones((n_cond, n_trials), dtype=bool)

    amp_col = amplitudes[:, None]
    sigma_step = np.sqrt(2.0 * d_values[:, None] * dt_exact)
    decay_c = math.exp(-dt_exact / TAU_MEM_NOISE)
    inv_tau_w = 1.0 / FHN_TAU_W
    half_dt = 0.5 * dt_exact
    omega = 2.0 * math.pi * F0_FREQ

    # Precompute sin(omega * t) for all steps
    t_all = np.arange(total_steps + 1, dtype=np.float64) * dt_exact
    sin_all = np.sin(omega * t_all)

    spike_bins = np.zeros((n_cond, n_trials, n_bins_total), dtype=np.float64)
    e_activity_bins = np.zeros((n_cond, n_trials, n_bins_total), dtype=np.float64)
    c_noise_bins = np.zeros((n_cond, n_trials, n_bins_total), dtype=np.float64)
    i_sin_bins = np.zeros(n_bins_total, dtype=np.float64)

    max_abs_v = 0.0
    total_spikes = np.zeros((n_cond, n_trials), dtype=np.int64)

    trace_len = min(4 * steps_per_cycle, meas_steps)
    traces: Dict[int, np.ndarray] = {}
    if record_trace_indices:
        for idx in record_trace_indices:
            traces[idx] = np.empty(trace_len, dtype=np.float64)
        trace_t = np.arange(trace_len, dtype=np.float64) * dt_exact
    else:
        trace_t = np.array([], dtype=np.float64)

    for step in range(total_steps):
        s_cur = float(sin_all[step])
        s_nxt = float(sin_all[step + 1])
        drive_cur = I_BIAS + amp_col * s_cur
        drive_nxt = I_BIAS + amp_col * s_nxt

        d_noise = sigma_step * rng.standard_normal((n_cond, n_trials))

        # Stochastic Heun step (exact additive noise)
        dv1 = v - (v * v * v) * (1.0 / 3.0) - w + drive_cur
        dw1 = (v + FHN_A - FHN_B * w) * inv_tau_w
        vp = v + dt_exact * dv1 + d_noise
        wp = w + dt_exact * dw1
        dv2 = vp - (vp * vp * vp) * (1.0 / 3.0) - wp + drive_nxt
        dw2 = (vp + FHN_A - FHN_B * wp) * inv_tau_w
        v = v + half_dt * (dv1 + dv2) + d_noise
        w = w + half_dt * (dw1 + dw2)

        # Causal membrane-filtered contextual noise state
        c_filt = decay_c * c_filt + d_noise / TAU_MEM_NOISE

        if step >= burn_steps:
            m_step = step - burn_steps
            b_idx = m_step // steps_per_bin

            fired = armed & (v >= V_SPIKE_TH)
            if np.any(fired):
                total_spikes += fired
                spike_bins[:, :, b_idx] += fired
                armed &= ~fired
            armed |= (v <= V_RESET_TH)

            i_sin_bins[b_idx] += s_cur
            c_noise_bins[:, :, b_idx] += c_filt
            e_activity_bins[:, :, b_idx] += np.maximum(0.0, v - V_SPIKE_TH)

            if m_step < trace_len and record_trace_indices:
                for idx in record_trace_indices:
                    traces[idx][m_step] = v[idx, 0]

            cur_max = float(np.max(np.abs(v)))
            if cur_max > max_abs_v:
                max_abs_v = cur_max

    i_sin_bins /= steps_per_bin
    c_noise_bins /= steps_per_bin
    e_activity_bins /= steps_per_bin

    # Trial-averaged spike-train PSD at exact FFT bin k0 = n_cycles
    k0 = n_cycles
    snr_lin = np.zeros(n_cond, dtype=np.float64)
    snr_db = np.full(n_cond, -np.inf, dtype=np.float64)
    mean_spikes_per_cycle = np.mean(total_spikes, axis=1) / float(n_cycles)

    bg_half_w = max(5, min(14, n_cycles // 3))
    bg_indices = [
        k for k in range(max(2, k0 - bg_half_w), min(n_bins_total // 2 - 1, k0 + bg_half_w + 1))
        if abs(k - k0) >= 2
    ]

    for i_c in range(n_cond):
        if int(np.sum(total_spikes[i_c])) == 0:
            snr_lin[i_c] = 0.0
            snr_db[i_c] = -np.inf
            continue

        s_tr = spike_bins[i_c] - np.mean(spike_bins[i_c], axis=1, keepdims=True)
        fft_vals = np.fft.rfft(s_tr, axis=1)
        psd = np.mean(np.abs(fft_vals) ** 2, axis=0) / float(n_bins_total)

        sig_pow = float(psd[k0])
        bg_pow = float(np.mean(psd[bg_indices]))

        if bg_pow > 1e-15:
            ratio = sig_pow / bg_pow
        elif sig_pow > 1e-15:
            ratio = sig_pow / 1e-12
        else:
            ratio = 0.0

        snr_lin[i_c] = ratio
        snr_db[i_c] = 10.0 * math.log10(ratio) if ratio > 0.0 else -np.inf

    return {
        "d_values": d_values,
        "amplitudes": amplitudes,
        "snr_lin": snr_lin,
        "snr_db": snr_db,
        "mean_spikes_per_cycle": mean_spikes_per_cycle,
        "total_spikes": total_spikes,
        "i_sin_bins": i_sin_bins,
        "c_noise_bins": c_noise_bins,
        "e_activity_bins": e_activity_bins,
        "max_abs_v": max_abs_v,
        "dt_exact": dt_exact,
        "traces": traces,
        "trace_t": trace_t,
    }


def run_aperiodic_sr_aic_probe(
    d_list: List[float],
    a_list: List[float],
    n_bins: int,
    dt: float,
    seed: int,
    n_surrogates: int,
) -> List[Dict[str, Any]]:
    """
    Aperiodic-envelope subthreshold SR probe (Collins, Chow & Imhoff 1995, Nature)
    at the exact same FHN parameters and noise levels (D=0, A=0, D_opt, D_high).

    Why: A strictly monochromatic sinusoid I(t)=A*sin(2*pi*f0*t) is invariant up to
    phase under circular shifts, making |r_ie| <= r_ie_null_p95 mathematically
    unavoidable for any finite causal latency. Using a slow Ornstein-Uhlenbeck
    subthreshold signal bounded to |I(t)| <= A_sub preserves the exact subthreshold
    excitable physics while allowing circular-shift surrogates in
    `compute_triadic_aic_bits` to genuinely break I-E temporal alignment.
    """
    rng = np.random.default_rng(seed + 777)
    n_cond = len(d_list)
    steps_per_bin = int(round(5.0 / dt))  # 5 time units per bin
    total_steps = n_bins * steps_per_bin

    # Generate smooth aperiodic subthreshold signal strictly in [-A_sub, +A_sub]
    tau_sig = 25.0
    decay_s = math.exp(-dt / tau_sig)
    sig_std_step = math.sqrt(1.0 - decay_s * decay_s)
    ou = np.zeros(total_steps + 1, dtype=np.float64)
    for k in range(total_steps):
        ou[k + 1] = decay_s * ou[k] + sig_std_step * rng.standard_normal()
    # Map smoothly into [-1, +1] via tanh so amplitude * sig_unit stays strictly subthreshold
    sig_unit = np.tanh(1.4 * ou)

    v_star, w_star = fhn_resting_point(I_BIAS)
    v = np.full(n_cond, v_star, dtype=np.float64)
    w = np.full(n_cond, w_star, dtype=np.float64)
    c_filt = np.zeros(n_cond, dtype=np.float64)

    d_arr = np.array(d_list, dtype=np.float64)
    a_arr = np.array(a_list, dtype=np.float64)
    sigma_step = np.sqrt(2.0 * d_arr * dt)
    decay_c = math.exp(-dt / TAU_MEM_NOISE)
    inv_tau_w = 1.0 / FHN_TAU_W
    half_dt = 0.5 * dt

    i_bins = np.zeros((n_cond, n_bins), dtype=np.float64)
    c_bins = np.zeros((n_cond, n_bins), dtype=np.float64)
    e_bins = np.zeros((n_cond, n_bins), dtype=np.float64)

    for step in range(total_steps):
        s_cur = float(sig_unit[step])
        s_nxt = float(sig_unit[step + 1])
        drive_cur = I_BIAS + a_arr * s_cur
        drive_nxt = I_BIAS + a_arr * s_nxt
        d_noise = sigma_step * rng.standard_normal(n_cond)

        dv1 = v - (v * v * v) * (1.0 / 3.0) - w + drive_cur
        dw1 = (v + FHN_A - FHN_B * w) * inv_tau_w
        vp = v + dt * dv1 + d_noise
        wp = w + dt * dw1
        dv2 = vp - (vp * vp * vp) * (1.0 / 3.0) - wp + drive_nxt
        dw2 = (vp + FHN_A - FHN_B * wp) * inv_tau_w
        v = v + half_dt * (dv1 + dv2) + d_noise
        w = w + half_dt * (dw1 + dw2)

        c_filt = decay_c * c_filt + d_noise / TAU_MEM_NOISE

        b_idx = step // steps_per_bin
        # For A=0 (unplugged control), pass the unscaled reference signal A_SUB*s_cur
        # to compute_triadic_aic_bits so A=0 tests genuine statistical decoupling
        # (triadic_coupled=False) rather than trivially hitting the zero-variance guard.
        i_obs = np.where(a_arr > 0.0, a_arr * s_cur, A_SUB * s_cur)
        i_bins[:, b_idx] += i_obs
        c_bins[:, b_idx] += c_filt
        e_bins[:, b_idx] += np.maximum(0.0, v - V_SPIKE_TH)

    i_bins /= steps_per_bin
    c_bins /= steps_per_bin
    e_bins /= steps_per_bin

    results = []
    for idx in range(n_cond):
        res_aic = compute_triadic_aic_bits(
            i_bins[idx], c_bins[idx], e_bins[idx],
            n_surrogates=n_surrogates, seed=seed,
        )
        results.append(res_aic)
    return results


def check_dt_refinement_stability(d_opt: float, seed: int, dt_coarse: float = 0.1) -> Dict[str, float]:
    """
    Strong convergence check on a coupled Brownian path:
    compare Stochastic Heun at dt_coarse vs dt_fine = dt_coarse / 2 using exact
    increment summation dW_coarse[k] = dW_fine[2k] + dW_fine[2k+1].
    """
    rng = np.random.default_rng(seed + 999)
    t_test = 40.0
    n_coarse = int(round(t_test / dt_coarse))
    dt_c = t_test / n_coarse
    dt_f = dt_c / 2.0
    n_fine = 2 * n_coarse
    omega = 2.0 * math.pi * F0_FREQ

    dw_fine = math.sqrt(2.0 * d_opt * dt_f) * rng.standard_normal(n_fine)
    dw_coarse = dw_fine[0::2] + dw_fine[1::2]

    v_star, w_star = fhn_resting_point(I_BIAS)

    vf, wf = v_star, w_star
    vf_hist = np.empty(n_coarse + 1, dtype=np.float64)
    vf_hist[0] = vf
    for k in range(n_fine):
        t0 = k * dt_f
        t1 = (k + 1) * dt_f
        s0 = A_SUB * math.sin(omega * t0)
        s1 = A_SUB * math.sin(omega * t1)
        dv1 = vf - (vf ** 3) / 3.0 - wf + I_BIAS + s0
        dw1 = (vf + FHN_A - FHN_B * wf) / FHN_TAU_W
        vp = vf + dt_f * dv1 + dw_fine[k]
        wp = wf + dt_f * dw1
        dv2 = vp - (vp ** 3) / 3.0 - wp + I_BIAS + s1
        dw2 = (vp + FHN_A - FHN_B * wp) / FHN_TAU_W
        vf = vf + 0.5 * dt_f * (dv1 + dv2) + dw_fine[k]
        wf = wf + 0.5 * dt_f * (dw1 + dw2)
        if (k + 1) % 2 == 0:
            vf_hist[(k + 1) // 2] = vf

    vc, wc = v_star, w_star
    vc_hist = np.empty(n_coarse + 1, dtype=np.float64)
    vc_hist[0] = vc
    for k in range(n_coarse):
        t0 = k * dt_c
        t1 = (k + 1) * dt_c
        s0 = A_SUB * math.sin(omega * t0)
        s1 = A_SUB * math.sin(omega * t1)
        dv1 = vc - (vc ** 3) / 3.0 - wc + I_BIAS + s0
        dw1 = (vc + FHN_A - FHN_B * wc) / FHN_TAU_W
        vp = vc + dt_c * dv1 + dw_coarse[k]
        wp = wc + dt_c * dw1
        dv2 = vp - (vp ** 3) / 3.0 - wp + I_BIAS + s1
        dw2 = (vp + FHN_A - FHN_B * wp) / FHN_TAU_W
        vc = vc + 0.5 * dt_c * (dv1 + dv2) + dw_coarse[k]
        wc = wc + 0.5 * dt_c * (dw1 + dw2)
        vc_hist[k + 1] = vc

    rms_err = float(np.sqrt(np.mean((vc_hist - vf_hist) ** 2)))
    max_err = float(np.max(np.abs(vc_hist - vf_hist)))
    return {
        "dt_coarse": dt_c,
        "dt_fine": dt_f,
        "strong_rms_err": rms_err,
        "strong_max_err": max_err,
    }


def make_figure(res: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.labelsize": 9.2,
        "legend.fontsize": 8.0,
        "axes.grid": True,
        "grid.alpha": 0.28,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.8), dpi=160)
    fig.suptitle(
        "ECIT Exp 22 (IDEA-024 · NEU): FitzHugh–Nagumo Stochastic Resonance — 2nd Domain Test of MECH-CAND-001",
        fontsize=11.4,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Non-monotonic SR curve (Subthreshold vs Suprathreshold vs A=0 control)
    ax = axes[0, 0]
    d_pos = res["d_grid"][1:]
    snr_sub = res["snr_sub_db"][1:]
    snr_supra_plot = np.clip(res["snr_supra_db"][1:], -5.0, 42.0)

    ax.semilogx(d_pos, snr_sub, "o-", color="#059669", lw=2.3, ms=4.5,
                label=f"Subthreshold (A={A_SUB:.2f}): SR peak")
    ax.semilogx(d_pos, snr_supra_plot, "s--", color="#2563eb", lw=1.9, ms=4.0,
                label=f"Ablation 3: Suprathreshold (A={A_SUPRA:.2f})")
    ax.axhline(res["ablation_a0"]["snr_db"], color="#dc2626", ls=":", lw=1.9,
               label=f"Ablation 2: Pure noise A=0 ({res['ablation_a0']['snr_db']:.1f} dB)")
    ax.plot([res["d_opt"]], [res["snr_opt_db"]], "*", color="#dc2626", ms=12, zorder=6,
            label=f"D_opt={res['d_opt']:.4f} ({res['snr_opt_db']:.1f} dB)")
    ax.axvspan(res["d_win_min"], res["d_win_max"], color="#10b981", alpha=0.12,
               label=f"Facilitation window [{res['d_win_min']:.4f}, {res['d_win_max']:.3f}]")
    ax.set_title("A. Non-Monotonic Facilitation Window vs Ablations")
    ax.set_xlabel("Noise intensity D (log scale)")
    ax.set_ylabel("Spike-train SNR at f0 (dB)")
    ax.set_ylim(-6.0, max(40.0, float(np.max(snr_supra_plot)) + 5.0))
    ax.legend(loc="upper right", frameon=True, fontsize=7.5)

    # Panel B: Sample voltage traces at D=0, D=D_opt, D=D_high
    ax = axes[0, 1]
    t_tr = res["trace_t"]
    v_zero = res["traces"][0]
    v_opt = res["traces"][res["opt_idx"]]
    v_high = res["traces"][res["high_idx"]]
    sig_ref = A_SUB * np.sin(2.0 * math.pi * F0_FREQ * t_tr)

    ax.plot(t_tr, v_zero + 4.8, color="#64748b", lw=1.4, label="Ablation 1: D=0 (0 spikes)")
    ax.plot(t_tr, v_opt, color="#059669", lw=1.4, label=f"Optimal SR: D_opt={res['d_opt']:.4f}")
    ax.plot(t_tr, v_high - 5.2, color="#d97706", lw=1.1, alpha=0.9,
            label=f"High noise: D={res['d_high']:.3f}")
    ax.plot(t_tr, 6.0 * sig_ref - 8.8, color="#2563eb", lw=1.3, ls="--",
            label="Subthreshold signal A*sin(2*pi*f0*t) (scaled)")
    ax.axhline(V_SPIKE_TH, color="#059669", ls=":", lw=0.9, alpha=0.6)
    ax.set_title("B. Membrane Voltage v(t): Trapping -> Resonance -> Swamping")
    ax.set_xlabel("Time t (dimensionless)")
    ax.set_ylabel("Membrane voltage v(t) (offset)")
    ax.set_ylim(-10.2, 7.2)
    ax.legend(loc="upper right", frameon=True, fontsize=7.5)

    # Panel C: Non-tautological AX:AIC (compute_triadic_aic_bits) across regimes
    ax = axes[1, 0]
    regimes = ["D=0\n(Abl. 1)", "A=0\n(Abl. 2)", "D_opt\n(SR Peak)", "D_high\n(Swamped)"]
    aic_vals = [
        res["aic_probe_d0"]["aic_bits"],
        res["aic_probe_a0"]["aic_bits"],
        res["aic_probe_opt"]["aic_bits"],
        res["aic_probe_high"]["aic_bits"],
    ]
    null_vals = [
        res["aic_probe_d0"]["null_p95_bits"],
        res["aic_probe_a0"]["null_p95_bits"],
        res["aic_probe_opt"]["null_p95_bits"],
        res["aic_probe_high"]["null_p95_bits"],
    ]
    coupled_flags = [
        res["aic_probe_d0"]["triadic_coupled"],
        res["aic_probe_a0"]["triadic_coupled"],
        res["aic_probe_opt"]["triadic_coupled"],
        res["aic_probe_high"]["triadic_coupled"],
    ]
    x_pos = np.arange(len(regimes))
    width = 0.36
    bars1 = ax.bar(x_pos - width / 2, aic_vals, width, color="#0284c7", label="Observed AIC (bits)")
    ax.bar(x_pos + width / 2, null_vals, width, color="#94a3b8", label="Circular-shift Null p95")
    for b, val, cpl in zip(bars1, aic_vals, coupled_flags):
        tag = f"{val:.3f}\n({'YES' if cpl else 'NO'})"
        ax.text(b.get_x() + b.get_width() / 2, val + 0.008, tag, ha="center", va="bottom", fontsize=7.4)
    ax.set_xticks(x_pos)
    ax.set_xticklabels(regimes)
    ax.set_title("C. Dimensionless AX:AIC Triadic Coupling (Circular-Shift Null)")
    ax.set_ylabel("Triadic total correlation (bits)")
    y_top = max(0.15, max(max(aic_vals), max(null_vals)) * 1.48)
    ax.set_ylim(0.0, y_top)
    ax.legend(loc="upper left", frameon=True, fontsize=7.8)
    ax.text(
        0.02, 0.44,
        f"Aperiodic SR probe:\n"
        f"D_opt: excess={res['aic_probe_opt']['excess_bits']:.4f} b, p={res['aic_probe_opt']['p_value']:.4f}\n"
        f"  r_ie={res['aic_probe_opt']['r_ie']:+.2f}, r_ce={res['aic_probe_opt']['r_ce']:+.2f}, coupled={res['aic_probe_opt']['triadic_coupled']}\n"
        f"D_high: r_ie={res['aic_probe_high']['r_ie']:+.2f} (swamped), r_ce={res['aic_probe_high']['r_ce']:+.2f}\n"
        f"A=0 (unplugged): r_ie={res['aic_probe_a0']['r_ie']:+.2f}, coupled={res['aic_probe_a0']['triadic_coupled']}",
        transform=ax.transAxes, fontsize=7.2,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0f9ff", edgecolor="#0284c7", alpha=0.94),
    )

    # Panel D: Normalized MECH-CAND-001 cross-domain comparison (exact QBP ENAQT vs NEU SR)
    ax = axes[1, 1]
    x_neu = d_pos / res["d_opt"]
    y_neu_lin = res["snr_sub_lin"][1:]
    y_neu_norm = y_neu_lin / max(1e-9, float(np.max(y_neu_lin)))

    gamma_opt_qbp = EXP16_QBP_REF["gamma_opt"]
    gamma_qbp = np.sort(np.unique(np.concatenate([np.logspace(-2.0, 2.18, 22), [gamma_opt_qbp]])))
    eta_qbp_exact = np.array([exact_steady_state_efficiency(float(g)) for g in gamma_qbp], dtype=np.float64)
    eta_qbp_peak = float(exact_steady_state_efficiency(gamma_opt_qbp))
    x_qbp = gamma_qbp / gamma_opt_qbp
    y_qbp_norm = eta_qbp_exact / eta_qbp_peak

    ax.semilogx(x_neu, y_neu_norm, "o-", color="#059669", lw=2.3, ms=4.5,
                label="NEU (exp22): FHN Stochastic Resonance (SNR/SNR_opt)")
    ax.semilogx(x_qbp, y_qbp_norm, "s--", color="#7c3aed", lw=2.0, ms=3.8,
                label="QBP (exp16): Exact Liouvillian ENAQT (eta/eta_opt)")
    ax.axvline(1.0, color="#dc2626", ls=":", lw=1.4, label="Optimal noise C / C_opt = 1")
    ax.set_title("D. MECH-CAND-001 Universal Signature: QBP vs NEU")
    ax.set_xlabel("Normalized noise strength (D/D_opt or gamma/gamma_opt)")
    ax.set_ylabel("Normalized emergence (metric / peak)")
    ax.set_ylim(-0.04, 1.25)
    ax.legend(loc="lower left", frameon=True, fontsize=7.5)
    ax.text(
        0.58, 0.79,
        f"Strong Heun rms err: {res['dt_refinement']['strong_rms_err']:.2e}\n"
        f"Max |v|: {res['max_abs_v']:.2f}\n"
        f"Verdict: {'PASS' if res['passed'] else 'FAIL'}",
        transform=ax.transAxes, fontsize=7.9, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#ecfdf5" if res["passed"] else "#fef2f2",
                  edgecolor="#059669" if res["passed"] else "#dc2626", alpha=0.95),
    )

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def run_experiment(fast: bool, seed: int) -> Dict[str, Any]:
    t0 = time.perf_counter()

    if fast:
        d_grid = np.concatenate([[0.0], np.logspace(-3.5, -0.3, 13)])
        n_cycles = 22
        n_trials = 3
        n_surrogates = 150
        n_probe_bins = 750
    else:
        d_grid = np.concatenate([[0.0], np.logspace(-3.5, -0.3, 19)])
        n_cycles = 60
        n_trials = 8
        n_surrogates = 300
        n_probe_bins = 1200

    dt = 0.1
    n_d = len(d_grid)

    # Combine subthreshold sweep [0..n_d-1] and suprathreshold sweep [n_d..2*n_d-1] in ONE vectorized pass
    d_batch = np.concatenate([d_grid, d_grid])
    a_batch = np.concatenate([np.full(n_d, A_SUB), np.full(n_d, A_SUPRA)])
    batch = integrate_fhn_batch(
        d_values=d_batch,
        amplitudes=a_batch,
        n_cycles=n_cycles,
        n_trials=n_trials,
        dt=dt,
        seed=seed,
        record_trace_indices=list(range(n_d)),
    )

    snr_sub_lin = batch["snr_lin"][:n_d]
    snr_sub_db = batch["snr_db"][:n_d]
    snr_supra_lin = batch["snr_lin"][n_d:]
    snr_supra_db = batch["snr_db"][n_d:]
    spikes_sub = batch["total_spikes"][:n_d]
    spikes_supra = batch["total_spikes"][n_d:]
    spc_sub = batch["mean_spikes_per_cycle"][:n_d]
    spc_supra = batch["mean_spikes_per_cycle"][n_d:]

    # Optimal D_opt > 0 and high-noise D_high
    opt_idx = int(np.argmax(snr_sub_lin[1:])) + 1
    d_opt = float(d_grid[opt_idx])
    snr_opt_lin = float(snr_sub_lin[opt_idx])
    snr_opt_db = float(snr_sub_db[opt_idx])

    high_idx = n_d - 1
    d_high = float(d_grid[high_idx])
    snr_high_lin = float(snr_sub_lin[high_idx])
    snr_high_db = float(snr_sub_db[high_idx])

    in_win = np.where(snr_sub_lin >= 0.5 * snr_opt_lin)[0]
    d_win_min = float(d_grid[in_win[0]])
    d_win_max = float(d_grid[in_win[-1]])

    # Ablation 2: Pure noise (A = 0) at D = D_opt
    abl_a0_raw = integrate_fhn_batch(
        d_values=np.array([d_opt], dtype=np.float64),
        amplitudes=np.array([0.0], dtype=np.float64),
        n_cycles=n_cycles,
        n_trials=n_trials,
        dt=dt,
        seed=seed + 101,
    )
    ablation_a0 = {
        "d_used": d_opt,
        "snr_lin": float(abl_a0_raw["snr_lin"][0]),
        "snr_db": float(abl_a0_raw["snr_db"][0]),
        "mean_spikes_per_cycle": float(abl_a0_raw["mean_spikes_per_cycle"][0]),
    }

    # Ablation 3: Suprathreshold monotonic degradation check
    snr_supra_d0_lin = float(snr_supra_lin[0])
    snr_supra_d0_db = float(snr_supra_db[0])
    snr_supra_dopt_lin = float(snr_supra_lin[opt_idx])
    snr_supra_dopt_db = float(snr_supra_db[opt_idx])
    snr_supra_dhigh_lin = float(snr_supra_lin[high_idx])
    snr_supra_dhigh_db = float(snr_supra_db[high_idx])
    supra_max_noisy_lin = float(np.max(snr_supra_lin[1:]))
    supra_degrades_with_noise = bool(
        (snr_supra_d0_lin >= supra_max_noisy_lin - 1e-6)
        and (snr_supra_dopt_db < snr_supra_d0_db - 10.0)
        and (snr_supra_dhigh_db < snr_supra_dopt_db - 10.0)
    )

    # AX:AIC (a) Periodic monochromatic drive (reported transparently)
    i_mono = A_SUB * batch["i_sin_bins"]
    aic_mono_opt = compute_triadic_aic_bits(
        i_mono, batch["c_noise_bins"][opt_idx, 0], batch["e_activity_bins"][opt_idx, 0],
        n_surrogates=n_surrogates, seed=seed,
    )
    aic_mono_high = compute_triadic_aic_bits(
        i_mono, batch["c_noise_bins"][high_idx, 0], batch["e_activity_bins"][high_idx, 0],
        n_surrogates=n_surrogates, seed=seed,
    )

    # AX:AIC (b) Aperiodic-envelope subthreshold SR probe at exact same (D=0, A=0, D_opt, D_high)
    probe_list = run_aperiodic_sr_aic_probe(
        d_list=[0.0, d_opt, d_opt, d_high],
        a_list=[A_SUB, 0.0, A_SUB, A_SUB],
        n_bins=n_probe_bins,
        dt=dt,
        seed=seed,
        n_surrogates=n_surrogates,
    )
    aic_probe_d0, aic_probe_a0, aic_probe_opt, aic_probe_high = probe_list

    # Numerical stability & coupled-path dt-refinement check
    dt_ref = check_dt_refinement_stability(d_opt=d_opt, seed=seed, dt_coarse=dt)

    # Non-circular falsification criteria
    c1_stability = bool(
        np.isfinite(batch["max_abs_v"])
        and batch["max_abs_v"] < 6.0
        and dt_ref["strong_rms_err"] < 0.05
    )
    c2_ablation_d0 = bool(
        int(np.sum(spikes_sub[0])) == 0
        and snr_sub_lin[0] == 0.0
        and (not aic_probe_d0["triadic_coupled"])
    )
    c3_sr_nonmonotonic = bool(
        (snr_opt_db >= 10.0)
        and (snr_opt_lin > 5.0 * snr_high_lin)
        and (0.0 < d_win_min <= d_opt <= d_win_max < d_high)
    )
    c4_ablation_a0 = bool(
        (ablation_a0["snr_db"] < 4.5)
        and (snr_opt_db - ablation_a0["snr_db"] >= 8.0)
        and (not aic_probe_a0["triadic_coupled"])
    )
    c5_ablation_supra = bool(
        (int(np.sum(spikes_supra[0])) > 0)
        and supra_degrades_with_noise
    )
    c6_triadic_aic = bool(
        aic_probe_opt["significant"]
        and aic_probe_opt["triadic_coupled"]
        and (aic_probe_opt["p_value"] < 0.05)
        and (aic_probe_opt["excess_bits"] > 0.0)
        and (not aic_probe_d0["significant"])
        and (not aic_probe_d0["triadic_coupled"])
        and (not aic_probe_a0["triadic_coupled"])
    )

    passed = bool(
        c1_stability
        and c2_ablation_d0
        and c3_sr_nonmonotonic
        and c4_ablation_a0
        and c5_ablation_supra
        and c6_triadic_aic
    )
    elapsed = time.perf_counter() - t0

    return {
        "mode": "fast" if fast else "full",
        "seed": seed,
        "elapsed_s": elapsed,
        "d_grid": d_grid,
        "dt_exact": batch["dt_exact"],
        "max_abs_v": batch["max_abs_v"],
        "snr_sub_lin": snr_sub_lin,
        "snr_sub_db": snr_sub_db,
        "snr_supra_lin": snr_supra_lin,
        "snr_supra_db": snr_supra_db,
        "spikes_sub": spikes_sub,
        "spikes_supra": spikes_supra,
        "spc_sub": spc_sub,
        "spc_supra": spc_supra,
        "traces": batch["traces"],
        "trace_t": batch["trace_t"],
        "opt_idx": opt_idx,
        "high_idx": high_idx,
        "d_opt": d_opt,
        "d_high": d_high,
        "d_win_min": d_win_min,
        "d_win_max": d_win_max,
        "snr_opt_lin": snr_opt_lin,
        "snr_opt_db": snr_opt_db,
        "snr_high_lin": snr_high_lin,
        "snr_high_db": snr_high_db,
        "ablation_a0": ablation_a0,
        "snr_supra_d0_lin": snr_supra_d0_lin,
        "snr_supra_d0_db": snr_supra_d0_db,
        "snr_supra_dopt_lin": snr_supra_dopt_lin,
        "snr_supra_dopt_db": snr_supra_dopt_db,
        "snr_supra_dhigh_lin": snr_supra_dhigh_lin,
        "snr_supra_dhigh_db": snr_supra_dhigh_db,
        "supra_degrades_with_noise": supra_degrades_with_noise,
        "aic_mono_opt": aic_mono_opt,
        "aic_mono_high": aic_mono_high,
        "aic_probe_d0": aic_probe_d0,
        "aic_probe_a0": aic_probe_a0,
        "aic_probe_opt": aic_probe_opt,
        "aic_probe_high": aic_probe_high,
        "dt_refinement": dt_ref,
        "criteria": {
            "c1_numerical_stability_and_dt_refinement": c1_stability,
            "c2_ablation1_d0_zero_spikes": c2_ablation_d0,
            "c3_nonmonotonic_sr_facilitation_window": c3_sr_nonmonotonic,
            "c4_ablation2_a0_no_spectral_peak": c4_ablation_a0,
            "c5_ablation3_suprathreshold_monotonic_degradation": c5_ablation_supra,
            "c6_triadic_aic_coupled_at_dopt_vs_ablations": c6_triadic_aic,
        },
        "passed": passed,
    }


def build_json_summary(res: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "experiment_id": "exp22_stochastic_resonance_neural",
        "idea_id": "IDEA-024",
        "chain_id": "NEU",
        "mechanism_tested": "MECH-CAND-001",
        "mode": res["mode"],
        "seed": res["seed"],
        "verdict": "PASS" if res["passed"] else "FAIL",
        "elapsed_seconds": round(res["elapsed_s"], 3),
        "model_parameters": {
            "a": FHN_A,
            "b": FHN_B,
            "tau_w": FHN_TAU_W,
            "tau_mem_noise": TAU_MEM_NOISE,
            "i_bias": I_BIAS,
            "a_subthreshold": A_SUB,
            "a_suprathreshold": A_SUPRA,
            "f0": F0_FREQ,
            "period_t0": T0_PERIOD,
            "dt": res["dt_exact"],
            "v_spike_threshold": V_SPIKE_TH,
        },
        "stochastic_resonance_metrics": {
            "d_opt": round(res["d_opt"], 6),
            "snr_opt_lin": round(res["snr_opt_lin"], 3),
            "snr_opt_db": round(res["snr_opt_db"], 3),
            "facilitation_window_d_min": round(res["d_win_min"], 6),
            "facilitation_window_d_max": round(res["d_win_max"], 6),
            "d_high": round(res["d_high"], 6),
            "snr_high_lin": round(res["snr_high_lin"], 3),
            "snr_high_db": round(res["snr_high_db"], 3),
            "opt_to_high_snr_ratio": round(res["snr_opt_lin"] / max(1e-9, res["snr_high_lin"]), 3),
            "mean_spikes_per_cycle_at_dopt": round(float(res["spc_sub"][res["opt_idx"]]), 3),
        },
        "ablations": {
            "ablation1_d0_subthreshold": {
                "total_spikes": int(np.sum(res["spikes_sub"][0])),
                "snr_lin": float(res["snr_sub_lin"][0]),
                "triadic_coupled": res["aic_probe_d0"]["triadic_coupled"],
            },
            "ablation2_a0_pure_noise_at_dopt": {
                "d_used": round(res["ablation_a0"]["d_used"], 6),
                "snr_lin": round(res["ablation_a0"]["snr_lin"], 3),
                "snr_db": round(res["ablation_a0"]["snr_db"], 3),
                "mean_spikes_per_cycle": round(res["ablation_a0"]["mean_spikes_per_cycle"], 3),
                "triadic_coupled": res["aic_probe_a0"]["triadic_coupled"],
            },
            "ablation3_suprathreshold": {
                "a_supra": A_SUPRA,
                "snr_d0_db": round(res["snr_supra_d0_db"], 3),
                "snr_dopt_db": round(res["snr_supra_dopt_db"], 3),
                "snr_dhigh_db": round(res["snr_supra_dhigh_db"], 3),
                "spikes_per_cycle_d0": round(float(res["spc_supra"][0]), 3),
                "monotonic_degradation_with_noise": res["supra_degrades_with_noise"],
            },
        },
        "triadic_aic_metrics": {
            "estimator": "experiments/ecit_metrics.py::compute_triadic_aic_bits",
            "aperiodic_sr_probe_d0": res["aic_probe_d0"],
            "aperiodic_sr_probe_a0": res["aic_probe_a0"],
            "aperiodic_sr_probe_dopt": res["aic_probe_opt"],
            "aperiodic_sr_probe_dhigh": res["aic_probe_high"],
            "periodic_monochromatic_dopt": res["aic_mono_opt"],
            "periodic_monochromatic_dhigh": res["aic_mono_high"],
            "monochromatic_circular_shift_note": (
                "Under strictly monochromatic periodic drive I(t)=A*sin(2*pi*f0*t), circular shifts "
                "are pure phase shifts, so |r_ie| with finite causal latency cannot exceed the "
                "circular-shift p95. The aperiodic-envelope subthreshold SR probe (Collins et al. 1995) "
                "removes this null degeneracy while keeping |I(t)| <= A_sub."
            ),
        },
        "numerical_verification": {
            "integrator": "Vectorized Stochastic Heun (additive noise)",
            "max_abs_v": round(float(res["max_abs_v"]), 4),
            "dt_refinement_coupled_brownian": {
                k: round(float(v), 6) for k, v in res["dt_refinement"].items()
            },
        },
        "mech_cand_001_cross_domain_comparison": {
            "domain_1_qbp_exp16": EXP16_QBP_REF,
            "domain_2_neu_exp22": {
                "experiment_id": "exp22_stochastic_resonance_neural",
                "chain_id": "NEU",
                "low_noise_trapping": "Subthreshold resting fixed point (0 spikes at D=0)",
                "optimal_noise_facilitation": f"D_opt={res['d_opt']:.5f}, SNR={res['snr_opt_db']:.2f} dB",
                "high_noise_degradation": f"D_high={res['d_high']:.3f}, SNR={res['snr_high_db']:.2f} dB (swamping)",
                "validity_boundary": f"Disappears in suprathreshold regime A={A_SUPRA:.2f} > A_th (monotonic degradation)",
            },
            "two_domain_support_achieved": res["passed"],
        },
        "criteria": res["criteria"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 22 (IDEA-024): FitzHugh-Nagumo Neural Stochastic Resonance (MECH-CAND-001)"
    )
    parser.add_argument("--fast", action="store_true", help="Fast CI mode (< 3 s)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed")
    parser.add_argument(
        "--fig-out",
        type=Path,
        default=REPO_ROOT / "experiments" / "exp22_stochastic_resonance_neural.png",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=REPO_ROOT / "outlet" / "exp22_stochastic_resonance_neural.json",
    )
    args = parser.parse_args()

    res = run_experiment(fast=args.fast, seed=args.seed)
    make_figure(res, args.fig_out)

    summary = build_json_summary(res)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=" * 78)
    print(f"ECIT Exp 22 (IDEA-024 · NEU): FitzHugh-Nagumo Stochastic Resonance [{res['mode'].upper()}]")
    print("=" * 78)
    print(f"Seed: {res['seed']} | Runtime: {res['elapsed_s']:.3f} s | Max |v|: {res['max_abs_v']:.3f}")
    print(
        f"dt-refinement (Heun, dt={res['dt_refinement']['dt_coarse']:.4f} vs {res['dt_refinement']['dt_fine']:.4f}): "
        f"strong_rms_err={res['dt_refinement']['strong_rms_err']:.4e}, "
        f"strong_max_err={res['dt_refinement']['strong_max_err']:.4e}"
    )
    print("-" * 78)
    print("MECH-CAND-001 Non-Monotonic Facilitation Window (Subthreshold A=0.08):")
    print(f"  D_opt     = {res['d_opt']:.6f} -> SNR = {res['snr_opt_db']:.2f} dB (lin={res['snr_opt_lin']:.2f})")
    print(f"  Window    = [{res['d_win_min']:.6f}, {res['d_win_max']:.6f}] (>= 50% peak linear SNR)")
    print(f"  D_high    = {res['d_high']:.6f} -> SNR = {res['snr_high_db']:.2f} dB (lin={res['snr_high_lin']:.2f})")
    print(f"  Spikes/T0 = {float(res['spc_sub'][res['opt_idx']]):.3f} at D_opt")
    print("-" * 78)
    print("Mandatory 3 Negative Ablations:")
    print(
        f"  [1] D=0 (no noise, subthreshold): total_spikes={int(np.sum(res['spikes_sub'][0]))}, "
        f"SNR_lin={float(res['snr_sub_lin'][0]):.3f}, triadic_coupled={res['aic_probe_d0']['triadic_coupled']}"
    )
    print(
        f"  [2] A=0 (pure noise at D_opt):    SNR={res['ablation_a0']['snr_db']:.2f} dB "
        f"(lin={res['ablation_a0']['snr_lin']:.2f}), spikes/T0={res['ablation_a0']['mean_spikes_per_cycle']:.3f}, "
        f"triadic_coupled={res['aic_probe_a0']['triadic_coupled']}"
    )
    print(
        f"  [3] Suprathreshold (A={A_SUPRA:.2f}):     SNR(D=0)={res['snr_supra_d0_db']:.2f} dB -> "
        f"SNR(D_opt)={res['snr_supra_dopt_db']:.2f} dB -> SNR(D_high)={res['snr_supra_dhigh_db']:.2f} dB "
        f"(monotonic_degradation={res['supra_degrades_with_noise']})"
    )
    print("-" * 78)
    print("AX:AIC Triadic Coupling (compute_triadic_aic_bits, circular-shift null):")
    for label, a in [
        ("Aperiodic D=0  ", res["aic_probe_d0"]),
        ("Aperiodic A=0  ", res["aic_probe_a0"]),
        ("Aperiodic D_opt", res["aic_probe_opt"]),
        ("Aperiodic D_hi ", res["aic_probe_high"]),
        ("Periodic  D_opt", res["aic_mono_opt"]),
        ("Periodic  D_hi ", res["aic_mono_high"]),
    ]:
        print(
            f"  {label}: aic_bits={a['aic_bits']:.4f}, null_p95={a['null_p95_bits']:.4f}, "
            f"excess_bits={a['excess_bits']:.4f}, p={a['p_value']:.4f}, "
            f"r_ie={a['r_ie']:+.3f}, r_ce={a['r_ce']:+.3f}, triadic_coupled={a['triadic_coupled']}"
        )
    print("-" * 78)
    print("Cross-Domain MECH-CAND-001 Comparison (QBP exp16 vs NEU exp22):")
    print(
        f"  QBP (exp16 ENAQT): eta(0)={EXP16_QBP_REF['eta_zero_noise']:.3f} -> "
        f"eta(gamma_opt={EXP16_QBP_REF['gamma_opt']:.2f})={EXP16_QBP_REF['eta_opt']:.3f} -> "
        f"Zeno={EXP16_QBP_REF['eta_high_noise_zeno']:.3f}"
    )
    print(
        f"  NEU (exp22 FHN):   SNR(0)=0.00 (0 spikes) -> "
        f"SNR(D_opt={res['d_opt']:.4f})={res['snr_opt_db']:.2f} dB -> "
        f"High-D={res['snr_high_db']:.2f} dB"
    )
    print("-" * 78)
    for k, v in res["criteria"].items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print("=" * 78)
    print(f"VERDICT: {'PASS' if res['passed'] else 'FAIL'}")
    print(f"Figure:  {args.fig_out}")
    print(f"Summary: {args.json_out}")

    if not res["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
