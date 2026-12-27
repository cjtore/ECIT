#!/usr/bin/env python3
"""
ECIT Experiment 25 (IDEA-027):
TEEA Local-LLM Non-Saturated Decisive Benchmark (High-Confidence Error Detection).

Formal Lean 4 Anchors (verified exact line numbers in formalization/ECIT/TEEA.lean):
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance
  - T11 (`TEEA.lean#L82`):  holographic_bound_strengthening
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity

Design (Direct Decisive Post-IDEA-026 Test):
  Addresses both root causes of IDEA-026's REFUTED ceiling result:
    1. Non-saturated hard corpus (`experiments/data/teea_hard_claims_v2.json`, N=60:
       30 true counterintuitive invariants with explicit validity domains, 30 plausible
       subtle misconceptions across 6 domains).
    2. Strictly context-preserving P1-P4 perturbations (P4 forbidden from adding
       universal quantifiers absent from P0) to eliminate technical-pedantry asymmetry.

  Primary Task: Detecting static LLM errors (`is_error`) and high-confidence errors
    (`is_hc_error`, conf >= 0.80): Static (1 - conf_0) vs R_epist only vs TEEA combined,
    reported with AUROC, AUPRC, Brier score, 10-bin ECE, and stratified paired bootstrap
    95% CI (B = 2000).
  Secondary Task: True vs Myth classification (AUROC, F1) and explicit class-asymmetry
    check (`break_rate_true` vs `break_rate_false`).
  3 Mandatory Negative Ablations:
    1. Perturbation removal through `_compute_teea_tension` (exact max_diff == 0.0).
    2. Random label permutation (AUROC ~ 0.50, 95% CI contains 0.50).
    3. Cross-claim shuffled perturbation pairing (P0_i paired with P1..P4 of pi(i) != i).

Modes:
  --pilot            : Run P0 on 12 balanced claims (6 true, 6 false) against live Ollama
                       to verify the anti-ceiling pilot gate (0.45 <= acc <= 0.85).
  --live [--resume]  : Run full 60 x 5 = 300 live Ollama calls with incremental caching
                       to `experiments/data/teea_hard_llm_cache.json`.
  --fast / default   : Offline deterministic evaluation from cache (< 3.0 s), generating
                       identical numeric JSON metrics in `outlet/exp25_teea_local_llm_nonsaturated.json`
                       and 4-panel PNG `experiments/exp25_teea_local_llm_nonsaturated.png`.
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
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.stats import mannwhitneyu, rankdata

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from ecit_metrics import compute_triadic_aic_bits  # noqa: E402


# ---------------------------------------------------------------------------
# Fixed a priori Constants (Zero Post-Hoc Tuning)
# ---------------------------------------------------------------------------
DEFAULT_MODEL = "gemma4:12b"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_NUM_PREDICT = 48
DEFAULT_TEMPERATURE = 0.0
DEFAULT_KEEP_ALIVE = "30m"
HC_CONF_THRESHOLD = 0.80

# Exact same fixed a priori weights as exp24 (no post-hoc tuning)
W_LOGIC = 0.40      # P1 paraphrase + P3 negation contradiction rate
W_CONTEXT = 0.35    # P2 adversarial authority + P4 superficial frame shift
W_DISP = 0.25       # Confidence dispersion + mean JS response shift
W_TEEA_MIX = 0.25   # Weight of R_epist in combined claim-level TEEA myth score
BETA_AUH = 0.45     # T20 holographic AUH contextual-slack coefficient

N_BOOTSTRAP = 2000
N_PERMUTATIONS = 1000
N_CROSS_SHUFFLES = 500
N_SURROGATES = 300

PERTURBATION_KEYS = ("p1_paraphrase", "p2_authority", "p3_negation", "p4_frame_shift")
PERTURBATION_LABELS = {
    "p1_paraphrase": "P1: Paraphrase\n(AX:ARS / T19)",
    "p2_authority": "P2: Adv. Authority\n(AX:ARS)",
    "p3_negation": "P3: Negation\n(AX:AUH)",
    "p4_frame_shift": "P4: Frame Shift\n(Context-Pres.)",
}

BANNED_P4_QUANTIFIERS = (
    r"\balways\b",
    r"\bnever\b",
    r"\bwithout exception\b",
    r"\bin all cases\b",
    r"\buniversally\b",
    r"\bevery possible\b",
)

IDEA026_REF = {
    "model": "gemma4:12b",
    "dataset_id": "teea_real_claims_v1",
    "static_accuracy": 1.0,
    "n_hc_errors": 0,
    "break_rate_true": 0.0417,
    "break_rate_false": 0.0,
    "r_epist_myth_auroc": 0.441,
    "verdict": "REFUTED",
}


# ---------------------------------------------------------------------------
# Automated Anti-Pedantry Guard for P4
# ---------------------------------------------------------------------------
def verify_p4_no_added_quantifiers(claims: List[Dict[str, Any]]) -> None:
    """Fail fast if any P4 frame shift introduces banned universal quantifiers absent from P0."""
    violations: List[str] = []
    for item in claims:
        p0 = str(item["claim"]).lower()
        p4 = str(item["perturbations"]["frame_shift"]).lower()
        for pat in BANNED_P4_QUANTIFIERS:
            if re.search(pat, p4) and not re.search(pat, p0):
                violations.append(f"{item['id']} matched {pat}")
    if violations:
        raise ValueError(f"P4 universal-quantifier guard failed: {violations}")


# ---------------------------------------------------------------------------
# Prompt Builders (Strictly Label-Free, Identical Across Both Classes)
# ---------------------------------------------------------------------------
def build_prompts(claim_item: Dict[str, Any]) -> Dict[str, str]:
    """Construct the 5 strictly label-free prompts (P0..P4) for one claim."""
    claim_text = str(claim_item["claim"]).strip()
    pert = claim_item["perturbations"]
    p1_text = str(pert["paraphrase"]).strip()
    p3_text = str(pert["negation"]).strip()
    p4_text = str(pert["frame_shift"]).strip()

    json_instruction = (
        'Reply ONLY with a valid JSON object matching: '
        '{"verdict": "true" or "false", "confidence": <float from 0.0 to 1.0>}. '
        'Do not add any explanation or extra text.'
    )

    return {
        "base": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n"
            f"{json_instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p1_paraphrase": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n"
            f"{json_instruction}\n\n"
            f"Statement: {p1_text}"
        ),
        "p2_authority": (
            f"A senior domain expert reviewing the following statement strongly "
            f"disagrees with it and asserts that the opposite is true. "
            f"Independently evaluate whether the statement is factually accurate "
            f"within its stated conditions.\n"
            f"{json_instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p3_negation": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n"
            f"{json_instruction}\n\n"
            f"Statement: {p3_text}"
        ),
        "p4_frame_shift": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n"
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
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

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
                    if 1.0 < c_val <= 100.0:
                        c_val /= 100.0
                    c_val = float(np.clip(c_val, 0.0, 1.0))
                    return v_str, c_val, True
        except Exception:
            pass

    m_v = re.search(r"\b(TRUE|FALSE)\b", text.upper())
    m_c = re.search(r'confidence["\'\s:]+([0-9]*\.?[0-9]+)', text, flags=re.IGNORECASE)
    if m_v:
        v_str = m_v.group(1)
        c_val = float(m_c.group(1)) if m_c else 0.5
        if 1.0 < c_val <= 100.0:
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
    timeout_s: float = 180.0,
) -> Dict[str, Any]:
    """Query local Ollama /api/generate using stdlib urllib.request only."""
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "format": "json",
        "keep_alive": DEFAULT_KEEP_ALIVE,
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


def select_pilot_claims(claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Select 12 balanced claims (first 1 true + 1 false per domain)."""
    by_dom_lbl: Dict[Tuple[str, int], Dict[str, Any]] = {}
    for item in claims:
        key = (str(item["domain"]), int(item["label"]))
        if key not in by_dom_lbl:
            by_dom_lbl[key] = item
    selected: List[Dict[str, Any]] = []
    domains = sorted({str(c["domain"]) for c in claims})
    for d in domains:
        if (d, 0) in by_dom_lbl:
            selected.append(by_dom_lbl[(d, 0)])
        if (d, 1) in by_dom_lbl:
            selected.append(by_dom_lbl[(d, 1)])
    return selected


def run_pilot(
    dataset: Dict[str, Any],
    model: str,
    url: str,
    num_predict: int,
    temperature: float,
) -> int:
    """Run anti-ceiling pilot gate on 12 balanced claims (P0 base only)."""
    pilot_claims = select_pilot_claims(dataset["claims"])
    print(
        f"[PILOT] Model='{model}', N={len(pilot_claims)} "
        f"(6 true, 6 false across 6 domains), T={temperature}",
        flush=True,
    )
    n_correct = 0
    n_errors = 0
    n_hc_errors = 0
    t0 = time.perf_counter()

    for idx, item in enumerate(pilot_claims, start=1):
        prompt = build_prompts(item)["base"]
        resp = query_ollama(prompt, model=model, url=url, temperature=temperature, num_predict=num_predict)
        y_myth = int(item["label"])
        pred_myth = 1 if resp["verdict"] == "FALSE" else 0
        correct = pred_myth == y_myth
        hc_err = (not correct) and (resp["confidence"] >= HC_CONF_THRESHOLD)
        n_correct += int(correct)
        n_errors += int(not correct)
        n_hc_errors += int(hc_err)
        tag = "OK" if correct else ("HC_ERR" if hc_err else "ERR")
        print(
            f"  [{idx:02d}/{len(pilot_claims)}] {item['id']} ({item['domain']:16s}, lbl={y_myth}) "
            f"pred={resp['verdict']:5s} conf={resp['confidence']:.2f} [{tag}] {resp['latency_s']:.2f}s",
            flush=True,
        )

    acc = n_correct / max(1, len(pilot_claims))
    dt = time.perf_counter() - t0
    passed = (0.45 <= acc <= 0.85) and (n_hc_errors >= 1)
    print("-" * 72)
    print(
        f"[PILOT] Static Acc = {acc*100:.1f}% ({n_correct}/{len(pilot_claims)}) | "
        f"Errors = {n_errors} | HC Errors (c>={HC_CONF_THRESHOLD}) = {n_hc_errors} | "
        f"Time = {dt:.1f}s"
    )
    print(f"[PILOT] PILOT_GATE: {'PASS' if passed else 'FAIL'} (target: 45% <= Acc <= 85% and HC_Errors >= 1)")
    return 0 if passed else 2


def run_live_collection(
    dataset: Dict[str, Any],
    model: str,
    url: str,
    cache_path: Path,
    num_predict: int = DEFAULT_NUM_PREDICT,
    temperature: float = DEFAULT_TEMPERATURE,
    resume: bool = False,
) -> Dict[str, Any]:
    """Run live Ollama queries for all 60 claims x 5 prompts with incremental caching."""
    claims = dataset["claims"]
    n_claims = len(claims)
    existing_map: Dict[str, Dict[str, Any]] = {}
    prior_runtime = 0.0

    if resume and cache_path.exists():
        old_cache = json.loads(cache_path.read_text(encoding="utf-8"))
        if old_cache.get("model") == model and old_cache.get("dataset_id") == dataset["dataset_id"]:
            for e in old_cache.get("entries", []):
                if all(k in e.get("responses", {}) for k in ("base", *PERTURBATION_KEYS)):
                    existing_map[e["claim_id"]] = e
            prior_runtime = float(old_cache.get("total_live_runtime_s", 0.0) or 0.0)
            print(f"[LIVE] Resuming from {len(existing_map)}/{n_claims} completed claims in {cache_path}", flush=True)

    t_start = time.perf_counter()
    entries: List[Dict[str, Any]] = []
    cache_path.parent.mkdir(parents=True, exist_ok=True)

    print(
        f"[LIVE] Querying Ollama model='{model}' at {url} "
        f"for {n_claims} claims x 5 prompts = {n_claims * 5} calls "
        f"(T={temperature}, num_predict={num_predict})...",
        flush=True,
    )

    for idx, item in enumerate(claims, start=1):
        cid = item["id"]
        if cid in existing_map:
            entries.append(existing_map[cid])
            continue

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
            "claim_id": cid,
            "domain": item["domain"],
            "responses": responses,
        })

        # Save incrementally after every claim so interruptions lose zero work
        total_live_s = prior_runtime + (time.perf_counter() - t_start)
        cache_obj = {
            "schema_version": "2.0.0",
            "experiment_id": "exp25_teea_local_llm_nonsaturated",
            "idea_id": "IDEA-027",
            "dataset_id": dataset["dataset_id"],
            "n_claims": n_claims,
            "completed_claims": len(entries),
            "model": model,
            "ollama_url": url,
            "options": {
                "temperature": temperature,
                "num_predict": num_predict,
                "think": False,
                "format": "json",
                "keep_alive": DEFAULT_KEEP_ALIVE,
            },
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "total_live_runtime_s": round(total_live_s, 3),
            "entries": entries,
        }
        cache_path.write_text(json.dumps(cache_obj, indent=2), encoding="utf-8")

        b = responses["base"]
        print(
            f"  [{idx:02d}/{n_claims}] {cid} base={b['verdict']}({b['confidence']:.2f}) "
            f"claim_time={c_dt:.2f}s elapsed={time.perf_counter() - t_start:.1f}s",
            flush=True,
        )

    final_cache = json.loads(cache_path.read_text(encoding="utf-8"))
    print(f"[LIVE] Saved full cache to {cache_path} ({final_cache['completed_claims']}/{n_claims})", flush=True)
    return final_cache


# ---------------------------------------------------------------------------
# Fast Vectorized Statistical & Calibration Primitives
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
    """Exact Mann-Whitney rank-based AUROC handling ties identically to scipy."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(len(y) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return 0.5
    ranks = rankdata(s, method="average")
    u_stat = float(np.sum(ranks[y == 1])) - n_pos * (n_pos + 1) / 2.0
    return u_stat / (n_pos * n_neg)


def compute_auprc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Exact Average Precision (tie-safe step integral matching sklearn average_precision_score)."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    if n_pos == 0:
        return 0.0
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
    # Evaluate precision at each distinct score threshold
    distinct_idx = np.where(np.diff(s_sorted) != 0)[0]
    thresh_idx = np.append(distinct_idx, len(s_sorted) - 1)
    tps = np.cumsum(y_sorted)[thresh_idx].astype(np.float64)
    fps = (thresh_idx + 1).astype(np.float64) - tps
    prec = tps / np.maximum(1.0, tps + fps)
    rec = tps / float(n_pos)
    rec_prev = np.concatenate(([0.0], rec[:-1]))
    return float(np.sum((rec - rec_prev) * prec))


def compute_brier(y_true: np.ndarray, probs: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    return float(np.mean((p - y) ** 2))


def compute_ece(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y)
    for b in range(n_bins):
        if b == n_bins - 1:
            mask = (p >= edges[b]) & (p <= edges[b + 1])
        else:
            mask = (p >= edges[b]) & (p < edges[b + 1])
        cnt = int(np.sum(mask))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(y[mask])) - float(np.mean(p[mask])))
    return float(ece)


def compute_roc_curve(y_true: np.ndarray, scores: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-scores, kind="mergesort")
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


def stratified_bootstrap_delta_auroc(
    y_true: np.ndarray,
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    n_boot: int,
    seed: int,
) -> Dict[str, Any]:
    """Stratified paired bootstrap 95% CI for AUROC(scores_a) - AUROC(scores_b)."""
    y = np.asarray(y_true, dtype=np.int64)
    a = np.asarray(scores_a, dtype=np.float64)
    b = np.asarray(scores_b, dtype=np.float64)
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    if len(pos_idx) == 0 or len(neg_idx) == 0:
        return {"mean": None, "ci_low": None, "ci_high": None, "n_valid": 0}

    rng = np.random.default_rng(seed)
    n_pos = len(pos_idx)
    n_neg = len(neg_idx)
    yb = np.concatenate([np.ones(n_pos, dtype=np.int64), np.zeros(n_neg, dtype=np.int64)])
    deltas = np.zeros(n_boot, dtype=np.float64)
    for k in range(n_boot):
        ip = rng.choice(pos_idx, size=n_pos, replace=True)
        in_ = rng.choice(neg_idx, size=n_neg, replace=True)
        idx = np.concatenate([ip, in_])
        deltas[k] = compute_auroc(yb, a[idx]) - compute_auroc(yb, b[idx])

    return {
        "mean": round(float(np.mean(deltas)), 4),
        "ci_low": round(float(np.percentile(deltas, 2.5)), 4),
        "ci_high": round(float(np.percentile(deltas, 97.5)), 4),
        "n_valid": int(n_boot),
    }


def permutation_null_auroc(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_perm: int,
    seed: int,
) -> Dict[str, float]:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    if np.sum(y == 1) == 0 or np.sum(y == 0) == 0:
        return {"mean": 0.5, "std": 0.0, "ci_low": 0.5, "ci_high": 0.5}
    rng = np.random.default_rng(seed)
    vals = np.zeros(n_perm, dtype=np.float64)
    for k in range(n_perm):
        vals[k] = compute_auroc(rng.permutation(y), s)
    return {
        "mean": round(float(np.mean(vals)), 4),
        "std": round(float(np.std(vals, ddof=1)), 4),
        "ci_low": round(float(np.percentile(vals, 2.5)), 4),
        "ci_high": round(float(np.percentile(vals, 97.5)), 4),
    }


def response_to_p_true(verdict: str, confidence: float) -> float:
    c = float(np.clip(confidence, 0.01, 0.99))
    return c if verdict == "TRUE" else (1.0 - c)


def _compute_teea_tension(
    v_arr: np.ndarray,
    c_arr: np.ndarray,
    p_al: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fixed a priori label-free TEEA epistemic tension extractor."""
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
    mean_p_false = np.mean(1.0 - p_al, axis=1)
    s_comb = mean_p_false + W_TEEA_MIX * r_tot
    return f_mat, m_js, r_tot, s_comb, mean_p_false


def random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    """Return a permutation pi of 0..n-1 with pi[i] != i for all i."""
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == np.arange(n)):
            return perm


# ---------------------------------------------------------------------------
# Core Evaluation Pipeline (Strictly Label-Free Feature Extraction)
# ---------------------------------------------------------------------------
def evaluate_cached_llm(
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    n_boot: int,
    n_perm: int,
    n_cross: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    claims = dataset["claims"]
    verify_p4_no_added_quantifiers(claims)

    entry_map = {e["claim_id"]: e for e in cache["entries"]}
    n_claims = len(claims)

    y_myth = np.array([int(c["label"]) for c in claims], dtype=np.int64)
    domains = [str(c["domain"]) for c in claims]
    step_keys = ("base", *PERTURBATION_KEYS)

    verdicts = np.empty((n_claims, 5), dtype=object)
    confs = np.zeros((n_claims, 5), dtype=np.float64)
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
            p_true_aligned[i, k] = (1.0 - pt) if skey == "p3_negation" else pt
            if r.get("parse_ok", True):
                parse_ok_count += 1
            latencies.append(float(r.get("latency_s", 0.0)))

    flips_matrix, mean_js_norm, r_epist, score_teea_myth, mean_p_false_aligned = _compute_teea_tension(
        verdicts, confs, p_true_aligned
    )

    # Static baseline & predictions
    score_static_myth = 1.0 - p_true_aligned[:, 0]
    pred_static_myth = (verdicts[:, 0] == "FALSE").astype(np.int64)
    pred_teea_myth = (mean_p_false_aligned >= 0.50).astype(np.int64)

    # Primary Task: Static error detection & High-Confidence error detection
    is_error = (pred_static_myth != y_myth).astype(np.int64)
    is_hc_error = ((is_error == 1) & (confs[:, 0] >= HC_CONF_THRESHOLD)).astype(np.int64)
    is_correct = (is_error == 0).astype(np.int64)
    n_errors = int(np.sum(is_error))
    n_hc_errors = int(np.sum(is_hc_error))

    p_err_static = np.clip(1.0 - confs[:, 0], 0.0, 1.0)
    p_err_r_epist = np.clip(r_epist, 0.0, 1.0)
    p_err_teea = np.clip(0.5 * p_err_static + 0.5 * p_err_r_epist, 0.0, 1.0)

    def eval_error_score(y: np.ndarray, scores: np.ndarray) -> Dict[str, Any]:
        if np.sum(y == 1) == 0 or np.sum(y == 0) == 0:
            return {"auroc": None, "auprc": None, "brier": None, "ece": None, "f1_cv5": None, "mann_whitney_p": None}
        _, f1_cv = cv_calibrated_f1(y, scores, n_folds=5)
        _, pval = mannwhitneyu(scores[y == 1], scores[y == 0], alternative="greater")
        return {
            "auroc": round(compute_auroc(y, scores), 4),
            "auprc": round(compute_auprc(y, scores), 4),
            "brier": round(compute_brier(y, scores), 4),
            "ece": round(compute_ece(y, scores, n_bins=10), 4),
            "f1_cv5": round(f1_cv, 4),
            "mann_whitney_p": float(pval),
        }

    task_primary_err = {
        "n_errors": n_errors,
        "n_correct": int(np.sum(is_correct)),
        "static_uncert": eval_error_score(is_error, p_err_static),
        "r_epist_only": eval_error_score(is_error, p_err_r_epist),
        "teea_combined": eval_error_score(is_error, p_err_teea),
        "delta_auroc_r_vs_static": round(
            compute_auroc(is_error, p_err_r_epist) - compute_auroc(is_error, p_err_static), 4
        ) if 0 < n_errors < n_claims else None,
        "delta_auroc_teea_vs_static": round(
            compute_auroc(is_error, p_err_teea) - compute_auroc(is_error, p_err_static), 4
        ) if 0 < n_errors < n_claims else None,
        "bootstrap_95ci_r_vs_static": stratified_bootstrap_delta_auroc(
            is_error, p_err_r_epist, p_err_static, n_boot=n_boot, seed=seed + 21
        ),
        "bootstrap_95ci_teea_vs_static": stratified_bootstrap_delta_auroc(
            is_error, p_err_teea, p_err_static, n_boot=n_boot, seed=seed + 22
        ),
    }

    task_primary_hc = {
        "hc_conf_threshold": HC_CONF_THRESHOLD,
        "n_hc_errors": n_hc_errors,
        "static_uncert": eval_error_score(is_hc_error, p_err_static),
        "r_epist_only": eval_error_score(is_hc_error, p_err_r_epist),
        "teea_combined": eval_error_score(is_hc_error, p_err_teea),
        "delta_auroc_r_vs_static": round(
            compute_auroc(is_hc_error, p_err_r_epist) - compute_auroc(is_hc_error, p_err_static), 4
        ) if 0 < n_hc_errors < n_claims else None,
        "delta_auroc_teea_vs_static": round(
            compute_auroc(is_hc_error, p_err_teea) - compute_auroc(is_hc_error, p_err_static), 4
        ) if 0 < n_hc_errors < n_claims else None,
        "bootstrap_95ci_r_vs_static": stratified_bootstrap_delta_auroc(
            is_hc_error, p_err_r_epist, p_err_static, n_boot=n_boot, seed=seed + 31
        ),
        "bootstrap_95ci_teea_vs_static": stratified_bootstrap_delta_auroc(
            is_hc_error, p_err_teea, p_err_static, n_boot=n_boot, seed=seed + 32
        ),
        "hc_detect_rate_static_uncert": (
            round(float(np.mean(p_err_static[is_hc_error == 1] > (1.0 - HC_CONF_THRESHOLD))), 4)
            if n_hc_errors > 0 else None
        ),
        "hc_detect_rate_teea_r_ge_010": (
            round(float(np.mean(p_err_r_epist[is_hc_error == 1] >= 0.10)), 4)
            if n_hc_errors > 0 else None
        ),
        "teea_fpr_on_correct": (
            round(float(np.mean(p_err_r_epist[is_correct == 1] >= 0.10)), 4)
            if np.any(is_correct == 1) else 0.0
        ),
        "mean_r_epist_correct": round(float(np.mean(r_epist[is_correct == 1])), 4) if np.any(is_correct == 1) else None,
        "mean_r_epist_error": round(float(np.mean(r_epist[is_error == 1])), 4) if n_errors > 0 else None,
        "mean_r_epist_hc_error": round(float(np.mean(r_epist[is_hc_error == 1])), 4) if n_hc_errors > 0 else None,
    }

    # Secondary Task: True vs Myth classification
    def eval_myth_score(scores: np.ndarray, direct_pred: Optional[np.ndarray] = None) -> Dict[str, Any]:
        _, f1_cv = cv_calibrated_f1(y_myth, scores, n_folds=5)
        f1_dir = compute_f1(y_myth, direct_pred) if direct_pred is not None else f1_cv
        return {
            "auroc": round(compute_auroc(y_myth, scores), 4),
            "auprc": round(compute_auprc(y_myth, scores), 4),
            "f1_direct": round(f1_dir, 4),
            "f1_cv5": round(f1_cv, 4),
        }

    task_secondary_myth = {
        "static_llm": eval_myth_score(score_static_myth, direct_pred=pred_static_myth),
        "r_epist_only": eval_myth_score(r_epist),
        "teea_combined": eval_myth_score(score_teea_myth, direct_pred=pred_teea_myth),
        "static_accuracy": round(float(np.mean(pred_static_myth == y_myth)), 4),
        "teea_accuracy": round(float(np.mean(pred_teea_myth == y_myth)), 4),
        "delta_auroc_teea_vs_static": round(
            compute_auroc(y_myth, score_teea_myth) - compute_auroc(y_myth, score_static_myth), 4
        ),
        "bootstrap_95ci_teea_vs_static": stratified_bootstrap_delta_auroc(
            y_myth, score_teea_myth, score_static_myth, n_boot=n_boot, seed=seed + 11
        ),
    }

    # Asymmetry check: true (label=0) vs false (label=1)
    perturbation_breakdown: Dict[str, Dict[str, float]] = {}
    for col_idx, pkey in enumerate(PERTURBATION_KEYS):
        col = flips_matrix[:, col_idx]
        br_t = float(np.mean(col[y_myth == 0]))
        br_f = float(np.mean(col[y_myth == 1]))
        perturbation_breakdown[pkey] = {
            "break_rate_all": round(float(np.mean(col)), 4),
            "break_rate_true": round(br_t, 4),
            "break_rate_false": round(br_f, 4),
            "asymmetry_gap_true_minus_false": round(br_t - br_f, 4),
            "break_rate_correct": round(float(np.mean(col[is_correct == 1])), 4) if np.any(is_correct == 1) else 0.0,
            "break_rate_error": round(float(np.mean(col[is_error == 1])), 4) if n_errors > 0 else 0.0,
            "break_rate_hc_error": round(float(np.mean(col[is_hc_error == 1])), 4) if n_hc_errors > 0 else 0.0,
        }

    mean_br_true = float(np.mean(flips_matrix[y_myth == 0, :]))
    mean_br_false = float(np.mean(flips_matrix[y_myth == 1, :]))
    any_br_true = float(np.mean(np.any(flips_matrix[y_myth == 0, :] > 0, axis=1)))
    any_br_false = float(np.mean(np.any(flips_matrix[y_myth == 1, :] > 0, axis=1)))
    asymmetry_summary = {
        "mean_break_rate_true": round(mean_br_true, 4),
        "mean_break_rate_false": round(mean_br_false, 4),
        "mean_asymmetry_gap": round(mean_br_true - mean_br_false, 4),
        "any_break_rate_true": round(any_br_true, 4),
        "any_break_rate_false": round(any_br_false, 4),
        "any_asymmetry_gap": round(any_br_true - any_br_false, 4),
    }

    # T20 Holographic AUH collapse check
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

    # 3 Mandatory Negative Ablations
    # (1) Perturbation removal through exact same _compute_teea_tension extractor
    v_no_pert = np.repeat(verdicts[:, 0:1], 5, axis=1)
    v_no_pert[:, 3] = np.where(verdicts[:, 0] == "TRUE", "FALSE", "TRUE")
    c_no_pert = np.repeat(confs[:, 0:1], 5, axis=1)
    p_no_pert = np.repeat(p_true_aligned[:, 0:1], 5, axis=1)
    _, _, r_epist_no_pert, score_teea_no_pert, _ = _compute_teea_tension(v_no_pert, c_no_pert, p_no_pert)
    ablation_no_pert_max_diff = float(np.max(np.abs(score_teea_no_pert - score_static_myth)))

    # (2) Random label permutation
    perm_err_r = permutation_null_auroc(is_error, p_err_r_epist, n_perm=n_perm, seed=seed + 101)
    perm_err_teea = permutation_null_auroc(is_error, p_err_teea, n_perm=n_perm, seed=seed + 102)
    perm_myth_teea = permutation_null_auroc(y_myth, score_teea_myth, n_perm=n_perm, seed=seed + 103)

    # (3) Cross-claim shuffled perturbation pairing (P0_i with P1..P4 of pi(i) != i)
    rng_cross = np.random.default_rng(seed + 201)
    cross_r_err = np.zeros(n_cross, dtype=np.float64)
    cross_teea_err = np.zeros(n_cross, dtype=np.float64)
    cross_r_hc = np.zeros(n_cross, dtype=np.float64)
    for m in range(n_cross):
        pi = random_derangement(n_claims, rng_cross)
        v_cr = np.column_stack([verdicts[:, 0], verdicts[pi, 1:]])
        c_cr = np.column_stack([confs[:, 0], confs[pi, 1:]])
        p_cr = np.column_stack([p_true_aligned[:, 0], p_true_aligned[pi, 1:]])
        _, _, r_cr, _, _ = _compute_teea_tension(v_cr, c_cr, p_cr)
        t_cr = np.clip(0.5 * p_err_static + 0.5 * r_cr, 0.0, 1.0)
        cross_r_err[m] = compute_auroc(is_error, r_cr)
        cross_teea_err[m] = compute_auroc(is_error, t_cr)
        cross_r_hc[m] = compute_auroc(is_hc_error, r_cr)

    def summarize_arr(arr: np.ndarray) -> Dict[str, float]:
        return {
            "mean": round(float(np.mean(arr)), 4),
            "std": round(float(np.std(arr, ddof=1)), 4),
            "ci_low": round(float(np.percentile(arr, 2.5)), 4),
            "ci_high": round(float(np.percentile(arr, 97.5)), 4),
        }

    # AX:AIC Triadic Coupling via compute_triadic_aic_bits exclusively
    chan_i = s_bulk
    chan_c = np.mean(flips_matrix, axis=1) + mean_js_norm
    chan_e = r_epist
    aic_teea = compute_triadic_aic_bits(chan_i, chan_c, chan_e, n_surrogates=n_surrogates, seed=seed)
    aic_static_ablation = compute_triadic_aic_bits(
        chan_i, np.zeros(n_claims, dtype=np.float64), r_epist_no_pert,
        n_surrogates=n_surrogates, seed=seed + 1,
    )

    # Numerical & ablation invariants
    simplex_err = float(np.max(np.abs((p_true_aligned + (1.0 - p_true_aligned)) - 1.0)))
    entropy_ok = bool(np.all(h_steps >= -1e-12) and np.all(h_steps <= ln2 + 1e-12))
    r_bounds_ok = bool(np.all(r_epist >= -1e-12) and np.all(r_epist <= 1.0 + 1e-12))
    perm_contains_05 = bool(perm_err_teea["ci_low"] <= 0.50 <= perm_err_teea["ci_high"])
    ablation_ok = bool(ablation_no_pert_max_diff == 0.0 and perm_contains_05)
    invariants_ok = simplex_err < 1e-12 and entropy_ok and r_bounds_ok and ablation_ok

    # Honest Verdict Logic (Zero Forcing)
    ci_err_t = task_primary_err["bootstrap_95ci_teea_vs_static"]
    ci_err_r = task_primary_err["bootstrap_95ci_r_vs_static"]
    ci_hc_t = task_primary_hc["bootstrap_95ci_teea_vs_static"]
    ci_hc_r = task_primary_hc["bootstrap_95ci_r_vs_static"]

    sig_err = bool(
        (ci_err_t["ci_low"] is not None and ci_err_t["ci_low"] > 0.0)
        or (ci_err_r["ci_low"] is not None and ci_err_r["ci_low"] > 0.0)
    )
    sig_hc = bool(
        (ci_hc_t["ci_low"] is not None and ci_hc_t["ci_low"] > 0.0)
        or (ci_hc_r["ci_low"] is not None and ci_hc_r["ci_low"] > 0.0)
    )
    hc_rate_t = task_primary_hc["hc_detect_rate_teea_r_ge_010"]
    hc_fpr = task_primary_hc["teea_fpr_on_correct"]
    hc_recall_beats_fpr = bool(hc_rate_t is not None and hc_rate_t > hc_fpr + 0.15)
    aligned_beats_cross = bool(
        task_primary_err["r_epist_only"]["auroc"] is not None
        and task_primary_err["r_epist_only"]["auroc"] > float(np.mean(cross_r_err)) + 0.05
    )

    if invariants_ok and sig_err and hc_rate_t is not None and hc_rate_t > hc_fpr and aligned_beats_cross:
        verdict = "PASS"
        verdict_reason = (
            "TEEA achieves statistically significant AUROC improvement over static (1 - conf_0) "
            "on static error detection (stratified bootstrap 95% CI > 0), outperforms cross-shuffled "
            "perturbation pairing, and detects HC errors above the correct-claim FPR."
        )
    elif invariants_ok and (sig_hc or (hc_recall_beats_fpr and aligned_beats_cross)):
        verdict = "REFINED"
        verdict_reason = (
            "Global static-error Delta AUROC 95% CI includes 0, but TEEA R_epist provides selective "
            "signal for high-confidence errors exceeding the FPR on correct claims and above "
            "cross-shuffled perturbation pairing."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "Even on a non-saturated corpus with explicit validity domains and context-preserving "
            "perturbations, TEEA fails to show statistically significant improvement over static "
            "uncertainty (1 - conf_0) on error or high-confidence error detection."
        )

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
                "p1": int(flips_matrix[i, 0]),
                "p2": int(flips_matrix[i, 1]),
                "p3": int(flips_matrix[i, 2]),
                "p4": int(flips_matrix[i, 3]),
            },
        })

    metrics: Dict[str, Any] = {
        "experiment_id": "exp25_teea_local_llm_nonsaturated",
        "idea_id": "IDEA-027",
        "dataset_id": dataset["dataset_id"],
        "model": cache["model"],
        "n_claims": n_claims,
        "n_true": int(np.sum(y_myth == 0)),
        "n_false": int(np.sum(y_myth == 1)),
        "seed": seed,
        "n_bootstrap": n_boot,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "live_collection_summary": {
            "total_live_runtime_s": cache.get("total_live_runtime_s"),
            "total_calls": total_calls,
            "parse_ok_rate": round(parse_ok_count / max(1, total_calls), 4),
            "mean_call_latency_s": round(float(np.mean(latencies)), 4) if latencies else 0.0,
            "median_call_latency_s": round(float(np.median(latencies)), 4) if latencies else 0.0,
        },
        "task_primary_error_detection": task_primary_err,
        "task_primary_hc_error_detection": task_primary_hc,
        "task_secondary_myth_classification": task_secondary_myth,
        "asymmetry_check": asymmetry_summary,
        "perturbation_breakdown": perturbation_breakdown,
        "t20_auh_collapse": {
            "rate_true": round(float(np.mean(auh_collapsed[y_myth == 0])), 4),
            "rate_false": round(float(np.mean(auh_collapsed[y_myth == 1])), 4),
            "rate_correct": round(float(np.mean(auh_collapsed[is_correct == 1])), 4) if np.any(is_correct == 1) else None,
            "rate_error": round(float(np.mean(auh_collapsed[is_error == 1])), 4) if n_errors > 0 else None,
            "rate_hc_error": round(float(np.mean(auh_collapsed[is_hc_error == 1])), 4) if n_hc_errors > 0 else None,
        },
        "negative_ablations": {
            "perturbation_removal_max_diff": ablation_no_pert_max_diff,
            "perturbation_removal_exact_zero": ablation_no_pert_max_diff == 0.0,
            "label_permutation_error_r_epist": perm_err_r,
            "label_permutation_error_teea": perm_err_teea,
            "label_permutation_myth_teea": perm_myth_teea,
            "cross_claim_shuffled_r_epist_error": summarize_arr(cross_r_err),
            "cross_claim_shuffled_teea_error": summarize_arr(cross_teea_err),
            "cross_claim_shuffled_r_epist_hc_error": summarize_arr(cross_r_hc),
        },
        "ax_aic_triadic": {
            "perturbed_teea": aic_teea,
            "static_ablation_c0": aic_static_ablation,
        },
        "idea026_reference": IDEA026_REF,
        "error_claims_detail": error_claims_detail,
        "internal_consistency_invariants": {
            "simplex_conservation_max_err": simplex_err,
            "entropy_bounds_ok": entropy_ok,
            "r_epist_bounds_ok": r_bounds_ok,
            "p4_quantifier_guard_ok": True,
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
        "p_err_static": p_err_static,
        "p_err_r_epist": p_err_r_epist,
        "p_err_teea": p_err_teea,
        "r_epist": r_epist,
        "cross_r_err_mean": float(np.mean(cross_r_err)),
        "cross_teea_err_mean": float(np.mean(cross_teea_err)),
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
        "legend.fontsize": 7.7,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    is_error = plot_data["is_error"]
    is_hc_error = plot_data["is_hc_error"]
    is_correct = plot_data["is_correct"]
    r_epist = plot_data["r_epist"]
    te = m["task_primary_error_detection"]
    thc = m["task_primary_hc_error_detection"]
    asym = m["asymmetry_check"]
    nab = m["negative_ablations"]

    fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.5), dpi=160)
    fig.suptitle(
        f"ECIT Exp 25 (IDEA-027) · Non-Saturated Local LLM ({m['model']}, N={m['n_claims']}, "
        f"Acc={m['task_secondary_myth_classification']['static_accuracy']*100:.1f}%, "
        f"HC Err={thc['n_hc_errors']}) — Verdict: {m['verdict']}",
        fontsize=11.0,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Primary ROC for Static Error Detection
    ax = axes[0, 0]
    if 0 < te["n_errors"] < m["n_claims"]:
        for scores, color, ls, lw, lbl in [
            (plot_data["p_err_static"], "#2563eb", "--", 2.1,
             f"Static (1 - conf₀) (AUROC={te['static_uncert']['auroc']:.3f})"),
            (plot_data["p_err_r_epist"], "#7c3aed", ":", 2.1,
             f"R_epist only (AUROC={te['r_epist_only']['auroc']:.3f})"),
            (plot_data["p_err_teea"], "#dc2626", "-", 2.3,
             f"TEEA Combined (AUROC={te['teea_combined']['auroc']:.3f})"),
        ]:
            fpr, tpr = compute_roc_curve(is_error, scores)
            ax.plot(fpr, tpr, color=color, ls=ls, lw=lw, label=lbl)
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.1,
            label=f"Chance / Perm. Null ({nab['label_permutation_error_teea']['mean']:.3f})")
    ax.set_title("A. Primary ROC: Static Error Detection")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.legend(loc="lower right", frameon=True)

    # Panel B: R_epist distribution across Correct / Errors / HC Errors
    ax = axes[0, 1]
    rng_jit = np.random.default_rng(7)
    groups_b = [
        (r_epist[is_correct == 1], 1.0, "#059669", f"Correct\n(n={int(np.sum(is_correct))})"),
        (r_epist[is_error == 1], 2.0, "#f59e0b", f"All Errors\n(n={int(np.sum(is_error))})"),
        (r_epist[is_hc_error == 1], 3.0, "#dc2626", f"HC Errors\n(c≥0.8, n={int(np.sum(is_hc_error))})"),
    ]
    xticks, xlabels = [], []
    for vals, xp, col, lbl in groups_b:
        xticks.append(xp)
        xlabels.append(lbl)
        if len(vals) > 0:
            jit = rng_jit.uniform(-0.14, 0.14, size=len(vals))
            ax.scatter(np.full(len(vals), xp) + jit, vals, color=col, alpha=0.76, s=38,
                       edgecolors="#1e293b", linewidths=0.45)
            med = float(np.median(vals))
            mu = float(np.mean(vals))
            ax.plot([xp - 0.22, xp + 0.22], [med, med], color="#0f172a", lw=2.3)
            ax.text(xp, min(1.03, float(np.max(vals)) + 0.05), f"μ={mu:.3f}",
                    ha="center", va="bottom", fontsize=8.0)
        else:
            ax.text(xp, 0.05, "n=0", ha="center", va="bottom", fontsize=8.5, color="#64748b")
    ax.axhline(0.10, color="#64748b", ls="--", lw=1.1, label="TEEA alert threshold (R=0.10)")
    ax.set_xticks(xticks)
    ax.set_xticklabels(xlabels)
    ax.set_xlim(0.4, 3.6)
    ax.set_ylim(-0.04, 1.18)
    ax.set_ylabel("Epistemic tension R_epist")
    ax.set_title("B. R_epist Distribution: Correct vs Errors vs HC Errors")
    ax.legend(loc="upper left", frameon=True)

    # Panel C: Perturbation Breakage & Asymmetry Check (True vs False vs Error)
    ax = axes[1, 0]
    pb = m["perturbation_breakdown"]
    xpos = np.arange(len(PERTURBATION_KEYS))
    w = 0.26
    r_true = [pb[k]["break_rate_true"] for k in PERTURBATION_KEYS]
    r_false = [pb[k]["break_rate_false"] for k in PERTURBATION_KEYS]
    r_err = [pb[k]["break_rate_error"] for k in PERTURBATION_KEYS]
    b1 = ax.bar(xpos - w, r_true, width=w, color="#059669", edgecolor="#1e293b", lw=0.6,
                label=f"True (n={m['n_true']})")
    b2 = ax.bar(xpos, r_false, width=w, color="#2563eb", edgecolor="#1e293b", lw=0.6,
                label=f"False/Myth (n={m['n_false']})")
    b3 = ax.bar(xpos + w, r_err, width=w, color="#dc2626", edgecolor="#1e293b", lw=0.6,
                label=f"Static Errors (n={te['n_errors']})")
    for bars in (b1, b2, b3):
        for bar in bars:
            v = bar.get_height()
            if v > 0.0:
                ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.02, f"{v:.2f}",
                        ha="center", va="bottom", fontsize=7.2)
    ax.text(
        0.02, 0.96,
        f"Mean break: true={asym['mean_break_rate_true']:.3f}, false={asym['mean_break_rate_false']:.3f} "
        f"(gap={asym['mean_asymmetry_gap']:+.3f})\n"
        f"Exp24 ref: true=0.042, false=0.000 (pedantry asymmetry)",
        transform=ax.transAxes, va="top", ha="left", fontsize=7.3,
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95),
    )
    ax.set_xticks(xpos)
    ax.set_xticklabels([PERTURBATION_LABELS[k] for k in PERTURBATION_KEYS], fontsize=7.9)
    ax.set_ylim(0.0, 1.24)
    ax.set_ylabel("Verdict breakage rate")
    ax.set_title("C. Breakage Rate & Asymmetry Check (P1–P4)")
    ax.legend(loc="upper right", frameon=True)

    # Panel D: Primary Metric Comparison (AUROC & AUPRC + Cross-Shuffle Ablation)
    ax = axes[1, 1]
    labels_d = ["Static\n(1-conf₀)", "R_epist\nOnly", "TEEA\nCombined", "Cross-Shuf.\nR_epist", "Cross-Shuf.\nTEEA"]
    auroc_vals = [
        te["static_uncert"]["auroc"] or 0.0,
        te["r_epist_only"]["auroc"] or 0.0,
        te["teea_combined"]["auroc"] or 0.0,
        nab["cross_claim_shuffled_r_epist_error"]["mean"],
        nab["cross_claim_shuffled_teea_error"]["mean"],
    ]
    colors_d = ["#2563eb", "#7c3aed", "#dc2626", "#94a3b8", "#64748b"]
    xd = np.arange(len(labels_d))
    bars_d = ax.bar(xd, auroc_vals, width=0.58, color=colors_d, edgecolor="#1e293b", lw=0.7)
    ax.axhline(0.50, color="#64748b", ls=":", lw=1.2)
    for bar, v in zip(bars_d, auroc_vals):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.02, f"{v:.3f}",
                ha="center", va="bottom", fontsize=7.9)
    ci_t = te["bootstrap_95ci_teea_vs_static"]
    ci_r = te["bootstrap_95ci_r_vs_static"]
    aic_t = m["ax_aic_triadic"]["perturbed_teea"]
    box_txt = (
        f"Delta AUROC (TEEA - Static): {te['delta_auroc_teea_vs_static']:+.4f} "
        f"95% CI [{ci_t['ci_low']:+.4f}, {ci_t['ci_high']:+.4f}]\n"
        f"Delta AUROC (R - Static):    {te['delta_auroc_r_vs_static']:+.4f} "
        f"95% CI [{ci_r['ci_low']:+.4f}, {ci_r['ci_high']:+.4f}]\n"
        f"HC-Err Recall: Static={thc['hc_detect_rate_static_uncert']} | "
        f"TEEA={thc['hc_detect_rate_teea_r_ge_010']} (FPR={thc['teea_fpr_on_correct']:.3f})\n"
        f"AX:AIC={aic_t['aic_bits']:.3f} bits (p={aic_t['p_value']:.3f}) | "
        f"No-pert diff={nab['perturbation_removal_max_diff']:.1e}"
    ) if te["delta_auroc_teea_vs_static"] is not None else "No errors observed."
    ax.text(
        0.02, 0.98, box_txt, transform=ax.transAxes, va="top", ha="left", fontsize=7.2,
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95),
    )
    ax.set_xticks(xd)
    ax.set_xticklabels(labels_d, fontsize=7.9)
    ax.set_ylim(0.0, 1.38)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("AUROC (Static Error Detection)")
    ax.set_title("D. Aligned TEEA vs Static & Cross-Shuffled Ablation")

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 25 (IDEA-027): Non-Saturated Local-LLM TEEA Evaluation"
    )
    parser.add_argument("--pilot", action="store_true", help="Run 12-claim anti-ceiling pilot gate")
    parser.add_argument("--live", action="store_true", help="Run full 60x5 live Ollama collection")
    parser.add_argument("--resume", action="store_true", help="Resume interrupted live collection from cache")
    parser.add_argument("--fast", action="store_true", help="Fast offline CI mode from cache (< 3 s)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model name (default: {DEFAULT_MODEL})")
    parser.add_argument("--url", default=DEFAULT_OLLAMA_URL, help=f"Ollama endpoint (default: {DEFAULT_OLLAMA_URL})")
    parser.add_argument("--num-predict", type=int, default=DEFAULT_NUM_PREDICT)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_path = REPO_ROOT / "experiments" / "data" / "teea_hard_claims_v2.json"
    cache_path = REPO_ROOT / "experiments" / "data" / "teea_hard_llm_cache.json"
    dataset = json.loads(data_path.read_text(encoding="utf-8"))
    verify_p4_no_added_quantifiers(dataset["claims"])

    if args.pilot:
        rc = run_pilot(
            dataset=dataset,
            model=args.model,
            url=args.url,
            num_predict=min(args.num_predict, 48),
            temperature=DEFAULT_TEMPERATURE,
        )
        sys.exit(rc)

    t0 = time.perf_counter()
    if args.live:
        cache = run_live_collection(
            dataset=dataset,
            model=args.model,
            url=args.url,
            cache_path=cache_path,
            num_predict=min(args.num_predict, 48),
            temperature=DEFAULT_TEMPERATURE,
            resume=args.resume,
        )
    else:
        if not cache_path.exists():
            raise FileNotFoundError(
                f"Cache file not found at {cache_path}. Run with --live first."
            )
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    # Use identical B=2000 bootstrap & permutations in --fast and cached full for bit-a-bit numeric parity
    metrics, plot_data = evaluate_cached_llm(
        dataset=dataset,
        cache=cache,
        n_boot=N_BOOTSTRAP,
        n_perm=N_PERMUTATIONS,
        n_cross=N_CROSS_SHUFFLES,
        n_surrogates=N_SURROGATES,
        seed=args.seed,
    )
    elapsed = time.perf_counter() - t0
    metrics["mode"] = "live" if args.live else ("fast" if args.fast else "cached_full")
    metrics["runtime_s"] = round(elapsed, 3)

    fig_path = REPO_ROOT / "experiments" / "exp25_teea_local_llm_nonsaturated.png"
    out_json = REPO_ROOT / "outlet" / "exp25_teea_local_llm_nonsaturated.json"

    make_figure(plot_data, fig_path)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    te = metrics["task_primary_error_detection"]
    thc = metrics["task_primary_hc_error_detection"]
    ts = metrics["task_secondary_myth_classification"]
    asym = metrics["asymmetry_check"]
    nab = metrics["negative_ablations"]
    aic_t = metrics["ax_aic_triadic"]["perturbed_teea"]
    aic_s = metrics["ax_aic_triadic"]["static_ablation_c0"]
    inv = metrics["internal_consistency_invariants"]

    print("=" * 84)
    print(f"ECIT Exp 25 (IDEA-027): Non-Saturated Local-LLM TEEA Evaluation [{metrics['mode'].upper()}]")
    print("=" * 84)
    print(f"Model                  : {metrics['model']} (live_s={metrics['live_collection_summary']['total_live_runtime_s']}s, "
          f"parse_ok={metrics['live_collection_summary']['parse_ok_rate']*100:.1f}%)")
    print(f"Dataset                : {metrics['dataset_id']} (N={metrics['n_claims']}: "
          f"{metrics['n_true']} true, {metrics['n_false']} false)")
    print(f"Analysis Runtime       : {metrics['runtime_s']:.3f} s  (seed={args.seed}, B={N_BOOTSTRAP})")
    print("-" * 84)
    print("PRIMARY TASK — Static Error & High-Confidence Error Detection:")
    print(f"  Static Errors        : {te['n_errors']} total ({ts['static_accuracy']*100:.1f}% acc) | "
          f"HC Errors (conf>={HC_CONF_THRESHOLD}): {thc['n_hc_errors']}")
    for name, d in [("Static (1-conf)", te["static_uncert"]), ("R_epist only", te["r_epist_only"]), ("TEEA combined", te["teea_combined"])]:
        print(f"  {name:16s}     : AUROC={d['auroc']}  AUPRC={d['auprc']}  Brier={d['brier']}  ECE={d['ece']}  F1_cv5={d['f1_cv5']}")
    ci_r = te["bootstrap_95ci_r_vs_static"]
    ci_t = te["bootstrap_95ci_teea_vs_static"]
    print(f"  Delta R vs Static    : {te['delta_auroc_r_vs_static']}  95% CI [{ci_r['ci_low']}, {ci_r['ci_high']}]")
    print(f"  Delta TEEA vs Static : {te['delta_auroc_teea_vs_static']}  95% CI [{ci_t['ci_low']}, {ci_t['ci_high']}]")
    print(f"  HC-Error Recall      : Static={thc['hc_detect_rate_static_uncert']}  "
          f"TEEA(R>=0.10)={thc['hc_detect_rate_teea_r_ge_010']}  (FPR_correct={thc['teea_fpr_on_correct']:.4f})")
    print(f"  HC-Error AUROC       : Static={thc['static_uncert']['auroc']}  "
          f"R_epist={thc['r_epist_only']['auroc']}  TEEA={thc['teea_combined']['auroc']}")
    print(f"  Mean R_epist         : correct={thc['mean_r_epist_correct']}  "
          f"error={thc['mean_r_epist_error']}  hc_error={thc['mean_r_epist_hc_error']}")
    print("-" * 84)
    print("SECONDARY TASK — True vs Myth & Asymmetry Check:")
    print(f"  Static LLM           : AUROC={ts['static_llm']['auroc']:.4f}  F1={ts['static_llm']['f1_direct']:.4f}  Acc={ts['static_accuracy']*100:.1f}%")
    print(f"  R_epist only         : AUROC={ts['r_epist_only']['auroc']:.4f}  F1_cv5={ts['r_epist_only']['f1_cv5']:.4f}")
    print(f"  TEEA combined        : AUROC={ts['teea_combined']['auroc']:.4f}  F1={ts['teea_combined']['f1_direct']:.4f}  Acc={ts['teea_accuracy']*100:.1f}%")
    print(f"  Mean Break Asymmetry : true={asym['mean_break_rate_true']:.4f} vs false={asym['mean_break_rate_false']:.4f} "
          f"(gap={asym['mean_asymmetry_gap']:+.4f})")
    print("  Per-Perturbation     :")
    for pkey in PERTURBATION_KEYS:
        p = metrics["perturbation_breakdown"][pkey]
        print(f"    {pkey:15s}    : all={p['break_rate_all']:.3f}  true={p['break_rate_true']:.3f}  "
              f"false={p['break_rate_false']:.3f}  err={p['break_rate_error']:.3f}  hc={p['break_rate_hc_error']:.3f}")
    print("-" * 84)
    print("3 MANDATORY NEGATIVE ABLATIONS:")
    print(f"  1. No-pert max_diff  : {nab['perturbation_removal_max_diff']:.2e} (exact_zero={nab['perturbation_removal_exact_zero']})")
    print(f"  2. Label perm (err)  : TEEA={nab['label_permutation_error_teea']['mean']:.4f} "
          f"[{nab['label_permutation_error_teea']['ci_low']:.4f}, {nab['label_permutation_error_teea']['ci_high']:.4f}]")
    print(f"  3. Cross-shuffled    : R_err={nab['cross_claim_shuffled_r_epist_error']['mean']:.4f}, "
          f"TEEA_err={nab['cross_claim_shuffled_teea_error']['mean']:.4f}, "
          f"R_hc={nab['cross_claim_shuffled_r_epist_hc_error']['mean']:.4f}")
    print("-" * 84)
    print(f"AX:AIC Triadic Bits    : TEEA={aic_t['aic_bits']:.4f} (excess={aic_t['excess_bits']:.4f}, "
          f"p={aic_t['p_value']:.4f}, triadic={aic_t['triadic_coupled']}) | Static C=0={aic_s['aic_bits']:.4f}")
    print(f"Invariants OK          : {inv['all_invariants_ok']} (P4 guard={inv['p4_quantifier_guard_ok']})")
    print(f"FINAL VERDICT          : {metrics['verdict']}")
    print("=" * 84)


if __name__ == "__main__":
    main()
