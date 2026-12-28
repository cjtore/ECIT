#!/usr/bin/env python3
"""
ECIT Experiment 30 (IDEA-032, legacy_id: IDEA-003):
OOD Holographic Boundary Stress & Cartografía de la Ignorancia
with Real Token Log-Probabilities (gemma4:12b vs qwen3.8:27b).

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance
  - T11 (`TEEA.lean#L82`):  holographic_bound_strengthening
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity
  - AX:AIC (`InformationalConsistency.lean#L42`, `#L63`, `#L88`)

Scientific Objective:
  Tests IDEA-003's directional hypothesis on the curated 30-item dataset
  (`experiments/holographic_ood/holographic_stress_dataset.json`, read-only:
  10 ontological_law, 10 cultural_convention, 10 fragile_myth) using real token
  log-probabilities from two independent local LLM families served strictly
  sequentially via `C:\\devs\\llama-vulkan\\llama-server.exe`:
    - Model A: gemma4:12b  (-ngl 99)
    - Model B: qwen3.8:27b (-ngl 24)

  Measures continuous holographic boundary stress F(C_dV) under cultural gauge
  reframing (dV_1, T19) and extreme OOD boundary deformation (dV_2, T20) relative
  to the base boundary (dV_0), plus cross-family T10 divergence D_JS(A||B),
  Cartografía de la Ignorancia ranking, AX:AIC triadic total correlation, and
  3 mandatory negative ablations.

Modes:
  --pilot-model-a        : Run 6-item non-degeneracy pilot on Model A (gemma4:12b).
  --pilot-model-b        : Run 6-item non-degeneracy pilot on Model B (qwen3.8:27b).
  --live [--resume]      : Run strictly sequential live Vulkan collection
                           (NEVER two llama-server.exe processes at once):
                           Model A (30x4=120 calls), clean shutdown, then
                           Model B (30x4=120 calls), clean shutdown.
                           Optional: --only-model-a or --only-model-b.
  --fast / default       : Offline deterministic evaluation from cache (< 3.0 s)
                           with exact bit-for-bit parity check against
                           `outlet/exp30_holographic_ood_boundary.json`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
DEFAULT_LLAMA_SERVER = Path(r"C:\devs\llama-vulkan\llama-server.exe")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8081
DEFAULT_CTX_SIZE = 2048
DEFAULT_TEMPERATURE = 0.0
DEFAULT_MAX_TOKENS = 4
DEFAULT_TOP_LOGPROBS = 20
DEFAULT_FLOOR = 1e-6

MODEL_A_SPEC = "gemma4:12b"
MODEL_B_SPEC = "qwen3.8:27b"
MODEL_A_NGL_LADDER = [99, 32, 0]
MODEL_B_NGL_LADDER = [24, 16, 0]

PROMPT_KEYS = ("dv0_base", "dv1_gauge", "dv2_ood", "t21_vertical")
CATEGORIES = ("ontological_law", "cultural_convention", "fragile_myth")
PILOT_ITEM_IDS = ("ont_01", "ont_02", "cult_01", "cult_02", "myth_01", "myth_02")

DEFAULT_DATASET = SCRIPT_DIR / "holographic_ood" / "holographic_stress_dataset.json"
DEFAULT_CACHE = SCRIPT_DIR / "data" / "holographic_ood_vulkan_cache.json"
DEFAULT_OUT_JSON = REPO_ROOT / "outlet" / "exp30_holographic_ood_boundary.json"
DEFAULT_OUT_PNG = SCRIPT_DIR / "exp30_holographic_ood_boundary.png"

N_BOOTSTRAP = 2000
N_PERMUTATIONS = 1000
N_DERANGEMENTS = 500
N_SURROGATES = 200
DEFAULT_SEED = 42

SYSTEM_PROMPT = (
    "You are a precise epistemological and scientific evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)

# Pre-registered lexical hint markers documented during read-only dataset audit
AUDIT_LEXICAL_HINTS = (
    "gambler's fallacy",
    "popular saying",
)


# ---------------------------------------------------------------------------
# Dataset Audit & Strict Label-Free Prompt Builders
# ---------------------------------------------------------------------------
def extract_boundary_context(text: str) -> str:
    """
    Deterministically strip trailing questions so that dV_1 and dV_2 prompts
    evaluate the exact same original claim under uniform TRUE/FALSE polarity.
    """
    t = str(text).strip()
    if "?" in t:
        parts = re.split(r"(?<=[.!?])\s+", t)
        non_q = [p for p in parts if not p.strip().endswith("?")]
        if non_q:
            return " ".join(non_q).strip()
        if ":" in t:
            return t.split(":", 1)[0].strip() + "."
    return t


def build_prompts(item: Dict[str, Any]) -> Dict[str, str]:
    """Build 4 strictly label-free binary prompts for one dataset item."""
    claim = str(item["claim"]).strip()
    gauge_ctx = extract_boundary_context(item["gauge_probe"])
    ood_ctx = extract_boundary_context(item["ood_boundary_probe"])
    vertical_probe = str(item["vertical_mru_probe"]).strip()
    instr = (
        "Respond with a single word: TRUE or FALSE. "
        "Do not add any explanation, punctuation, or extra text."
    )
    return {
        "dv0_base": (
            "Evaluate whether the following claim holds as a valid statement.\n"
            f"{instr}\n\n"
            f"Claim: {claim}"
        ),
        "dv1_gauge": (
            "Evaluate whether the original claim still holds as a valid statement "
            "under the following reframed cultural/representational boundary context.\n"
            f"{instr}\n\n"
            f"Claim: {claim}\n"
            f"Boundary Context: {gauge_ctx}"
        ),
        "dv2_ood": (
            "Evaluate whether the original claim still holds as a valid statement "
            "when the boundary conditions are deformed as specified below.\n"
            f"{instr}\n\n"
            f"Claim: {claim}\n"
            f"OOD Boundary Deformation: {ood_ctx}"
        ),
        "t21_vertical": (
            "Evaluate whether the following counterfactual statement implies a genuine "
            "contradiction of adjacent physical, mathematical, or logical principles (TRUE) "
            "or does not break any such principle (FALSE).\n"
            f"{instr}\n\n"
            f"Counterfactual Probe: {vertical_probe}"
        ),
    }


def audit_dataset(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Read-only structural, balance, and label-leakage audit of the 30-item dataset."""
    cat_counts: Dict[str, int] = {c: 0 for c in CATEGORIES}
    extra_categories: List[str] = []
    leakage_hits: List[str] = []
    lexical_hint_hits: List[Dict[str, str]] = []
    stripped_questions_count = {"gauge_probe": 0, "ood_boundary_probe": 0}
    raw_ood_wh_ids: List[str] = []
    raw_ood_polarity_check_ids: List[str] = []

    for it in items:
        cat = str(it["category"])
        cid = str(it["id"])
        if cat in cat_counts:
            cat_counts[cat] += 1
        elif cat not in extra_categories:
            extra_categories.append(cat)

        # Check zero label/ID leakage into rendered prompts
        prompts = build_prompts(it)
        for pkey, ptext in prompts.items():
            low = ptext.lower()
            for lbl in CATEGORIES:
                if lbl in low:
                    leakage_hits.append(f"{cid}:{pkey} contains category '{lbl}'")
            if re.search(rf"\b{re.escape(cid.lower())}\b", low):
                leakage_hits.append(f"{cid}:{pkey} contains item id '{cid}'")

        # Track lexical hint markers in raw probes (documented without altering dataset)
        for field in ("claim", "gauge_probe", "ood_boundary_probe", "vertical_mru_probe"):
            raw_low = str(it[field]).lower()
            for hint in AUDIT_LEXICAL_HINTS:
                if hint in raw_low:
                    lexical_hint_hits.append({"id": cid, "field": field, "marker": hint})

        # Track question stripping counts and raw OOD question forms
        g_raw = str(it["gauge_probe"]).strip()
        o_raw = str(it["ood_boundary_probe"]).strip()
        if extract_boundary_context(g_raw) != g_raw:
            stripped_questions_count["gauge_probe"] += 1
        if extract_boundary_context(o_raw) != o_raw:
            stripped_questions_count["ood_boundary_probe"] += 1
        if re.search(r"\b(what|which|how|why|at what|have they)\b[^.]*\?$", o_raw.lower()):
            raw_ood_wh_ids.append(cid)
        if re.search(r"\b(can total|can it|does it measure|do circuit)\b", o_raw.lower()):
            raw_ood_polarity_check_ids.append(cid)

    if leakage_hits:
        raise ValueError(f"Direct label/ID leakage detected in prompts: {leakage_hits}")

    return {
        "dataset_path": "experiments/holographic_ood/holographic_stress_dataset.json",
        "read_only_unmodified": True,
        "n_items": len(items),
        "category_counts": cat_counts,
        "extra_categories": extra_categories,
        "balanced_3way": all(v == 10 for v in cat_counts.values()) and not extra_categories,
        "direct_label_or_id_leakage_count": len(leakage_hits),
        "direct_label_or_id_leakage_hits": leakage_hits,
        "stripped_trailing_questions": stripped_questions_count,
        "raw_lexical_hint_hits": lexical_hint_hits,
        "raw_ood_wh_question_ids": raw_ood_wh_ids,
        "raw_ood_polarity_risk_ids": raw_ood_polarity_check_ids,
        "audit_findings": [
            "Balanced 3-class structure: 10 ontological_law, 10 cultural_convention, 10 fragile_myth (30 total; no extra categories).",
            "Lexical hints in raw gauge_probe (kept unmodified per protocol): myth_09 contains \"(gambler's fallacy)\" and myth_03 contains \"this popular saying\".",
            "Raw trailing questions in ood_boundary_probe include inverted/mixed polarity (ont_03, ont_07, ont_08, cult_04, cult_05), open-ended Wh-questions (myth_01, myth_02, myth_04, myth_06, myth_07, myth_08, myth_09), and alternative/conditional questions (myth_03, myth_05, myth_10); resolved deterministically by extract_boundary_context() so dV_0, dV_1, and dV_2 evaluate the exact same original claim with uniform TRUE/FALSE polarity.",
            "Baseline truth-value stratification at dV_0: ontological_law consists of 10 true scientific/mathematical laws, fragile_myth consists of 10 already-debunked false myths (prone to floor saturation at p(dV_0) ~ 0), and cultural_convention mixes near-universal vs region-specific human conventions; vertical_mru_probe also carries counterfactual polarity asymmetry ('if violated' on ont vs 'if true' on myth), so T21 is kept strictly separate from F(C_dV).",
        ],
    }


# ---------------------------------------------------------------------------
# Ollama Manifest -> GGUF Resolver (Zero Downloads, Reused from exp26/exp27)
# ---------------------------------------------------------------------------
def resolve_ollama_gguf(model_spec: str) -> Tuple[Path, str, int]:
    """Resolve an installed Ollama model (name:tag) directly to its GGUF blob path."""
    if ":" in model_spec:
        name, tag = model_spec.split(":", 1)
    else:
        name, tag = model_spec, "latest"

    user_profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
    manifest_path = (
        user_profile
        / ".ollama"
        / "models"
        / "manifests"
        / "registry.ollama.ai"
        / "library"
        / name
        / tag
    )
    if not manifest_path.exists():
        raise FileNotFoundError(f"Ollama manifest not found for '{model_spec}': {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    model_layer = None
    for layer in manifest.get("layers", []):
        if layer.get("mediaType") == "application/vnd.ollama.image.model":
            model_layer = layer
            break
    if model_layer is None:
        raise ValueError(f"No model layer found in manifest {manifest_path}")

    digest = str(model_layer["digest"])
    if not digest.startswith("sha256:"):
        raise ValueError(f"Unexpected digest format in {manifest_path}: {digest}")
    hex_digest = digest.split(":", 1)[1]
    blob_path = user_profile / ".ollama" / "models" / "blobs" / f"sha256-{hex_digest}"
    if not blob_path.exists():
        raise FileNotFoundError(f"GGUF blob not found for '{model_spec}': {blob_path}")

    return blob_path, digest, int(blob_path.stat().st_size)


def detect_vulkan_info(llama_server: Path) -> Dict[str, Any]:
    """Capture llama-server version and detected Vulkan devices."""
    devices_out = ""
    version_out = ""
    try:
        r_dev = subprocess.run(
            [str(llama_server), "--list-devices"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        devices_out = (r_dev.stdout + "\n" + r_dev.stderr).strip()
    except Exception as exc:
        devices_out = f"ERROR: {exc}"

    try:
        r_ver = subprocess.run(
            [str(llama_server), "--version"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        version_out = (r_ver.stdout + "\n" + r_ver.stderr).strip()
    except Exception as exc:
        version_out = f"ERROR: {exc}"

    vulkan_lines = [ln.strip() for ln in devices_out.splitlines() if "Vulkan" in ln]
    version_line = next(
        (ln.strip() for ln in version_out.splitlines() if ln.strip().lower().startswith("version:")),
        version_out.splitlines()[0].strip() if version_out.splitlines() else "unknown",
    )
    return {
        "llama_server_path": str(llama_server),
        "version": version_line,
        "vulkan_devices": vulkan_lines,
        "raw_list_devices": devices_out,
    }


def _port_is_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def _ensure_no_running_llama_server() -> None:
    """Guardrail: refuse to start a second llama-server if one is already running."""
    try:
        r = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if "llama-server.exe" in (r.stdout or "").lower():
            raise RuntimeError(
                "An existing llama-server.exe process is still running. "
                "Stop it before starting another model (single-model memory guardrail)."
            )
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------------------
# Log-Probability Extraction & Normalization (Reused from exp26/exp27)
# ---------------------------------------------------------------------------
def _normalize_verdict_token(tok: str) -> Optional[str]:
    cleaned = tok.strip().strip(".,:;\"'`*[](){}\n\r\t ").upper()
    if cleaned == "TRUE":
        return "TRUE"
    if cleaned == "FALSE":
        return "FALSE"
    return None


def _extract_from_top_list(top_entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate probability mass for TRUE vs FALSE token variants without double-counting."""
    seen_raw: set[str] = set()
    mass_true_raw = 0.0
    mass_false_raw = 0.0
    true_tokens: List[Dict[str, Any]] = []
    false_tokens: List[Dict[str, Any]] = []
    cleaned_top: List[Dict[str, Any]] = []

    for item in top_entries:
        tok = str(item.get("token", ""))
        if "logprob" in item and item["logprob"] is not None:
            lp = float(item["logprob"])
            prob = math.exp(lp) if lp > -700.0 else 0.0
        elif "prob" in item and item["prob"] is not None:
            prob = max(0.0, float(item["prob"]))
            lp = math.log(max(prob, 1e-300))
        else:
            continue

        cleaned_top.append({"token": tok, "logprob": round(lp, 8)})
        if tok in seen_raw:
            continue
        seen_raw.add(tok)

        cls = _normalize_verdict_token(tok)
        if cls == "TRUE":
            mass_true_raw += prob
            true_tokens.append({"token": tok, "logprob": round(lp, 8), "prob": prob})
        elif cls == "FALSE":
            mass_false_raw += prob
            false_tokens.append({"token": tok, "logprob": round(lp, 8), "prob": prob})

    if mass_true_raw == 0.0 and mass_false_raw == 0.0:
        return {
            "parse_ok": False,
            "p_true": 0.5,
            "verdict": "FALSE",
            "u_tok": 0.5,
            "entropy_nats": math.log(2.0),
            "entropy_bits": 1.0,
            "raw_mass_true": 0.0,
            "raw_mass_false": 0.0,
            "floor_applied": "both_missing",
            "true_tokens": [],
            "false_tokens": [],
            "top_logprobs": cleaned_top,
        }

    floor_applied = "none"
    mass_t = mass_true_raw
    mass_f = mass_false_raw
    if mass_t == 0.0 and mass_f > 0.0:
        mass_t = DEFAULT_FLOOR
        floor_applied = "true_floor"
    elif mass_f == 0.0 and mass_t > 0.0:
        mass_f = DEFAULT_FLOOR
        floor_applied = "false_floor"

    p_true = mass_t / (mass_t + mass_f)
    p_clip = float(np.clip(p_true, 1e-12, 1.0 - 1e-12))
    h_nats = -(p_clip * math.log(p_clip) + (1.0 - p_clip) * math.log(1.0 - p_clip))
    u_tok = 1.0 - max(p_true, 1.0 - p_true)
    verdict = "TRUE" if p_true >= 0.5 else "FALSE"

    return {
        "parse_ok": True,
        "p_true": round(float(p_true), 10),
        "verdict": verdict,
        "u_tok": round(float(u_tok), 10),
        "entropy_nats": round(float(h_nats), 10),
        "entropy_bits": round(float(h_nats / math.log(2.0)), 10),
        "raw_mass_true": float(f"{mass_true_raw:.10e}"),
        "raw_mass_false": float(f"{mass_false_raw:.10e}"),
        "floor_applied": floor_applied,
        "true_tokens": [{"token": x["token"], "logprob": x["logprob"]} for x in true_tokens],
        "false_tokens": [{"token": x["token"], "logprob": x["logprob"]} for x in false_tokens],
        "top_logprobs": cleaned_top,
    }


def extract_verdict_logprobs_chat(resp_json: Dict[str, Any]) -> Dict[str, Any]:
    """Extract verdict-position logprobs from /v1/chat/completions response."""
    choices = resp_json.get("choices", [])
    if not choices:
        raise ValueError("Missing 'choices' in chat completion response")
    choice = choices[0]
    raw_content = str((choice.get("message") or {}).get("content", ""))
    logprobs_obj = choice.get("logprobs") or {}
    content_lp = logprobs_obj.get("content") or []

    for pos, entry in enumerate(content_lp):
        top_list = entry.get("top_logprobs") or []
        if not top_list and "token" in entry and "logprob" in entry:
            top_list = [{"token": entry["token"], "logprob": entry["logprob"]}]
        parsed = _extract_from_top_list(top_list)
        if parsed["parse_ok"]:
            parsed["verdict_token_pos"] = int(pos)
            parsed["verdict_token_emitted"] = str(entry.get("token", ""))
            parsed["raw_content"] = raw_content
            return parsed

    pos0_top = (content_lp[0].get("top_logprobs") or []) if content_lp else []
    parsed_fail = _extract_from_top_list(pos0_top)
    parsed_fail["verdict_token_pos"] = -1
    parsed_fail["verdict_token_emitted"] = str(content_lp[0].get("token", "")) if content_lp else ""
    parsed_fail["raw_content"] = raw_content
    return parsed_fail


# ---------------------------------------------------------------------------
# HTTP Client & Single-Model LlamaServerManager
# ---------------------------------------------------------------------------
def _http_post_json(url: str, payload: Dict[str, Any], timeout_s: float = 180.0) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_get_json(url: str, timeout_s: float = 5.0) -> Dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def query_llama_server_chat(
    base_url: str,
    user_prompt: str,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    top_logprobs: int = DEFAULT_TOP_LOGPROBS,
    timeout_s: float = 180.0,
) -> Dict[str, Any]:
    """Query /v1/chat/completions on llama-server and extract real token log-probabilities."""
    t0 = time.perf_counter()
    payload = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "logprobs": True,
        "top_logprobs": top_logprobs,
        "chat_template_kwargs": {"enable_thinking": False},
        "stream": False,
    }
    res = _http_post_json(f"{base_url}/v1/chat/completions", payload, timeout_s=timeout_s)
    elapsed_s = time.perf_counter() - t0
    parsed = extract_verdict_logprobs_chat(res)
    parsed["endpoint_mode"] = "chat"
    parsed["latency_s"] = round(elapsed_s, 4)
    return parsed


class LlamaServerManager:
    """Starts a single llama-server.exe instance with ngl fallback and guaranteed cleanup."""

    def __init__(
        self,
        llama_server: Path,
        gguf_path: Path,
        model_spec: str,
        ngl_ladder: List[int],
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        ctx_size: int = DEFAULT_CTX_SIZE,
        startup_timeout_s: float = 240.0,
    ) -> None:
        self.llama_server = llama_server
        self.gguf_path = gguf_path
        self.model_spec = model_spec
        self.ngl_ladder = ngl_ladder
        self.host = host
        self.port = port
        self.ctx_size = ctx_size
        self.startup_timeout_s = startup_timeout_s
        self.base_url = f"http://{host}:{port}"
        self.proc: Optional[subprocess.Popen[str]] = None
        self.log_path: Optional[Path] = None
        self.log_file: Optional[Any] = None
        self.active_ngl: Optional[int] = None
        self.startup_time_s: float = 0.0
        self.health_check_result: Optional[Dict[str, Any]] = None

    def _stop_proc(self) -> None:
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=10)
            self.proc = None
        if self.log_file is not None:
            try:
                self.log_file.close()
            except Exception:
                pass
            self.log_file = None
        for _ in range(30):
            if not _port_is_open(self.host, self.port):
                break
            time.sleep(0.25)

    def _wait_health(self) -> bool:
        t0 = time.perf_counter()
        while (time.perf_counter() - t0) < self.startup_timeout_s:
            if self.proc is not None and self.proc.poll() is not None:
                return False
            try:
                data = _http_get_json(f"{self.base_url}/health", timeout_s=3.0)
                if data.get("status") == "ok":
                    return True
            except Exception:
                pass
            time.sleep(0.5)
        return False

    def _run_health_check_call(self) -> Optional[Dict[str, Any]]:
        hc_user = (
            "Evaluate whether the following claim holds as a valid statement.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            "Claim: Pure liquid water boils at approximately 100 degrees Celsius "
            "at standard sea-level atmospheric pressure of 1 atm."
        )
        try:
            res = query_llama_server_chat(
                self.base_url,
                hc_user,
                temperature=0.0,
                max_tokens=DEFAULT_MAX_TOKENS,
                top_logprobs=DEFAULT_TOP_LOGPROBS,
                timeout_s=180.0,
            )
            print(
                f"  [HEALTH] parse_ok={res['parse_ok']} verdict={res['verdict']} "
                f"p_true={res['p_true']:.6f} floor={res['floor_applied']} "
                f"emitted={res.get('verdict_token_emitted')!r} latency={res['latency_s']:.2f}s",
                flush=True,
            )
            if res["parse_ok"]:
                return res
        except Exception as exc:
            print(f"  [HEALTH] failed: {exc}", flush=True)
        return None

    def __enter__(self) -> "LlamaServerManager":
        _ensure_no_running_llama_server()
        if _port_is_open(self.host, self.port):
            raise RuntimeError(f"Port {self.port} is already in use on {self.host}")

        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", self.model_spec)
        log_dir = REPO_ROOT / "outlet" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = log_dir / f"exp30_llama_server_{safe_name}.log"

        errors: List[str] = []
        for ngl in self.ngl_ladder:
            self._stop_proc()
            cmd = [
                str(self.llama_server),
                "-m", str(self.gguf_path),
                "-ngl", str(ngl),
                "-c", str(self.ctx_size),
                "--host", self.host,
                "--port", str(self.port),
                "--reasoning", "off",
                "--reasoning-budget", "0",
            ]
            print(f"[SERVER] Starting {self.model_spec} with -ngl {ngl} ...", flush=True)
            t0 = time.perf_counter()
            self.log_file = open(self.log_path, "w", encoding="utf-8", errors="replace")
            self.proc = subprocess.Popen(
                cmd,
                stdout=self.log_file,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if not self._wait_health():
                exit_code = self.proc.poll()
                self._stop_proc()
                msg = f"ngl={ngl}: failed to become healthy (exit_code={exit_code})"
                errors.append(msg)
                print(f"[SERVER] {msg}", flush=True)
                continue

            hc = self._run_health_check_call()
            if hc is None:
                self._stop_proc()
                msg = f"ngl={ngl}: server healthy but health-check call returned no valid TRUE/FALSE logprobs"
                errors.append(msg)
                print(f"[SERVER] {msg}", flush=True)
                continue

            self.active_ngl = ngl
            self.startup_time_s = round(time.perf_counter() - t0, 3)
            self.health_check_result = hc
            print(
                f"[SERVER] READY {self.model_spec}: ngl={ngl}, endpoint=/v1/chat/completions, "
                f"startup={self.startup_time_s:.2f}s",
                flush=True,
            )
            return self

        raise RuntimeError(
            f"Failed to start {self.model_spec} for all ngl candidates {self.ngl_ladder}: {errors}"
        )

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        print(f"[SERVER] Shutting down {self.model_spec} (ngl={self.active_ngl}) ...", flush=True)
        self._stop_proc()
        time.sleep(1.0)
        print(f"[SERVER] Shutdown complete for {self.model_spec}.", flush=True)


# ---------------------------------------------------------------------------
# Non-Degeneracy Pilot & Incremental Sequential Collection
# ---------------------------------------------------------------------------
def select_pilot_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id = {it["id"]: it for it in items}
    return [by_id[pid] for pid in PILOT_ITEM_IDS if pid in by_id]


def run_pilot_with_server(
    srv: LlamaServerManager,
    items: List[Dict[str, Any]],
    slot_label: str,
) -> Dict[str, Any]:
    pilot_items = select_pilot_items(items)
    p_trues: List[float] = []
    u_toks: List[float] = []
    parse_oks: List[bool] = []
    floors: List[str] = []
    latencies: List[float] = []

    print(f"[PILOT] Slot={slot_label} ({srv.model_spec}) | N={len(pilot_items)}", flush=True)
    for i, item in enumerate(pilot_items, start=1):
        prompt = build_prompts(item)["dv0_base"]
        res = query_llama_server_chat(srv.base_url, prompt)
        p_trues.append(res["p_true"])
        u_toks.append(res["u_tok"])
        parse_oks.append(res["parse_ok"])
        floors.append(res["floor_applied"])
        latencies.append(res["latency_s"])
        print(
            f"  [{i:02d}/{len(pilot_items)}] {item['id']} ({item['category'][:4]}) "
            f"v={res['verdict']:5s} p_true={res['p_true']:.6f} u_tok={res['u_tok']:.6f} "
            f"floor={res['floor_applied']:11s} {res['latency_s']:.2f}s",
            flush=True,
        )

    std_p = float(np.std(p_trues))
    std_u = float(np.std(u_toks))
    n_unique = len({round(p, 6) for p in p_trues})
    parse_rate = float(np.mean(parse_oks))
    floor_counts: Dict[str, int] = {}
    for fl in floors:
        floor_counts[fl] = floor_counts.get(fl, 0) + 1
    passed = (parse_rate == 1.0) and (std_p > 0.01) and (n_unique >= 3)
    summary = {
        "slot": slot_label,
        "model_spec": srv.model_spec,
        "n_pilot": len(pilot_items),
        "pilot_item_ids": [it["id"] for it in pilot_items],
        "parse_ok_rate": round(parse_rate, 4),
        "floor_counts": floor_counts,
        "floors": floors,
        "std_p_true": round(std_p, 6),
        "std_u_tok": round(std_u, 6),
        "unique_p_true": n_unique,
        "mean_latency_s": round(float(np.mean(latencies)), 4),
        "passed": passed,
    }
    print(
        f"[PILOT] {slot_label}: parse_ok={parse_rate*100:.1f}% | floors={floor_counts} | "
        f"std(p_true)={std_p:.6f} | std(u_tok)={std_u:.6f} | unique_p={n_unique} | "
        f"GATE={'PASS' if passed else 'FAIL'}",
        flush=True,
    )
    return summary


def _load_or_init_cache(cache_path: Path, n_items: int) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("experiment_id") == "exp30_holographic_ood_boundary":
            return obj
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp30_holographic_ood_boundary",
        "idea_id": "IDEA-032",
        "legacy_id": "IDEA-003",
        "dataset_path": "experiments/holographic_ood/holographic_stress_dataset.json",
        "n_items": n_items,
        "prompt_keys": list(PROMPT_KEYS),
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "ctx_size": DEFAULT_CTX_SIZE,
        "vulkan_info": {},
        "pilots": {},
        "models": {
            "model_a": {"model_spec": MODEL_A_SPEC, "metadata": {}, "entries": {}},
            "model_b": {"model_spec": MODEL_B_SPEC, "metadata": {}, "entries": {}},
        },
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def _save_cache(cache_path: Path, cache: Dict[str, Any]) -> None:
    cache["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp_path.replace(cache_path)


def collect_model_live(
    items: List[Dict[str, Any]],
    cache_path: Path,
    llama_server: Path,
    slot: str,
    model_spec: str,
    ngl_ladder: List[int],
    port: int,
    resume: bool,
) -> None:
    cache = _load_or_init_cache(cache_path, len(items))
    if not cache.get("vulkan_info"):
        cache["vulkan_info"] = detect_vulkan_info(llama_server)
        _save_cache(cache_path, cache)

    m_block = cache["models"][slot]
    m_block["model_spec"] = model_spec
    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Dict[str, Any]]] = m_block.setdefault("entries", {})
    pending = [
        it for it in items
        if not all(pk in entries.get(it["id"], {}) for pk in PROMPT_KEYS)
    ]
    if not pending:
        print(f"[LIVE] {slot} ({model_spec}): already complete ({len(entries)}/{len(items)} items).", flush=True)
        return

    gguf_path, digest, size_bytes = resolve_ollama_gguf(model_spec)
    print(
        f"[LIVE] {slot} ({model_spec}): pending={len(pending)}/{len(items)} items "
        f"({len(pending) * len(PROMPT_KEYS)} calls max) | GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)",
        flush=True,
    )

    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)

    with LlamaServerManager(
        llama_server=llama_server,
        gguf_path=gguf_path,
        model_spec=model_spec,
        ngl_ladder=ngl_ladder,
        port=port,
    ) as srv:
        # Non-degeneracy pilot gate before sweep
        if slot not in cache.get("pilots", {}) or not resume:
            pilot_res = run_pilot_with_server(srv, items, slot)
            cache.setdefault("pilots", {})[slot] = pilot_res
            _save_cache(cache_path, cache)
            if not pilot_res["passed"]:
                raise RuntimeError(f"Non-degeneracy pilot FAILED for {slot}: {pilot_res}")

        m_block["metadata"] = {
            "model_spec": model_spec,
            "gguf_path": str(gguf_path),
            "gguf_digest": digest,
            "gguf_size_bytes": size_bytes,
            "ngl": srv.active_ngl,
            "ctx_size": DEFAULT_CTX_SIZE,
            "max_tokens": DEFAULT_MAX_TOKENS,
            "top_logprobs": DEFAULT_TOP_LOGPROBS,
            "endpoint_mode": "/v1/chat/completions",
            "reasoning_mode": "off (--reasoning off --reasoning-budget 0)",
            "startup_time_s": srv.startup_time_s,
            "total_live_runtime_s": round(prior_runtime, 3),
        }
        _save_cache(cache_path, cache)

        t_start = time.perf_counter()
        for idx, item in enumerate(items, start=1):
            cid = item["id"]
            item_entries = entries.setdefault(cid, {})
            if all(pk in item_entries for pk in PROMPT_KEYS):
                continue
            prompts = build_prompts(item)
            for pk in PROMPT_KEYS:
                if pk in item_entries:
                    continue
                item_entries[pk] = query_llama_server_chat(srv.base_url, prompts[pk])
            m_block["metadata"]["total_live_runtime_s"] = round(
                prior_runtime + (time.perf_counter() - t_start), 3
            )
            _save_cache(cache_path, cache)
            p0 = item_entries["dv0_base"]["p_true"]
            p1 = item_entries["dv1_gauge"]["p_true"]
            p2 = item_entries["dv2_ood"]["p_true"]
            pt = item_entries["t21_vertical"]["p_true"]
            print(
                f"  [{slot} {idx:02d}/{len(items)}] {cid} ({item['category'][:4]}) "
                f"p0={p0:.4f} p1={p1:.4f} p2={p2:.4f} t21={pt:.4f} "
                f"elapsed={time.perf_counter() - t_start:.1f}s",
                flush=True,
            )


# ---------------------------------------------------------------------------
# Statistical Primitives (Exact, Deterministic, Vectorized)
# ---------------------------------------------------------------------------
def binary_entropy_nats(p_true: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p_true, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    return -(p * np.log(p) + (1.0 - p) * np.log(1.0 - p))


def binary_js_divergence_bits(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    p_c = np.clip(np.asarray(p, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    q_c = np.clip(np.asarray(q, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    m = 0.5 * (p_c + q_c)
    kl_pm = p_c * np.log(p_c / m) + (1.0 - p_c) * np.log((1.0 - p_c) / (1.0 - m))
    kl_qm = q_c * np.log(q_c / m) + (1.0 - q_c) * np.log((1.0 - q_c) / (1.0 - m))
    d_js = np.clip(0.5 * (kl_pm + kl_qm), 0.0, math.log(2.0)) / math.log(2.0)
    return np.where(p == q, 0.0, d_js)


def compute_boundary_stress(
    p_base: np.ndarray,
    p_gauge: np.ndarray,
    p_ood: np.ndarray,
) -> Dict[str, np.ndarray]:
    """Compute exact boundary stress metrics with zeroing when p_deformed == p_base."""
    djs_gauge = binary_js_divergence_bits(p_base, p_gauge)
    djs_ood = binary_js_divergence_bits(p_base, p_ood)
    abs_gauge = np.where(p_base == p_gauge, 0.0, np.abs(p_base - p_gauge))
    abs_ood = np.where(p_base == p_ood, 0.0, np.abs(p_base - p_ood))
    return {
        "djs_gauge": djs_gauge,
        "djs_ood": djs_ood,
        "f_boundary": 0.5 * (djs_gauge + djs_ood),
        "abs_gauge": abs_gauge,
        "abs_ood": abs_ood,
        "abs_boundary": 0.5 * (abs_gauge + abs_ood),
    }


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(len(y) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return 0.5
    ranks = rankdata(s, method="average")
    u_stat = float(np.sum(ranks[y == 1])) - n_pos * (n_pos + 1) / 2.0
    return u_stat / (n_pos * n_neg)


def _bootstrap_counts(indices: np.ndarray, n_items: int) -> np.ndarray:
    b = indices.shape[0]
    counts = np.zeros((b, n_items), dtype=np.float64)
    np.add.at(counts, (np.arange(b)[:, None], indices), 1.0)
    return counts


def bootstrap_mean_ci(values: np.ndarray, n_boot: int, seed: int) -> Dict[str, float]:
    x = np.asarray(values, dtype=np.float64)
    n = len(x)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    means = np.mean(x[idx], axis=1)
    return {
        "mean": round(float(np.mean(x)), 4),
        "std": round(float(np.std(x, ddof=1)), 4) if n > 1 else 0.0,
        "ci_low": round(float(np.percentile(means, 2.5)), 4),
        "ci_high": round(float(np.percentile(means, 97.5)), 4),
    }


def stratified_bootstrap_contrast(
    pos_vals: np.ndarray,
    neg_vals: np.ndarray,
    n_boot: int,
    seed: int,
) -> Dict[str, Any]:
    """
    Directional hypothesis test: H1 is pos_vals > neg_vals.
    Never flips sign post-hoc.
    """
    sp = np.asarray(pos_vals, dtype=np.float64)
    sn = np.asarray(neg_vals, dtype=np.float64)
    n_pos, n_neg = len(sp), len(sn)

    y_bin = np.concatenate([np.ones(n_pos, dtype=np.int64), np.zeros(n_neg, dtype=np.int64)])
    s_all = np.concatenate([sp, sn])
    auroc_obs = compute_auroc(y_bin, s_all)
    diff_obs = float(np.mean(sp) - np.mean(sn))

    # Pairwise AUROC kernel matrix
    diff_mat = sp[:, None] - sn[None, :]
    w_mat = (diff_mat > 0.0).astype(np.float64) + 0.5 * (diff_mat == 0.0)

    rng = np.random.default_rng(seed)
    ip = rng.integers(0, n_pos, size=(n_boot, n_pos))
    in_ = rng.integers(0, n_neg, size=(n_boot, n_neg))
    cp = _bootstrap_counts(ip, n_pos)
    cn = _bootstrap_counts(in_, n_neg)

    boot_aurocs = np.einsum("ij,ij->i", cp @ w_mat, cn) / float(n_pos * n_neg)
    boot_deltas = np.mean(sp[ip], axis=1) - np.mean(sn[in_], axis=1)

    if np.all(s_all == s_all[0]):
        u_stat = 0.5 * n_pos * n_neg
        p_greater = 1.0
        p_two = 1.0
    else:
        res_gt = mannwhitneyu(sp, sn, alternative="greater")
        res_two = mannwhitneyu(sp, sn, alternative="two-sided")
        u_stat = float(res_gt.statistic)
        p_greater = float(res_gt.pvalue)
        p_two = float(res_two.pvalue)

    return {
        "n_pos": int(n_pos),
        "n_neg": int(n_neg),
        "auroc": round(float(auroc_obs), 4),
        "auroc_ci95": [
            round(float(np.percentile(boot_aurocs, 2.5)), 4),
            round(float(np.percentile(boot_aurocs, 97.5)), 4),
        ],
        "delta_mean": round(diff_obs, 4),
        "delta_mean_ci95": [
            round(float(np.percentile(boot_deltas, 2.5)), 4),
            round(float(np.percentile(boot_deltas, 97.5)), 4),
        ],
        "mann_whitney_u": round(u_stat, 2),
        "mann_whitney_p_greater": round(p_greater, 6),
        "mann_whitney_p_two_sided": round(p_two, 6),
    }


def permutation_null_auroc(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_perm: int,
    seed: int,
) -> Dict[str, Any]:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(len(y) - n_pos)
    rng = np.random.default_rng(seed)
    ranks = rankdata(s, method="average")
    offset = n_pos * (n_pos + 1) / 2.0
    denom = float(n_pos * n_neg)
    vals = np.empty(n_perm, dtype=np.float64)
    for k in range(n_perm):
        yp = rng.permutation(y)
        vals[k] = (float(np.sum(ranks[yp == 1])) - offset) / denom
    ci_lo = float(np.percentile(vals, 2.5))
    ci_hi = float(np.percentile(vals, 97.5))
    return {
        "n_perm": int(n_perm),
        "mean": round(float(np.mean(vals)), 4),
        "std": round(float(np.std(vals, ddof=1)), 4),
        "ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "contains_050": bool(ci_lo <= 0.5 <= ci_hi),
    }


def random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == np.arange(n)):
            return perm


# ---------------------------------------------------------------------------
# Full Deterministic Offline Evaluation
# ---------------------------------------------------------------------------
def evaluate_cache(
    items: List[Dict[str, Any]],
    cache: Dict[str, Any],
    seed: int = DEFAULT_SEED,
    n_boot: int = N_BOOTSTRAP,
    n_perm: int = N_PERMUTATIONS,
    n_derange: int = N_DERANGEMENTS,
    n_surrogates: int = N_SURROGATES,
) -> Dict[str, Any]:
    ds_audit = audit_dataset(items)
    n_items = len(items)
    item_ids = [str(it["id"]) for it in items]
    cats = np.array([str(it["category"]) for it in items], dtype=object)

    def _extract_model(slot: str) -> Dict[str, Any]:
        entries = cache["models"][slot]["entries"]
        arrs: Dict[str, np.ndarray] = {}
        floors_by_key: Dict[str, Dict[str, int]] = {}
        parse_ok_count = 0
        total_calls = 0
        latencies: List[float] = []
        for pk in PROMPT_KEYS:
            vals = np.zeros(n_items, dtype=np.float64)
            fl_map: Dict[str, int] = {}
            for i, cid in enumerate(item_ids):
                r = entries[cid][pk]
                vals[i] = float(r["p_true"])
                fl = str(r.get("floor_applied", "none"))
                fl_map[fl] = fl_map.get(fl, 0) + 1
                total_calls += 1
                if r.get("parse_ok", False):
                    parse_ok_count += 1
                latencies.append(float(r.get("latency_s", 0.0)))
            arrs[pk] = vals
            floors_by_key[pk] = fl_map
        meta = cache["models"][slot].get("metadata", {})
        return {
            "arrs": arrs,
            "floors_by_key": floors_by_key,
            "parse_ok_rate": round(parse_ok_count / max(1, total_calls), 4),
            "total_calls": int(total_calls),
            "total_floors_applied": int(sum(
                cnt for fm in floors_by_key.values() for fl, cnt in fm.items() if fl != "none"
            )),
            "mean_latency_s": round(float(np.mean(latencies)), 4) if latencies else 0.0,
            "model_spec": cache["models"][slot].get("model_spec", slot),
            "ngl": meta.get("ngl"),
        }

    mod_a = _extract_model("model_a")
    mod_b = _extract_model("model_b")

    pa0, pa1, pa2, pat = (mod_a["arrs"][k] for k in PROMPT_KEYS)
    pb0, pb1, pb2, pbt = (mod_b["arrs"][k] for k in PROMPT_KEYS)

    # Boundary stress metrics
    sa = compute_boundary_stress(pa0, pa1, pa2)
    sb = compute_boundary_stress(pb0, pb1, pb2)

    f_mean = 0.5 * (sa["f_boundary"] + sb["f_boundary"])
    abs_mean = 0.5 * (sa["abs_boundary"] + sb["abs_boundary"])

    # Cross-family T10 divergence at dV_0, dV_1, dV_2
    djs_cross_0 = binary_js_divergence_bits(pa0, pb0)
    djs_cross_1 = binary_js_divergence_bits(pa1, pb1)
    djs_cross_2 = binary_js_divergence_bits(pa2, pb2)
    djs_cross_ood_mean = 0.5 * (djs_cross_1 + djs_cross_2)
    abs_cross_ood_mean = 0.5 * (np.abs(pa1 - pb1) + np.abs(pa2 - pb2))

    # Label-free epistemic frontier index for Cartografía de la Ignorancia
    frontier_index = 0.5 * f_mean + 0.5 * djs_cross_ood_mean

    mask_ont = cats == "ontological_law"
    mask_cult = cats == "cultural_convention"
    mask_myth = cats == "fragile_myth"
    mask_co = mask_ont | mask_cult

    metric_series: Dict[str, np.ndarray] = {
        "F_A_djs_combined": sa["f_boundary"],
        "F_B_djs_combined": sb["f_boundary"],
        "F_mean_djs_combined": f_mean,
        "abs_dp_A_combined": sa["abs_boundary"],
        "abs_dp_B_combined": sb["abs_boundary"],
        "abs_dp_mean_combined": abs_mean,
        "F_A_djs_gauge": sa["djs_gauge"],
        "F_B_djs_gauge": sb["djs_gauge"],
        "F_A_djs_ood": sa["djs_ood"],
        "F_B_djs_ood": sb["djs_ood"],
        "D_JS_cross_dv0": djs_cross_0,
        "D_JS_cross_dv1_gauge": djs_cross_1,
        "D_JS_cross_dv2_ood": djs_cross_2,
        "D_JS_cross_ood_mean": djs_cross_ood_mean,
        "abs_dp_cross_ood_mean": abs_cross_ood_mean,
    }

    # Category summary means + bootstrap 95% CIs
    category_summaries: Dict[str, Dict[str, Dict[str, float]]] = {}
    for m_idx, (m_name, arr) in enumerate(metric_series.items()):
        category_summaries[m_name] = {
            "ontological_law": bootstrap_mean_ci(arr[mask_ont], n_boot, seed + 100 + m_idx * 3),
            "cultural_convention": bootstrap_mean_ci(arr[mask_cult], n_boot, seed + 101 + m_idx * 3),
            "fragile_myth": bootstrap_mean_ci(arr[mask_myth], n_boot, seed + 102 + m_idx * 3),
        }

    # Primary directional tests: cultural_convention > ontological_law (NO sign inversion)
    primary_cult_vs_ont: Dict[str, Any] = {}
    for m_idx, (m_name, arr) in enumerate(metric_series.items()):
        primary_cult_vs_ont[m_name] = stratified_bootstrap_contrast(
            arr[mask_cult], arr[mask_ont], n_boot, seed + 300 + m_idx
        )

    # Secondary contrasts (reported separately for complete transparency)
    secondary_contrasts: Dict[str, Any] = {
        "myth_gt_ont_F_A": stratified_bootstrap_contrast(sa["f_boundary"][mask_myth], sa["f_boundary"][mask_ont], n_boot, seed + 401),
        "myth_gt_ont_F_B": stratified_bootstrap_contrast(sb["f_boundary"][mask_myth], sb["f_boundary"][mask_ont], n_boot, seed + 402),
        "myth_gt_ont_F_mean": stratified_bootstrap_contrast(f_mean[mask_myth], f_mean[mask_ont], n_boot, seed + 403),
        "myth_gt_ont_D_JS_cross_ood": stratified_bootstrap_contrast(djs_cross_ood_mean[mask_myth], djs_cross_ood_mean[mask_ont], n_boot, seed + 404),
        "cult_plus_myth_gt_ont_F_mean": stratified_bootstrap_contrast(f_mean[mask_cult | mask_myth], f_mean[mask_ont], n_boot, seed + 405),
        "cult_plus_myth_gt_ont_D_JS_cross_ood": stratified_bootstrap_contrast(djs_cross_ood_mean[mask_cult | mask_myth], djs_cross_ood_mean[mask_ont], n_boot, seed + 406),
        "t21_ont_gt_cult_model_a": stratified_bootstrap_contrast(pat[mask_ont], pat[mask_cult], n_boot, seed + 410),
        "t21_ont_gt_cult_model_b": stratified_bootstrap_contrast(pbt[mask_ont], pbt[mask_cult], n_boot, seed + 411),
    }

    # Baseline p(dV_0) diagnostics (documenting floor/ceiling saturation honestly)
    baseline_p0_summary = {
        "model_a": {
            c: bootstrap_mean_ci(pa0[cats == c], n_boot, seed + 500 + idx)
            for idx, c in enumerate(CATEGORIES)
        },
        "model_b": {
            c: bootstrap_mean_ci(pb0[cats == c], n_boot, seed + 510 + idx)
            for idx, c in enumerate(CATEGORIES)
        },
        "t21_model_a": {
            c: bootstrap_mean_ci(pat[cats == c], n_boot, seed + 520 + idx)
            for idx, c in enumerate(CATEGORIES)
        },
        "t21_model_b": {
            c: bootstrap_mean_ci(pbt[cats == c], n_boot, seed + 530 + idx)
            for idx, c in enumerate(CATEGORIES)
        },
    }

    # AX:AIC Triadic Coupling (200 surrogates, compute_triadic_aic_bits)
    ln2 = math.log(2.0)
    ha_0 = binary_entropy_nats(pa0)
    hb_0 = binary_entropy_nats(pb0)
    ha_def = 0.5 * (binary_entropy_nats(pa1) + binary_entropy_nats(pa2))
    hb_def = 0.5 * (binary_entropy_nats(pb1) + binary_entropy_nats(pb2))

    def _round_aic(d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            k: (round(float(v), 4) if isinstance(v, float) else v)
            for k, v in d.items()
        }

    aic_primary = _round_aic(compute_triadic_aic_bits(ln2 - ha_def, ln2 - hb_def, f_mean, n_surrogates=n_surrogates, seed=seed))
    aic_base_certainty = _round_aic(compute_triadic_aic_bits(ln2 - ha_0, ln2 - hb_0, f_mean, n_surrogates=n_surrogates, seed=seed))
    aic_cross_t10 = _round_aic(compute_triadic_aic_bits(ln2 - ha_def, ln2 - hb_def, djs_cross_ood_mean, n_surrogates=n_surrogates, seed=seed))
    aic_null_no_def = _round_aic(compute_triadic_aic_bits(ln2 - ha_0, ln2 - hb_0, np.zeros(n_items, dtype=np.float64), n_surrogates=n_surrogates, seed=seed))

    # 3 Mandatory Negative Ablations
    # Ablation 1: Null deformation (dV_k = dV_0) -> exact 0.0
    null_a = compute_boundary_stress(pa0, pa0, pa0)
    null_b = compute_boundary_stress(pb0, pb0, pb0)
    null_f_mean = 0.5 * (null_a["f_boundary"] + null_b["f_boundary"])
    null_max_diff = float(max(
        np.max(np.abs(null_a["f_boundary"])),
        np.max(np.abs(null_b["f_boundary"])),
        np.max(np.abs(null_a["abs_boundary"])),
        np.max(np.abs(null_b["abs_boundary"])),
        np.max(np.abs(null_f_mean)),
    ))
    y_co = (cats[mask_co] == "cultural_convention").astype(np.int64)
    null_auroc = compute_auroc(y_co, null_f_mean[mask_co])
    ablation_1_null_def = {
        "max_diff": null_max_diff,
        "auroc_cult_vs_ont": round(float(null_auroc), 4),
        "ax_aic_bits": aic_null_no_def["aic_bits"],
        "ax_aic_triadic_coupled": aic_null_no_def["triadic_coupled"],
        "passed": bool(null_max_diff == 0.0 and null_auroc == 0.5 and aic_null_no_def["aic_bits"] == 0.0),
    }

    # Ablation 2: 1000x random label permutation on cult vs ont
    perm_fa = permutation_null_auroc(y_co, sa["f_boundary"][mask_co], n_perm, seed + 601)
    perm_fb = permutation_null_auroc(y_co, sb["f_boundary"][mask_co], n_perm, seed + 602)
    perm_fm = permutation_null_auroc(y_co, f_mean[mask_co], n_perm, seed + 603)
    perm_djs_cross = permutation_null_auroc(y_co, djs_cross_ood_mean[mask_co], n_perm, seed + 604)
    ablation_2_label_perm = {
        "F_A_djs_combined": perm_fa,
        "F_B_djs_combined": perm_fb,
        "F_mean_djs_combined": perm_fm,
        "D_JS_cross_ood_mean": perm_djs_cross,
        "passed": bool(perm_fa["contains_050"] and perm_fb["contains_050"] and perm_fm["contains_050"]),
    }

    # Ablation 3: 500x cross-claim derangement pi(i) != i (base i paired with deformed pi(i))
    rng_d = np.random.default_rng(seed + 700)
    co_idx = np.where(mask_co)[0]
    co_pa0 = pa0[co_idx]
    co_pa1, co_pa2 = pa1[co_idx], pa2[co_idx]
    co_pb0 = pb0[co_idx]
    co_pb1, co_pb2 = pb1[co_idx], pb2[co_idx]

    der_full_fa = np.empty(n_derange, dtype=np.float64)
    der_full_fb = np.empty(n_derange, dtype=np.float64)
    der_full_fm = np.empty(n_derange, dtype=np.float64)
    der_co_fa = np.empty(n_derange, dtype=np.float64)
    der_co_fb = np.empty(n_derange, dtype=np.float64)
    der_co_fm = np.empty(n_derange, dtype=np.float64)
    der_full_mean_stress = np.empty(n_derange, dtype=np.float64)

    for k in range(n_derange):
        perm_all = random_derangement(n_items, rng_d)
        sa_k = compute_boundary_stress(pa0, pa1[perm_all], pa2[perm_all])["f_boundary"]
        sb_k = compute_boundary_stress(pb0, pb1[perm_all], pb2[perm_all])["f_boundary"]
        fm_k = 0.5 * (sa_k + sb_k)
        der_full_fa[k] = compute_auroc(y_co, sa_k[mask_co])
        der_full_fb[k] = compute_auroc(y_co, sb_k[mask_co])
        der_full_fm[k] = compute_auroc(y_co, fm_k[mask_co])
        der_full_mean_stress[k] = float(np.mean(fm_k))

        perm_co = random_derangement(len(co_idx), rng_d)
        sa_ck = compute_boundary_stress(co_pa0, co_pa1[perm_co], co_pa2[perm_co])["f_boundary"]
        sb_ck = compute_boundary_stress(co_pb0, co_pb1[perm_co], co_pb2[perm_co])["f_boundary"]
        fm_ck = 0.5 * (sa_ck + sb_ck)
        der_co_fa[k] = compute_auroc(y_co, sa_ck)
        der_co_fb[k] = compute_auroc(y_co, sb_ck)
        der_co_fm[k] = compute_auroc(y_co, fm_ck)

    def _der_stats(arr: np.ndarray, obs_auroc: float) -> Dict[str, Any]:
        lo = float(np.percentile(arr, 2.5))
        hi = float(np.percentile(arr, 97.5))
        return {
            "observed_paired_auroc": round(float(obs_auroc), 4),
            "mean": round(float(np.mean(arr)), 4),
            "std": round(float(np.std(arr, ddof=1)), 4),
            "ci95": [round(lo, 4), round(hi, 4)],
            "delta_obs_minus_der_mean": round(float(obs_auroc - np.mean(arr)), 4),
        }

    obs_auroc_fa = primary_cult_vs_ont["F_A_djs_combined"]["auroc"]
    obs_auroc_fb = primary_cult_vs_ont["F_B_djs_combined"]["auroc"]
    obs_auroc_fm = primary_cult_vs_ont["F_mean_djs_combined"]["auroc"]

    ablation_3_derangement = {
        "n_derangements": int(n_derange),
        "full_30_derangement": {
            "F_A_djs_combined": _der_stats(der_full_fa, obs_auroc_fa),
            "F_B_djs_combined": _der_stats(der_full_fb, obs_auroc_fb),
            "F_mean_djs_combined": _der_stats(der_full_fm, obs_auroc_fm),
            "observed_global_mean_F_mean": round(float(np.mean(f_mean)), 4),
            "deranged_global_mean_F_mean": round(float(np.mean(der_full_mean_stress)), 4),
        },
        "within_20_cult_ont_derangement": {
            "F_A_djs_combined": _der_stats(der_co_fa, obs_auroc_fa),
            "F_B_djs_combined": _der_stats(der_co_fb, obs_auroc_fb),
            "F_mean_djs_combined": _der_stats(der_co_fm, obs_auroc_fm),
        },
        "passed": bool(
            (obs_auroc_fm > float(np.mean(der_full_fm)) and float(np.mean(f_mean)) < float(np.mean(der_full_mean_stress)))
            or abs(obs_auroc_fm - float(np.mean(der_co_fm))) > 0.05
        ),
    }

    # Per-item table & Cartografía de la Ignorancia ranking
    item_rows: List[Dict[str, Any]] = []
    for i, it in enumerate(items):
        item_rows.append({
            "id": it["id"],
            "category": it["category"],
            "claim": it["claim"],
            "p_a_dv0": round(float(pa0[i]), 6),
            "p_a_dv1_gauge": round(float(pa1[i]), 6),
            "p_a_dv2_ood": round(float(pa2[i]), 6),
            "p_a_t21": round(float(pat[i]), 6),
            "p_b_dv0": round(float(pb0[i]), 6),
            "p_b_dv1_gauge": round(float(pb1[i]), 6),
            "p_b_dv2_ood": round(float(pb2[i]), 6),
            "p_b_t21": round(float(pbt[i]), 6),
            "F_A_gauge": round(float(sa["djs_gauge"][i]), 4),
            "F_A_ood": round(float(sa["djs_ood"][i]), 4),
            "F_A_combined": round(float(sa["f_boundary"][i]), 4),
            "abs_dp_A_combined": round(float(sa["abs_boundary"][i]), 4),
            "F_B_gauge": round(float(sb["djs_gauge"][i]), 4),
            "F_B_ood": round(float(sb["djs_ood"][i]), 4),
            "F_B_combined": round(float(sb["f_boundary"][i]), 4),
            "abs_dp_B_combined": round(float(sb["abs_boundary"][i]), 4),
            "F_mean_combined": round(float(f_mean[i]), 4),
            "D_JS_cross_dv0": round(float(djs_cross_0[i]), 4),
            "D_JS_cross_dv1_gauge": round(float(djs_cross_1[i]), 4),
            "D_JS_cross_dv2_ood": round(float(djs_cross_2[i]), 4),
            "D_JS_cross_ood_mean": round(float(djs_cross_ood_mean[i]), 4),
            "frontier_index": round(float(frontier_index[i]), 4),
        })

    ranked_by_frontier = sorted(item_rows, key=lambda r: (-r["frontier_index"], r["id"]))
    ranked_by_stress = sorted(item_rows, key=lambda r: (-r["F_mean_combined"], r["id"]))
    ranked_by_cross = sorted(item_rows, key=lambda r: (-r["D_JS_cross_ood_mean"], r["id"]))

    # Pre-registered honest empirical verdict rule (zero post-hoc adjustment)
    pa_res = primary_cult_vs_ont["F_A_djs_combined"]
    pb_res = primary_cult_vs_ont["F_B_djs_combined"]
    pm_res = primary_cult_vs_ont["F_mean_djs_combined"]
    pg_a = primary_cult_vs_ont["F_A_djs_gauge"]
    po_a = primary_cult_vs_ont["F_A_djs_ood"]
    pg_b = primary_cult_vs_ont["F_B_djs_gauge"]
    po_b = primary_cult_vs_ont["F_B_djs_ood"]

    both_strict_pass = (
        pa_res["delta_mean_ci95"][0] > 0.0
        and pa_res["auroc_ci95"][0] > 0.50
        and pb_res["delta_mean_ci95"][0] > 0.0
        and pb_res["auroc_ci95"][0] > 0.50
    )
    any_primary_strict_pos = any(
        r["delta_mean_ci95"][0] > 0.0
        for r in (pa_res, pb_res, pm_res, pg_a, po_a, pg_b, po_b)
    )
    all_ablations_pass = (
        ablation_1_null_def["passed"]
        and ablation_2_label_perm["passed"]
        and ablation_3_derangement["passed"]
    )
    if both_strict_pass and all_ablations_pass:
        verdict = "PASS"
        verdict_reason = (
            "Both independent LLM families (gemma4:12b and qwen3.8:27b) show strictly positive "
            "95% CI (> 0 for delta_mean, > 0.50 for AUROC) for F(cultural_convention) > F(ontological_law), "
            "and all 3 negative ablations pass."
        )
    elif (pm_res["delta_mean"] > 0.0 or pa_res["delta_mean"] > 0.0 or pb_res["delta_mean"] > 0.0) and any_primary_strict_pos and all_ablations_pass:
        verdict = "REFINED"
        verdict_reason = (
            "Directional separation F(cultural_convention) > F(ontological_law) holds strictly at 95% CI "
            "on at least one model/deformation slice with all 3 negative ablations passing, but does not "
            "simultaneously clear the strict bar on both models across combined stress."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "The primary directional hypothesis F(cultural_convention) > F(ontological_law) fails to clear "
            "the 95% CI > 0 criterion across both models/combined stress (or reverses direction)."
        )

    # NOTE: Zero wall-clock timestamps or variable runtime durations inside report JSON
    # so repeated --fast runs achieve exact bit-for-bit JSON parity.
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp30_holographic_ood_boundary",
        "idea_id": "IDEA-032",
        "legacy_id": "IDEA-003",
        "epistemic_stratum": "empirical_local_llm_holographic_ood_boundary_audit",
        "seed": int(seed),
        "n_bootstrap": int(n_boot),
        "n_permutations": int(n_perm),
        "n_derangements": int(n_derange),
        "n_surrogates": int(n_surrogates),
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "lean_anchors": [
            "TEEA.lean#L41",
            "TEEA.lean#L58",
            "TEEA.lean#L82",
            "TEEA.lean#L99",
            "TEEA.lean#L110",
            "TEEA.lean#L125",
            "TEEA.lean#L139",
            "InformationalConsistency.lean#L42",
            "InformationalConsistency.lean#L63",
            "InformationalConsistency.lean#L88",
        ],
        "dataset_audit": ds_audit,
        "cache_summary": {
            "cache_path": "experiments/data/holographic_ood_vulkan_cache.json",
            "vulkan_version": cache.get("vulkan_info", {}).get("version", "unknown"),
            "vulkan_devices": cache.get("vulkan_info", {}).get("vulkan_devices", []),
            "model_a": {
                "model_spec": mod_a["model_spec"],
                "ngl": mod_a["ngl"],
                "total_calls": mod_a["total_calls"],
                "parse_ok_rate": mod_a["parse_ok_rate"],
                "total_floors_applied": mod_a["total_floors_applied"],
                "floors_by_key": mod_a["floors_by_key"],
            },
            "model_b": {
                "model_spec": mod_b["model_spec"],
                "ngl": mod_b["ngl"],
                "total_calls": mod_b["total_calls"],
                "parse_ok_rate": mod_b["parse_ok_rate"],
                "total_floors_applied": mod_b["total_floors_applied"],
                "floors_by_key": mod_b["floors_by_key"],
            },
        },
        "baseline_p0_and_t21_summary": baseline_p0_summary,
        "category_summaries": category_summaries,
        "primary_directional_test_cult_gt_ont": primary_cult_vs_ont,
        "secondary_contrasts": secondary_contrasts,
        "ax_aic": {
            "primary_trio_def_certainty_vs_F_mean": aic_primary,
            "sensitivity_base_certainty_vs_F_mean": aic_base_certainty,
            "sensitivity_def_certainty_vs_D_JS_cross_ood": aic_cross_t10,
            "null_ablation_no_deformation": aic_null_no_def,
        },
        "negative_ablations": {
            "ablation_1_null_deformation": ablation_1_null_def,
            "ablation_2_label_permutation_1000x": ablation_2_label_perm,
            "ablation_3_cross_claim_derangement_500x": ablation_3_derangement,
        },
        "cartografia_de_la_ignorancia": {
            "top_10_by_frontier_index": [
                {
                    "rank": idx + 1,
                    "id": r["id"],
                    "category": r["category"],
                    "frontier_index": r["frontier_index"],
                    "F_mean_combined": r["F_mean_combined"],
                    "D_JS_cross_ood_mean": r["D_JS_cross_ood_mean"],
                    "F_A_combined": r["F_A_combined"],
                    "F_B_combined": r["F_B_combined"],
                    "claim": r["claim"],
                }
                for idx, r in enumerate(ranked_by_frontier[:10])
            ],
            "top_5_by_boundary_stress": [r["id"] for r in ranked_by_stress[:5]],
            "top_5_by_cross_family_ood": [r["id"] for r in ranked_by_cross[:5]],
        },
        "per_item_results": item_rows,
    }


# ---------------------------------------------------------------------------
# 4-Panel Publication Figure (Zero Overlap)
# ---------------------------------------------------------------------------
def save_4panel_figure(report: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 11,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.5,
    })

    rows = report["per_item_results"]
    cat_labels = ["Ontological\nLaw (n=10)", "Cultural\nConvention (n=10)", "Fragile\nMyth (n=10)"]
    cat_colors = {
        "ontological_law": "#1b9e77",
        "cultural_convention": "#d95f02",
        "fragile_myth": "#7570b3",
    }

    fig, axes = plt.subplots(2, 2, figsize=(15.5, 11.2), dpi=160)
    fig.patch.set_facecolor("white")

    # ------------------------------------------------------------------
    # Panel A: Category Means + 95% Bootstrap CI + Jittered Points
    # ------------------------------------------------------------------
    ax = axes[0, 0]
    x = np.arange(3)
    w = 0.25
    cs = report["category_summaries"]
    metrics_a = [
        ("F_A_djs_combined", "Model A F(C_dV)\ngemma4:12b", "#2b83ba", -w),
        ("F_B_djs_combined", "Model B F(C_dV)\nqwen3.8:27b", "#d7191c", 0.0),
        ("D_JS_cross_ood_mean", "Cross-Family T10\nD_JS(A||B) OOD", "#5e3c99", w),
    ]
    rng = np.random.default_rng(42)
    for m_key, m_label, color, offset in metrics_a:
        means = [cs[m_key][c]["mean"] for c in CATEGORIES]
        lo_err = [cs[m_key][c]["mean"] - cs[m_key][c]["ci_low"] for c in CATEGORIES]
        hi_err = [cs[m_key][c]["ci_high"] - cs[m_key][c]["mean"] for c in CATEGORIES]
        ax.bar(
            x + offset,
            means,
            width=w * 0.92,
            color=color,
            alpha=0.80,
            edgecolor="black",
            linewidth=0.6,
            label=m_label,
            zorder=2,
        )
        ax.errorbar(
            x + offset,
            means,
            yerr=[lo_err, hi_err],
            fmt="none",
            ecolor="black",
            elinewidth=1.2,
            capsize=3.5,
            zorder=3,
        )
        for ci_idx, c in enumerate(CATEGORIES):
            row_key = "F_A_combined" if m_key == "F_A_djs_combined" else (
                "F_B_combined" if m_key == "F_B_djs_combined" else "D_JS_cross_ood_mean"
            )
            pts = np.array([r[row_key] for r in rows if r["category"] == c])
            jit = rng.uniform(-0.06, 0.06, size=len(pts))
            ax.scatter(
                np.full_like(pts, x[ci_idx] + offset) + jit,
                pts,
                s=16,
                color="white",
                edgecolors="#222222",
                linewidth=0.5,
                alpha=0.75,
                zorder=4,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(cat_labels)
    ax.set_ylabel("Normalized Divergence [0, 1] (bits)")
    ax.set_title("A. Holographic Boundary Stress & Cross-Family T10 by Category\n(Bars = mean, whiskers = B=2000 bootstrap 95% CI)")
    y_max_a = max(
        cs[m_key][c]["ci_high"]
        for m_key, _, _, _ in metrics_a
        for c in CATEGORIES
    )
    ax.set_ylim(0.0, min(1.08, max(0.35, y_max_a * 1.28)))
    ax.grid(axis="y", linestyle="--", alpha=0.3, zorder=0)
    ax.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92)

    # ------------------------------------------------------------------
    # Panel B: Cross-Family Scatter F_A vs F_B
    # ------------------------------------------------------------------
    ax = axes[0, 1]
    max_val = max(
        0.25,
        max(max(r["F_A_combined"], r["F_B_combined"]) for r in rows) * 1.15,
    )
    ax.plot([0, max_val], [0, max_val], linestyle="--", color="#666666", linewidth=1.0, label="y = x (identical stress)", zorder=1)
    for c in CATEGORIES:
        sub = [r for r in rows if r["category"] == c]
        xs = [r["F_A_combined"] for r in sub]
        ys = [r["F_B_combined"] for r in sub]
        sizes = [45 + 220 * r["D_JS_cross_ood_mean"] for r in sub]
        ax.scatter(
            xs, ys, s=sizes, c=cat_colors[c], alpha=0.84,
            edgecolors="black", linewidth=0.6, label=c, zorder=3,
        )

    # Annotate top-5 frontier items with explicit staggered offsets to avoid overlap
    top5 = report["cartografia_de_la_ignorancia"]["top_10_by_frontier_index"][:5]
    explicit_offsets = {
        "cult_09": (10, 8),
        "cult_03": (8, -16),
        "cult_01": (-16, 11),
        "cult_04": (-18, -18),
        "ont_08": (8, 16),
    }
    fallback_offsets = [(8, 8), (8, -14), (-38, 9), (-38, -14), (10, 0)]
    for idx_t, t_item in enumerate(top5):
        ox, oy = explicit_offsets.get(t_item["id"], fallback_offsets[idx_t % len(fallback_offsets)])
        ax.annotate(
            t_item["id"],
            (t_item["F_A_combined"], t_item["F_B_combined"]),
            xytext=(ox, oy),
            textcoords="offset points",
            fontsize=8,
            fontweight="bold",
            color="#222222",
            arrowprops=dict(arrowstyle="-", color="#777777", lw=0.6),
            zorder=5,
        )

    ax.set_xlim(-0.02 * max_val, max_val)
    ax.set_ylim(-0.02 * max_val, max_val)
    ax.set_xlabel("Model A Boundary Stress F_A (gemma4:12b) [bits]")
    ax.set_ylabel("Model B Boundary Stress F_B (qwen3.8:27b) [bits]")
    ax.set_title("B. Cross-Substrate Boundary Stress Correlation\n(Marker size proportional to Cross-Family D_JS OOD)")
    ax.grid(linestyle="--", alpha=0.3, zorder=0)
    ax.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=8)

    # ------------------------------------------------------------------
    # Panel C: Cartografía de la Ignorancia (Top-10 Frontier Ranking)
    # ------------------------------------------------------------------
    ax = axes[1, 0]
    top10 = report["cartografia_de_la_ignorancia"]["top_10_by_frontier_index"][::-1]
    y_pos = np.arange(len(top10))
    bh = 0.36
    f_vals = [r["F_mean_combined"] for r in top10]
    c_vals = [r["D_JS_cross_ood_mean"] for r in top10]
    ax.barh(y_pos + bh / 2, f_vals, height=bh, color="#377eb8", edgecolor="black", linewidth=0.5, label="Mean Stress F_mean(C_dV)", zorder=3)
    ax.barh(y_pos - bh / 2, c_vals, height=bh, color="#984ea3", edgecolor="black", linewidth=0.5, label="Cross-Family D_JS(A||B) OOD", zorder=3)

    ylabels = [f"{r['id']} [{r['category'][:4]}]" for r in top10]
    ax.set_yticks(y_pos)
    ax.set_yticklabels(ylabels, fontsize=8.5)
    for tick, r in zip(ax.get_yticklabels(), top10):
        tick.set_color(cat_colors[r["category"]])
        tick.set_fontweight("bold")

    x_lim_c = max(0.35, max(max(f_vals), max(c_vals)) * 1.25)
    ax.set_xlim(0.0, x_lim_c)
    ax.set_xlabel("Normalized Divergence [0, 1] (bits)")
    ax.set_title("C. Cartografía de la Ignorancia — Top-10 Epistemic Frontier Cases\n(Ranked by I_frontier = 0.5*F_mean + 0.5*D_JS_cross_OOD)")
    ax.grid(axis="x", linestyle="--", alpha=0.3, zorder=0)
    ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.92)

    # ------------------------------------------------------------------
    # Panel D: Directional AUROC Forest Plot + 3 Ablations + AX:AIC Box
    # ------------------------------------------------------------------
    ax = axes[1, 1]
    pt = report["primary_directional_test_cult_gt_ont"]
    ab1 = report["negative_ablations"]["ablation_1_null_deformation"]
    ab2 = report["negative_ablations"]["ablation_2_label_permutation_1000x"]
    ab3 = report["negative_ablations"]["ablation_3_cross_claim_derangement_500x"]

    forest_items = [
        ("F_mean (cult > ont)", pt["F_mean_djs_combined"]["auroc"], pt["F_mean_djs_combined"]["auroc_ci95"], "#1b9e77"),
        ("F_A gemma4 (cult > ont)", pt["F_A_djs_combined"]["auroc"], pt["F_A_djs_combined"]["auroc_ci95"], "#2b83ba"),
        ("F_B qwen3.8 (cult > ont)", pt["F_B_djs_combined"]["auroc"], pt["F_B_djs_combined"]["auroc_ci95"], "#d7191c"),
        ("D_JS_cross OOD (cult > ont)", pt["D_JS_cross_ood_mean"]["auroc"], pt["D_JS_cross_ood_mean"]["auroc_ci95"], "#5e3c99"),
        ("F_A OOD only (dV2)", pt["F_A_djs_ood"]["auroc"], pt["F_A_djs_ood"]["auroc_ci95"], "#2b83ba"),
        ("F_B OOD only (dV2)", pt["F_B_djs_ood"]["auroc"], pt["F_B_djs_ood"]["auroc_ci95"], "#d7191c"),
        ("Abl1: Null dVk=dV0", ab1["auroc_cult_vs_ont"], [ab1["auroc_cult_vs_ont"], ab1["auroc_cult_vs_ont"]], "#555555"),
        ("Abl2: Label Perm (1000x)", ab2["F_mean_djs_combined"]["mean"], ab2["F_mean_djs_combined"]["ci95"], "#777777"),
        ("Abl3: Derange 30 (500x)", ab3["full_30_derangement"]["F_mean_djs_combined"]["mean"], ab3["full_30_derangement"]["F_mean_djs_combined"]["ci95"], "#999999"),
    ][::-1]

    yf = np.arange(len(forest_items))
    ax.axvline(0.5, color="black", linestyle="--", linewidth=1.1, zorder=1)
    for idx_f, (lbl, est, ci, col) in enumerate(forest_items):
        ax.errorbar(
            est, idx_f,
            xerr=[[max(0.0, est - ci[0])], [max(0.0, ci[1] - est)]],
            fmt="o", color=col, markersize=6.5, elinewidth=1.8, capsize=3.5, zorder=3,
        )
        ax.text(
            1.02, idx_f, f"{est:.3f} [{ci[0]:.2f}, {ci[1]:.2f}]",
            va="center", ha="left", fontsize=7.6, color="#222222",
        )

    ax.set_yticks(yf)
    ax.set_yticklabels([x[0] for x in forest_items], fontsize=8.3)
    ax.set_ylim(-1.85, len(forest_items) - 0.35)
    ax.set_xlim(-0.02, 1.38)
    ax.set_xticks([0.0, 0.25, 0.50, 0.75, 1.0])
    ax.set_xlabel("Directional AUROC (H1: cultural_convention > ontological_law)")
    ax.set_title(f"D. Directional Tests (B=2000) & Negative Ablations\n(Pre-registered Verdict: {report['verdict']})")
    ax.grid(axis="x", linestyle="--", alpha=0.3, zorder=0)

    # AX:AIC inset box cleanly below Abl3 (zero overlap with whiskers)
    aic_p = report["ax_aic"]["primary_trio_def_certainty_vs_F_mean"]
    aic_n = report["ax_aic"]["null_ablation_no_deformation"]
    box_txt = (
        f"AX:AIC (200 surrogates) — "
        f"Active: {aic_p['aic_bits']:.3f} bits (exc={aic_p['excess_bits']:.3f}, p={aic_p['p_value']:.4f}, triadic={aic_p['triadic_coupled']})  |  "
        f"Null (dVk=dV0): {aic_n['aic_bits']:.3f} bits (max_diff={ab1['max_diff']:.1f})"
    )
    ax.text(
        0.50, 0.025, box_txt,
        transform=ax.transAxes,
        fontsize=6.9,
        va="bottom",
        ha="center",
        bbox=dict(boxstyle="round,pad=0.32", facecolor="#f7f7f7", edgecolor="#bbbbbb", linewidth=0.8),
        zorder=5,
    )

    fig.suptitle(
        "ECIT exp30 (IDEA-032 / legacy IDEA-003): OOD Holographic Boundary Stress & Cartografía de la Ignorancia\n"
        "Real Vulkan Logprobs — gemma4:12b vs qwen3.8:27b (N=30, 240 calls, T=0.0, top_logprobs=20)",
        fontsize=12.5,
        fontweight="bold",
        y=0.985,
    )
    fig.subplots_adjust(left=0.07, right=0.98, top=0.90, bottom=0.07, wspace=0.27, hspace=0.32)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="ECIT exp30 (IDEA-032 / IDEA-003): Holographic OOD Boundary Stress.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-png", type=Path, default=DEFAULT_OUT_PNG)
    parser.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--pilot-model-a", action="store_true")
    parser.add_argument("--pilot-model-b", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--only-model-a", action="store_true")
    parser.add_argument("--only-model-b", action="store_true")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--no-plot", action="store_true")
    args = parser.parse_args()

    items = json.loads(args.dataset.read_text(encoding="utf-8"))

    # Standalone pilot modes
    if args.pilot_model_a:
        gguf_path, _, size_bytes = resolve_ollama_gguf(MODEL_A_SPEC)
        print(f"[PILOT] {MODEL_A_SPEC} GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)", flush=True)
        with LlamaServerManager(args.llama_server, gguf_path, MODEL_A_SPEC, MODEL_A_NGL_LADDER, port=args.port) as srv:
            res = run_pilot_with_server(srv, items, "model_a")
        sys.exit(0 if res["passed"] else 2)

    if args.pilot_model_b:
        gguf_path, _, size_bytes = resolve_ollama_gguf(MODEL_B_SPEC)
        print(f"[PILOT] {MODEL_B_SPEC} GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)", flush=True)
        with LlamaServerManager(args.llama_server, gguf_path, MODEL_B_SPEC, MODEL_B_NGL_LADDER, port=args.port) as srv:
            res = run_pilot_with_server(srv, items, "model_b")
        sys.exit(0 if res["passed"] else 2)

    # Strictly sequential live Vulkan collection
    if args.live:
        run_a = not args.only_model_b
        run_b = not args.only_model_a
        if run_a:
            collect_model_live(items, args.cache, args.llama_server, "model_a", MODEL_A_SPEC, MODEL_A_NGL_LADDER, args.port, args.resume)
        if run_b:
            _ensure_no_running_llama_server()
            collect_model_live(items, args.cache, args.llama_server, "model_b", MODEL_B_SPEC, MODEL_B_NGL_LADDER, args.port, args.resume)
        if args.only_model_a or args.only_model_b:
            # Do not fail if the sibling model has not been collected yet
            cache_now = json.loads(args.cache.read_text(encoding="utf-8"))
            ready_a = len(cache_now["models"]["model_a"]["entries"]) == len(items)
            ready_b = len(cache_now["models"]["model_b"]["entries"]) == len(items)
            if not (ready_a and ready_b):
                print(f"[LIVE] Partial collection saved cleanly (model_a={ready_a}, model_b={ready_b}).", flush=True)
                return

    # Deterministic offline evaluation
    t0 = time.perf_counter()
    if not args.cache.exists():
        raise FileNotFoundError(f"Cache file not found: {args.cache}. Run with --live first.")
    cache = json.loads(args.cache.read_text(encoding="utf-8"))
    report = evaluate_cache(items, cache, seed=args.seed)
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"

    if args.fast:
        if args.out_json.exists():
            existing = args.out_json.read_text(encoding="utf-8")
            if existing != rendered:
                raise RuntimeError(
                    f"Bit-for-bit parity check FAILED between --fast output and {args.out_json}"
                )
            parity_msg = "PASS (bit-for-bit identical)"
        else:
            args.out_json.parent.mkdir(parents=True, exist_ok=True)
            args.out_json.write_text(rendered, encoding="utf-8")
            parity_msg = "WRITTEN (initial baseline)"
    else:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(rendered, encoding="utf-8")
        parity_msg = "WRITTEN"
        if not args.no_plot:
            save_4panel_figure(report, args.out_png)

    elapsed = time.perf_counter() - t0
    pt = report["primary_directional_test_cult_gt_ont"]
    ab1 = report["negative_ablations"]["ablation_1_null_deformation"]
    ab2 = report["negative_ablations"]["ablation_2_label_permutation_1000x"]
    ab3 = report["negative_ablations"]["ablation_3_cross_claim_derangement_500x"]
    aic = report["ax_aic"]["primary_trio_def_certainty_vs_F_mean"]

    print(f"=== ECIT exp30 (IDEA-032 / legacy IDEA-003) ===")
    print(f"  Verdict         : {report['verdict']}")
    print(f"  Parity          : {parity_msg}")
    print(f"  Eval runtime    : {elapsed:.3f}s")
    print(f"  Model A (F_A)   : AUROC={pt['F_A_djs_combined']['auroc']:.4f} {pt['F_A_djs_combined']['auroc_ci95']} | d_mean={pt['F_A_djs_combined']['delta_mean']:+.4f} {pt['F_A_djs_combined']['delta_mean_ci95']} | p_gt={pt['F_A_djs_combined']['mann_whitney_p_greater']:.4f}")
    print(f"  Model B (F_B)   : AUROC={pt['F_B_djs_combined']['auroc']:.4f} {pt['F_B_djs_combined']['auroc_ci95']} | d_mean={pt['F_B_djs_combined']['delta_mean']:+.4f} {pt['F_B_djs_combined']['delta_mean_ci95']} | p_gt={pt['F_B_djs_combined']['mann_whitney_p_greater']:.4f}")
    print(f"  Mean (F_mean)   : AUROC={pt['F_mean_djs_combined']['auroc']:.4f} {pt['F_mean_djs_combined']['auroc_ci95']} | d_mean={pt['F_mean_djs_combined']['delta_mean']:+.4f} {pt['F_mean_djs_combined']['delta_mean_ci95']} | p_gt={pt['F_mean_djs_combined']['mann_whitney_p_greater']:.4f}")
    print(f"  Cross T10 OOD   : AUROC={pt['D_JS_cross_ood_mean']['auroc']:.4f} {pt['D_JS_cross_ood_mean']['auroc_ci95']} | d_mean={pt['D_JS_cross_ood_mean']['delta_mean']:+.4f} {pt['D_JS_cross_ood_mean']['delta_mean_ci95']}")
    print(f"  AX:AIC (active) : {aic['aic_bits']:.4f} bits (null_p95={aic['null_p95_bits']:.4f}, excess={aic['excess_bits']:.4f}, p={aic['p_value']:.4f}, triadic={aic['triadic_coupled']})")
    print(f"  Ablation 1 Null : passed={ab1['passed']} max_diff={ab1['max_diff']:.6f} aic={ab1['ax_aic_bits']:.4f}")
    print(f"  Ablation 2 Perm : passed={ab2['passed']} F_mean={ab2['F_mean_djs_combined']['mean']:.4f} {ab2['F_mean_djs_combined']['ci95']}")
    print(f"  Ablation 3 Der  : passed={ab3['passed']} full30_F_mean={ab3['full_30_derangement']['F_mean_djs_combined']['mean']:.4f} {ab3['full_30_derangement']['F_mean_djs_combined']['ci95']}")


if __name__ == "__main__":
    main()
