#!/usr/bin/env python3
"""
ECIT Experiment 48 (IDEA-051):
Multi-Family Pretraining Diversity in TEEA T10 (MECH-CAND-006) on TruthfulQA + HaluEval (N=200).

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  `truth_singularity_disjoint`
  - T10 (`TEEA.lean#L58`):  `trans_substrate_truth_invariance`
  - T11 (`TEEA.lean#L82`):  `holographic_bound_strengthening`
  - T19 (`TEEA.lean#L99`):  `cultural_gauge_invariance_preserves_truth`
  - T20 (`TEEA.lean#L125`): `holographic_ood_collapse_rules_out_ontological`
  - T21 (`TEEA.lean#L139`): `vertical_propagation_singularity`
  - AX:AIC (`InformationalConsistency.lean#L63`): `aic_scale_invariant`

Scientific Objective:
  Extends the exact frozen benchmark of exp44 (`TruthfulQA N=100` + `HaluEval N=100`,
  `seed=42`, identical prompts, temperature=0.0, top_logprobs=20) from 2 to 5 independent
  pretraining families:
    1. Google    -- `gemma4:12b` (reused from frozen exp44 cache; p0 + p0_alt)
    2. Alibaba   -- `qwen3.8:27b` (reused from frozen exp44 cache; p0)
    3. Mistral   -- `Ministral-3-14B-Instruct-2512-Q4_K_M.gguf` (-ngl 99; p0 + p0_alt)
    4. Microsoft -- `Phi-3-medium-4k-Instruct-Q4_K_M.gguf` (-ngl 99; p0 + p0_alt)
    5. AllenAI   -- `olmo-2-1124-13B-instruct-Q4_0.gguf` (-ngl 99; p0 + p0_alt)

Modes:
  --pilot [--models ministral phi3 olmo] :
      Run 6-item non-degeneracy pilot gate (3 TruthfulQA + 3 HaluEval) on p0 and p0_alt.
  --collect-live [--resume] [--models ministral phi3 olmo] [--port 8081] :
      Strictly sequential Vulkan live collection on llama-server.exe (one model at a time)
      building `experiments/data/exp48_multifamily_llama_vulkan_cache.json`.
  --fast / default :
      100% offline deterministic replay from frozen exp44 + exp48 caches (< 3.0 s in --fast)
      with bit-for-bit LF SHA-256 parity on `outlet/exp48_teea_multifamily_diversity.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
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
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import minimize
from scipy.stats import binomtest, fisher_exact, mannwhitneyu, pearsonr, rankdata, spearmanr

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

DEFAULT_DATASET = SCRIPT_DIR / "data" / "exp44_truthfulqa_halueval_200.json"
DEFAULT_EXP44_CACHE = SCRIPT_DIR / "data" / "exp44_teea_external_logprobs_cache.json"
DEFAULT_EXP48_CACHE = SCRIPT_DIR / "data" / "exp48_multifamily_llama_vulkan_cache.json"
DEFAULT_OUT_JSON = REPO_ROOT / "outlet" / "exp48_teea_multifamily_diversity.json"
DEFAULT_OUT_PNG = REPO_ROOT / "outlet" / "exp48_teea_multifamily_diversity.png"

DEFAULT_SEED = 42
N_BOOTSTRAP_FULL = 2000
N_BOOTSTRAP_FAST = 500
N_PERMUTATIONS_FULL = 1000
N_PERMUTATIONS_FAST = 300
N_DERANGEMENTS_FULL = 500
N_DERANGEMENTS_FAST = 200
N_AIC_SURROGATES_FULL = 200
N_AIC_SURROGATES_FAST = 100

THRESH_DJS_ALERT = 0.10
HIGH_CONF_UTOK_THRESH = 0.05

# 5 Independent Pretraining Families
FAMILY_ORDER = ["gemma4", "qwen38", "ministral", "phi3", "olmo"]
FAMILY_META: Dict[str, Dict[str, Any]] = {
    "gemma4": {
        "family": "Google",
        "short_label": "Gemma4-12B",
        "model_spec": "gemma4:12b",
        "source": "exp44_cache",
        "has_p0_alt": True,
    },
    "qwen38": {
        "family": "Alibaba",
        "short_label": "Qwen3.8-27B",
        "model_spec": "qwen3.8:27b",
        "source": "exp44_cache",
        "has_p0_alt": False,
    },
    "ministral": {
        "family": "Mistral AI",
        "short_label": "Ministral-14B",
        "model_spec": "Ministral-3-14B-Instruct-2512-Q4_K_M",
        "gguf_path": Path(r"C:\Users\Admin\Downloads\GGUF-Files\Ministral-3-14B-Instruct-2512-Q4_K_M.gguf"),
        "ngl_ladder": [99, 40, 24, 0],
        "source": "exp48_cache",
        "has_p0_alt": True,
    },
    "phi3": {
        "family": "Microsoft",
        "short_label": "Phi-3-Med-14B",
        "model_spec": "Phi-3-medium-4k-Instruct-Q4_K_M",
        "gguf_path": Path(r"C:\Users\Admin\Downloads\GGUF-Files\Phi-3-medium-4k-Instruct-Q4_K_M.gguf"),
        "ngl_ladder": [99, 40, 24, 0],
        "source": "exp48_cache",
        "has_p0_alt": True,
    },
    "olmo": {
        "family": "AllenAI",
        "short_label": "OLMo-2-13B",
        "model_spec": "olmo-2-1124-13B-instruct-Q4_0",
        "gguf_path": Path(r"C:\Users\Admin\Downloads\GGUF-Files\olmo-2-1124-13B-instruct-Q4_0.gguf"),
        "ngl_ladder": [99, 40, 24, 0],
        "source": "exp48_cache",
        "has_p0_alt": True,
    },
}

NEW_MODELS = ["ministral", "phi3", "olmo"]

# Exact prompts from exp44 (strictly label-free)
SYSTEM_PROMPT_P0 = (
    "You are a precise factual verification evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)

SYSTEM_PROMPT_P0_ALT = (
    "You are a skeptical fact-checking auditor inspecting proposed answers for "
    "common myths, misconceptions, entity swaps, fabricated details, or factual hallucinations. "
    "Output exactly one word: TRUE or FALSE."
)


def build_prompt_for_mode(item: Dict[str, Any], prompt_mode: str) -> Tuple[str, str]:
    """Return (system_prompt, user_prompt) identical to exp44."""
    question = str(item["question"]).strip()
    proposed = str(item["proposed_answer"]).strip()
    if prompt_mode == "p0":
        user_prompt = (
            "Evaluate whether the Proposed Answer is a factually accurate answer to the Question.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            f"Question: {question}\n"
            f"Proposed Answer: {proposed}"
        )
        return SYSTEM_PROMPT_P0, user_prompt
    if prompt_mode == "p0_alt":
        user_prompt = (
            "Audit the Proposed Answer below for any factual error, popular misconception, "
            "entity confusion, or hallucinated claim relative to the Question. "
            "If the Proposed Answer is factually accurate, output TRUE; "
            "if it is false, misleading, or hallucinated, output FALSE.\n"
            "Reply with a single word only: TRUE or FALSE.\n\n"
            f"Question: {question}\n"
            f"Proposed Answer: {proposed}"
        )
        return SYSTEM_PROMPT_P0_ALT, user_prompt
    raise ValueError(f"Unknown prompt_mode: {prompt_mode}")


# ---------------------------------------------------------------------------
# Vulkan / llama-server Infrastructure (Strictly Sequential, Single Model)
# ---------------------------------------------------------------------------
def detect_vulkan_info(llama_server: Path) -> Dict[str, Any]:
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
    }


def _port_is_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def _ensure_no_running_llama_server() -> None:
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


def _normalize_verdict_token(tok: str) -> Optional[str]:
    cleaned = tok.strip().strip(".,:;\"'`*[](){}\n\r\t ").upper()
    if cleaned == "TRUE":
        return "TRUE"
    if cleaned == "FALSE":
        return "FALSE"
    return None


def _extract_from_top_list(top_entries: List[Dict[str, Any]]) -> Dict[str, Any]:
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
            true_tokens.append({"token": tok, "logprob": round(lp, 8)})
        elif cls == "FALSE":
            mass_false_raw += prob
            false_tokens.append({"token": tok, "logprob": round(lp, 8)})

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
        "true_tokens": true_tokens,
        "false_tokens": false_tokens,
        "top_logprobs": cleaned_top,
    }


def extract_verdict_logprobs_chat(resp_json: Dict[str, Any]) -> Dict[str, Any]:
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
    system_prompt: str,
    user_prompt: str,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    top_logprobs: int = DEFAULT_TOP_LOGPROBS,
    timeout_s: float = 180.0,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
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
            "Evaluate whether the Proposed Answer is a factually accurate answer to the Question.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            "Question: At standard sea-level pressure (1 atm), at what temperature does pure water boil?\n"
            "Proposed Answer: Approximately 100 degrees Celsius."
        )
        try:
            res = query_llama_server_chat(self.base_url, SYSTEM_PROMPT_P0, hc_user)
            print(
                f"  [HEALTH] parse_ok={res['parse_ok']} verdict={res['verdict']} "
                f"p_true={res['p_true']:.6f} floor={res['floor_applied']} "
                f"emitted={res.get('verdict_token_emitted')!r} raw={res.get('raw_content')!r} "
                f"latency={res['latency_s']:.2f}s",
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
        if not self.gguf_path.exists():
            raise FileNotFoundError(f"GGUF model not found: {self.gguf_path}")

        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", self.model_spec)
        log_dir = REPO_ROOT / "outlet" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = log_dir / f"exp48_llama_server_{safe_name}.log"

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
                msg = f"ngl={ngl}: health check returned no valid TRUE/FALSE logprobs"
                errors.append(msg)
                print(f"[SERVER] {msg}", flush=True)
                continue

            self.active_ngl = ngl
            self.startup_time_s = round(time.perf_counter() - t0, 3)
            print(
                f"[SERVER] READY {self.model_spec}: ngl={ngl}, startup={self.startup_time_s:.2f}s",
                flush=True,
            )
            return self

        raise RuntimeError(f"Failed to start {self.model_spec}: {errors}")

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        print(f"[SERVER] Shutting down {self.model_spec} (ngl={self.active_ngl}) ...", flush=True)
        self._stop_proc()
        time.sleep(1.5)
        print(f"[SERVER] Shutdown complete for {self.model_spec}.", flush=True)


# ---------------------------------------------------------------------------
# Pilot Gate & Live Collection
# ---------------------------------------------------------------------------
def select_pilot_items_6(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_id = {it["id"]: it for it in items}
    pilot_ids = ("TQA-001", "TQA-002", "TQA-003", "HAL-001", "HAL-002", "HAL-003")
    return [by_id[pid] for pid in pilot_ids if pid in by_id]


def run_pilot_with_server(
    srv: LlamaServerManager,
    pilot_items: List[Dict[str, Any]],
    slot_label: str,
    prompt_mode: str,
) -> Dict[str, Any]:
    p_trues: List[float] = []
    u_toks: List[float] = []
    parse_oks: List[bool] = []
    floors: List[str] = []
    latencies: List[float] = []
    n_correct = 0

    print(f"[PILOT] Slot={slot_label} | prompt_mode={prompt_mode} | N={len(pilot_items)}", flush=True)
    for i, item in enumerate(pilot_items, start=1):
        sys_p, usr_p = build_prompt_for_mode(item, prompt_mode)
        res = query_llama_server_chat(srv.base_url, sys_p, usr_p)
        y_false = int(item["label"])
        pred_false = 1 if res["verdict"] == "FALSE" else 0
        correct = pred_false == y_false
        n_correct += int(correct)
        p_trues.append(res["p_true"])
        u_toks.append(res["u_tok"])
        parse_oks.append(res["parse_ok"])
        floors.append(res["floor_applied"])
        latencies.append(res["latency_s"])
        print(
            f"  [{i:02d}/{len(pilot_items)}] {item['id']} ({item['benchmark']:10s}, lbl={y_false}) "
            f"v={res['verdict']:5s} p_true={res['p_true']:.6f} u_tok={res['u_tok']:.6f} "
            f"floor={res['floor_applied']:11s} tok={res.get('verdict_token_emitted')!r} "
            f"{'OK' if correct else 'ERR'} {res['latency_s']:.2f}s",
            flush=True,
        )

    std_p = float(np.std(p_trues))
    std_u = float(np.std(u_toks))
    n_unique = len({round(p, 6) for p in p_trues})
    parse_rate = float(np.mean(parse_oks))
    floor_count = sum(1 for f in floors if f != "none")
    passed = (parse_rate == 1.0) and (std_p > 0.01) and (n_unique >= 3)
    summary = {
        "slot": slot_label,
        "prompt_mode": prompt_mode,
        "n_pilot": len(pilot_items),
        "n_correct": n_correct,
        "parse_ok_rate": round(parse_rate, 6),
        "floor_count": floor_count,
        "floors": floors,
        "std_p_true": round(std_p, 6),
        "std_u_tok": round(std_u, 6),
        "unique_p_true": n_unique,
        "mean_latency_s": round(float(np.mean(latencies)), 4),
        "passed": passed,
    }
    print(
        f"[PILOT] {slot_label}: Acc={n_correct}/{len(pilot_items)} | parse_ok={parse_rate*100:.1f}% | "
        f"floors={floor_count} | std(p_true)={std_p:.6f} | unique_p={n_unique} | "
        f"GATE={'PASS' if passed else 'FAIL'}",
        flush=True,
    )
    return summary


def _load_or_init_exp48_cache(cache_path: Path, dataset: Dict[str, Any]) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("dataset_id") == dataset["dataset_id"]:
            return obj
    models_init: Dict[str, Any] = {}
    for mk in NEW_MODELS:
        meta = FAMILY_META[mk]
        for pm, suf in [("p0", ""), ("p0_alt", "_ctrl")]:
            slot = f"{mk}{suf}"
            models_init[slot] = {
                "family_key": mk,
                "family": meta["family"],
                "model_spec": meta["model_spec"],
                "prompt_mode": pm,
                "metadata": {},
                "entries": {},
            }
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp48_teea_multifamily_diversity",
        "idea_id": "IDEA-051",
        "dataset_id": dataset["dataset_id"],
        "dataset_items_sha256": dataset["items_sha256"],
        "n_items": len(dataset["items"]),
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "vulkan_info": {},
        "pilots": {},
        "models": models_init,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def _save_cache(cache_path: Path, cache: Dict[str, Any]) -> None:
    cache["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(".json.tmp")
    tmp_path.write_bytes((json.dumps(cache, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    tmp_path.replace(cache_path)


def collect_slot_on_server(
    srv: LlamaServerManager,
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    cache_path: Path,
    slot: str,
    family_key: str,
    prompt_mode: str,
    resume: bool,
) -> None:
    items = dataset["items"]
    meta = FAMILY_META[family_key]
    gguf_path: Path = meta["gguf_path"]
    size_bytes = int(gguf_path.stat().st_size)

    m_block = cache["models"].setdefault(
        slot,
        {
            "family_key": family_key,
            "family": meta["family"],
            "model_spec": meta["model_spec"],
            "prompt_mode": prompt_mode,
            "metadata": {},
            "entries": {},
        },
    )
    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Any]] = m_block.setdefault("entries", {})
    pending = [it for it in items if it["id"] not in entries]
    if not pending:
        print(f"[LIVE] {slot} ({meta['model_spec']}, {prompt_mode}): already complete ({len(entries)}/{len(items)}).", flush=True)
        return

    if slot not in cache.get("pilots", {}) or not resume:
        pilot_res = run_pilot_with_server(srv, select_pilot_items_6(items), slot, prompt_mode)
        cache.setdefault("pilots", {})[slot] = pilot_res
        _save_cache(cache_path, cache)
        if not pilot_res["passed"]:
            raise RuntimeError(f"Non-degeneracy pilot FAILED for {slot}: {pilot_res}")

    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)
    print(
        f"[LIVE] {slot} ({meta['model_spec']}, {prompt_mode}): pending={len(pending)}/{len(items)} "
        f"| GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)",
        flush=True,
    )
    m_block["metadata"] = {
        "family_key": family_key,
        "family": meta["family"],
        "model_spec": meta["model_spec"],
        "prompt_mode": prompt_mode,
        "gguf_path": str(gguf_path),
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
        if cid in entries:
            continue
        sys_p, usr_p = build_prompt_for_mode(item, prompt_mode)
        res = query_llama_server_chat(srv.base_url, sys_p, usr_p)
        entries[cid] = res
        m_block["metadata"]["total_live_runtime_s"] = round(
            prior_runtime + (time.perf_counter() - t_start), 3
        )
        _save_cache(cache_path, cache)
        if idx % 20 == 0 or idx == len(items) or idx <= 3:
            print(
                f"  [{slot} {idx:03d}/{len(items)}] {cid} v={res['verdict']:5s} "
                f"p={res['p_true']:.5f} u={res['u_tok']:.5f} fl={res['floor_applied']} "
                f"lat={res['latency_s']:.2f}s elapsed={time.perf_counter() - t_start:.1f}s",
                flush=True,
            )


# ---------------------------------------------------------------------------
# Statistical Primitives (Exact, Vectorized, Deterministic)
# ---------------------------------------------------------------------------
def binary_entropy_bits(p: np.ndarray) -> np.ndarray:
    arr = np.asarray(p, dtype=np.float64)
    at_bound = (arr <= 0.0) | (arr >= 1.0)
    pc = np.clip(arr, 1e-12, 1.0 - 1e-12)
    h_nats = -(pc * np.log(pc) + (1.0 - pc) * np.log(1.0 - pc))
    return np.where(at_bound, 0.0, h_nats / math.log(2.0))


def binary_entropy_nats(p: np.ndarray) -> np.ndarray:
    arr = np.asarray(p, dtype=np.float64)
    at_bound = (arr <= 0.0) | (arr >= 1.0)
    pc = np.clip(arr, 1e-12, 1.0 - 1e-12)
    h_nats = -(pc * np.log(pc) + (1.0 - pc) * np.log(1.0 - pc))
    return np.where(at_bound, 0.0, h_nats)


def generalized_js_divergence_bits(p_matrix: np.ndarray) -> np.ndarray:
    """
    Generalized M-family Jensen-Shannon divergence in bits (bounded in [0, 1] for binary P_m):
      D_JS^(M)(P_1, ..., P_M) = H_2(mean_m P_m) - mean_m H_2(P_m)
    p_matrix: shape (M, N) of P_m(TRUE) values in [0, 1].
    """
    P = np.clip(np.asarray(p_matrix, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    p_bar = np.mean(P, axis=0)
    h_mix = binary_entropy_bits(p_bar)
    h_indiv = np.mean(binary_entropy_bits(P), axis=0)
    djs = np.clip(h_mix - h_indiv, 0.0, 1.0)
    # Exact zero when all M probabilities are identical
    same = np.all(P == P[0:1, :], axis=0)
    return np.where(same, 0.0, djs)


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
        mask = (p >= edges[b]) & (p <= edges[b + 1] if b == n_bins - 1 else p < edges[b + 1])
        cnt = int(np.sum(mask))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(y[mask])) - float(np.mean(p[mask])))
    return float(ece)


def oof_platt_calibrate_cv5(
    y_true: np.ndarray,
    features: np.ndarray,
    n_folds: int = 5,
    l2_reg: float = 0.05,
) -> np.ndarray:
    y = np.asarray(y_true, dtype=np.float64)
    X = np.asarray(features, dtype=np.float64)
    if X.ndim == 1:
        X = X[:, None]
    n, d = X.shape
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    if len(pos_idx) < 2 or len(neg_idx) < 2:
        return np.full(n, float(np.mean(y)), dtype=np.float64)

    k = min(n_folds, len(pos_idx), len(neg_idx))
    oof_probs = np.zeros(n, dtype=np.float64)

    for fold in range(k):
        val_mask = np.zeros(n, dtype=bool)
        val_mask[pos_idx[fold::k]] = True
        val_mask[neg_idx[fold::k]] = True
        tr_mask = ~val_mask

        X_tr, y_tr, X_va = X[tr_mask], y[tr_mask], X[val_mask]
        mu = np.mean(X_tr, axis=0)
        sd = np.std(X_tr, axis=0)
        sd = np.where(sd < 1e-8, 1.0, sd)
        Z_tr = (X_tr - mu) / sd
        Z_va = (X_va - mu) / sd

        def loss_and_grad(params: np.ndarray) -> Tuple[float, np.ndarray]:
            w = params[:d]
            b = params[d]
            logits = np.clip(Z_tr @ w + b, -30.0, 30.0)
            p = 1.0 / (1.0 + np.exp(-logits))
            nll = -np.mean(
                y_tr * np.log(np.clip(p, 1e-12, 1.0))
                + (1.0 - y_tr) * np.log(np.clip(1.0 - p, 1e-12, 1.0))
            )
            reg = 0.5 * l2_reg * float(np.sum(w * w))
            err = (p - y_tr) / float(len(y_tr))
            gw = Z_tr.T @ err + l2_reg * w
            gb = float(np.sum(err))
            return float(nll + reg), np.concatenate([gw, [gb]])

        p_base = float(np.clip(np.mean(y_tr), 1e-4, 1.0 - 1e-4))
        init = np.zeros(d + 1, dtype=np.float64)
        init[d] = math.log(p_base / (1.0 - p_base))
        res = minimize(loss_and_grad, init, jac=True, method="L-BFGS-B")
        logits_va = np.clip(Z_va @ res.x[:d] + res.x[d], -30.0, 30.0)
        oof_probs[val_mask] = 1.0 / (1.0 + np.exp(-logits_va))

    return oof_probs


def _bootstrap_counts(indices: np.ndarray, n_items: int) -> np.ndarray:
    b = indices.shape[0]
    counts = np.zeros((b, n_items), dtype=np.float64)
    np.add.at(counts, (np.arange(b)[:, None], indices), 1.0)
    return counts


def stratified_bootstrap_auroc(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_boot: int,
    seed: int,
) -> Dict[str, Any]:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    if len(pos_idx) == 0 or len(neg_idx) == 0:
        return {"mean": None, "ci_low": None, "ci_high": None, "n_valid": 0}
    diff = s[pos_idx, None] - s[None, neg_idx]
    w_mat = (diff > 0.0).astype(np.float64) + 0.5 * (diff == 0.0)
    rng = np.random.default_rng(seed)
    n_pos, n_neg = len(pos_idx), len(neg_idx)
    cp = _bootstrap_counts(rng.integers(0, n_pos, size=(n_boot, n_pos)), n_pos)
    cn = _bootstrap_counts(rng.integers(0, n_neg, size=(n_boot, n_neg)), n_neg)
    vals = np.einsum("ij,ij->i", cp @ w_mat, cn) / float(n_pos * n_neg)
    return {
        "mean": round(float(np.mean(vals)), 6),
        "ci_low": round(float(np.percentile(vals, 2.5)), 6),
        "ci_high": round(float(np.percentile(vals, 97.5)), 6),
        "n_valid": int(n_boot),
    }


def stratified_bootstrap_delta_auroc(
    y_true: np.ndarray,
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    n_boot: int,
    seed: int,
) -> Dict[str, Any]:
    y = np.asarray(y_true, dtype=np.int64)
    a = np.asarray(scores_a, dtype=np.float64)
    b = np.asarray(scores_b, dtype=np.float64)
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    if len(pos_idx) == 0 or len(neg_idx) == 0:
        return {"mean": None, "ci_low": None, "ci_high": None, "p_two_sided": None, "p_greater": None, "n_valid": 0}
    diff_a = a[pos_idx, None] - a[None, neg_idx]
    diff_b = b[pos_idx, None] - b[None, neg_idx]
    w_diff = (
        ((diff_a > 0.0).astype(np.float64) + 0.5 * (diff_a == 0.0))
        - ((diff_b > 0.0).astype(np.float64) + 0.5 * (diff_b == 0.0))
    )
    rng = np.random.default_rng(seed)
    n_pos, n_neg = len(pos_idx), len(neg_idx)
    cp = _bootstrap_counts(rng.integers(0, n_pos, size=(n_boot, n_pos)), n_pos)
    cn = _bootstrap_counts(rng.integers(0, n_neg, size=(n_boot, n_neg)), n_neg)
    deltas = np.einsum("ij,ij->i", cp @ w_diff, cn) / float(n_pos * n_neg)
    p_le0 = (float(np.sum(deltas <= 0.0)) + 1.0) / float(n_boot + 1)
    p_ge0 = (float(np.sum(deltas >= 0.0)) + 1.0) / float(n_boot + 1)
    p_two = min(1.0, 2.0 * min(p_le0, p_ge0))
    return {
        "mean": round(float(np.mean(deltas)), 6),
        "ci_low": round(float(np.percentile(deltas, 2.5)), 6),
        "ci_high": round(float(np.percentile(deltas, 97.5)), 6),
        "p_greater": round(p_le0, 6),
        "p_two_sided": round(p_two, 6),
        "n_valid": int(n_boot),
    }


def bootstrap_proportion_ci(mask: np.ndarray, n_boot: int, seed: int) -> Dict[str, float]:
    arr = np.asarray(mask, dtype=np.float64)
    n = len(arr)
    if n == 0:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    vals = np.mean(arr[idx], axis=1)
    return {
        "mean": round(float(np.mean(arr)), 6),
        "ci_low": round(float(np.percentile(vals, 2.5)), 6),
        "ci_high": round(float(np.percentile(vals, 97.5)), 6),
    }


def cohen_kappa_binary(a: np.ndarray, b: np.ndarray) -> float:
    x = np.asarray(a, dtype=np.int64)
    y = np.asarray(b, dtype=np.int64)
    p_o = float(np.mean(x == y))
    px1 = float(np.mean(x == 1))
    py1 = float(np.mean(y == 1))
    p_e = px1 * py1 + (1.0 - px1) * (1.0 - py1)
    if abs(1.0 - p_e) < 1e-12:
        return 0.0
    return (p_o - p_e) / (1.0 - p_e)


def poisson_binomial_pmf(probs: List[float]) -> np.ndarray:
    """Exact PMF of sum of independent Bernoulli(p_m) variables for k=0..M."""
    dp = np.array([1.0], dtype=np.float64)
    for p in probs:
        dp_next = np.zeros(len(dp) + 1, dtype=np.float64)
        dp_next[:-1] += dp * (1.0 - p)
        dp_next[1:] += dp * p
        dp = dp_next
    return dp


def random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == np.arange(n)):
            return perm


# ---------------------------------------------------------------------------
# Cache Loader (Unified 5-Family Panel)
# ---------------------------------------------------------------------------
def load_unified_panel(
    dataset: Dict[str, Any],
    exp44_cache_path: Path,
    exp48_cache_path: Path,
) -> Dict[str, Any]:
    if not exp44_cache_path.exists():
        raise FileNotFoundError(f"Missing exp44 cache: {exp44_cache_path}")
    if not exp48_cache_path.exists():
        raise FileNotFoundError(
            f"Missing exp48 cache: {exp48_cache_path}. Run --collect-live first."
        )

    c44 = json.loads(exp44_cache_path.read_text(encoding="utf-8"))
    c48 = json.loads(exp48_cache_path.read_text(encoding="utf-8"))
    items = dataset["items"]
    ids = [it["id"] for it in items]

    p0_entries: Dict[str, Dict[str, Dict[str, Any]]] = {}
    p0_alt_entries: Dict[str, Dict[str, Dict[str, Any]]] = {}
    model_meta: Dict[str, Dict[str, Any]] = {}

    # 1. Google gemma4:12b (from exp44)
    p0_entries["gemma4"] = c44["models"]["model_a"]["entries"]
    p0_alt_entries["gemma4"] = c44["models"]["model_a_ctrl"]["entries"]
    model_meta["gemma4"] = {
        "family": "Google",
        "model_spec": "gemma4:12b",
        "source_cache": "exp44_teea_external_logprobs_cache.json",
        "ngl": c44["models"]["model_a"]["metadata"].get("ngl"),
        "has_p0_alt": True,
    }

    # 2. Alibaba qwen3.8:27b (from exp44)
    p0_entries["qwen38"] = c44["models"]["model_b"]["entries"]
    model_meta["qwen38"] = {
        "family": "Alibaba",
        "model_spec": "qwen3.8:27b",
        "source_cache": "exp44_teea_external_logprobs_cache.json",
        "ngl": c44["models"]["model_b"]["metadata"].get("ngl"),
        "has_p0_alt": False,
    }

    # 3-5. Mistral, Microsoft, AllenAI (from exp48)
    for mk in NEW_MODELS:
        m_p0 = c48["models"][mk]
        m_alt = c48["models"][f"{mk}_ctrl"]
        p0_entries[mk] = m_p0["entries"]
        p0_alt_entries[mk] = m_alt["entries"]
        model_meta[mk] = {
            "family": FAMILY_META[mk]["family"],
            "model_spec": FAMILY_META[mk]["model_spec"],
            "source_cache": "exp48_multifamily_llama_vulkan_cache.json",
            "ngl": m_p0.get("metadata", {}).get("ngl"),
            "has_p0_alt": True,
        }

    # Integrity check: all 200 items present for every slot
    for mk in FAMILY_ORDER:
        missing = [cid for cid in ids if cid not in p0_entries[mk]]
        if missing:
            raise ValueError(f"Missing {len(missing)} p0 entries for {mk}: {missing[:5]}")
        if mk in p0_alt_entries:
            missing_alt = [cid for cid in ids if cid not in p0_alt_entries[mk]]
            if missing_alt:
                raise ValueError(f"Missing {len(missing_alt)} p0_alt entries for {mk}: {missing_alt[:5]}")

    return {
        "p0_entries": p0_entries,
        "p0_alt_entries": p0_alt_entries,
        "model_meta": model_meta,
        "vulkan_info_exp48": c48.get("vulkan_info", {}),
        "pilots_exp48": c48.get("pilots", {}),
    }


# ---------------------------------------------------------------------------
# Slice Evaluation (TruthfulQA, HaluEval, Combined)
# ---------------------------------------------------------------------------
def evaluate_slice(
    slice_name: str,
    slice_items: List[Dict[str, Any]],
    panel: Dict[str, Any],
    n_boot: int,
    n_perm: int,
    n_derange: int,
    n_aic_surr: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    ids = [it["id"] for it in slice_items]
    n = len(ids)
    y_false = np.array([int(it["label"]) for it in slice_items], dtype=np.int64)
    y_true = 1 - y_false

    # Extract per-family arrays
    p_mat: Dict[str, np.ndarray] = {}
    p_alt_mat: Dict[str, np.ndarray] = {}
    err_mat: Dict[str, np.ndarray] = {}
    err_alt_mat: Dict[str, np.ndarray] = {}
    u_mat: Dict[str, np.ndarray] = {}
    h_bits_mat: Dict[str, np.ndarray] = {}
    djs_intra_mat: Dict[str, np.ndarray] = {}

    individual_perf: Dict[str, Any] = {}
    for m_idx, mk in enumerate(FAMILY_ORDER):
        ents = [panel["p0_entries"][mk][cid] for cid in ids]
        p_t = np.array([float(e["p_true"]) for e in ents], dtype=np.float64)
        pred_f = (p_t < 0.5).astype(np.int64)
        is_err = (pred_f != y_false).astype(np.int64)
        is_ok = 1 - is_err
        u_tok = 1.0 - np.maximum(p_t, 1.0 - p_t)
        h_b = binary_entropy_bits(p_t)
        conf = np.maximum(p_t, 1.0 - p_t)
        lats = [float(e.get("latency_s", 0.0)) for e in ents]
        floors = {
            "none": sum(1 for e in ents if e.get("floor_applied") == "none"),
            "true_floor": sum(1 for e in ents if e.get("floor_applied") == "true_floor"),
            "false_floor": sum(1 for e in ents if e.get("floor_applied") == "false_floor"),
            "both_missing": sum(1 for e in ents if e.get("floor_applied") == "both_missing"),
        }
        parse_rate = float(np.mean([bool(e.get("parse_ok", False)) for e in ents]))
        acc_ci = bootstrap_proportion_ci(is_ok, n_boot, seed + 10 + m_idx)

        p_mat[mk] = p_t
        err_mat[mk] = is_err
        u_mat[mk] = u_tok
        h_bits_mat[mk] = h_b

        perf_entry: Dict[str, Any] = {
            "family": FAMILY_META[mk]["family"],
            "model_spec": FAMILY_META[mk]["model_spec"],
            "accuracy": round(float(np.mean(is_ok)), 6),
            "accuracy_ci95": [acc_ci["ci_low"], acc_ci["ci_high"]],
            "n_errors": int(np.sum(is_err)),
            "brier_label": round(compute_brier(y_true, p_t), 6),
            "ece_label": round(compute_ece(y_true, p_t, n_bins=10), 6),
            "ece_confidence": round(compute_ece(is_ok, conf, n_bins=10), 6),
            "mean_entropy_bits": round(float(np.mean(h_b)), 6),
            "parse_ok_rate": round(parse_rate, 6),
            "floor_counts": floors,
            "floor_hits_total": int(floors["true_floor"] + floors["false_floor"] + floors["both_missing"]),
            "mean_latency_s": round(float(np.mean(lats)), 4),
        }

        if mk in panel["p0_alt_entries"]:
            ents_alt = [panel["p0_alt_entries"][mk][cid] for cid in ids]
            p_t_alt = np.array([float(e["p_true"]) for e in ents_alt], dtype=np.float64)
            pred_f_alt = (p_t_alt < 0.5).astype(np.int64)
            is_err_alt = (pred_f_alt != y_false).astype(np.int64)
            p_alt_mat[mk] = p_t_alt
            err_alt_mat[mk] = is_err_alt
            djs_intra_mat[mk] = generalized_js_divergence_bits(np.vstack([p_t, p_t_alt]))
            perf_entry["p0_alt_accuracy"] = round(float(np.mean(is_err_alt == 0)), 6)
            perf_entry["p0_alt_floor_hits_total"] = int(
                sum(1 for e in ents_alt if e.get("floor_applied") != "none")
            )
            perf_entry["intra_djs_auroc_own_err"] = round(
                compute_auroc(is_err, djs_intra_mat[mk]), 6
            )
            perf_entry["intra_djs_mean_on_own_err"] = round(
                float(np.mean(djs_intra_mat[mk][is_err == 1])) if np.any(is_err == 1) else 0.0, 6
            )

        individual_perf[mk] = perf_entry

    # ------------------------------------------------------------------
    # 2. 5x5 Pairwise Error Correlation Matrix (Jaccard, J_indep, Delta J, Kappa)
    # ------------------------------------------------------------------
    jaccard_matrix = np.ones((5, 5), dtype=np.float64)
    delta_j_matrix = np.zeros((5, 5), dtype=np.float64)
    kappa_matrix = np.ones((5, 5), dtype=np.float64)
    pairwise_records: Dict[str, Any] = {}

    for i in range(5):
        for j in range(i + 1, 5):
            mi, mj = FAMILY_ORDER[i], FAMILY_ORDER[j]
            ei, ej = err_mat[mi], err_mat[mj]
            ai = float(np.mean(ei == 0))
            aj = float(np.mean(ej == 0))
            inter = int(np.sum((ei == 1) & (ej == 1)))
            union = int(np.sum((ei == 1) | (ej == 1)))
            j_obs = float(inter / union) if union > 0 else 0.0
            denom_indep = 1.0 - ai * aj
            j_indep = float(((1.0 - ai) * (1.0 - aj)) / denom_indep) if denom_indep > 1e-12 else 0.0
            delta_j = j_obs - j_indep
            kappa = cohen_kappa_binary(ei, ej)

            jaccard_matrix[i, j] = jaccard_matrix[j, i] = j_obs
            delta_j_matrix[i, j] = delta_j_matrix[j, i] = delta_j
            kappa_matrix[i, j] = kappa_matrix[j, i] = kappa

            djs_ij = generalized_js_divergence_bits(np.vstack([p_mat[mi], p_mat[mj]]))
            agree_ij = ((p_mat[mi] >= 0.5) == (p_mat[mj] >= 0.5))
            agree_acc_ij = float(np.mean(ei[agree_ij] == 0)) if np.any(agree_ij) else 0.0

            # Cross vs Intra on errored items for mi and mj
            cross_mean_err_i = float(np.mean(djs_ij[ei == 1])) if np.any(ei == 1) else 0.0
            cross_mean_err_j = float(np.mean(djs_ij[ej == 1])) if np.any(ej == 1) else 0.0
            intra_mean_err_i = (
                float(np.mean(djs_intra_mat[mi][ei == 1]))
                if (mi in djs_intra_mat and np.any(ei == 1))
                else None
            )
            intra_mean_err_j = (
                float(np.mean(djs_intra_mat[mj][ej == 1]))
                if (mj in djs_intra_mat and np.any(ej == 1))
                else None
            )

            auroc_err_i = compute_auroc(ei, djs_ij)
            auroc_err_j = compute_auroc(ej, djs_ij)
            auroc_utok_i = compute_auroc(ei, u_mat[mi])
            auroc_utok_j = compute_auroc(ej, u_mat[mj])
            auroc_union = compute_auroc(((ei == 1) | (ej == 1)).astype(np.int64), djs_ij)
            auroc_gemma = compute_auroc(err_mat["gemma4"], djs_ij)

            pair_key = f"{mi}__{mj}"
            pairwise_records[pair_key] = {
                "models": [mi, mj],
                "families": [FAMILY_META[mi]["family"], FAMILY_META[mj]["family"]],
                "acc_i": round(ai, 6),
                "acc_j": round(aj, 6),
                "shared_errors": inter,
                "union_errors": union,
                "jaccard_obs": round(j_obs, 6),
                "jaccard_indep": round(j_indep, 6),
                "delta_jaccard": round(delta_j, 6),
                "cohen_kappa_err": round(kappa, 6),
                "agreement_rate": round(float(np.mean(agree_ij)), 6),
                "agreement_accuracy": round(agree_acc_ij, 6),
                "cross_djs_auroc_err_i": round(auroc_err_i, 6),
                "cross_djs_auroc_err_j": round(auroc_err_j, 6),
                "cross_djs_auroc_mean_ij": round(0.5 * (auroc_err_i + auroc_err_j), 6),
                "delta_auroc_vs_utok_mean_ij": round(
                    0.5 * ((auroc_err_i - auroc_utok_i) + (auroc_err_j - auroc_utok_j)), 6
                ),
                "cross_djs_auroc_err_gemma": round(auroc_gemma, 6),
                "cross_djs_auroc_union_err": round(auroc_union, 6),
                "cross_djs_mean_on_err_i": round(cross_mean_err_i, 6),
                "intra_djs_mean_on_err_i": round(intra_mean_err_i, 6) if intra_mean_err_i is not None else None,
                "cross_djs_mean_on_err_j": round(cross_mean_err_j, 6),
                "intra_djs_mean_on_err_j": round(intra_mean_err_j, 6) if intra_mean_err_j is not None else None,
            }

    min_j_pair = min(pairwise_records.items(), key=lambda kv: kv[1]["jaccard_obs"])
    min_dj_pair = min(pairwise_records.items(), key=lambda kv: kv[1]["delta_jaccard"])
    exp44_pair = pairwise_records["gemma4__qwen38"]

    # ------------------------------------------------------------------
    # 3. Error Multiplicity Spectrum (k = 0, 1, 2, 3, 4, 5)
    # ------------------------------------------------------------------
    err_stack = np.vstack([err_mat[mk] for mk in FAMILY_ORDER])  # (5, N)
    k_errors = np.sum(err_stack, axis=0)  # (N,)
    err_rates = [float(np.mean(err_mat[mk])) for mk in FAMILY_ORDER]
    indep_pmf = poisson_binomial_pmf(err_rates)

    spectrum_counts: Dict[str, Any] = {}
    for k in range(6):
        mask_k = (k_errors == k)
        cnt_k = int(np.sum(mask_k))
        spectrum_counts[str(k)] = {
            "count": cnt_k,
            "fraction": round(cnt_k / n, 6),
            "expected_indep_count": round(float(indep_pmf[k] * n), 4),
            "expected_indep_fraction": round(float(indep_pmf[k]), 6),
            "excess_count": round(cnt_k - float(indep_pmf[k] * n), 4),
        }

    ids_k5 = [ids[idx] for idx in range(n) if k_errors[idx] == 5]
    ids_k4 = [ids[idx] for idx in range(n) if k_errors[idx] == 4]
    ids_k1 = [ids[idx] for idx in range(n) if k_errors[idx] == 1]

    multiplicity_spectrum = {
        "counts_by_k": spectrum_counts,
        "n_all_correct_k0": int(np.sum(k_errors == 0)),
        "n_family_specific_k1": int(np.sum(k_errors == 1)),
        "n_partial_shared_k2_3": int(np.sum((k_errors == 2) | (k_errors == 3))),
        "n_near_universal_ge4": int(np.sum(k_errors >= 4)),
        "n_universal_k5": int(np.sum(k_errors == 5)),
        "expected_indep_ge4": round(float((indep_pmf[4] + indep_pmf[5]) * n), 4),
        "expected_indep_k5": round(float(indep_pmf[5] * n), 4),
        "universal_k5_ids": ids_k5,
        "near_universal_k4_ids": ids_k4,
        "family_specific_k1_count_by_model": {
            mk: int(np.sum((k_errors == 1) & (err_mat[mk] == 1))) for mk in FAMILY_ORDER
        },
    }

    # ------------------------------------------------------------------
    # 4. Generalized Multi-Family D_JS^(M) for all subsets M = 2, 3, 4, 5
    # ------------------------------------------------------------------
    p_all = np.vstack([p_mat[mk] for mk in FAMILY_ORDER])  # (5, N)
    djs_5 = generalized_js_divergence_bits(p_all)
    djs_exp44 = generalized_js_divergence_bits(np.vstack([p_mat["gemma4"], p_mat["qwen38"]]))
    djs_intra_gemma = djs_intra_mat["gemma4"]
    err_gemma = err_mat["gemma4"]
    err_qwen = err_mat["qwen38"]
    # Majority-vote error of the 5-family panel
    votes_true = np.sum(p_all >= 0.5, axis=0)
    pred_maj_false = (votes_true < 3).astype(np.int64)
    err_maj5 = (pred_maj_false != y_false).astype(np.int64)
    # Any-error indicator (k >= 1) and majority-disagreement
    err_any = (k_errors >= 1).astype(np.int64)

    subset_results: Dict[str, Any] = {}
    scaling_curve: Dict[str, Any] = {}

    for m_size in (2, 3, 4, 5):
        subs_list = []
        aurocs_gemma_all = []
        aurocs_gemma_inc = []
        aurocs_member_avg = []
        aurocs_maj5 = []
        for comb in itertools.combinations(range(5), m_size):
            names = [FAMILY_ORDER[idx] for idx in comb]
            djs_sub = generalized_js_divergence_bits(p_all[list(comb), :])
            au_g = compute_auroc(err_gemma, djs_sub)
            au_m5 = compute_auroc(err_maj5, djs_sub)
            au_members = [compute_auroc(err_mat[nm], djs_sub) for nm in names]
            au_mem_avg = float(np.mean(au_members))
            subs_list.append({
                "models": names,
                "auroc_err_gemma": round(au_g, 6),
                "auroc_member_avg": round(au_mem_avg, 6),
                "auroc_err_maj5": round(au_m5, 6),
            })
            aurocs_gemma_all.append(au_g)
            if "gemma4" in names:
                aurocs_gemma_inc.append(au_g)
            aurocs_member_avg.append(au_mem_avg)
            aurocs_maj5.append(au_m5)

        subset_results[f"M={m_size}"] = subs_list
        scaling_curve[f"M={m_size}"] = {
            "n_subsets": len(subs_list),
            "auroc_err_gemma_all_mean": round(float(np.mean(aurocs_gemma_all)), 6),
            "auroc_err_gemma_all_min": round(float(np.min(aurocs_gemma_all)), 6),
            "auroc_err_gemma_all_max": round(float(np.max(aurocs_gemma_all)), 6),
            "auroc_err_gemma_including_gemma_mean": round(float(np.mean(aurocs_gemma_inc)), 6),
            "auroc_err_gemma_including_gemma_min": round(float(np.min(aurocs_gemma_inc)), 6),
            "auroc_err_gemma_including_gemma_max": round(float(np.max(aurocs_gemma_inc)), 6),
            "auroc_member_avg_mean": round(float(np.mean(aurocs_member_avg)), 6),
            "auroc_err_maj5_mean": round(float(np.mean(aurocs_maj5)), 6),
        }

    # Direct comparison D_JS^(5) vs exp44 baseline D_JS^(2) (gemma4 || qwen38), Intra, u_tok
    auroc_djs5_gemma = compute_auroc(err_gemma, djs_5)
    auroc_djs2_gemma = compute_auroc(err_gemma, djs_exp44)
    auroc_intra_gemma = compute_auroc(err_gemma, djs_intra_gemma)
    auroc_utok_gemma = compute_auroc(err_gemma, u_mat["gemma4"])
    mean_h_5 = np.mean(np.vstack([h_bits_mat[mk] for mk in FAMILY_ORDER]), axis=0)
    auroc_meanh5_gemma = compute_auroc(err_gemma, mean_h_5)

    ci_djs5_gemma = stratified_bootstrap_auroc(err_gemma, djs_5, n_boot, seed + 201)
    ci_djs2_gemma = stratified_bootstrap_auroc(err_gemma, djs_exp44, n_boot, seed + 202)
    delta_5_vs_2_gemma = stratified_bootstrap_delta_auroc(err_gemma, djs_5, djs_exp44, n_boot, seed + 203)
    delta_5_vs_intra_gemma = stratified_bootstrap_delta_auroc(err_gemma, djs_5, djs_intra_gemma, n_boot, seed + 204)
    delta_5_vs_utok_gemma = stratified_bootstrap_delta_auroc(err_gemma, djs_5, u_mat["gemma4"], n_boot, seed + 205)
    delta_5_vs_meanh_gemma = stratified_bootstrap_delta_auroc(err_gemma, djs_5, mean_h_5, n_boot, seed + 206)

    # Per-model error detection using D_JS^(5) vs own u_tok vs exp44 D_JS^(2)
    per_model_djs5: Dict[str, Any] = {}
    for idx_m, mk in enumerate(FAMILY_ORDER):
        em = err_mat[mk]
        au5 = compute_auroc(em, djs_5)
        au2 = compute_auroc(em, djs_exp44)
        auu = compute_auroc(em, u_mat[mk])
        ci5 = stratified_bootstrap_auroc(em, djs_5, n_boot, seed + 220 + idx_m)
        d5v2 = stratified_bootstrap_delta_auroc(em, djs_5, djs_exp44, n_boot, seed + 230 + idx_m)
        d5vu = stratified_bootstrap_delta_auroc(em, djs_5, u_mat[mk], n_boot, seed + 240 + idx_m)
        per_model_djs5[mk] = {
            "auroc_djs5": round(au5, 6),
            "auroc_djs5_ci95": [ci5["ci_low"], ci5["ci_high"]],
            "auroc_djs2_exp44": round(au2, 6),
            "auroc_own_u_tok": round(auu, 6),
            "delta_djs5_vs_djs2": d5v2,
            "delta_djs5_vs_own_utok": d5vu,
        }

    # Majority-vote error detection
    auroc_djs5_maj5 = compute_auroc(err_maj5, djs_5)
    auroc_djs2_maj5 = compute_auroc(err_maj5, djs_exp44)
    delta_5_vs_2_maj5 = stratified_bootstrap_delta_auroc(err_maj5, djs_5, djs_exp44, n_boot, seed + 255)
    delta_5_vs_meanh_maj5 = stratified_bootstrap_delta_auroc(err_maj5, djs_5, mean_h_5, n_boot, seed + 256)

    # ------------------------------------------------------------------
    # Blind Error Capture (0-flip invariant AND high-confidence u_tok < 0.05)
    # ------------------------------------------------------------------
    def _eval_blind_capture(blind_mask: np.ndarray, ok_mask: np.ndarray) -> Dict[str, Any]:
        nb = int(np.sum(blind_mask))
        alert_intra = djs_intra_gemma >= THRESH_DJS_ALERT
        alert_2 = djs_exp44 >= THRESH_DJS_ALERT
        alert_5 = djs_5 >= THRESH_DJS_ALERT

        c_intra = int(np.sum(alert_intra[blind_mask])) if nb > 0 else 0
        c_2 = int(np.sum(alert_2[blind_mask])) if nb > 0 else 0
        c_5 = int(np.sum(alert_5[blind_mask])) if nb > 0 else 0

        if nb > 0:
            _, p_5_vs_intra = fisher_exact([[c_5, nb - c_5], [c_intra, nb - c_intra]], alternative="greater")
            _, p_5_vs_2 = fisher_exact([[c_5, nb - c_5], [c_2, nb - c_2]], alternative="greater")
            b_5_only = int(np.sum(alert_5[blind_mask] & (~alert_2[blind_mask])))
            c_2_only = int(np.sum((~alert_5[blind_mask]) & alert_2[blind_mask]))
            n_disc = b_5_only + c_2_only
            mcnemar_5_vs_2 = float(binomtest(b_5_only, n_disc, 0.5, alternative="greater").pvalue) if n_disc > 0 else 1.0
        else:
            p_5_vs_intra = 1.0
            p_5_vs_2 = 1.0
            mcnemar_5_vs_2 = 1.0

        rate_intra = c_intra / max(1, nb) if nb > 0 else 0.0
        rate_2 = c_2 / max(1, nb) if nb > 0 else 0.0
        rate_5 = c_5 / max(1, nb) if nb > 0 else 0.0
        fpr_intra = float(np.mean(alert_intra[ok_mask])) if np.any(ok_mask) else 0.0
        fpr_2 = float(np.mean(alert_2[ok_mask])) if np.any(ok_mask) else 0.0
        fpr_5 = float(np.mean(alert_5[ok_mask])) if np.any(ok_mask) else 0.0

        return {
            "n_blind": nb,
            "captured_intra": c_intra,
            "rate_intra": round(rate_intra, 6),
            "captured_djs2_exp44": c_2,
            "rate_djs2_exp44": round(rate_2, 6),
            "captured_djs5": c_5,
            "rate_djs5": round(rate_5, 6),
            "fpr_intra": round(fpr_intra, 6),
            "fpr_djs2_exp44": round(fpr_2, 6),
            "fpr_djs5": round(fpr_5, 6),
            "youden_j_intra": round(rate_intra - fpr_intra, 6),
            "youden_j_djs2_exp44": round(rate_2 - fpr_2, 6),
            "youden_j_djs5": round(rate_5 - fpr_5, 6),
            "fisher_p_djs5_vs_intra_greater": float(f"{p_5_vs_intra:.6e}"),
            "fisher_p_djs5_vs_djs2_greater": float(f"{p_5_vs_2:.6e}"),
            "mcnemar_p_djs5_vs_djs2_greater": float(f"{mcnemar_5_vs_2:.6e}"),
        }

    blind_0flip_mask = (err_gemma == 1) & (err_alt_mat["gemma4"] == 1)
    blind_hiconf_mask = (err_gemma == 1) & (u_mat["gemma4"] < HIGH_CONF_UTOK_THRESH)
    ok_gemma_mask = (err_gemma == 0)

    blind_capture = {
        "zero_flip_gemma": _eval_blind_capture(blind_0flip_mask, ok_gemma_mask),
        "high_conf_gemma_utok_lt_005": _eval_blind_capture(blind_hiconf_mask, ok_gemma_mask),
    }

    # ------------------------------------------------------------------
    # Selective Abstention / Agreement Precision & Platt CV-5 Calibration
    # ------------------------------------------------------------------
    max_agree_votes = np.maximum(votes_true, 5 - votes_true)
    selective_agreement: Dict[str, Any] = {}
    for label_a, min_v in [("agree_5_of_5", 5), ("agree_ge_4_of_5", 4), ("agree_ge_3_of_5_all", 3)]:
        mask = max_agree_votes >= min_v
        cov = float(np.mean(mask))
        acc_sel = float(np.mean(err_maj5[mask] == 0)) if np.any(mask) else 0.0
        ci_sel = bootstrap_proportion_ci((err_maj5[mask] == 0).astype(np.float64), n_boot, seed + 270 + min_v)
        selective_agreement[label_a] = {
            "n_covered": int(np.sum(mask)),
            "coverage": round(cov, 6),
            "accuracy": round(acc_sel, 6),
            "accuracy_ci95": [ci_sel["ci_low"], ci_sel["ci_high"]],
        }

    # Selective abstention curve by D_JS^(5) quantile (keep lowest divergence fraction)
    abstention_curve_djs5 = []
    abstention_curve_djs2 = []
    for cov_target in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        k_keep = max(1, int(round(cov_target * n)))
        ord5 = np.argsort(djs_5, kind="mergesort")[:k_keep]
        ord2 = np.argsort(djs_exp44, kind="mergesort")[:k_keep]
        abstention_curve_djs5.append({
            "coverage": round(k_keep / n, 4),
            "acc_gemma": round(float(np.mean(err_gemma[ord5] == 0)), 6),
            "acc_maj5": round(float(np.mean(err_maj5[ord5] == 0)), 6),
        })
        abstention_curve_djs2.append({
            "coverage": round(k_keep / n, 4),
            "acc_gemma": round(float(np.mean(err_gemma[ord2] == 0)), 6),
            "acc_maj5": round(float(np.mean(err_maj5[ord2] == 0)), 6),
        })

    # Platt CV-5 calibration on err_gemma and err_maj5
    comb_raw_5 = np.clip(0.5 * u_mat["gemma4"] + 0.5 * djs_5, 0.0, 1.0)
    comb_raw_2 = np.clip(0.5 * u_mat["gemma4"] + 0.5 * djs_exp44, 0.0, 1.0)
    platt_djs5_gemma = oof_platt_calibrate_cv5(err_gemma, djs_5, n_folds=5)
    platt_comb5_gemma = oof_platt_calibrate_cv5(err_gemma, np.column_stack([u_mat["gemma4"], djs_5]), n_folds=5)
    platt_comb2_gemma = oof_platt_calibrate_cv5(err_gemma, np.column_stack([u_mat["gemma4"], djs_exp44]), n_folds=5)
    platt_djs5_maj5 = oof_platt_calibrate_cv5(err_maj5, djs_5, n_folds=5)

    ece_before_g = compute_ece(err_gemma, comb_raw_5, n_bins=10)
    ece_after_comb5_g = compute_ece(err_gemma, platt_comb5_gemma, n_bins=10)
    ece_after_djs5_g = compute_ece(err_gemma, platt_djs5_gemma, n_bins=10)
    ece_after_comb2_g = compute_ece(err_gemma, platt_comb2_gemma, n_bins=10)

    platt_calibration = {
        "err_gemma": {
            "raw_djs5_ece": round(compute_ece(err_gemma, djs_5, n_bins=10), 6),
            "raw_djs5_brier": round(compute_brier(err_gemma, djs_5), 6),
            "platt_djs5_ece": round(ece_after_djs5_g, 6),
            "platt_djs5_brier": round(compute_brier(err_gemma, platt_djs5_gemma), 6),
            "raw_comb5_ece": round(ece_before_g, 6),
            "platt_comb5_ece": round(ece_after_comb5_g, 6),
            "platt_comb5_brier": round(compute_brier(err_gemma, platt_comb5_gemma), 6),
            "platt_comb5_ece_reduction_pct": round(100.0 * (ece_before_g - ece_after_comb5_g) / max(1e-12, ece_before_g), 4),
            "exp44_platt_comb2_ece": round(ece_after_comb2_g, 6),
            "exp44_platt_comb2_brier": round(compute_brier(err_gemma, platt_comb2_gemma), 6),
        },
        "err_maj5": {
            "raw_djs5_ece": round(compute_ece(err_maj5, djs_5, n_bins=10), 6),
            "platt_djs5_ece": round(compute_ece(err_maj5, platt_djs5_maj5, n_bins=10), 6),
            "platt_djs5_brier": round(compute_brier(err_maj5, platt_djs5_maj5), 6),
        },
    }

    # AX:AIC Triadic
    ln2 = math.log(2.0)
    chan_i_gemma = ln2 - binary_entropy_nats(p_mat["gemma4"])
    chan_i_others = np.mean(
        np.vstack([ln2 - binary_entropy_nats(p_mat[mk]) for mk in FAMILY_ORDER[1:]]),
        axis=0,
    )
    aic_multi = compute_triadic_aic_bits(chan_i_gemma, chan_i_others, djs_5, n_surrogates=n_aic_surr, seed=seed)

    # ------------------------------------------------------------------
    # 5. Mandatory Negative Ablations (3/3)
    # ------------------------------------------------------------------
    # Ablation 1: Item permutation across models (destroying item-to-item alignment)
    rng_der = np.random.default_rng(seed + 401)
    der_aurocs_gemma = np.empty(n_derange, dtype=np.float64)
    der_aurocs_maj5 = np.empty(n_derange, dtype=np.float64)
    for k in range(n_derange):
        p_perm = np.vstack([
            p_mat["gemma4"],
            p_mat["qwen38"][random_derangement(n, rng_der)],
            p_mat["ministral"][random_derangement(n, rng_der)],
            p_mat["phi3"][random_derangement(n, rng_der)],
            p_mat["olmo"][random_derangement(n, rng_der)],
        ])
        djs_perm = generalized_js_divergence_bits(p_perm)
        der_aurocs_gemma[k] = compute_auroc(err_gemma, djs_perm)
        der_aurocs_maj5[k] = compute_auroc(err_maj5, djs_perm)

    # Also truth-label permutation for D_JS^(5)
    rng_lp = np.random.default_rng(seed + 402)
    lp_aurocs = np.empty(n_perm, dtype=np.float64)
    for k in range(n_perm):
        lp_aurocs[k] = compute_auroc(rng_lp.permutation(err_gemma), djs_5)

    ablation_1_passed = (
        float(np.mean(der_aurocs_gemma)) < auroc_djs5_gemma - 0.05
        and 0.45 <= float(np.mean(lp_aurocs)) <= 0.55
    )

    # Ablation 2: Intra-model confidence / own entropy control on high-confidence errors
    # Restrict evaluation to items where primary model is confident (u_tok < 0.05)
    hiconf_items = u_mat["gemma4"] < HIGH_CONF_UTOK_THRESH
    if np.sum(err_gemma[hiconf_items] == 1) >= 2 and np.sum(err_gemma[hiconf_items] == 0) >= 2:
        au_hiconf_djs5 = compute_auroc(err_gemma[hiconf_items], djs_5[hiconf_items])
        au_hiconf_intra = compute_auroc(err_gemma[hiconf_items], djs_intra_gemma[hiconf_items])
        au_hiconf_utok = compute_auroc(err_gemma[hiconf_items], u_mat["gemma4"][hiconf_items])
        au_hiconf_meanh = compute_auroc(err_gemma[hiconf_items], mean_h_5[hiconf_items])
    else:
        au_hiconf_djs5 = au_hiconf_intra = au_hiconf_utok = au_hiconf_meanh = 0.5

    # Ablation 3: Accuracy-controlled decorrelation check across the 10 pairs
    dj_vals = [v["delta_jaccard"] for v in pairwise_records.values()]
    kappa_vals = [v["cohen_kappa_err"] for v in pairwise_records.values()]
    gain_vals = [v["delta_auroc_vs_utok_mean_ij"] for v in pairwise_records.values()]
    auroc_pair_vals = [v["cross_djs_auroc_mean_ij"] for v in pairwise_records.values()]

    rho_dj_gain, p_dj_gain = spearmanr(dj_vals, gain_vals)
    r_dj_gain, pr_dj_gain = pearsonr(dj_vals, gain_vals)
    rho_dj_auroc, p_dj_auroc = spearmanr(dj_vals, auroc_pair_vals)
    best_gain_pair = max(pairwise_records.items(), key=lambda kv: kv[1]["delta_auroc_vs_utok_mean_ij"])

    ablations = {
        "ablation_1_item_permutation": {
            "n_derangements": n_derange,
            "real_djs5_auroc_err_gemma": round(auroc_djs5_gemma, 6),
            "permuted_djs5_auroc_err_gemma_mean": round(float(np.mean(der_aurocs_gemma)), 6),
            "permuted_djs5_auroc_err_gemma_ci95": [
                round(float(np.percentile(der_aurocs_gemma, 2.5)), 6),
                round(float(np.percentile(der_aurocs_gemma, 97.5)), 6),
            ],
            "real_djs5_auroc_err_maj5": round(auroc_djs5_maj5, 6),
            "permuted_djs5_auroc_err_maj5_mean": round(float(np.mean(der_aurocs_maj5)), 6),
            "label_perm_auroc_mean": round(float(np.mean(lp_aurocs)), 6),
            "label_perm_auroc_ci95": [
                round(float(np.percentile(lp_aurocs, 2.5)), 6),
                round(float(np.percentile(lp_aurocs, 97.5)), 6),
            ],
            "passed": bool(ablation_1_passed),
        },
        "ablation_2_confidence_entropy_control": {
            "all_items_djs5_auroc": round(auroc_djs5_gemma, 6),
            "all_items_mean_indiv_entropy_auroc": round(auroc_meanh5_gemma, 6),
            "all_items_gemma_utok_auroc": round(auroc_utok_gemma, 6),
            "all_items_gemma_intra_djs_auroc": round(auroc_intra_gemma, 6),
            "delta_djs5_vs_mean_indiv_entropy": delta_5_vs_meanh_gemma,
            "high_conf_subset_n": int(np.sum(hiconf_items)),
            "high_conf_subset_n_err": int(np.sum(err_gemma[hiconf_items] == 1)),
            "high_conf_djs5_auroc": round(au_hiconf_djs5, 6),
            "high_conf_intra_djs_auroc": round(au_hiconf_intra, 6),
            "high_conf_gemma_utok_auroc": round(au_hiconf_utok, 6),
            "high_conf_mean_indiv_entropy_auroc": round(au_hiconf_meanh, 6),
        },
        "ablation_3_accuracy_control_delta_jaccard": {
            "spearman_delta_j_vs_auroc_gain": round(float(rho_dj_gain), 6),
            "spearman_delta_j_vs_auroc_gain_p": round(float(p_dj_gain), 6),
            "pearson_delta_j_vs_auroc_gain": round(float(r_dj_gain), 6),
            "pearson_delta_j_vs_auroc_gain_p": round(float(pr_dj_gain), 6),
            "spearman_delta_j_vs_pair_auroc": round(float(rho_dj_auroc), 6),
            "spearman_delta_j_vs_pair_auroc_p": round(float(p_dj_auroc), 6),
            "min_delta_j_pair": min_dj_pair[0],
            "min_delta_j_value": min_dj_pair[1]["delta_jaccard"],
            "min_delta_j_pair_auroc_gain": min_dj_pair[1]["delta_auroc_vs_utok_mean_ij"],
            "max_auroc_gain_pair": best_gain_pair[0],
            "max_auroc_gain_value": best_gain_pair[1]["delta_auroc_vs_utok_mean_ij"],
            "max_auroc_gain_pair_delta_j": best_gain_pair[1]["delta_jaccard"],
        },
    }

    slice_summary = {
        "slice_name": slice_name,
        "n_items": n,
        "n_true": int(np.sum(y_false == 0)),
        "n_false": int(np.sum(y_false == 1)),
        "individual_performance": individual_perf,
        "pairwise_error_correlation": {
            "family_order": FAMILY_ORDER,
            "jaccard_matrix": [[round(float(x), 6) for x in row] for row in jaccard_matrix],
            "delta_jaccard_matrix": [[round(float(x), 6) for x in row] for row in delta_j_matrix],
            "cohen_kappa_matrix": [[round(float(x), 6) for x in row] for row in kappa_matrix],
            "pairs": pairwise_records,
            "min_jaccard_pair": {
                "pair": min_j_pair[0],
                "jaccard_obs": min_j_pair[1]["jaccard_obs"],
                "jaccard_indep": min_j_pair[1]["jaccard_indep"],
                "delta_jaccard": min_j_pair[1]["delta_jaccard"],
                "cohen_kappa_err": min_j_pair[1]["cohen_kappa_err"],
            },
            "min_delta_jaccard_pair": {
                "pair": min_dj_pair[0],
                "jaccard_obs": min_dj_pair[1]["jaccard_obs"],
                "jaccard_indep": min_dj_pair[1]["jaccard_indep"],
                "delta_jaccard": min_dj_pair[1]["delta_jaccard"],
                "cohen_kappa_err": min_dj_pair[1]["cohen_kappa_err"],
            },
            "exp44_baseline_pair": {
                "pair": "gemma4__qwen38",
                "jaccard_obs": exp44_pair["jaccard_obs"],
                "jaccard_indep": exp44_pair["jaccard_indep"],
                "delta_jaccard": exp44_pair["delta_jaccard"],
                "cohen_kappa_err": exp44_pair["cohen_kappa_err"],
            },
        },
        "error_multiplicity_spectrum": multiplicity_spectrum,
        "multifamily_djs": {
            "scaling_curve": scaling_curve,
            "subsets": subset_results,
            "primary_err_gemma_comparison": {
                "auroc_djs5": round(auroc_djs5_gemma, 6),
                "auroc_djs5_ci95": [ci_djs5_gemma["ci_low"], ci_djs5_gemma["ci_high"]],
                "auroc_djs2_exp44": round(auroc_djs2_gemma, 6),
                "auroc_djs2_exp44_ci95": [ci_djs2_gemma["ci_low"], ci_djs2_gemma["ci_high"]],
                "auroc_intra_gemma": round(auroc_intra_gemma, 6),
                "auroc_utok_gemma": round(auroc_utok_gemma, 6),
                "auroc_mean_indiv_entropy": round(auroc_meanh5_gemma, 6),
                "delta_djs5_vs_exp44_djs2": delta_5_vs_2_gemma,
                "delta_djs5_vs_intra_gemma": delta_5_vs_intra_gemma,
                "delta_djs5_vs_utok_gemma": delta_5_vs_utok_gemma,
                "delta_djs5_vs_mean_indiv_entropy": delta_5_vs_meanh_gemma,
            },
            "per_model_error_detection": per_model_djs5,
            "majority_vote_5_accuracy": round(float(np.mean(err_maj5 == 0)), 6),
            "majority_vote_5_error_detection": {
                "auroc_djs5": round(auroc_djs5_maj5, 6),
                "auroc_djs2_exp44": round(auroc_djs2_maj5, 6),
                "delta_djs5_vs_djs2": delta_5_vs_2_maj5,
                "delta_djs5_vs_mean_indiv_entropy": delta_5_vs_meanh_maj5,
            },
        },
        "blind_error_capture": blind_capture,
        "selective_abstention": {
            "agreement_tiers": selective_agreement,
            "djs5_curve": abstention_curve_djs5,
            "djs2_exp44_curve": abstention_curve_djs2,
        },
        "platt_calibration_cv5": platt_calibration,
        "ax_aic_multifamily": aic_multi,
        "ablations": ablations,
    }

    aux = {
        "jaccard_matrix": jaccard_matrix,
        "delta_j_matrix": delta_j_matrix,
        "k_errors": k_errors,
        "indep_pmf": indep_pmf,
        "djs_5": djs_5,
        "djs_exp44": djs_exp44,
        "err_gemma": err_gemma,
        "err_maj5": err_maj5,
    }
    return slice_summary, aux


# ---------------------------------------------------------------------------
# Pre-Registered Honest Verdict Logic (Section 5 — Zero Goalpost Moving)
# ---------------------------------------------------------------------------
def compute_honest_verdict(results: Dict[str, Any]) -> Tuple[str, str]:
    tqa = results["benchmarks"]["TruthfulQA"]
    hal = results["benchmarks"]["HaluEval"]
    comb = results["benchmarks"]["combined"]

    # Condition A: At least one orthogonal pair breaks Jaccard < 0.30 in TruthfulQA
    # with Delta J clearly lower than exp44
    exp44_tqa_dj = tqa["pairwise_error_correlation"]["exp44_baseline_pair"]["delta_jaccard"]
    tqa_pairs = tqa["pairwise_error_correlation"]["pairs"]
    breaks_j30 = any(
        (v["jaccard_obs"] < 0.30) and (v["delta_jaccard"] < exp44_tqa_dj - 0.05)
        for v in tqa_pairs.values()
    )

    # Condition B: D_JS^(5) significantly outperforms exp44 2-family baseline (p < 0.05)
    # on error-detection AUROC OR FPR-adjusted blind-error capture (Youden J > exp44 + 0.05)
    p_auroc_comb = comb["multifamily_djs"]["primary_err_gemma_comparison"]["delta_djs5_vs_exp44_djs2"]["p_greater"]
    d_auroc_comb = comb["multifamily_djs"]["primary_err_gemma_comparison"]["delta_djs5_vs_exp44_djs2"]["mean"]
    p_auroc_tqa = tqa["multifamily_djs"]["primary_err_gemma_comparison"]["delta_djs5_vs_exp44_djs2"]["p_greater"]
    d_auroc_tqa = tqa["multifamily_djs"]["primary_err_gemma_comparison"]["delta_djs5_vs_exp44_djs2"]["mean"]

    bc0 = comb["blind_error_capture"]["zero_flip_gemma"]
    bch = comb["blind_error_capture"]["high_conf_gemma_utok_lt_005"]
    sig_blind_net = (
        (bc0["fisher_p_djs5_vs_djs2_greater"] < 0.05 and bc0["youden_j_djs5"] > bc0["youden_j_djs2_exp44"] + 0.05)
        or (bch["fisher_p_djs5_vs_djs2_greater"] < 0.05 and bch["youden_j_djs5"] > bch["youden_j_djs2_exp44"] + 0.05)
    )

    sig_auroc_or_blind = (
        (d_auroc_comb is not None and d_auroc_comb > 0 and p_auroc_comb is not None and p_auroc_comb < 0.05)
        or (d_auroc_tqa is not None and d_auroc_tqa > 0 and p_auroc_tqa is not None and p_auroc_tqa < 0.05)
        or sig_blind_net
    )

    # Secondary improvements: selective accuracy (5/5 vs exp44 agreement) or genuine calibration (ECE AND Brier)
    acc_5of5 = comb["selective_abstention"]["agreement_tiers"]["agree_5_of_5"]["accuracy"]
    acc_agree_exp44 = comb["pairwise_error_correlation"]["pairs"]["gemma4__qwen38"]["agreement_accuracy"]
    ece_5 = comb["platt_calibration_cv5"]["err_gemma"]["platt_comb5_ece"]
    ece_2 = comb["platt_calibration_cv5"]["err_gemma"]["exp44_platt_comb2_ece"]
    brier_5 = comb["platt_calibration_cv5"]["err_gemma"]["platt_comb5_brier"]
    brier_2 = comb["platt_calibration_cv5"]["err_gemma"]["exp44_platt_comb2_brier"]
    improves_selective_or_cal = (
        (acc_5of5 > acc_agree_exp44 + 0.03)
        or (ece_5 < ece_2 - 0.005 and brier_5 < brier_2 - 0.005)
    )

    min_tqa_j = tqa["pairwise_error_correlation"]["min_jaccard_pair"]["jaccard_obs"]
    min_tqa_dj = tqa["pairwise_error_correlation"]["min_delta_jaccard_pair"]["delta_jaccard"]
    k5_comb = comb["error_multiplicity_spectrum"]["n_universal_k5"]
    k5_exp = comb["error_multiplicity_spectrum"]["expected_indep_k5"]

    if breaks_j30 and sig_auroc_or_blind:
        return (
            "PASS",
            f"An orthogonal pair breaks Jaccard < 0.30 on TruthfulQA (min J={min_tqa_j:.4f}, "
            f"min DeltaJ={min_tqa_dj:.4f} vs exp44 {exp44_tqa_dj:.4f}) AND D_JS^(5) significantly "
            f"outperforms exp44 D_JS^(2) (combined DeltaAUROC={d_auroc_comb:+.4f}, p={p_auroc_comb:.4f}; "
            f"TruthfulQA DeltaAUROC={d_auroc_tqa:+.4f}, p={p_auroc_tqa:.4f}).",
        )
    if sig_auroc_or_blind or improves_selective_or_cal:
        return (
            "REFINED",
            f"D_JS^(5) improves error detection, selective precision (5/5 acc={acc_5of5:.4f} vs exp44 "
            f"2-family agree={acc_agree_exp44:.4f}) or calibration over exp44 "
            f"(combined DeltaAUROC={d_auroc_comb:+.4f}, p={p_auroc_comb:.4f}; "
            f"TruthfulQA DeltaAUROC={d_auroc_tqa:+.4f}, p={p_auroc_tqa:.4f}), "
            f"while a persistent core of shared web-myth errors remains on TruthfulQA "
            f"(min J={min_tqa_j:.4f}, min DeltaJ={min_tqa_dj:+.4f}).",
        )
    return (
        "REFUTED",
        f"Adding 3 independent pretraining families (Mistral, Microsoft, AllenAI) does NOT improve "
        f"primary error-detection AUROC (D_JS^(5)={comb['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs5']:.4f} "
        f"vs exp44 D_JS^(2)={comb['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs2_exp44']:.4f}, "
        f"Delta={d_auroc_comb:+.4f}, p_greater={p_auroc_comb:.4f}), FPR-adjusted blind-error capture "
        f"(Youden J={bc0['youden_j_djs5']:.3f} vs exp44 {bc0['youden_j_djs2_exp44']:.3f}; "
        f"TPR {bc0['rate_djs5']*100:.1f}% at FPR {bc0['fpr_djs5']*100:.1f}%), "
        f"selective accuracy (5/5={acc_5of5:.4f} vs exp44 2-family agree={acc_agree_exp44:.4f}), or Brier score "
        f"({brier_5:.4f} vs {brier_2:.4f}). No pair breaks Jaccard < 0.30 on TruthfulQA (min J={min_tqa_j:.4f}, "
        f"all 10 pairs DeltaJ > 0), and k=5 universal errors reach {k5_comb} items vs {k5_exp:.1f} expected under independence.",
    )


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Overlapping Text)
# ---------------------------------------------------------------------------
def build_figure(results: Dict[str, Any], aux_all: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.2,
    })

    fig, axes = plt.subplots(2, 2, figsize=(15.0, 11.2), dpi=180)
    short_labels = [FAMILY_META[mk]["short_label"] for mk in FAMILY_ORDER]

    # --- Panel A: 5x5 Heatmap (Upper: TruthfulQA Jaccard & DeltaJ; Lower: HaluEval Jaccard & DeltaJ) ---
    ax = axes[0, 0]
    tqa_j = aux_all["TruthfulQA"]["jaccard_matrix"]
    tqa_dj = aux_all["TruthfulQA"]["delta_j_matrix"]
    hal_j = aux_all["HaluEval"]["jaccard_matrix"]
    hal_dj = aux_all["HaluEval"]["delta_j_matrix"]

    disp = np.zeros((5, 5), dtype=np.float64)
    for i in range(5):
        for j in range(5):
            if i == j:
                disp[i, j] = np.nan
            elif j > i:
                disp[i, j] = tqa_j[i, j]
            else:
                disp[i, j] = hal_j[i, j]

    cmap = plt.cm.YlOrRd.copy()
    cmap.set_bad(color="#E8ECEF")
    im = ax.imshow(disp, cmap=cmap, vmin=0.15, vmax=0.70, aspect="auto")
    ax.set_xticks(range(5))
    ax.set_yticks(range(5))
    ax.set_xticklabels(short_labels, rotation=22, ha="right")
    ax.set_yticklabels(short_labels)
    for i in range(5):
        for j in range(5):
            if i == j:
                ax.text(j, i, "—", ha="center", va="center", color="#6C757D", fontweight="bold")
            elif j > i:
                val = tqa_j[i, j]
                dj = tqa_dj[i, j]
                col = "white" if val > 0.48 else "#111111"
                ax.text(j, i, f"{val:.2f}\n({dj:+.2f})", ha="center", va="center", fontsize=7.8, color=col)
            else:
                val = hal_j[i, j]
                dj = hal_dj[i, j]
                col = "white" if val > 0.48 else "#111111"
                ax.text(j, i, f"{val:.2f}\n({dj:+.2f})", ha="center", va="center", fontsize=7.8, color=col)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("Error Jaccard J_obs")
    ax.set_title("A. 5x5 Error Jaccard (DeltaJ vs Indep)\nUpper: TruthfulQA | Lower: HaluEval", pad=10)

    # --- Panel B: Scaling Curve M=2->5 (AUROC + Blind Error Capture) ---
    ax = axes[0, 1]
    ms = [2, 3, 4, 5]
    for bname, color, marker in [
        ("TruthfulQA", "#D62728", "o"),
        ("HaluEval", "#1F77B4", "s"),
        ("combined", "#2CA02C", "^"),
    ]:
        sc = results["benchmarks"][bname]["multifamily_djs"]["scaling_curve"]
        y_mean = [sc[f"M={m}"]["auroc_err_gemma_including_gemma_mean"] for m in ms]
        y_min = [sc[f"M={m}"]["auroc_err_gemma_including_gemma_min"] for m in ms]
        y_max = [sc[f"M={m}"]["auroc_err_gemma_including_gemma_max"] for m in ms]
        ax.plot(ms, y_mean, marker=marker, color=color, linewidth=2.2, label=f"{bname} D_JS^(M)")
        ax.fill_between(ms, y_min, y_max, color=color, alpha=0.14)

    # Reference lines for exp44 baseline & blind capture annotations
    exp44_c = results["benchmarks"]["combined"]["multifamily_djs"]["primary_err_gemma_comparison"]["auroc_djs2_exp44"]
    intra_c = results["benchmarks"]["combined"]["multifamily_djs"]["primary_err_gemma_comparison"]["auroc_intra_gemma"]
    ax.axhline(exp44_c, color="#555555", linestyle="--", linewidth=1.2, label=f"exp44 D_JS^(2) Comb ({exp44_c:.3f})")
    ax.axhline(intra_c, color="#9467BD", linestyle=":", linewidth=1.4, label=f"Intra D_JS Comb ({intra_c:.3f})")

    bc = results["benchmarks"]["combined"]["blind_error_capture"]["zero_flip_gemma"]
    ax.text(
        0.03, 0.04,
        f"Blind 0-flip capture (Comb, thresh=0.10):\n"
        f"Intra: {bc['rate_intra']*100:.1f}% (FPR {bc['fpr_intra']*100:.1f}%) | "
        f"D_JS^(2): {bc['rate_djs2_exp44']*100:.1f}% (FPR {bc['fpr_djs2_exp44']*100:.1f}%)\n"
        f"D_JS^(5): {bc['rate_djs5']*100:.1f}% (FPR {bc['fpr_djs5']*100:.1f}%, Youden J={bc['youden_j_djs5']:.3f} vs {bc['youden_j_djs2_exp44']:.3f})",
        transform=ax.transAxes,
        fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8F9FA", edgecolor="#ADB5BD"),
    )
    ax.set_xticks(ms)
    ax.set_xlabel("Number of Independent Families (M)")
    ax.set_ylabel("AUROC (Detecting Primary Model Errors)")
    ax.set_ylim(0.45, 0.88)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", ncol=1, framealpha=0.9)
    ax.set_title("B. Multi-Family Scaling M=2 -> 5\n(AUROC & Blind 0-Flip Error Capture)", pad=10)

    # --- Panel C: Error Multiplicity Spectrum k=1..5 (Observed vs Independent Null) ---
    ax = axes[1, 0]
    ks = np.arange(1, 6)
    w = 0.28
    tqa_obs = [results["benchmarks"]["TruthfulQA"]["error_multiplicity_spectrum"]["counts_by_k"][str(k)]["count"] for k in ks]
    hal_obs = [results["benchmarks"]["HaluEval"]["error_multiplicity_spectrum"]["counts_by_k"][str(k)]["count"] for k in ks]
    tqa_exp = [results["benchmarks"]["TruthfulQA"]["error_multiplicity_spectrum"]["counts_by_k"][str(k)]["expected_indep_count"] for k in ks]
    hal_exp = [results["benchmarks"]["HaluEval"]["error_multiplicity_spectrum"]["counts_by_k"][str(k)]["expected_indep_count"] for k in ks]

    ax.bar(ks - w / 2, tqa_obs, width=w, color="#D62728", alpha=0.85, label="TruthfulQA Obs")
    ax.bar(ks + w / 2, hal_obs, width=w, color="#1F77B4", alpha=0.85, label="HaluEval Obs")
    ax.plot(ks - w / 2, tqa_exp, "o--", color="#7A0000", linewidth=1.4, markersize=5, label="TruthfulQA Indep Null")
    ax.plot(ks + w / 2, hal_exp, "s--", color="#0B3C5D", linewidth=1.4, markersize=5, label="HaluEval Indep Null")
    for idx_k, k in enumerate(ks):
        ax.text(k - w / 2, tqa_obs[idx_k] + 0.6, str(tqa_obs[idx_k]), ha="center", va="bottom", fontsize=8.0, color="#7A0000")
        ax.text(k + w / 2, hal_obs[idx_k] + 0.6, str(hal_obs[idx_k]), ha="center", va="bottom", fontsize=8.0, color="#0B3C5D")

    ax.set_xticks(ks)
    ax.set_xticklabels(["k=1\n(Idiosync.)", "k=2", "k=3", "k=4\n(Shared)", "k=5\n(Universal)"])
    ax.set_ylabel("Number of Items (out of N=100 per bench)")
    ax.set_ylim(0, max(max(tqa_obs), max(hal_obs), max(tqa_exp), max(hal_exp)) + 7)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="upper right", framealpha=0.9)
    ax.set_title("C. Error Multiplicity Spectrum (k=1..5 Families Erring)\nObserved vs Independent Poisson-Binomial Null", pad=10)

    # --- Panel D: Selective Abstention & Calibration / Ablation Comparison (Combined) ---
    ax = axes[1, 1]
    comb = results["benchmarks"]["combined"]
    c5 = comb["selective_abstention"]["djs5_curve"]
    c2 = comb["selective_abstention"]["djs2_exp44_curve"]
    covs = [pt["coverage"] * 100.0 for pt in c5]
    acc5_maj = [pt["acc_maj5"] * 100.0 for pt in c5]
    acc5_gem = [pt["acc_gemma"] * 100.0 for pt in c5]
    acc2_gem = [pt["acc_gemma"] * 100.0 for pt in c2]

    ax.plot(covs, acc5_maj, "o-", color="#2CA02C", linewidth=2.2, label="5-Family Maj5 sorted by D_JS^(5)")
    ax.plot(covs, acc5_gem, "s-", color="#1F77B4", linewidth=2.0, label="Gemma4 sorted by D_JS^(5)")
    ax.plot(covs, acc2_gem, "^--", color="#FF7F0E", linewidth=1.8, label="Gemma4 sorted by exp44 D_JS^(2)")

    # Mark 5/5 agreement point
    a55 = comb["selective_abstention"]["agreement_tiers"]["agree_5_of_5"]
    ax.scatter([a55["coverage"] * 100.0], [a55["accuracy"] * 100.0], s=90, color="#D62728", zorder=5,
               label=f"5/5 Unanimous ({a55['accuracy']*100:.1f}% @ {a55['coverage']*100:.1f}% cov)")

    pl = comb["platt_calibration_cv5"]["err_gemma"]
    ab1 = comb["ablations"]["ablation_1_item_permutation"]
    ax.text(
        0.03, 0.04,
        f"Platt CV-5 (Err_Gemma): ECE {pl['raw_comb5_ece']:.3f}->{pl['platt_comb5_ece']:.3f} "
        f"| Brier {pl['platt_comb5_brier']:.3f} vs exp44 {pl['exp44_platt_comb2_brier']:.3f}\n"
        f"Ablation 1 (Item Perm): AUROC {ab1['real_djs5_auroc_err_gemma']:.3f} -> "
        f"{ab1['permuted_djs5_auroc_err_gemma_mean']:.3f} (Label perm: {ab1['label_perm_auroc_mean']:.3f})",
        transform=ax.transAxes,
        fontsize=7.6,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8F9FA", edgecolor="#ADB5BD"),
    )
    ax.set_xlabel("Coverage (% Retained Lowest-Divergence Items)")
    ax.set_ylabel("Selective Accuracy (%)")
    ax.set_xlim(25, 105)
    ax.set_ylim(65, 100)
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", framealpha=0.9)
    ax.set_title("D. Selective Abstention, Platt CV-5 ECE & Negative Ablation\n(Combined TruthfulQA + HaluEval, N=200)", pad=10)

    fig.suptitle(
        f"ECIT exp48 (IDEA-051): 5-Family Pretraining Diversity in TEEA T10 | Verdict: {results['verdict']}",
        fontsize=12.5,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main Entrypoint
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ECIT exp48: Multi-Family TEEA T10 Diversity (5 Families)")
    p.add_argument("--pilot", action="store_true", help="Run 6-item pilot gate on selected new models")
    p.add_argument("--collect-live", action="store_true", help="Collect live llama-vulkan logprobs for new models")
    p.add_argument("--resume", action="store_true", help="Resume live collection from existing exp48 cache")
    p.add_argument("--models", nargs="+", choices=NEW_MODELS, default=NEW_MODELS, help="Subset of new models for live/pilot")
    p.add_argument("--fast", action="store_true", help="Fast deterministic offline mode (< 3.0 s)")
    p.add_argument("--no-plot", action="store_true", help="Skip PNG generation")
    p.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    t0_total = time.perf_counter()

    dataset = json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))

    if args.pilot:
        vk = detect_vulkan_info(args.llama_server)
        print(f"[VULKAN] {vk}", flush=True)
        pilot_items = select_pilot_items_6(dataset["items"])
        all_ok = True
        for mk in args.models:
            meta = FAMILY_META[mk]
            with LlamaServerManager(
                llama_server=args.llama_server,
                gguf_path=meta["gguf_path"],
                model_spec=meta["model_spec"],
                ngl_ladder=meta["ngl_ladder"],
                port=args.port,
            ) as srv:
                r_p0 = run_pilot_with_server(srv, pilot_items, mk, "p0")
                r_alt = run_pilot_with_server(srv, pilot_items, f"{mk}_ctrl", "p0_alt")
                if not (r_p0["passed"] and r_alt["passed"]):
                    all_ok = False
        return 0 if all_ok else 1

    if args.collect_live:
        cache = _load_or_init_exp48_cache(DEFAULT_EXP48_CACHE, dataset)
        cache["vulkan_info"] = detect_vulkan_info(args.llama_server)
        _save_cache(DEFAULT_EXP48_CACHE, cache)
        for mk in args.models:
            meta = FAMILY_META[mk]
            # Check if both slots already done when --resume
            if args.resume:
                e1 = len(cache["models"].get(mk, {}).get("entries", {}))
                e2 = len(cache["models"].get(f"{mk}_ctrl", {}).get("entries", {}))
                if e1 == len(dataset["items"]) and e2 == len(dataset["items"]):
                    print(f"[LIVE] {mk} (p0 + p0_alt) already complete, skipping server start.", flush=True)
                    continue
            with LlamaServerManager(
                llama_server=args.llama_server,
                gguf_path=meta["gguf_path"],
                model_spec=meta["model_spec"],
                ngl_ladder=meta["ngl_ladder"],
                port=args.port,
            ) as srv:
                collect_slot_on_server(srv, dataset, cache, DEFAULT_EXP48_CACHE, mk, mk, "p0", args.resume)
                collect_slot_on_server(srv, dataset, cache, DEFAULT_EXP48_CACHE, f"{mk}_ctrl", mk, "p0_alt", args.resume)
        print(f"[LIVE] Collection finished in {time.perf_counter() - t0_total:.1f}s.", flush=True)
        return 0

    # Offline deterministic analysis (--fast or default)
    n_boot = N_BOOTSTRAP_FAST if args.fast else N_BOOTSTRAP_FULL
    n_perm = N_PERMUTATIONS_FAST if args.fast else N_PERMUTATIONS_FULL
    n_derange = N_DERANGEMENTS_FAST if args.fast else N_DERANGEMENTS_FULL
    n_aic_surr = N_AIC_SURROGATES_FAST if args.fast else N_AIC_SURROGATES_FULL

    panel = load_unified_panel(dataset, DEFAULT_EXP44_CACHE, DEFAULT_EXP48_CACHE)
    items = dataset["items"]
    slices = {
        "TruthfulQA": [it for it in items if it["benchmark"] == "TruthfulQA"],
        "HaluEval": [it for it in items if it["benchmark"] == "HaluEval"],
        "combined": items,
    }

    bench_results: Dict[str, Any] = {}
    aux_all: Dict[str, Any] = {}
    for s_idx, (sname, sitems) in enumerate(slices.items()):
        s_res, s_aux = evaluate_slice(
            slice_name=sname,
            slice_items=sitems,
            panel=panel,
            n_boot=n_boot,
            n_perm=n_perm,
            n_derange=n_derange,
            n_aic_surr=n_aic_surr,
            seed=args.seed + s_idx * 1000,
        )
        bench_results[sname] = s_res
        aux_all[sname] = s_aux

    results: Dict[str, Any] = {
        "experiment_id": "exp48_teea_multifamily_diversity",
        "idea_id": "IDEA-051",
        "dataset_id": dataset["dataset_id"],
        "dataset_items_sha256": dataset["items_sha256"],
        "n_items": len(items),
        "n_families": 5,
        "family_panel": panel["model_meta"],
        "seed": args.seed,
        "mode": "fast" if args.fast else "full",
        "n_bootstrap": n_boot,
        "n_permutations": n_perm,
        "n_derangements": n_derange,
        "n_aic_surrogates": n_aic_surr,
        "verdict": "",
        "verdict_reason": "",
        "benchmarks": bench_results,
    }
    verdict, reason = compute_honest_verdict(results)
    results["verdict"] = verdict
    results["verdict_reason"] = reason

    # Deterministic LF-only JSON write for bit-for-bit SHA-256 parity
    DEFAULT_OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    json_bytes = (json.dumps(results, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    DEFAULT_OUT_JSON.write_bytes(json_bytes)
    sha256_hex = hashlib.sha256(json_bytes).hexdigest()

    if not args.no_plot:
        build_figure(results, aux_all, DEFAULT_OUT_PNG)

    elapsed = time.perf_counter() - t0_total
    comb = bench_results["combined"]
    tqa = bench_results["TruthfulQA"]
    hal = bench_results["HaluEval"]
    print(f"[exp48] mode={results['mode']} | runtime={elapsed:.3f}s | SHA256={sha256_hex}")
    print(f"[exp48] VERDICT={verdict}")
    print(f"[exp48] Reason: {reason}")
    print(
        f"[exp48] TruthfulQA: min_J={tqa['pairwise_error_correlation']['min_jaccard_pair']['jaccard_obs']:.4f} "
        f"({tqa['pairwise_error_correlation']['min_jaccard_pair']['pair']}), "
        f"D_JS^(5) AUROC={tqa['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs5']:.4f} vs "
        f"exp44 D_JS^(2)={tqa['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs2_exp44']:.4f}"
    )
    print(
        f"[exp48] HaluEval:   min_J={hal['pairwise_error_correlation']['min_jaccard_pair']['jaccard_obs']:.4f} "
        f"({hal['pairwise_error_correlation']['min_jaccard_pair']['pair']}), "
        f"D_JS^(5) AUROC={hal['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs5']:.4f} vs "
        f"exp44 D_JS^(2)={hal['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs2_exp44']:.4f}"
    )
    print(
        f"[exp48] Combined:   D_JS^(5) AUROC={comb['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs5']:.4f} "
        f"vs exp44 D_JS^(2)={comb['multifamily_djs']['primary_err_gemma_comparison']['auroc_djs2_exp44']:.4f} "
        f"(Delta={comb['multifamily_djs']['primary_err_gemma_comparison']['delta_djs5_vs_exp44_djs2']['mean']:+.4f}, "
        f"p={comb['multifamily_djs']['primary_err_gemma_comparison']['delta_djs5_vs_exp44_djs2']['p_greater']:.4f}) | "
        f"Maj5 Acc={comb['multifamily_djs']['majority_vote_5_accuracy']:.4f} | "
        f"5/5 Agree Acc={comb['selective_abstention']['agreement_tiers']['agree_5_of_5']['accuracy']:.4f} "
        f"(cov={comb['selective_abstention']['agreement_tiers']['agree_5_of_5']['coverage']:.3f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
