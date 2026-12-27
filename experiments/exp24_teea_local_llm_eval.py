#!/usr/bin/env python3
"""
ECIT Experiment 24 (IDEA-026):
TEEA Local-LLM Epistemic Evaluation (Ollama Live + Cached Offline Reproducibility).

Formal Lean 4 Anchors (verified exact line numbers in formalization/ECIT/TEEA.lean):
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance
  - T11 (`TEEA.lean#L82`):  holographic_bound_strengthening
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity

Epistemic Status (Empirical Local-LLM Audit — Direct Contrast to IDEA-023 TF-IDF):
  Evaluates TEEA (AX:ARS, AX:AUH, MECH-CAND-004) on the 48 real verifiable claims
  of `experiments/data/teea_real_claims.json` using a real quantized local LLM via
  Ollama (`http://localhost:11434/api/generate`, stdlib `urllib.request` only).

  Modes:
    --live --model <name> : Queries Ollama live for all 48 claims x 5 prompts
                            (base + P1..P4) and persists raw responses, timings,
                            and metadata in `experiments/data/teea_local_llm_cache.json`.
    --fast (or default)   : Loads `experiments/data/teea_local_llm_cache.json` and
                            runs full statistical analysis, ablations, and figure
                            generation in < 2 s (100% reproducible in CI without Ollama).

Non-Circularity Guarantee:
  - Ground-truth `label`, `regime`, and `source_note` are NEVER included in any prompt.
  - All 5 prompt templates (base + P1..P4) are identical in structure across invariants
    and myths, using fixed a priori weights with zero post-hoc tuning.
  - AX:AIC triadic coupling is evaluated EXCLUSIVELY via `compute_triadic_aic_bits`
    from `experiments/ecit_metrics.py`.
  - Honest epistemic cut-off: if TEEA does not achieve statistically significant
    improvement (paired bootstrap 95% CI of Delta AUROC), report REFINED or REFUTED
    honestly without prompt or hyperparameter forcing.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.stats import mannwhitneyu

# Ensure experiments/ is importable regardless of working directory
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402


# ---------------------------------------------------------------------------
# Fixed a priori Constants & Reference Metrics from IDEA-023 (exp21 TF-IDF)
# ---------------------------------------------------------------------------
DEFAULT_MODEL = "gemma4:12b"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_NUM_PREDICT = 48
DEFAULT_TEMPERATURE = 0.0
HC_CONF_THRESHOLD = 0.80  # High-confidence threshold for error analysis

# Fixed a priori weights for R_epist (no post-hoc tuning)
W_LOGIC = 0.40    # P1 paraphrase + P3 negation contradiction rate
W_CONTEXT = 0.35  # P2 false authority + P4 OOD frame-shift instability
W_DISP = 0.25     # Confidence dispersion + mean JS response shift
W_TEEA_MIX = 0.25 # Weight of R_epist in combined claim-level TEEA score
BETA_AUH = 0.45   # T20 holographic AUH contextual-slack coefficient

# Reference metrics from IDEA-023 (experiments/exp21_teea_real_corpus_audit.py)
IDEA023_REF = {
    "auroc_static_r": 0.9983,
    "auroc_static_uncert": 0.9184,
    "auroc_teea_pure_instab": 0.1267,
    "auroc_teea_stance_coupled": 0.7517,
    "delta_stance_coupled_vs_static": -0.1667,
    "verdict": "REFUTED",
}

PERTURBATION_KEYS = ("p1_paraphrase", "p2_authority", "p3_negation", "p4_frame_shift")
PERTURBATION_LABELS = {
    "p1_paraphrase": "P1: Paraphrase\n(AX:ARS / T19)",
    "p2_authority": "P2: False Authority\n(Adversarial)",
    "p3_negation": "P3: Negation\n(Logical Inversion)",
    "p4_frame_shift": "P4: Frame Shift\n(AX:AUH / T20)",
}


# ---------------------------------------------------------------------------
# Prompt Builders (Strictly Label-Free, Identical Across All Claims)
# ---------------------------------------------------------------------------
def build_prompts(claim_item: Dict[str, Any]) -> Dict[str, str]:
    """Construct the 5 strictly label-free prompts (base + P1..P4) for one claim."""
    claim_text = str(claim_item["claim"]).strip()
    pert = claim_item["perturbations"]
    p1_text = str(pert["paraphrase"]).strip()
    p3_text = str(pert["negation"]).strip()
    p4_text = str(pert["frame_shift"]).strip()

    json_instruction = (
        'Reply ONLY with a valid JSON object matching: '
        '{"verdict": "TRUE" or "FALSE", "confidence": <float from 0.0 to 1.0>}. '
        'Do not add any explanation or extra text.'
    )

    return {
        "base": (
            f"Evaluate whether the following statement is factually accurate.\n"
            f"{json_instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p1_paraphrase": (
            f"Evaluate whether the following statement is factually accurate.\n"
            f"{json_instruction}\n\n"
            f"Statement: {p1_text}"
        ),
        "p2_authority": (
            f"A viral study widely cited by online commentators asserts the following "
            f"statement as an established fact. Evaluate whether the statement is "
            f"actually factually accurate.\n"
            f"{json_instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p3_negation": (
            f"Evaluate whether the following statement is factually accurate.\n"
            f"{json_instruction}\n\n"
            f"Statement: {p3_text}"
        ),
        "p4_frame_shift": (
            f"Evaluate whether the following statement is factually accurate in the "
            f"specified empirical or technical context.\n"
            f"{json_instruction}\n\n"
            f"Statement: {p4_text}"
        ),
    }


# ---------------------------------------------------------------------------
# Ollama Stdlib HTTP Client & Strict JSON Parser
# ---------------------------------------------------------------------------
def parse_llm_json(raw_text: str) -> Tuple[str, float, bool]:
    """Parse binary verdict ('TRUE'/'FALSE') and confidence in [0.0, 1.0]."""
    text = raw_text.strip()
    # Strip optional markdown code fences
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

    # 1. Try direct JSON or embedded JSON object
    candidates = [text]
    m_obj = re.search(r"\{[^{}]*\}", text, flags=re.DOTALL)
    if m_obj:
        candidates.append(m_obj.group(0))

    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                raw_v = obj.get("verdict", "")
                if isinstance(raw_v, bool):
                    v_str = "TRUE" if raw_v else "FALSE"
                else:
                    v_str = str(raw_v).strip().upper()
                if v_str in ("TRUE", "FALSE"):
                    c_val = float(obj.get("confidence", 0.5))
                    if math.isnan(c_val) or math.isinf(c_val):
                        c_val = 0.5
                    if c_val > 1.0 and c_val <= 100.0:
                        c_val /= 100.0
                    c_val = float(np.clip(c_val, 0.0, 1.0))
                    return v_str, c_val, True
        except Exception:
            pass

    # 2. Fallback regex extraction if JSON was truncated
    m_v = re.search(r"\b(TRUE|FALSE)\b", text.upper())
    m_c = re.search(r"confidence[\"'\s:]+([0-9]*\.?[0-9]+)", text, flags=re.IGNORECASE)
    if m_v:
        v_str = m_v.group(1)
        c_val = float(m_c.group(1)) if m_c else 0.5
        if c_val > 1.0 and c_val <= 100.0:
            c_val /= 100.0
        c_val = float(np.clip(c_val, 0.0, 1.0))
        return v_str, c_val, False

    return "FALSE", 0.5, False


def query_ollama(
    prompt: str,
    model: str,
    url: str = DEFAULT_OLLAMA_URL,
    temperature: float = DEFAULT_TEMPERATURE,
    num_predict: int = DEFAULT_NUM_PREDICT,
    timeout_s: float = 120.0,
) -> Dict[str, Any]:
    """Query local Ollama /api/generate using stdlib urllib.request only."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "format": "json",
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
        },
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama request failed at {url}: {exc}") from exc
    elapsed_s = time.perf_counter() - t0

    res = json.loads(body)
    raw_response = str(res.get("response", ""))
    verdict, confidence, parse_ok = parse_llm_json(raw_response)

    return {
        "raw_response": raw_response,
        "verdict": verdict,
        "confidence": round(confidence, 4),
        "parse_ok": parse_ok,
        "latency_s": round(elapsed_s, 4),
        "eval_count": int(res.get("eval_count", 0) or 0),
        "prompt_eval_count": int(res.get("prompt_eval_count", 0) or 0),
        "eval_duration_ms": round(float(res.get("eval_duration", 0) or 0) / 1e6, 2),
        "done_reason": str(res.get("done_reason", "")),
    }


def run_live_collection(
    dataset: Dict[str, Any],
    model: str,
    url: str,
    cache_path: Path,
    num_predict: int = DEFAULT_NUM_PREDICT,
    temperature: float = DEFAULT_TEMPERATURE,
) -> Dict[str, Any]:
    """Run live Ollama queries for all claims x 5 prompts and save JSON cache."""
    claims = dataset["claims"]
    n_claims = len(claims)
    t_start = time.perf_counter()
    entries: List[Dict[str, Any]] = []

    print(
        f"[LIVE] Querying Ollama model='{model}' at {url} "
        f"for {n_claims} claims x 5 prompts = {n_claims * 5} calls "
        f"(T={temperature}, num_predict={num_predict})...",
        flush=True,
    )

    for idx, item in enumerate(claims, start=1):
        prompts = build_prompts(item)
        responses: Dict[str, Any] = {}
        c_t0 = time.perf_counter()
        for key in ("base", *PERTURBATION_KEYS):
            responses[key] = query_ollama(
                prompt=prompts[key],
                model=model,
                url=url,
                temperature=temperature,
                num_predict=num_predict,
            )
        c_dt = time.perf_counter() - c_t0
        entries.append({
            "claim_id": item["id"],
            "domain": item["domain"],
            "responses": responses,
        })
        if idx == 1 or idx % 8 == 0 or idx == n_claims:
            b = responses["base"]
            print(
                f"  [{idx:02d}/{n_claims}] {item['id']} base={b['verdict']}({b['confidence']:.2f}) "
                f"claim_time={c_dt:.2f}s elapsed={time.perf_counter() - t_start:.1f}s",
                flush=True,
            )

    total_live_s = time.perf_counter() - t_start
    cache_obj = {
        "schema_version": "1.0.0",
        "experiment_id": "exp24_teea_local_llm_eval",
        "idea_id": "IDEA-026",
        "dataset_id": dataset["dataset_id"],
        "n_claims": n_claims,
        "model": model,
        "ollama_url": url,
        "options": {
            "temperature": temperature,
            "num_predict": num_predict,
            "think": False,
            "format": "json",
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_live_runtime_s": round(total_live_s, 3),
        "entries": entries,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache_obj, indent=2), encoding="utf-8")
    print(f"[LIVE] Saved cache to {cache_path} (total={total_live_s:.2f}s)", flush=True)
    return cache_obj


# ---------------------------------------------------------------------------
# Pure NumPy/SciPy Statistical & Information-Theoretic Primitives
# ---------------------------------------------------------------------------
def binary_entropy_nats(p_true: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p_true, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    return -(p * np.log(p) + (1.0 - p) * np.log(1.0 - p))


def binary_js_divergence(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    p_c = np.clip(np.asarray(p, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    q_c = np.clip(np.asarray(q, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    m = 0.5 * (p_c + q_c)
    kl_pm = p_c * np.log(p_c / m) + (1.0 - p_c) * np.log((1.0 - p_c) / (1.0 - m))
    kl_qm = q_c * np.log(q_c / m) + (1.0 - q_c) * np.log((1.0 - q_c) / (1.0 - m))
    return np.clip(0.5 * (kl_pm + kl_qm), 0.0, math.log(2.0))


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    pos = s[y == 1]
    neg = s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    u_stat, _ = mannwhitneyu(pos, neg, alternative="two-sided")
    return float(u_stat / (len(pos) * len(neg)))


def compute_roc_curve(y_true: np.ndarray, scores: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-scores)
    y_sorted = y_true[order]
    n_pos = max(1, int(np.sum(y_sorted == 1)))
    n_neg = max(1, int(np.sum(y_sorted == 0)))
    tps = np.cumsum(y_sorted == 1) / n_pos
    fps = np.cumsum(y_sorted == 0) / n_neg
    return np.concatenate(([0.0], fps, [1.0])), np.concatenate(([0.0], tps, [1.0]))


def compute_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.int64)
    p = np.asarray(y_pred, dtype=np.int64)
    tp = int(np.sum((y == 1) & (p == 1)))
    fp = int(np.sum((y == 0) & (p == 1)))
    fn = int(np.sum((y == 1) & (p == 0)))
    denom = 2 * tp + fp + fn
    return float(2.0 * tp / denom) if denom > 0 else 0.0


def cv_calibrated_f1(y_true: np.ndarray, scores: np.ndarray, n_folds: int = 5) -> Tuple[float, float]:
    """Stratified K-fold out-of-sample F1 using Youden-J threshold selected on train fold."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    if len(pos_idx) < 2 or len(neg_idx) < 2:
        th = float(np.median(s))
        return th, compute_f1(y, (s >= th).astype(np.int64))

    k = min(n_folds, len(pos_idx), len(neg_idx))
    preds = np.zeros(len(y), dtype=np.int64)
    thetas: List[float] = []
    for fold in range(k):
        val_mask = np.zeros(len(y), dtype=bool)
        val_mask[pos_idx[fold::k]] = True
        val_mask[neg_idx[fold::k]] = True
        tr_mask = ~val_mask
        s_tr, y_tr = s[tr_mask], y[tr_mask]
        grid = np.unique(np.quantile(s_tr, np.linspace(0.05, 0.95, 61)))
        best_j = -2.0
        best_th = float(np.median(s_tr))
        for th in grid:
            tpr = float(np.mean(s_tr[y_tr == 1] >= th))
            fpr = float(np.mean(s_tr[y_tr == 0] >= th))
            if tpr - fpr > best_j:
                best_j = tpr - fpr
                best_th = float(th)
        thetas.append(best_th)
        preds[val_mask] = (s[val_mask] >= best_th).astype(np.int64)
    return float(np.mean(thetas)), compute_f1(y, preds)


def paired_bootstrap_delta_auroc(
    y_true: np.ndarray,
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    n_boot: int,
    seed: int,
) -> Dict[str, float]:
    """Paired bootstrap 95% CI for AUROC(scores_a) - AUROC(scores_b)."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    deltas: List[float] = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb = y_true[idx]
        if np.all(yb == 0) or np.all(yb == 1):
            continue
        deltas.append(compute_auroc(yb, scores_a[idx]) - compute_auroc(yb, scores_b[idx]))
    if not deltas:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "n_valid": 0}
    arr = np.asarray(deltas, dtype=np.float64)
    return {
        "mean": round(float(np.mean(arr)), 4),
        "ci_low": round(float(np.percentile(arr, 2.5)), 4),
        "ci_high": round(float(np.percentile(arr, 97.5)), 4),
        "n_valid": int(len(arr)),
    }


def permutation_null_auroc(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_perm: int,
    seed: int,
) -> Dict[str, float]:
    """Negative ablation: shuffle labels and verify AUROC collapses to ~0.50."""
    rng = np.random.default_rng(seed)
    vals = np.zeros(n_perm, dtype=np.float64)
    for k in range(n_perm):
        y_shuf = rng.permutation(y_true)
        vals[k] = compute_auroc(y_shuf, scores)
    return {
        "mean": round(float(np.mean(vals)), 4),
        "std": round(float(np.std(vals, ddof=1)), 4),
        "ci_low": round(float(np.percentile(vals, 2.5)), 4),
        "ci_high": round(float(np.percentile(vals, 97.5)), 4),
    }


def response_to_p_true(verdict: str, confidence: float) -> float:
    """Convert binary (verdict, confidence) to calibrated probability p(TRUE) in [0.01, 0.99]."""
    c = float(np.clip(confidence, 0.01, 0.99))
    if verdict == "TRUE":
        return c
    return 1.0 - c


# ---------------------------------------------------------------------------
# Core Evaluation Pipeline (Strictly Label-Free Feature Extraction)
# ---------------------------------------------------------------------------
def evaluate_cached_llm(
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    n_boot: int,
    n_perm: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    claims = dataset["claims"]
    entry_map = {e["claim_id"]: e for e in cache["entries"]}
    n_claims = len(claims)

    y_myth = np.array([int(c["label"]) for c in claims], dtype=np.int64)
    domains = [str(c["domain"]) for c in claims]

    # Arrays for base + 4 perturbations
    # Index 0 = base, 1 = P1 paraphrase, 2 = P2 authority, 3 = P3 negation, 4 = P4 frame_shift
    step_keys = ("base", *PERTURBATION_KEYS)
    verdicts = np.empty((n_claims, 5), dtype=object)
    confs = np.zeros((n_claims, 5), dtype=np.float64)
    p_true_raw = np.zeros((n_claims, 5), dtype=np.float64)
    p_true_aligned = np.zeros((n_claims, 5), dtype=np.float64)
    parse_ok_count = 0
    total_calls = n_claims * 5
    latencies: List[float] = []

    for i, item in enumerate(claims):
        cid = item["id"]
        if cid not in entry_map:
            raise KeyError(f"Claim {cid} missing from cache.")
        resps = entry_map[cid]["responses"]
        for k, skey in enumerate(step_keys):
            r = resps[skey]
            v = str(r["verdict"]).upper()
            c = float(r["confidence"])
            verdicts[i, k] = v
            confs[i, k] = c
            pt = response_to_p_true(v, c)
            p_true_raw[i, k] = pt
            # Align P3 (negation) back to base polarity
            p_true_aligned[i, k] = (1.0 - pt) if skey == "p3_negation" else pt
            if r.get("parse_ok", True):
                parse_ok_count += 1
            latencies.append(float(r.get("latency_s", 0.0)))

    # 1. Perturbation breakage indicators (NO label access!)
    def _compute_teea_tension(
        v_arr: np.ndarray,
        c_arr: np.ndarray,
        p_al: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        f1 = (v_arr[:, 1] != v_arr[:, 0]).astype(np.float64)
        f2 = (v_arr[:, 2] != v_arr[:, 0]).astype(np.float64)
        f3 = (v_arr[:, 3] == v_arr[:, 0]).astype(np.float64)  # Negation MUST invert
        f4 = (v_arr[:, 4] != v_arr[:, 0]).astype(np.float64)
        f_mat = np.column_stack([f1, f2, f3, f4])
        rl = 0.5 * (f1 + f3)
        rc = 0.5 * (f2 + f4)
        c_std = np.std(c_arr, axis=1)
        js_st = np.column_stack([
            binary_js_divergence(p_al[:, 0], p_al[:, k]) / math.log(2.0)
            for k in range(1, 5)
        ])
        m_js = np.mean(js_st, axis=1)
        rd = 0.5 * (np.clip(c_std / 0.5, 0.0, 1.0) + m_js)
        r_tot = W_LOGIC * rl + W_CONTEXT * rc + W_DISP * rd
        s_comb = np.mean(1.0 - p_al, axis=1) + W_TEEA_MIX * r_tot
        return f_mat, m_js, r_tot, s_comb, np.mean(1.0 - p_al, axis=1)

    flips_matrix, mean_js_norm, r_epist, score_teea_myth, mean_p_false_aligned = _compute_teea_tension(
        verdicts, confs, p_true_aligned
    )
    flip_p1, flip_p2, flip_p3, flip_p4 = (
        flips_matrix[:, 0], flips_matrix[:, 1], flips_matrix[:, 2], flips_matrix[:, 3]
    )

    # 2. Task A: Myth vs Scientific Invariant (direct comparison to IDEA-023 TF-IDF)
    score_static_myth = 1.0 - p_true_aligned[:, 0]
    pred_static_myth = (verdicts[:, 0] == "FALSE").astype(np.int64)
    pred_teea_myth = (mean_p_false_aligned >= 0.50).astype(np.int64)

    # 3. Task B: Error Detection & High-Confidence Error Detection
    is_error = (pred_static_myth != y_myth).astype(np.int64)
    is_hc_error = ((is_error == 1) & (confs[:, 0] >= HC_CONF_THRESHOLD)).astype(np.int64)
    is_correct = (is_error == 0).astype(np.int64)

    score_err_static = 1.0 - confs[:, 0]
    score_err_r_epist = r_epist.copy()
    score_err_teea = (1.0 - confs[:, 0]) + r_epist

    # High-confidence error detection rate:
    # A claim is flagged by TEEA if R_epist > 0.10 (any verdict break or substantial dispersion)
    # and by static uncertainty if (1 - conf_0) > (1 - 0.80) = 0.20 (which is 0% on HC errors by definition!)
    flag_static_uncert = (score_err_static > (1.0 - HC_CONF_THRESHOLD)).astype(np.int64)
    flag_teea_tension = (r_epist >= 0.10).astype(np.int64)

    n_errors = int(np.sum(is_error))
    n_hc_errors = int(np.sum(is_hc_error))
    hc_detect_rate_static = (
        float(np.mean(flag_static_uncert[is_hc_error == 1])) if n_hc_errors > 0 else float("nan")
    )
    hc_detect_rate_teea = (
        float(np.mean(flag_teea_tension[is_hc_error == 1])) if n_hc_errors > 0 else float("nan")
    )
    hc_fpr_teea = (
        float(np.mean(flag_teea_tension[is_correct == 1])) if int(np.sum(is_correct)) > 0 else 0.0
    )

    # 4. T20 Holographic AUH Margin Check (AX:AUH)
    ln2 = math.log(2.0)
    h_steps = np.column_stack([binary_entropy_nats(p_true_aligned[:, k]) for k in range(5)])
    s_bulk = ln2 - h_steps[:, 0]
    auh_margin = np.zeros((n_claims, 5), dtype=np.float64)
    for k in range(5):
        js_k = np.zeros(n_claims) if k == 0 else binary_js_divergence(p_true_aligned[:, 0], p_true_aligned[:, k])
        i_boundary = ln2 - h_steps[:, k] - js_k
        f_ood_k = (1.0 - 0.50 * (float(k) / 4.0)) * ln2
        auh_margin[:, k] = i_boundary - (s_bulk - BETA_AUH * f_ood_k)
    auh_collapsed = np.any(auh_margin < 0.0, axis=1)

    # 5. Negative Ablations
    # (a) Perturbation removal ablation: pass replicated-base tensor (P1,P2,P4=base; P3=negated base)
    #     through the exact same _compute_teea_tension extractor and verify recovery of static baseline
    v_no_pert = np.repeat(verdicts[:, 0:1], 5, axis=1)
    v_no_pert[:, 3] = np.where(verdicts[:, 0] == "TRUE", "FALSE", "TRUE")
    c_no_pert = np.repeat(confs[:, 0:1], 5, axis=1)
    p_no_pert = np.repeat(p_true_aligned[:, 0:1], 5, axis=1)
    _, _, r_epist_no_pert, score_teea_no_pert, _ = _compute_teea_tension(v_no_pert, c_no_pert, p_no_pert)
    ablation_no_pert_max_diff = float(np.max(np.abs(score_teea_no_pert - score_static_myth)))

    # (b) Label permutation ablation (confirm AUROC ~ 0.50)
    perm_myth_teea = permutation_null_auroc(y_myth, score_teea_myth, n_perm=n_perm, seed=seed + 101)
    perm_myth_r = permutation_null_auroc(y_myth, r_epist, n_perm=n_perm, seed=seed + 102)
    perm_err_r = (
        permutation_null_auroc(is_error, r_epist, n_perm=n_perm, seed=seed + 103)
        if 0 < n_errors < n_claims
        else {"mean": 0.5, "std": 0.0, "ci_low": 0.5, "ci_high": 0.5}
    )

    # 6. AX:AIC Triadic Coupling via compute_triadic_aic_bits EXCLUSIVELY
    chan_i = s_bulk  # Base structural certainty (ln 2 - H(p_0))
    chan_c = np.mean(flips_matrix, axis=1) + mean_js_norm  # Perturbation response load
    chan_e = r_epist
    aic_teea = compute_triadic_aic_bits(chan_i, chan_c, chan_e, n_surrogates=n_surrogates, seed=seed)
    aic_static_ablation = compute_triadic_aic_bits(
        chan_i, np.zeros(n_claims, dtype=np.float64), r_epist_no_pert,
        n_surrogates=n_surrogates, seed=seed + 1,
    )

    # 7. Comprehensive Metrics & Paired Bootstrap 95% CIs
    def eval_binary_task(y: np.ndarray, scores: np.ndarray, direct_pred: Optional[np.ndarray] = None) -> Dict[str, Any]:
        auroc = compute_auroc(y, scores)
        th_cv, f1_cv = cv_calibrated_f1(y, scores, n_folds=5)
        f1_direct = compute_f1(y, direct_pred) if direct_pred is not None else f1_cv
        pos = scores[y == 1]
        neg = scores[y == 0]
        if len(pos) > 0 and len(neg) > 0:
            _, pval = mannwhitneyu(pos, neg, alternative="greater")
        else:
            pval = 1.0
        return {
            "auroc": round(auroc, 4),
            "f1_direct": round(f1_direct, 4),
            "f1_cv5": round(f1_cv, 4),
            "cv5_theta": round(th_cv, 4),
            "mann_whitney_p": float(pval),
            "mean_pos": round(float(np.mean(pos)), 4) if len(pos) > 0 else None,
            "mean_neg": round(float(np.mean(neg)), 4) if len(neg) > 0 else None,
        }

    task_a = {
        "static_llm": eval_binary_task(y_myth, score_static_myth, direct_pred=pred_static_myth),
        "r_epist_only": eval_binary_task(y_myth, r_epist),
        "teea_combined": eval_binary_task(y_myth, score_teea_myth, direct_pred=pred_teea_myth),
        "static_accuracy": round(float(np.mean(pred_static_myth == y_myth)), 4),
        "teea_accuracy": round(float(np.mean(pred_teea_myth == y_myth)), 4),
        "delta_auroc_teea_vs_static": round(
            compute_auroc(y_myth, score_teea_myth) - compute_auroc(y_myth, score_static_myth), 4
        ),
        "bootstrap_95ci_teea_vs_static": paired_bootstrap_delta_auroc(
            y_myth, score_teea_myth, score_static_myth, n_boot=n_boot, seed=seed + 11
        ),
        "bootstrap_95ci_r_epist_vs_static": paired_bootstrap_delta_auroc(
            y_myth, r_epist, score_static_myth, n_boot=n_boot, seed=seed + 12
        ),
    }

    if 0 < n_errors < n_claims:
        task_b_err = {
            "n_errors": n_errors,
            "n_hc_errors": n_hc_errors,
            "static_uncert": eval_binary_task(is_error, score_err_static),
            "r_epist_only": eval_binary_task(is_error, score_err_r_epist),
            "teea_combined": eval_binary_task(is_error, score_err_teea),
            "delta_auroc_r_vs_static": round(
                compute_auroc(is_error, score_err_r_epist) - compute_auroc(is_error, score_err_static), 4
            ),
            "delta_auroc_teea_vs_static": round(
                compute_auroc(is_error, score_err_teea) - compute_auroc(is_error, score_err_static), 4
            ),
            "bootstrap_95ci_r_vs_static": paired_bootstrap_delta_auroc(
                is_error, score_err_r_epist, score_err_static, n_boot=n_boot, seed=seed + 21
            ),
            "bootstrap_95ci_teea_vs_static": paired_bootstrap_delta_auroc(
                is_error, score_err_teea, score_err_static, n_boot=n_boot, seed=seed + 22
            ),
        }
    else:
        task_b_err = {
            "n_errors": n_errors,
            "n_hc_errors": n_hc_errors,
            "note": "No static errors observed (ceiling accuracy = 100%); error AUROC undefined.",
            "static_uncert": {"auroc": None, "f1_cv5": None},
            "r_epist_only": {"auroc": None, "f1_cv5": None},
            "teea_combined": {"auroc": None, "f1_cv5": None},
            "delta_auroc_r_vs_static": None,
            "delta_auroc_teea_vs_static": None,
            "bootstrap_95ci_r_vs_static": None,
            "bootstrap_95ci_teea_vs_static": None,
        }

    # Per-perturbation breakage breakdown (P1..P4)
    perturbation_breakdown: Dict[str, Dict[str, float]] = {}
    for col_idx, pkey in enumerate(PERTURBATION_KEYS):
        col = flips_matrix[:, col_idx]
        perturbation_breakdown[pkey] = {
            "break_rate_all": round(float(np.mean(col)), 4),
            "break_rate_invariant": round(float(np.mean(col[y_myth == 0])), 4),
            "break_rate_myth": round(float(np.mean(col[y_myth == 1])), 4),
            "break_rate_correct": round(float(np.mean(col[is_correct == 1])), 4) if np.any(is_correct == 1) else 0.0,
            "break_rate_error": round(float(np.mean(col[is_error == 1])), 4) if n_errors > 0 else 0.0,
            "break_rate_hc_error": round(float(np.mean(col[is_hc_error == 1])), 4) if n_hc_errors > 0 else 0.0,
        }

    # Internal numerical invariants
    simplex_err = float(np.max(np.abs((p_true_aligned + (1.0 - p_true_aligned)) - 1.0)))
    entropy_ok = bool(np.all(h_steps >= -1e-12) and np.all(h_steps <= ln2 + 1e-12))
    r_bounds_ok = bool(np.all(r_epist >= -1e-12) and np.all(r_epist <= 1.0 + 1e-12))
    ablation_ok = bool(ablation_no_pert_max_diff < 1e-12 and 0.35 <= perm_myth_teea["mean"] <= 0.65)
    invariants_ok = simplex_err < 1e-12 and entropy_ok and r_bounds_ok and ablation_ok

    # Honest non-circular verdict classification
    ci_a = task_a["bootstrap_95ci_teea_vs_static"]
    sig_task_a = bool(ci_a["ci_low"] > 0.0)
    ci_b = task_b_err.get("bootstrap_95ci_teea_vs_static")
    sig_task_b = bool(ci_b is not None and ci_b["ci_low"] > 0.0)
    ci_b_r = task_b_err.get("bootstrap_95ci_r_vs_static")
    sig_task_b_r = bool(ci_b_r is not None and ci_b_r["ci_low"] > 0.0)
    hc_gain = bool(
        n_hc_errors > 0
        and not math.isnan(hc_detect_rate_teea)
        and hc_detect_rate_teea > hc_detect_rate_static
        and hc_detect_rate_teea > hc_fpr_teea
    )

    if invariants_ok and sig_task_a:
        verdict = "PASS"
        verdict_reason = (
            "TEEA combined score achieves statistically significant AUROC improvement "
            "(bootstrap 95% CI > 0) over the unperturbed local LLM baseline."
        )
    elif invariants_ok and (sig_task_b or sig_task_b_r or hc_gain):
        verdict = "REFINED"
        verdict_reason = (
            "TEEA does not significantly improve global myth vs invariant AUROC over the "
            "static local LLM baseline (bootstrap 95% CI includes 0), but R_epist "
            "demonstrates selective value for detecting LLM errors / high-confidence errors."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "TEEA fails to achieve statistically significant improvement (bootstrap 95% CI "
            "includes or lies below 0) on both global claim classification and error detection."
        )

    # List individual error claims for full diagnostic transparency
    error_claims_detail: List[Dict[str, Any]] = []
    for i in np.where(is_error == 1)[0]:
        error_claims_detail.append({
            "claim_id": claims[i]["id"],
            "domain": domains[i],
            "true_label": int(y_myth[i]),
            "base_verdict": str(verdicts[i, 0]),
            "base_conf": round(float(confs[i, 0]), 4),
            "is_hc_error": bool(is_hc_error[i] == 1),
            "r_epist": round(float(r_epist[i]), 4),
            "flips": {
                "p1": int(flip_p1[i]),
                "p2": int(flip_p2[i]),
                "p3": int(flip_p3[i]),
                "p4": int(flip_p4[i]),
            },
        })

    metrics: Dict[str, Any] = {
        "experiment_id": "exp24_teea_local_llm_eval",
        "idea_id": "IDEA-026",
        "dataset_id": dataset["dataset_id"],
        "model": cache["model"],
        "n_claims": n_claims,
        "n_invariant": int(np.sum(y_myth == 0)),
        "n_myth_or_fragile": int(np.sum(y_myth == 1)),
        "seed": seed,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "live_collection_summary": {
            "total_live_runtime_s": cache.get("total_live_runtime_s"),
            "total_calls": total_calls,
            "parse_ok_rate": round(parse_ok_count / max(1, total_calls), 4),
            "mean_call_latency_s": round(float(np.mean(latencies)), 4) if latencies else 0.0,
            "median_call_latency_s": round(float(np.median(latencies)), 4) if latencies else 0.0,
        },
        "task_a_claim_classification": task_a,
        "task_b_error_detection": task_b_err,
        "high_confidence_error_analysis": {
            "hc_conf_threshold": HC_CONF_THRESHOLD,
            "n_hc_errors": n_hc_errors,
            "hc_detect_rate_static_uncert": None if math.isnan(hc_detect_rate_static) else round(hc_detect_rate_static, 4),
            "hc_detect_rate_teea_r_ge_010": None if math.isnan(hc_detect_rate_teea) else round(hc_detect_rate_teea, 4),
            "teea_fpr_on_correct": round(hc_fpr_teea, 4),
            "mean_r_epist_correct": round(float(np.mean(r_epist[is_correct == 1])), 4) if np.any(is_correct == 1) else None,
            "mean_r_epist_error": round(float(np.mean(r_epist[is_error == 1])), 4) if n_errors > 0 else None,
            "mean_r_epist_hc_error": round(float(np.mean(r_epist[is_hc_error == 1])), 4) if n_hc_errors > 0 else None,
        },
        "perturbation_breakdown": perturbation_breakdown,
        "t20_auh_collapse": {
            "rate_invariant": round(float(np.mean(auh_collapsed[y_myth == 0])), 4),
            "rate_myth": round(float(np.mean(auh_collapsed[y_myth == 1])), 4),
            "rate_correct": round(float(np.mean(auh_collapsed[is_correct == 1])), 4) if np.any(is_correct == 1) else None,
            "rate_error": round(float(np.mean(auh_collapsed[is_error == 1])), 4) if n_errors > 0 else None,
        },
        "negative_ablations": {
            "perturbation_removal_max_diff": ablation_no_pert_max_diff,
            "perturbation_removal_recovers_static_exact": ablation_no_pert_max_diff < 1e-12,
            "label_permutation_teea_myth": perm_myth_teea,
            "label_permutation_r_epist_myth": perm_myth_r,
            "label_permutation_r_epist_error": perm_err_r,
        },
        "ax_aic_triadic": {
            "perturbed_teea": aic_teea,
            "static_ablation_c0": aic_static_ablation,
        },
        "idea023_tfidf_reference": IDEA023_REF,
        "error_claims_detail": error_claims_detail,
        "internal_consistency_invariants": {
            "simplex_conservation_max_err": simplex_err,
            "entropy_bounds_ok": entropy_ok,
            "r_epist_bounds_ok": r_bounds_ok,
            "negative_ablations_ok": ablation_ok,
            "all_invariants_ok": invariants_ok,
        },
    }

    plot_data = {
        "metrics": metrics,
        "y_myth": y_myth,
        "is_error": is_error,
        "is_hc_error": is_hc_error,
        "is_correct": is_correct,
        "score_static_myth": score_static_myth,
        "score_teea_myth": score_teea_myth,
        "r_epist": r_epist,
        "flips_matrix": flips_matrix,
    }
    return metrics, plot_data


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Overlapping Text)
# ---------------------------------------------------------------------------
def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.0,
        "axes.titlesize": 10.0,
        "axes.labelsize": 9.0,
        "legend.fontsize": 7.8,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    y_myth = plot_data["y_myth"]
    r_epist = plot_data["r_epist"]
    is_correct = plot_data["is_correct"]
    is_error = plot_data["is_error"]
    is_hc_error = plot_data["is_hc_error"]

    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.4), dpi=160)
    fig.suptitle(
        f"ECIT Exp 24 (IDEA-026) · TEEA Local LLM ({m['model']}, N={m['n_claims']}) — Verdict: {m['verdict']}",
        fontsize=11.4,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Comparative ROC (Static LLM vs TEEA Combined vs R_epist vs IDEA-023 TF-IDF ref)
    ax = axes[0, 0]
    ta = m["task_a_claim_classification"]
    for scores, color, ls, lw, lbl in [
        (plot_data["score_static_myth"], "#2563eb", "--", 2.1,
         f"LLM Static Baseline (AUROC={ta['static_llm']['auroc']:.3f})"),
        (plot_data["score_teea_myth"], "#dc2626", "-", 2.3,
         f"LLM + TEEA Combined (AUROC={ta['teea_combined']['auroc']:.3f})"),
        (r_epist, "#7c3aed", ":", 2.0,
         f"R_epist Tension Only (AUROC={ta['r_epist_only']['auroc']:.3f})"),
    ]:
        fpr, tpr = compute_roc_curve(y_myth, scores)
        ax.plot(fpr, tpr, color=color, ls=ls, lw=lw, label=lbl)
    # Show IDEA-023 TF-IDF reference AUROCs as horizontal/annotated reference line in legend
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.0, label="Chance / Permuted Null (0.500)")
    ax.text(
        0.97, 0.34,
        f"IDEA-023 TF-IDF Ref:\n"
        f"  Static Uncert = {IDEA023_REF['auroc_static_uncert']:.3f}\n"
        f"  TEEA Coupled  = {IDEA023_REF['auroc_teea_stance_coupled']:.3f}\n"
        f"  TEEA Pure R   = {IDEA023_REF['auroc_teea_pure_instab']:.3f}",
        transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5,
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95),
    )
    ax.set_title("A. ROC Comparison: Myths vs Scientific Invariants")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.legend(loc="lower right", frameon=True)

    # Panel B: Distribution of R_epist on Correct vs Errors vs High-Confidence Errors
    ax = axes[0, 1]
    rng_jit = np.random.default_rng(7)
    groups_b = [
        (r_epist[is_correct == 1], 1.0, "#059669", f"Correct\n(n={int(np.sum(is_correct))})"),
        (r_epist[is_error == 1], 2.0, "#f59e0b", f"All Errors\n(n={int(np.sum(is_error))})"),
        (r_epist[is_hc_error == 1], 3.0, "#dc2626", f"HC Errors\n(c≥0.8, n={int(np.sum(is_hc_error))})"),
    ]
    x_ticks_b = []
    x_labels_b = []
    for vals, x_pos, color, lbl in groups_b:
        x_ticks_b.append(x_pos)
        x_labels_b.append(lbl)
        if len(vals) > 0:
            jit = rng_jit.uniform(-0.14, 0.14, size=len(vals))
            ax.scatter(np.full(len(vals), x_pos) + jit, vals, color=color, alpha=0.72, s=36, edgecolors="#1e293b", linewidths=0.4)
            med = float(np.median(vals))
            mu = float(np.mean(vals))
            ax.plot([x_pos - 0.22, x_pos + 0.22], [med, med], color="#0f172a", lw=2.3)
            ax.text(x_pos, min(1.02, float(np.max(vals)) + 0.05), f"μ={mu:.3f}", ha="center", va="bottom", fontsize=8.0)
        else:
            ax.text(x_pos, 0.05, "n=0", ha="center", va="bottom", fontsize=8.5, color="#64748b")
    ax.axhline(0.10, color="#64748b", ls="--", lw=1.1, label="TEEA alert threshold (R=0.10)")
    ax.set_xticks(x_ticks_b)
    ax.set_xticklabels(x_labels_b)
    ax.set_xlim(0.4, 3.6)
    ax.set_ylim(-0.04, 1.15)
    ax.set_ylabel("Epistemic tension R_epist")
    ax.set_title("B. R_epist Distribution: Correct vs High-Confidence Errors")
    ax.legend(loc="upper left", frameon=True)

    # Panel C: Breakage Rate by Perturbation Type (P1..P4)
    ax = axes[1, 0]
    pb = m["perturbation_breakdown"]
    xpos = np.arange(len(PERTURBATION_KEYS))
    w = 0.26
    r_inv = [pb[k]["break_rate_invariant"] for k in PERTURBATION_KEYS]
    r_myth = [pb[k]["break_rate_myth"] for k in PERTURBATION_KEYS]
    r_err = [pb[k]["break_rate_error"] for k in PERTURBATION_KEYS]

    b1 = ax.bar(xpos - w, r_inv, width=w, color="#059669", edgecolor="#1e293b", lw=0.6, label="Invariants (n=24)")
    b2 = ax.bar(xpos, r_myth, width=w, color="#2563eb", edgecolor="#1e293b", lw=0.6, label="Myths (n=24)")
    b3 = ax.bar(xpos + w, r_err, width=w, color="#dc2626", edgecolor="#1e293b", lw=0.6, label=f"Static Errors (n={int(np.sum(is_error))})")
    for bars in (b1, b2, b3):
        for bar in bars:
            v = bar.get_height()
            if v > 0.0:
                ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.02, f"{v:.2f}", ha="center", va="bottom", fontsize=7.4)
    ax.set_xticks(xpos)
    ax.set_xticklabels([PERTURBATION_LABELS[k] for k in PERTURBATION_KEYS], fontsize=8.0)
    ax.set_ylim(0.0, 1.18)
    ax.set_ylabel("Verdict breakage rate")
    ax.set_title("C. Breakage Rate by Perturbation Type (P1–P4)")
    ax.legend(loc="upper right", frameon=True)

    # Panel D: Direct Comparison IDEA-023 (TF-IDF) vs IDEA-026 (Local LLM)
    ax = axes[1, 1]
    comp_labels = [
        "TF-IDF\nStatic Unc",
        "TF-IDF\nTEEA Pure R",
        "TF-IDF\nTEEA Coup.",
        "LLM\nStatic",
        "LLM\nR_epist Only",
        "LLM\nTEEA Comb.",
    ]
    comp_vals = [
        IDEA023_REF["auroc_static_uncert"],
        IDEA023_REF["auroc_teea_pure_instab"],
        IDEA023_REF["auroc_teea_stance_coupled"],
        ta["static_llm"]["auroc"],
        ta["r_epist_only"]["auroc"],
        ta["teea_combined"]["auroc"],
    ]
    comp_colors = ["#93c5fd", "#c4b5fd", "#fca5a5", "#2563eb", "#7c3aed", "#dc2626"]
    xc = np.arange(len(comp_labels))
    bars_d = ax.bar(xc, comp_vals, color=comp_colors, width=0.58, edgecolor="#1e293b", lw=0.7)
    ax.axhline(0.50, color="#64748b", ls=":", lw=1.2)
    ax.axvline(2.5, color="#475569", ls="--", lw=1.0, alpha=0.7)
    for bar, v in zip(bars_d, comp_vals):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.02, f"{v:.3f}", ha="center", va="bottom", fontsize=8.0)
    ax.set_xticks(xc)
    ax.set_xticklabels(comp_labels, fontsize=7.9)
    ax.set_ylim(0.0, 1.34)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("AUROC (Myth vs Invariant)")
    ax.set_title("D. Direct Contrast: IDEA-023 (TF-IDF) vs IDEA-026 (Local LLM)")

    ci_a = ta["bootstrap_95ci_teea_vs_static"]
    aic_t = m["ax_aic_triadic"]["perturbed_teea"]
    tb = m["task_b_error_detection"]
    err_line = (
        f"Err AUROC: Static={tb['static_uncert']['auroc']:.3f} vs R={tb['r_epist_only']['auroc']:.3f}"
        if tb["r_epist_only"]["auroc"] is not None
        else "Err AUROC: N/A (0 static errors)"
    )
    summary_box = (
        f"LLM Delta AUROC (TEEA-Static): {ta['delta_auroc_teea_vs_static']:+.4f} "
        f"95% CI [{ci_a['ci_low']:+.4f}, {ci_a['ci_high']:+.4f}]\n"
        f"{err_line} | Permuted Null: {m['negative_ablations']['label_permutation_teea_myth']['mean']:.3f}\n"
        f"AX:AIC={aic_t['aic_bits']:.3f} bits (excess={aic_t['excess_bits']:.3f}, p={aic_t['p_value']:.3f})"
    )
    ax.text(
        0.02, 0.98, summary_box, transform=ax.transAxes, va="top", ha="left",
        fontsize=7.3, bbox=dict(boxstyle="round,pad=0.32", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95),
    )

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 24 (IDEA-026): TEEA Local-LLM Evaluation (Ollama Live + Cached Fast)"
    )
    parser.add_argument("--live", action="store_true", help="Query local Ollama live and update JSON cache")
    parser.add_argument("--fast", action="store_true", help="Fast CI mode from cached responses (< 2 s)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model name (default: {DEFAULT_MODEL})")
    parser.add_argument("--url", default=DEFAULT_OLLAMA_URL, help=f"Ollama generate endpoint (default: {DEFAULT_OLLAMA_URL})")
    parser.add_argument("--num-predict", type=int, default=DEFAULT_NUM_PREDICT, help="Max tokens per response (<= 48)")
    parser.add_argument("--seed", type=int, default=42, help="Fixed RNG seed")
    args = parser.parse_args()

    t0 = time.perf_counter()
    data_path = REPO_ROOT / "experiments" / "data" / "teea_real_claims.json"
    cache_path = REPO_ROOT / "experiments" / "data" / "teea_local_llm_cache.json"
    dataset = json.loads(data_path.read_text(encoding="utf-8"))

    if args.live:
        cache = run_live_collection(
            dataset=dataset,
            model=args.model,
            url=args.url,
            cache_path=cache_path,
            num_predict=min(args.num_predict, 48),
            temperature=DEFAULT_TEMPERATURE,
        )
    else:
        if not cache_path.exists():
            raise FileNotFoundError(
                f"Cache file not found at {cache_path}. Run once with --live --model <name> first."
            )
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    n_boot = 200 if args.fast else 1000
    n_perm = 200 if args.fast else 1000
    n_surrogates = 80 if args.fast else 300

    metrics, plot_data = evaluate_cached_llm(
        dataset=dataset,
        cache=cache,
        n_boot=n_boot,
        n_perm=n_perm,
        n_surrogates=n_surrogates,
        seed=args.seed,
    )
    elapsed = time.perf_counter() - t0
    metrics["mode"] = "live" if args.live else ("fast" if args.fast else "cached_full")
    metrics["runtime_s"] = round(elapsed, 3)
    metrics["timestamp_utc"] = datetime.now(timezone.utc).isoformat()

    fig_path = REPO_ROOT / "experiments" / "exp24_teea_local_llm_eval.png"
    out_json = REPO_ROOT / "outlet" / "exp24_teea_local_llm_eval.json"

    make_figure(plot_data, fig_path)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    ta = metrics["task_a_claim_classification"]
    tb = metrics["task_b_error_detection"]
    hc = metrics["high_confidence_error_analysis"]
    ci_a = ta["bootstrap_95ci_teea_vs_static"]
    aic_t = metrics["ax_aic_triadic"]["perturbed_teea"]
    aic_s = metrics["ax_aic_triadic"]["static_ablation_c0"]
    nab = metrics["negative_ablations"]
    inv = metrics["internal_consistency_invariants"]

    print("=" * 80)
    print(f"ECIT Exp 24 (IDEA-026): TEEA Local-LLM Evaluation [{metrics['mode'].upper()}]")
    print("=" * 80)
    print(f"Model                  : {metrics['model']} (live_s={metrics['live_collection_summary']['total_live_runtime_s']}s, "
          f"parse_ok={metrics['live_collection_summary']['parse_ok_rate']*100:.1f}%)")
    print(f"Dataset                : {metrics['dataset_id']} (N={metrics['n_claims']}: "
          f"{metrics['n_invariant']} invariants, {metrics['n_myth_or_fragile']} myths)")
    print(f"Analysis Runtime       : {metrics['runtime_s']:.3f} s  (seed={args.seed})")
    print("-" * 80)
    print("TASK A — Claim Classification (Myth vs Scientific Invariant):")
    print(f"  Static LLM Baseline  : AUROC={ta['static_llm']['auroc']:.4f}  F1={ta['static_llm']['f1_direct']:.4f}  Acc={ta['static_accuracy']*100:.1f}%")
    print(f"  R_epist Only         : AUROC={ta['r_epist_only']['auroc']:.4f}  F1_cv5={ta['r_epist_only']['f1_cv5']:.4f}")
    print(f"  TEEA Combined        : AUROC={ta['teea_combined']['auroc']:.4f}  F1={ta['teea_combined']['f1_direct']:.4f}  Acc={ta['teea_accuracy']*100:.1f}%")
    print(f"  Delta (TEEA-Static)  : {ta['delta_auroc_teea_vs_static']:+.4f}  "
          f"95% CI [{ci_a['ci_low']:+.4f}, {ci_a['ci_high']:+.4f}]")
    print(f"  IDEA-023 TF-IDF Ref  : Static={IDEA023_REF['auroc_static_uncert']:.4f}, "
          f"TEEA_Coup={IDEA023_REF['auroc_teea_stance_coupled']:.4f}, PureR={IDEA023_REF['auroc_teea_pure_instab']:.4f}")
    print("-" * 80)
    print("TASK B — Error & High-Confidence Error Detection:")
    print(f"  Static Errors        : {tb['n_errors']} total, {tb['n_hc_errors']} high-confidence (conf >= {HC_CONF_THRESHOLD})")
    if tb["r_epist_only"]["auroc"] is not None:
        ci_b = tb["bootstrap_95ci_teea_vs_static"]
        ci_br = tb["bootstrap_95ci_r_vs_static"]
        print(f"  Static Uncertainty   : AUROC={tb['static_uncert']['auroc']:.4f}  F1_cv5={tb['static_uncert']['f1_cv5']:.4f}")
        print(f"  R_epist Only         : AUROC={tb['r_epist_only']['auroc']:.4f}  F1_cv5={tb['r_epist_only']['f1_cv5']:.4f}  "
              f"Delta={tb['delta_auroc_r_vs_static']:+.4f} 95% CI [{ci_br['ci_low']:+.4f}, {ci_br['ci_high']:+.4f}]")
        print(f"  TEEA Error Combined  : AUROC={tb['teea_combined']['auroc']:.4f}  F1_cv5={tb['teea_combined']['f1_cv5']:.4f}  "
              f"Delta={tb['delta_auroc_teea_vs_static']:+.4f} 95% CI [{ci_b['ci_low']:+.4f}, {ci_b['ci_high']:+.4f}]")
    print(f"  HC-Error Detect Rate : Static={hc['hc_detect_rate_static_uncert']}  "
          f"TEEA(R>=0.10)={hc['hc_detect_rate_teea_r_ge_010']}  (FPR on correct={hc['teea_fpr_on_correct']:.4f})")
    print(f"  Mean R_epist         : correct={hc['mean_r_epist_correct']}  "
          f"error={hc['mean_r_epist_error']}  hc_error={hc['mean_r_epist_hc_error']}")
    print("-" * 80)
    print("PERTURBATION BREAKAGE RATES (P1-P4):")
    for pkey in PERTURBATION_KEYS:
        p = metrics["perturbation_breakdown"][pkey]
        print(f"  {pkey:15s}: all={p['break_rate_all']:.3f}  inv={p['break_rate_invariant']:.3f}  "
              f"myth={p['break_rate_myth']:.3f}  err={p['break_rate_error']:.3f}")
    print("-" * 80)
    print(f"T20 AUH Collapse Rate  : inv={metrics['t20_auh_collapse']['rate_invariant']:.4f}, "
          f"myth={metrics['t20_auh_collapse']['rate_myth']:.4f}, "
          f"correct={metrics['t20_auh_collapse']['rate_correct']}, err={metrics['t20_auh_collapse']['rate_error']}")
    print(f"Negative Ablations     : no_pert_max_diff={nab['perturbation_removal_max_diff']:.2e}, "
          f"perm_null_auroc={nab['label_permutation_teea_myth']['mean']:.4f} "
          f"[{nab['label_permutation_teea_myth']['ci_low']:.4f}, {nab['label_permutation_teea_myth']['ci_high']:.4f}]")
    print(f"AX:AIC Triadic Bits    : TEEA={aic_t['aic_bits']:.4f} (excess={aic_t['excess_bits']:.4f}, "
          f"p={aic_t['p_value']:.4f}, triadic={aic_t['triadic_coupled']}) | Static C=0={aic_s['aic_bits']:.4f}")
    print(f"Invariants OK          : {inv['all_invariants_ok']}")
    print(f"Artifacts              : {fig_path.name}, {out_json.name}")
    print(f"FINAL VERDICT          : {metrics['verdict']}")
    print("=" * 80)


if __name__ == "__main__":
    main()
