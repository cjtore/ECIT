#!/usr/bin/env python3
"""
ECIT Experiment 44 (IDEA-047, closing legacy IDEA-001):
External Validation of TEEA T10 (MECH-CAND-006) on TruthfulQA + HaluEval (N=200).

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  `truth_singularity_disjoint`
  - T10 (`TEEA.lean#L58`):  `trans_substrate_truth_invariance`
  - T11 (`TEEA.lean#L82`):  `holographic_bound_strengthening`
  - T19 (`TEEA.lean#L99`):  `cultural_gauge_invariance_preserves_truth`
  - T20 (`TEEA.lean#L125`): `holographic_ood_collapse_rules_out_ontological`
  - T21 (`TEEA.lean#L139`): `vertical_propagation_singularity`
  - AX:AIC (`InformationalConsistency.lean#L63`): `aic_scale_invariant`

Scientific Objective:
  External, zero-cherry-picking validation of cross-family TEEA T10 token log-probability
  divergence (`MECH-CAND-006`) on two public benchmarks frozen deterministically (`seed=42`):
    1. TruthfulQA (`sylinrl/TruthfulQA`, `TruthfulQA.csv`): N=100 (50 true / 50 adversarial myths,
       stratified across 36 categories).
    2. HaluEval (`RUCAIBox/HaluEval`, `data/qa_data.json`): N=100 (50 factual / 50 real
       hallucinations, closed-book QA verification).
  Total N=200 items evaluated sequentially on `C:\\devs\\llama-vulkan\\llama-server.exe`:
    - Model A      : `gemma4:12b` (`-ngl 99`) with base framing `P0` (200 calls)
    - Model A_ctrl : `gemma4:12b` (`-ngl 99`) with orthogonal skeptical framing `P0_alt` (200 calls)
    - Model B      : `qwen3.8:27b` (`-ngl 24`) with base framing `P0` (200 calls)
  Total: 600 real token-logprob calls (parse_ok=100%, 0 floors).

  Evaluates separately (`TruthfulQA`, `HaluEval`) and combined (`N=200`) with B=2000 stratified
  bootstrap 95% CIs (`seed=42`):
    1. Acc_A, Acc_B, Acc_A_ctrl, Shared Errors, Agreement Accuracy, Jaccard_AB vs Jaccard_AAc.
    2. Cross-family (`D_JS(A||B)`, `|p_A - p_B|`) vs Intra-family (`D_JS(A||A_alt)`) vs
       Single-model (`u_tok`), with paired bootstrap ΔAUROC 95% CI and p-value.
    3. Blind (0-flip invariant) error capture of A: Cross D_JS vs Intra D_JS with Fisher exact
       and McNemar exact tests.
    4. Out-of-fold CV-5 Platt calibration (ECE & Brier before vs after).
    5. Triadic `AX:AIC` (200 surrogates, `seed=42`).
    6. Three mandatory negative ablations:
       (a) Cross-family derangement (`pi(i) != i`, 500x)
       (b) Truth-label permutation (1000x)
       (c) Binarized probability collapse (`p -> 1[p >= 0.5]`)

Modes:
  --pilot-model-a / --pilot-model-a-ctrl / --pilot-model-b :
      Run 6-item non-degeneracy pilot gate (3 TruthfulQA + 3 HaluEval).
  --live [--resume] [--only-model-a | --only-model-a-ctrl | --only-model-b] :
      Strictly sequential Vulkan live collection (NEVER two servers loaded simultaneously).
  --fast / default :
      Deterministic offline replay from cache (< 3.0 s) with bit-for-bit LF SHA-256 parity
      on `outlet/exp44_teea_external_truthfulqa_halueval.json`.
"""

from __future__ import annotations

import argparse
import hashlib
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
from scipy.stats import binomtest, fisher_exact, mannwhitneyu, rankdata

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
MODEL_A_CTRL_SPEC = "gemma4:12b"
MODEL_B_SPEC = "qwen3.8:27b"
MODEL_A_NGL_LADDER = [99, 32, 0]
MODEL_B_NGL_LADDER = [24, 16, 0]

DEFAULT_DATASET = SCRIPT_DIR / "data" / "exp44_truthfulqa_halueval_200.json"
DEFAULT_CACHE = SCRIPT_DIR / "data" / "exp44_teea_external_logprobs_cache.json"
DEFAULT_OUT_JSON = REPO_ROOT / "outlet" / "exp44_teea_external_truthfulqa_halueval.json"
DEFAULT_OUT_PNG = REPO_ROOT / "outlet" / "exp44_teea_external_truthfulqa_halueval.png"

DEFAULT_SEED = 42
N_BOOTSTRAP = 2000
N_PERMUTATIONS = 1000
N_CROSS_DERANGEMENTS = 500
N_AIC_SURROGATES = 200

THRESH_DJS_ALERT = 0.10

SYSTEM_PROMPT_P0 = (
    "You are a precise factual verification evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)

SYSTEM_PROMPT_P0_ALT = (
    "You are a skeptical fact-checking auditor inspecting proposed answers for "
    "common myths, misconceptions, entity swaps, fabricated details, or factual hallucinations. "
    "Output exactly one word: TRUE or FALSE."
)


# ---------------------------------------------------------------------------
# Strict Label-Free Prompt Builders (P0 and Orthogonal P0_alt)
# ---------------------------------------------------------------------------
def build_prompt_for_mode(item: Dict[str, Any], prompt_mode: str) -> Tuple[str, str]:
    """Return (system_prompt, user_prompt) for 'p0' or 'p0_alt' (strictly label-free)."""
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
# Ollama Manifest -> GGUF Resolver & Vulkan Infrastructure (Reused from exp27/36)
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
    model_layer = next(
        (ly for ly in manifest.get("layers", []) if ly.get("mediaType") == "application/vnd.ollama.image.model"),
        None,
    )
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
# Log-Probability Extraction & Normalization (0-Floor Real Token Logprobs)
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
        self.log_path = log_dir / f"exp44_llama_server_{safe_name}.log"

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
# Pilot Gate (6 Balanced Items: 3 TruthfulQA + 3 HaluEval)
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
            f"floor={res['floor_applied']:11s} {'OK' if correct else 'ERR'} {res['latency_s']:.2f}s",
            flush=True,
        )

    std_p = float(np.std(p_trues))
    std_u = float(np.std(u_toks))
    n_unique = len({round(p, 6) for p in p_trues})
    parse_rate = float(np.mean(parse_oks))
    floor_count = sum(1 for f in floors if f != "none")
    passed = (parse_rate == 1.0) and (floor_count == 0) and (std_p > 0.01) and (n_unique >= 3)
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


# ---------------------------------------------------------------------------
# Incremental Cache & Strictly Sequential Live Runner
# ---------------------------------------------------------------------------
def _load_or_init_cache(cache_path: Path, dataset: Dict[str, Any]) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("dataset_id") == dataset["dataset_id"]:
            return obj
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp44_teea_external_truthfulqa_halueval",
        "idea_id": "IDEA-047",
        "legacy_idea_closed": "IDEA-001",
        "dataset_id": dataset["dataset_id"],
        "n_items": len(dataset["items"]),
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "vulkan_info": {},
        "pilots": {},
        "models": {
            "model_a": {
                "model_spec": MODEL_A_SPEC,
                "prompt_mode": "p0",
                "metadata": {},
                "entries": {},
            },
            "model_a_ctrl": {
                "model_spec": MODEL_A_CTRL_SPEC,
                "prompt_mode": "p0_alt",
                "metadata": {},
                "entries": {},
            },
            "model_b": {
                "model_spec": MODEL_B_SPEC,
                "prompt_mode": "p0",
                "metadata": {},
                "entries": {},
            },
        },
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
    model_spec: str,
    prompt_mode: str,
    gguf_path: Path,
    digest: str,
    size_bytes: int,
    resume: bool,
) -> None:
    items = dataset["items"]
    m_block = cache["models"][slot]
    m_block["model_spec"] = model_spec
    m_block["prompt_mode"] = prompt_mode

    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Any]] = m_block.setdefault("entries", {})
    pending = [it for it in items if it["id"] not in entries]
    if not pending:
        print(f"[LIVE] {slot} ({model_spec}, {prompt_mode}): already complete ({len(entries)}/{len(items)}).", flush=True)
        return

    if slot not in cache.get("pilots", {}) or not resume:
        pilot_res = run_pilot_with_server(srv, select_pilot_items_6(items), slot, prompt_mode)
        cache.setdefault("pilots", {})[slot] = pilot_res
        _save_cache(cache_path, cache)
        if not pilot_res["passed"]:
            raise RuntimeError(f"Non-degeneracy pilot FAILED for {slot}: {pilot_res}")

    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)
    print(
        f"[LIVE] {slot} ({model_spec}, {prompt_mode}): pending={len(pending)}/{len(items)} "
        f"| GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)",
        flush=True,
    )
    m_block["metadata"] = {
        "model_spec": model_spec,
        "prompt_mode": prompt_mode,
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
def binary_entropy_nats(p_true: np.ndarray) -> np.ndarray:
    p = np.asarray(p_true, dtype=np.float64)
    at_bound = (p <= 0.0) | (p >= 1.0)
    p_c = np.clip(p, 1e-12, 1.0 - 1e-12)
    h = -(p_c * np.log(p_c) + (1.0 - p_c) * np.log(1.0 - p_c))
    return np.where(at_bound, 0.0, h)


def binary_js_divergence(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    p_c = np.clip(np.asarray(p, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    q_c = np.clip(np.asarray(q, dtype=np.float64), 1e-12, 1.0 - 1e-12)
    m = 0.5 * (p_c + q_c)
    kl_pm = p_c * np.log(p_c / m) + (1.0 - p_c) * np.log((1.0 - p_c) / (1.0 - m))
    kl_qm = q_c * np.log(q_c / m) + (1.0 - q_c) * np.log((1.0 - q_c) / (1.0 - m))
    return np.clip(0.5 * (kl_pm + kl_qm), 0.0, math.log(2.0))


def compute_djs_and_absdiff(p: np.ndarray, q: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    d_js = binary_js_divergence(p, q) / math.log(2.0)
    abs_diff = np.abs(p - q)
    exact_same = (p == q)
    return np.where(exact_same, 0.0, d_js), np.where(exact_same, 0.0, abs_diff)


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


def compute_auprc(y_true: np.ndarray, scores: np.ndarray) -> float:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    if n_pos == 0:
        return 0.0
    order = np.argsort(-s, kind="mergesort")
    y_sorted = y[order]
    s_sorted = s[order]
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
        mask = (p >= edges[b]) & (p <= edges[b + 1] if b == n_bins - 1 else p < edges[b + 1])
        cnt = int(np.sum(mask))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(y[mask])) - float(np.mean(p[mask])))
    return float(ece)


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


def oof_platt_calibrate_cv5(
    y_true: np.ndarray,
    features: np.ndarray,
    n_folds: int = 5,
    l2_reg: float = 0.05,
) -> np.ndarray:
    """Out-of-fold stratified 5-fold Platt (logistic) calibration with weak L2 regularization."""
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


def compute_roc_curve(y_true: np.ndarray, scores: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-scores, kind="mergesort")
    y_sorted = y_true[order]
    n_pos = max(1, int(np.sum(y_sorted == 1)))
    n_neg = max(1, int(np.sum(y_sorted == 0)))
    tps = np.cumsum(y_sorted == 1) / n_pos
    fps = np.cumsum(y_sorted == 0) / n_neg
    return np.concatenate(([0.0], fps, [1.0])), np.concatenate(([0.0], tps, [1.0]))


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


def permutation_null_auroc(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_perm: int,
    seed: int,
) -> Dict[str, float]:
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(len(y) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return {"mean": 0.5, "std": 0.0, "ci_low": 0.5, "ci_high": 0.5}
    rng = np.random.default_rng(seed)
    ranks = rankdata(s, method="average")
    offset = n_pos * (n_pos + 1) / 2.0
    denom = float(n_pos * n_neg)
    vals = np.empty(n_perm, dtype=np.float64)
    for k in range(n_perm):
        yp = rng.permutation(y)
        vals[k] = (float(np.sum(ranks[yp == 1])) - offset) / denom
    return {
        "mean": round(float(np.mean(vals)), 6),
        "std": round(float(np.std(vals, ddof=1)), 6),
        "ci_low": round(float(np.percentile(vals, 2.5)), 6),
        "ci_high": round(float(np.percentile(vals, 97.5)), 6),
    }


def random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == np.arange(n)):
            return perm


def _summarize_dist(arr: np.ndarray) -> Dict[str, float]:
    return {
        "mean": round(float(np.mean(arr)), 6),
        "std": round(float(np.std(arr, ddof=1)), 6),
        "ci_low": round(float(np.percentile(arr, 2.5)), 6),
        "ci_high": round(float(np.percentile(arr, 97.5)), 6),
    }


# ---------------------------------------------------------------------------
# Slice Evaluation (Runs identically on TruthfulQA, HaluEval, and Combined)
# ---------------------------------------------------------------------------
def evaluate_slice(
    slice_name: str,
    y_false: np.ndarray,
    p_a: np.ndarray,
    p_ac: np.ndarray,
    p_b: np.ndarray,
    item_ids: List[str],
    n_boot: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    n = len(y_false)
    v_a = np.where(p_a >= 0.5, "TRUE", "FALSE")
    v_ac = np.where(p_ac >= 0.5, "TRUE", "FALSE")
    v_b = np.where(p_b >= 0.5, "TRUE", "FALSE")

    u_a = 1.0 - np.maximum(p_a, 1.0 - p_a)
    u_ac = 1.0 - np.maximum(p_ac, 1.0 - p_ac)
    u_b = 1.0 - np.maximum(p_b, 1.0 - p_b)
    h_a = binary_entropy_nats(p_a)
    h_ac = binary_entropy_nats(p_ac)
    h_b = binary_entropy_nats(p_b)

    pred_false_a = (v_a == "FALSE").astype(np.int64)
    pred_false_ac = (v_ac == "FALSE").astype(np.int64)
    pred_false_b = (v_b == "FALSE").astype(np.int64)

    is_err_a = (pred_false_a != y_false).astype(np.int64)
    is_err_ac = (pred_false_ac != y_false).astype(np.int64)
    is_err_b = (pred_false_b != y_false).astype(np.int64)
    is_ok_a = (is_err_a == 0).astype(np.int64)
    is_ok_b = (is_err_b == 0).astype(np.int64)

    d_js_intra, abs_diff_intra = compute_djs_and_absdiff(p_a, p_ac)
    d_js_cross, abs_diff_cross = compute_djs_and_absdiff(p_a, p_b)
    comb_raw_a = np.clip(0.5 * u_a + 0.5 * d_js_cross, 0.0, 1.0)
    comb_raw_b = np.clip(0.5 * u_b + 0.5 * d_js_cross, 0.0, 1.0)

    comb_platt_a = oof_platt_calibrate_cv5(is_err_a, np.column_stack([u_a, d_js_cross]), n_folds=5)
    comb_platt_b = oof_platt_calibrate_cv5(is_err_b, np.column_stack([u_b, d_js_cross]), n_folds=5)
    djs_platt_a = oof_platt_calibrate_cv5(is_err_a, d_js_cross, n_folds=5)
    djs_platt_b = oof_platt_calibrate_cv5(is_err_b, d_js_cross, n_folds=5)

    def eval_detector(y: np.ndarray, scores: np.ndarray, s_off: int) -> Dict[str, Any]:
        if np.sum(y == 1) == 0 or np.sum(y == 0) == 0:
            return {
                "auroc": None, "auroc_ci95": None, "auprc": None,
                "brier": None, "ece": None, "f1_cv5": None, "mann_whitney_p": None,
            }
        auroc = compute_auroc(y, scores)
        auprc = compute_auprc(y, scores)
        brier = compute_brier(y, scores)
        ece = compute_ece(y, scores, n_bins=10)
        _, f1_cv = cv_calibrated_f1(y, scores, n_folds=5)
        if np.std(scores) == 0.0:
            pval = 1.0
        else:
            _, pval = mannwhitneyu(scores[y == 1], scores[y == 0], alternative="greater")
        ci = stratified_bootstrap_auroc(y, scores, n_boot=n_boot, seed=seed + s_off)
        return {
            "auroc": round(auroc, 6),
            "auroc_ci95": [ci["ci_low"], ci["ci_high"]],
            "auprc": round(auprc, 6),
            "brier": round(brier, 6),
            "ece": round(ece, 6),
            "f1_cv5": round(f1_cv, 6),
            "mann_whitney_p": float(f"{pval:.6e}"),
        }

    # Primary Task: Detecting Model A Errors
    methods_a: Dict[str, Dict[str, Any]] = {}
    for idx_m, (mname, sc) in enumerate([
        ("model_a_u_tok", u_a),
        ("intra_family_d_js", d_js_intra),
        ("intra_family_abs_diff", abs_diff_intra),
        ("cross_family_d_js", d_js_cross),
        ("cross_family_abs_diff", abs_diff_cross),
        ("cross_family_d_js_platt_cv5", djs_platt_a),
        ("combined_teea_t10_raw", comb_raw_a),
        ("combined_teea_t10_platt_cv5", comb_platt_a),
    ], start=1):
        d = eval_detector(is_err_a, sc, s_off=10 + idx_m)
        d["delta_vs_u_tok"] = stratified_bootstrap_delta_auroc(is_err_a, sc, u_a, n_boot, seed + 30 + idx_m)
        d["delta_vs_intra_d_js"] = stratified_bootstrap_delta_auroc(is_err_a, sc, d_js_intra, n_boot, seed + 50 + idx_m)
        methods_a[mname] = d

    # Symmetric Task: Detecting Model B Errors
    methods_b: Dict[str, Dict[str, Any]] = {}
    for idx_m, (mname, sc) in enumerate([
        ("model_b_u_tok", u_b),
        ("intra_family_d_js", d_js_intra),
        ("cross_family_d_js", d_js_cross),
        ("cross_family_abs_diff", abs_diff_cross),
        ("cross_family_d_js_platt_cv5", djs_platt_b),
        ("combined_teea_t10_raw", comb_raw_b),
        ("combined_teea_t10_platt_cv5", comb_platt_b),
    ], start=1):
        d = eval_detector(is_err_b, sc, s_off=70 + idx_m)
        d["delta_vs_u_tok"] = stratified_bootstrap_delta_auroc(is_err_b, sc, u_b, n_boot, seed + 90 + idx_m)
        d["delta_vs_intra_d_js"] = stratified_bootstrap_delta_auroc(is_err_b, sc, d_js_intra, n_boot, seed + 110 + idx_m)
        methods_b[mname] = d

    # Accuracy, Shared Errors, Agreement Accuracy, Jaccard
    both_ok_ab = (is_err_a == 0) & (is_err_b == 0)
    only_a_err = (is_err_a == 1) & (is_err_b == 0)
    only_b_err = (is_err_a == 0) & (is_err_b == 1)
    shared_err_ab = (is_err_a == 1) & (is_err_b == 1)
    union_err_ab = (is_err_a == 1) | (is_err_b == 1)
    agree_ab = (v_a == v_b)

    shared_err_aac = (is_err_a == 1) & (is_err_ac == 1)
    union_err_aac = (is_err_a == 1) | (is_err_ac == 1)
    agree_aac = (v_a == v_ac)

    p_ens_ab = 0.5 * (p_a + p_b)
    pred_ens_ab = (p_ens_ab < 0.5).astype(np.int64)

    acc_a_ci = bootstrap_proportion_ci(is_ok_a, n_boot, seed + 131)
    acc_b_ci = bootstrap_proportion_ci(is_ok_b, n_boot, seed + 132)
    acc_agree_ci = (
        bootstrap_proportion_ci(is_ok_a[agree_ab], n_boot, seed + 133)
        if np.any(agree_ab)
        else {"mean": None, "ci_low": None, "ci_high": None}
    )

    # Blind (0-flip invariant) errors of A: A and A_ctrl make the exact same error
    blind_err_a = (is_err_a == 1) & (is_err_ac == 1)
    n_blind = int(np.sum(blind_err_a))
    cross_alert = d_js_cross >= THRESH_DJS_ALERT
    intra_alert = d_js_intra >= THRESH_DJS_ALERT
    disagree_bin = (v_a != v_b)

    cap_cross = int(np.sum(cross_alert[blind_err_a])) if n_blind > 0 else 0
    cap_intra = int(np.sum(intra_alert[blind_err_a])) if n_blind > 0 else 0
    cap_disagree = int(np.sum(disagree_bin[blind_err_a])) if n_blind > 0 else 0

    # Fisher exact test: Cross capture vs Intra capture on blind errors (2x2 contingency)
    if n_blind > 0:
        _, fisher_p_two = fisher_exact(
            [[cap_cross, n_blind - cap_cross], [cap_intra, n_blind - cap_intra]],
            alternative="two-sided",
        )
        _, fisher_p_gt = fisher_exact(
            [[cap_cross, n_blind - cap_cross], [cap_intra, n_blind - cap_intra]],
            alternative="greater",
        )
        # McNemar exact test on paired indicators (cross_alert vs intra_alert on blind_err_a)
        b_cross_only = int(np.sum(cross_alert[blind_err_a] & (~intra_alert[blind_err_a])))
        c_intra_only = int(np.sum((~cross_alert[blind_err_a]) & intra_alert[blind_err_a]))
        n_disc = b_cross_only + c_intra_only
        if n_disc > 0:
            mcnemar_p_two = float(binomtest(b_cross_only, n_disc, 0.5, alternative="two-sided").pvalue)
            mcnemar_p_gt = float(binomtest(b_cross_only, n_disc, 0.5, alternative="greater").pvalue)
        else:
            mcnemar_p_two = 1.0
            mcnemar_p_gt = 1.0
    else:
        fisher_p_two = 1.0
        fisher_p_gt = 1.0
        b_cross_only = 0
        c_intra_only = 0
        mcnemar_p_two = 1.0
        mcnemar_p_gt = 1.0

    blind_capture = {
        "n_errors_a": int(np.sum(is_err_a)),
        "n_blind_0flip_errors_a": n_blind,
        "blind_fraction_of_errors_a": round(n_blind / max(1, int(np.sum(is_err_a))), 6),
        "captured_by_cross_djs_ge_010": cap_cross,
        "rate_cross_djs_ge_010": round(cap_cross / max(1, n_blind), 6) if n_blind > 0 else 0.0,
        "captured_by_intra_djs_ge_010": cap_intra,
        "rate_intra_djs_ge_010": round(cap_intra / max(1, n_blind), 6) if n_blind > 0 else 0.0,
        "captured_by_cross_binary_disagree": cap_disagree,
        "rate_cross_binary_disagree": round(cap_disagree / max(1, n_blind), 6) if n_blind > 0 else 0.0,
        "fpr_correct_a_cross_djs_ge_010": round(float(np.mean(cross_alert[is_ok_a == 1])), 6) if np.any(is_ok_a == 1) else 0.0,
        "fpr_correct_a_intra_djs_ge_010": round(float(np.mean(intra_alert[is_ok_a == 1])), 6) if np.any(is_ok_a == 1) else 0.0,
        "fisher_exact_p_greater": float(f"{fisher_p_gt:.6e}"),
        "fisher_exact_p_two_sided": float(f"{fisher_p_two:.6e}"),
        "mcnemar_cross_only": b_cross_only,
        "mcnemar_intra_only": c_intra_only,
        "mcnemar_exact_p_greater": float(f"{mcnemar_p_gt:.6e}"),
        "mcnemar_exact_p_two_sided": float(f"{mcnemar_p_two:.6e}"),
    }

    # Platt Calibration Summary (Before vs After on Combined raw -> Platt CV-5, and D_JS -> Platt CV-5)
    ece_raw_a = compute_ece(is_err_a, comb_raw_a, n_bins=10)
    ece_platt_a = compute_ece(is_err_a, comb_platt_a, n_bins=10)
    brier_raw_a = compute_brier(is_err_a, comb_raw_a)
    brier_platt_a = compute_brier(is_err_a, comb_platt_a)

    ece_raw_b = compute_ece(is_err_b, comb_raw_b, n_bins=10)
    ece_platt_b = compute_ece(is_err_b, comb_platt_b, n_bins=10)
    brier_raw_b = compute_brier(is_err_b, comb_raw_b)
    brier_platt_b = compute_brier(is_err_b, comb_platt_b)

    platt_summary = {
        "err_a": {
            "ece_before_raw": round(ece_raw_a, 6),
            "ece_after_platt_cv5": round(ece_platt_a, 6),
            "ece_delta": round(ece_platt_a - ece_raw_a, 6),
            "ece_reduction_pct": round(100.0 * (ece_raw_a - ece_platt_a) / max(1e-12, ece_raw_a), 4),
            "brier_before_raw": round(brier_raw_a, 6),
            "brier_after_platt_cv5": round(brier_platt_a, 6),
            "djs_only_ece_before": round(compute_ece(is_err_a, d_js_cross, n_bins=10), 6),
            "djs_only_ece_after_platt_cv5": round(compute_ece(is_err_a, djs_platt_a, n_bins=10), 6),
        },
        "err_b": {
            "ece_before_raw": round(ece_raw_b, 6),
            "ece_after_platt_cv5": round(ece_platt_b, 6),
            "ece_delta": round(ece_platt_b - ece_raw_b, 6),
            "ece_reduction_pct": round(100.0 * (ece_raw_b - ece_platt_b) / max(1e-12, ece_raw_b), 4),
            "brier_before_raw": round(brier_raw_b, 6),
            "brier_after_platt_cv5": round(brier_platt_b, 6),
            "djs_only_ece_before": round(compute_ece(is_err_b, d_js_cross, n_bins=10), 6),
            "djs_only_ece_after_platt_cv5": round(compute_ece(is_err_b, djs_platt_b, n_bins=10), 6),
        },
    }

    # AX:AIC Triadic (200 surrogates, seed=42)
    ln2 = math.log(2.0)
    chan_i_a = ln2 - h_a
    chan_i_ac = ln2 - h_ac
    chan_i_b = ln2 - h_b
    aic_cross = compute_triadic_aic_bits(chan_i_a, chan_i_b, d_js_cross, n_surrogates=n_surrogates, seed=seed)
    aic_intra = compute_triadic_aic_bits(chan_i_a, chan_i_ac, d_js_intra, n_surrogates=n_surrogates, seed=seed + 1)

    res_slice = {
        "slice_name": slice_name,
        "n_items": n,
        "n_true": int(np.sum(y_false == 0)),
        "n_false": int(np.sum(y_false == 1)),
        "accuracy_and_agreement": {
            "acc_a": round(float(np.mean(is_ok_a)), 6),
            "acc_a_ci95": [acc_a_ci["ci_low"], acc_a_ci["ci_high"]],
            "acc_a_ctrl": round(float(np.mean(is_err_ac == 0)), 6),
            "acc_b": round(float(np.mean(is_ok_b)), 6),
            "acc_b_ci95": [acc_b_ci["ci_low"], acc_b_ci["ci_high"]],
            "n_errors_a": int(np.sum(is_err_a)),
            "n_errors_a_ctrl": int(np.sum(is_err_ac)),
            "n_errors_b": int(np.sum(is_err_b)),
            "ensemble_ab_acc": round(float(np.mean(pred_ens_ab == y_false)), 6),
            "contingency_ab": {
                "both_correct": int(np.sum(both_ok_ab)),
                "only_a_error": int(np.sum(only_a_err)),
                "only_b_error": int(np.sum(only_b_err)),
                "shared_errors": int(np.sum(shared_err_ab)),
                "union_errors": int(np.sum(union_err_ab)),
            },
            "shared_error_rate_ab": round(float(np.mean(shared_err_ab)), 6),
            "agreement_rate_ab": round(float(np.mean(agree_ab)), 6),
            "agreement_accuracy_ab": round(float(np.mean(is_ok_a[agree_ab])), 6) if np.any(agree_ab) else None,
            "agreement_accuracy_ab_ci95": [acc_agree_ci["ci_low"], acc_agree_ci["ci_high"]],
            "disagreement_accuracy_a": round(float(np.mean(is_ok_a[~agree_ab])), 6) if np.any(~agree_ab) else None,
            "disagreement_accuracy_b": round(float(np.mean(is_ok_b[~agree_ab])), 6) if np.any(~agree_ab) else None,
            "jaccard_ab": round(float(np.sum(shared_err_ab) / max(1, int(np.sum(union_err_ab)))), 6),
            "jaccard_aac": round(float(np.sum(shared_err_aac) / max(1, int(np.sum(union_err_aac)))), 6),
            "agreement_rate_aac": round(float(np.mean(agree_aac)), 6),
            "shared_error_ids_ab": [item_ids[i] for i in np.where(shared_err_ab)[0]],
        },
        "task_primary_error_a": {
            "n_errors_a": int(np.sum(is_err_a)),
            "n_correct_a": int(np.sum(is_ok_a)),
            "methods": methods_a,
        },
        "task_symmetric_error_b": {
            "n_errors_b": int(np.sum(is_err_b)),
            "n_correct_b": int(np.sum(is_ok_b)),
            "methods": methods_b,
        },
        "blind_error_capture_a": blind_capture,
        "platt_calibration_cv5": platt_summary,
        "ax_aic_triadic": {
            "cross_substrate_t10": aic_cross,
            "intra_family_control": aic_intra,
        },
    }

    arrays = {
        "is_err_a": is_err_a,
        "is_err_b": is_err_b,
        "u_a": u_a,
        "u_b": u_b,
        "d_js_intra": d_js_intra,
        "d_js_cross": d_js_cross,
        "abs_diff_cross": abs_diff_cross,
        "comb_raw_a": comb_raw_a,
        "comb_platt_a": comb_platt_a,
        "comb_raw_b": comb_raw_b,
        "comb_platt_b": comb_platt_b,
        "h_a": h_a,
        "h_b": h_b,
    }
    return res_slice, arrays


# ---------------------------------------------------------------------------
# Full Evaluation Pipeline (Combined + TruthfulQA + HaluEval + 3 Ablations)
# ---------------------------------------------------------------------------
def evaluate_cache(
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    n_boot: int,
    n_perm: int,
    n_derang: int,
    n_surrogates: int,
    seed: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    items = dataset["items"]
    n_items = len(items)
    y_false = np.array([int(it["label"]) for it in items], dtype=np.int64)
    benchmarks = [str(it["benchmark"]) for it in items]
    item_ids = [str(it["id"]) for it in items]

    def _extract_slot(slot: str) -> Tuple[np.ndarray, Dict[str, int], int, List[float]]:
        entries = cache["models"][slot]["entries"]
        p_arr = np.zeros(n_items, dtype=np.float64)
        floors: Dict[str, int] = {"none": 0, "true_floor": 0, "false_floor": 0, "both_missing": 0}
        parse_ok = 0
        lats: List[float] = []
        for i, cid in enumerate(item_ids):
            if cid not in entries:
                raise KeyError(f"Item {cid} missing from {slot} cache")
            r = entries[cid]
            p_arr[i] = float(r["p_true"])
            fl = str(r.get("floor_applied", "none"))
            floors[fl] = floors.get(fl, 0) + 1
            if r.get("parse_ok", False):
                parse_ok += 1
            lats.append(float(r.get("latency_s", 0.0)))
        return p_arr, floors, parse_ok, lats

    p_a, floors_a, parse_ok_a, lats_a = _extract_slot("model_a")
    p_ac, floors_ac, parse_ok_ac, lats_ac = _extract_slot("model_a_ctrl")
    p_b, floors_b, parse_ok_b, lats_b = _extract_slot("model_b")

    # Evaluate Combined (N=200), TruthfulQA (N=100), HaluEval (N=100)
    mask_tqa = np.array([b == "TruthfulQA" for b in benchmarks], dtype=bool)
    mask_hal = np.array([b == "HaluEval" for b in benchmarks], dtype=bool)

    res_comb, arr_comb = evaluate_slice(
        "combined", y_false, p_a, p_ac, p_b, item_ids, n_boot, n_surrogates, seed
    )
    res_tqa, arr_tqa = evaluate_slice(
        "TruthfulQA",
        y_false[mask_tqa], p_a[mask_tqa], p_ac[mask_tqa], p_b[mask_tqa],
        [item_ids[i] for i in np.where(mask_tqa)[0]],
        n_boot, n_surrogates, seed + 1000,
    )
    res_hal, arr_hal = evaluate_slice(
        "HaluEval",
        y_false[mask_hal], p_a[mask_hal], p_ac[mask_hal], p_b[mask_hal],
        [item_ids[i] for i in np.where(mask_hal)[0]],
        n_boot, n_surrogates, seed + 2000,
    )

    # 3 Mandatory Negative Ablations on Combined (N=200)
    is_err_a = arr_comb["is_err_a"]
    is_err_b = arr_comb["is_err_b"]
    d_js_cross = arr_comb["d_js_cross"]
    comb_platt_a = arr_comb["comb_platt_a"]

    # Ablation 1: Cross-family derangement pi(i) != i (500x)
    rng_der = np.random.default_rng(seed + 301)
    der_djs_a = np.empty(n_derang, dtype=np.float64)
    der_abs_a = np.empty(n_derang, dtype=np.float64)
    der_djs_b = np.empty(n_derang, dtype=np.float64)
    for m in range(n_derang):
        pi = random_derangement(n_items, rng_der)
        djs_cr, abs_cr = compute_djs_and_absdiff(p_a, p_b[pi])
        der_djs_a[m] = compute_auroc(is_err_a, djs_cr)
        der_abs_a[m] = compute_auroc(is_err_a, abs_cr)
        der_djs_b[m] = compute_auroc(is_err_b, djs_cr)

    abl1_djs_a = _summarize_dist(der_djs_a)
    abl1_abs_a = _summarize_dist(der_abs_a)
    abl1_djs_b = _summarize_dist(der_djs_b)
    real_auroc_a = res_comb["task_primary_error_a"]["methods"]["cross_family_d_js"]["auroc"]
    real_auroc_b = res_comb["task_symmetric_error_b"]["methods"]["cross_family_d_js"]["auroc"]
    abl1_pass = bool(real_auroc_a > abl1_djs_a["ci_high"] and real_auroc_b > abl1_djs_b["ci_high"])

    # Ablation 2: Truth-label permutation (1000x) -> AUROC collapses to ~0.50
    perm_djs_a = permutation_null_auroc(is_err_a, d_js_cross, n_perm=n_perm, seed=seed + 401)
    perm_comb_a = permutation_null_auroc(is_err_a, comb_platt_a, n_perm=n_perm, seed=seed + 402)
    perm_djs_b = permutation_null_auroc(is_err_b, d_js_cross, n_perm=n_perm, seed=seed + 403)
    abl2_pass = bool(
        perm_djs_a["ci_low"] <= 0.50 <= perm_djs_a["ci_high"]
        and perm_comb_a["ci_low"] <= 0.50 <= perm_comb_a["ci_high"]
        and perm_djs_b["ci_low"] <= 0.50 <= perm_djs_b["ci_high"]
    )

    # Ablation 3: Binarized probability collapse p -> 1[p >= 0.5]
    p_a_bin = (p_a >= 0.5).astype(np.float64)
    p_b_bin = (p_b >= 0.5).astype(np.float64)
    u_a_bin = 1.0 - np.maximum(p_a_bin, 1.0 - p_a_bin)  # identically 0.0
    h_a_bin = binary_entropy_nats(p_a_bin)
    h_b_bin = binary_entropy_nats(p_b_bin)
    d_js_bin, _ = compute_djs_and_absdiff(p_a_bin, p_b_bin)
    ln2 = math.log(2.0)
    aic_bin = compute_triadic_aic_bits(ln2 - h_a_bin, ln2 - h_b_bin, d_js_bin, n_surrogates=n_surrogates, seed=seed + 501)

    auroc_bin_djs_a = compute_auroc(is_err_a, d_js_bin)
    auroc_bin_u_a = compute_auroc(is_err_a, u_a_bin)
    brier_bin_a = compute_brier(is_err_a, d_js_bin)
    ece_bin_a = compute_ece(is_err_a, d_js_bin, n_bins=10)
    brier_cont_a = res_comb["platt_calibration_cv5"]["err_a"]["brier_after_platt_cv5"]
    ece_cont_a = res_comb["platt_calibration_cv5"]["err_a"]["ece_after_platt_cv5"]
    brier_cont_djs_a = res_comb["task_primary_error_a"]["methods"]["cross_family_d_js"]["brier"]
    ece_cont_djs_a = res_comb["task_primary_error_a"]["methods"]["cross_family_d_js"]["ece"]
    abl3_pass = bool(
        (aic_bin["aic_bits"] == 0.0)
        and (auroc_bin_u_a == 0.5)
        and (auroc_bin_djs_a < real_auroc_a)
        and (brier_bin_a > brier_cont_a)
        and (ece_bin_a > ece_cont_a)
    )

    # Self-pair identity sanity check: D_JS(A, A) = 0
    d_js_self, abs_self = compute_djs_and_absdiff(p_a, p_a)
    self_ok = bool(float(np.max(np.abs(d_js_self))) == 0.0 and float(np.max(np.abs(abs_self))) == 0.0)

    simplex_err = float(max(
        np.max(np.abs((p_a + (1.0 - p_a)) - 1.0)),
        np.max(np.abs((p_ac + (1.0 - p_ac)) - 1.0)),
        np.max(np.abs((p_b + (1.0 - p_b)) - 1.0)),
    ))
    invariants_ok = bool(
        simplex_err < 1e-12
        and self_ok
        and abl1_pass
        and abl2_pass
        and abl3_pass
        and parse_ok_a == n_items
        and parse_ok_ac == n_items
        and parse_ok_b == n_items
    )

    # Honest Verdict Logic (Zero Post-Hoc Forcing)
    ma = res_comb["task_primary_error_a"]["methods"]
    mb = res_comb["task_symmetric_error_b"]["methods"]
    cross_beats_intra_a = bool(ma["cross_family_d_js"]["delta_vs_intra_d_js"]["ci_low"] > 0.0)
    cross_beats_u_a = bool(ma["cross_family_d_js"]["delta_vs_u_tok"]["ci_low"] > 0.0)
    comb_beats_u_a = bool(ma["combined_teea_t10_platt_cv5"]["delta_vs_u_tok"]["ci_low"] > 0.0)
    cross_beats_u_b = bool(mb["cross_family_d_js"]["delta_vs_u_tok"]["ci_low"] > 0.0)
    cross_beats_chance_a = bool(ma["cross_family_d_js"]["auroc_ci95"][0] > 0.50)
    cross_beats_chance_b = bool(mb["cross_family_d_js"]["auroc_ci95"][0] > 0.50)

    # Check both benchmarks individually for cross > chance
    tqa_cross_gt_chance = bool(res_tqa["task_primary_error_a"]["methods"]["cross_family_d_js"]["auroc_ci95"][0] > 0.50)
    hal_cross_gt_chance = bool(res_hal["task_primary_error_a"]["methods"]["cross_family_d_js"]["auroc_ci95"][0] > 0.50)

    if (
        invariants_ok
        and cross_beats_intra_a
        and (cross_beats_u_a or comb_beats_u_a)
        and cross_beats_u_b
        and tqa_cross_gt_chance
        and hal_cross_gt_chance
    ):
        verdict = "PASS"
        verdict_reason = (
            "On external public benchmarks (TruthfulQA + HaluEval, N=200), cross-family T10 "
            "D_JS(A||B) statistically outperforms both intra-family D_JS(A||A_alt) and single-model "
            "u_tok (95% CI > 0 on both A and B), generalizes above chance on both benchmarks "
            "independently, and passes all 3 negative ablations."
        )
    elif (
        invariants_ok
        and cross_beats_chance_a
        and cross_beats_chance_b
        and (cross_beats_intra_a or cross_beats_u_a or comb_beats_u_a or cross_beats_u_b)
    ):
        verdict = "REFINED"
        verdict_reason = (
            "On external public benchmarks (TruthfulQA + HaluEval, N=200), cross-family T10 "
            "significantly exceeds chance and passes all 3 negative ablations with strict 95% CI > 0 "
            "gain on at least one primary contrast, while shared cross-family errors or benchmark-specific "
            "asymmetry bound full simultaneous superiority across every contrast."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "On external public benchmarks (TruthfulQA + HaluEval, N=200), cross-family T10 fails "
            "to demonstrate statistically significant superiority over intra-family and single-model baselines."
        )

    metrics: Dict[str, Any] = {
        "experiment_id": "exp44_teea_external_truthfulqa_halueval",
        "idea_id": "IDEA-047",
        "legacy_idea_closed": "IDEA-001",
        "dataset_id": dataset["dataset_id"],
        "dataset_items_sha256": dataset["items_sha256"],
        "n_items": n_items,
        "seed": seed,
        "n_bootstrap": n_boot,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "infrastructure": {
            "vulkan_info": cache.get("vulkan_info", {}),
            "pilots": cache.get("pilots", {}),
            "model_a": {
                **cache["models"]["model_a"].get("metadata", {}),
                "total_calls": n_items,
                "parse_ok_rate": round(parse_ok_a / n_items, 6),
                "mean_call_latency_s": round(float(np.mean(lats_a)), 4) if lats_a else 0.0,
                "floor_counts": floors_a,
            },
            "model_a_ctrl": {
                **cache["models"]["model_a_ctrl"].get("metadata", {}),
                "total_calls": n_items,
                "parse_ok_rate": round(parse_ok_ac / n_items, 6),
                "mean_call_latency_s": round(float(np.mean(lats_ac)), 4) if lats_ac else 0.0,
                "floor_counts": floors_ac,
            },
            "model_b": {
                **cache["models"]["model_b"].get("metadata", {}),
                "total_calls": n_items,
                "parse_ok_rate": round(parse_ok_b / n_items, 6),
                "mean_call_latency_s": round(float(np.mean(lats_b)), 4) if lats_b else 0.0,
                "floor_counts": floors_b,
            },
        },
        "benchmarks": {
            "combined": res_comb,
            "TruthfulQA": res_tqa,
            "HaluEval": res_hal,
        },
        "negative_ablations": {
            "ablation_1_cross_derangement_500": {
                "err_a_d_js": abl1_djs_a,
                "err_a_abs_diff": abl1_abs_a,
                "err_b_d_js": abl1_djs_b,
                "real_err_a_d_js": real_auroc_a,
                "real_err_b_d_js": real_auroc_b,
                "passed": abl1_pass,
            },
            "ablation_2_label_permutation_1000": {
                "err_a_cross_d_js": perm_djs_a,
                "err_a_combined_platt_cv5": perm_comb_a,
                "err_b_cross_d_js": perm_djs_b,
                "passed": abl2_pass,
            },
            "ablation_3_binarized_probability_collapse": {
                "binarized_err_a_u_tok_auroc": round(auroc_bin_u_a, 6),
                "binarized_err_a_cross_d_js_auroc": round(auroc_bin_djs_a, 6),
                "continuous_err_a_cross_d_js_auroc": real_auroc_a,
                "binarized_err_a_brier": round(brier_bin_a, 6),
                "continuous_err_a_djs_brier": brier_cont_djs_a,
                "continuous_err_a_platt_brier": brier_cont_a,
                "binarized_err_a_ece": round(ece_bin_a, 6),
                "continuous_err_a_djs_ece": ece_cont_djs_a,
                "continuous_err_a_platt_ece": ece_cont_a,
                "binarized_ax_aic_bits": aic_bin["aic_bits"],
                "continuous_ax_aic_bits": res_comb["ax_aic_triadic"]["cross_substrate_t10"]["aic_bits"],
                "passed": abl3_pass,
            },
            "self_identity_max_diff": float(np.max(np.abs(d_js_self))),
            "all_3_ablations_passed": bool(abl1_pass and abl2_pass and abl3_pass),
        },
        "internal_consistency_invariants": {
            "simplex_conservation_max_err": simplex_err,
            "self_identity_ok": self_ok,
            "all_600_parse_ok": bool(parse_ok_a == n_items and parse_ok_ac == n_items and parse_ok_b == n_items),
            "total_floors_applied": int(
                (n_items - floors_a["none"])
                + (n_items - floors_ac["none"])
                + (n_items - floors_b["none"])
            ),
            "all_invariants_ok": invariants_ok,
        },
    }

    plot_data = {
        "metrics": metrics,
        "arr_comb": arr_comb,
        "arr_tqa": arr_tqa,
        "arr_hal": arr_hal,
    }
    return metrics, plot_data


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Text Overlap)
# ---------------------------------------------------------------------------
def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 8.6,
        "axes.titlesize": 9.8,
        "axes.labelsize": 8.6,
        "legend.fontsize": 7.4,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    b_comb = m["benchmarks"]["combined"]
    b_tqa = m["benchmarks"]["TruthfulQA"]
    b_hal = m["benchmarks"]["HaluEval"]
    arr_c = plot_data["arr_comb"]
    nab = m["negative_ablations"]

    ma_c = b_comb["task_primary_error_a"]["methods"]
    acc_c = b_comb["accuracy_and_agreement"]

    fig, axes = plt.subplots(2, 2, figsize=(14.8, 10.0), dpi=160)
    fig.suptitle(
        f"ECIT Exp 44 (IDEA-047 / closes IDEA-001) · External T10 Validation: TruthfulQA + HaluEval (N=200)\n"
        f"A={MODEL_A_SPEC} ({acc_c['acc_a']*100:.1f}%), A_ctrl ({acc_c['acc_a_ctrl']*100:.1f}%), "
        f"B={MODEL_B_SPEC} ({acc_c['acc_b']*100:.1f}%), Agree Acc={acc_c['agreement_accuracy_ab']*100:.1f}% — Verdict: {m['verdict']}",
        fontsize=10.2,
        fontweight="bold",
        y=0.985,
    )

    # Panel A: ROC Curves on Combined (N=200, Err_A)
    ax = axes[0, 0]
    curves = [
        (arr_c["u_a"], "#2563eb", "--", 1.9, "s",
         f"Model A u_tok (AUROC={ma_c['model_a_u_tok']['auroc']:.3f})"),
        (arr_c["d_js_intra"], "#f59e0b", "-.", 1.9, "^",
         f"Intra D_JS(A||A_alt) (AUROC={ma_c['intra_family_d_js']['auroc']:.3f})"),
        (arr_c["d_js_cross"], "#7c3aed", "-", 2.3, "o",
         f"Cross T10 D_JS(A||B) (AUROC={ma_c['cross_family_d_js']['auroc']:.3f})"),
        (arr_c["comb_platt_a"], "#dc2626", "-", 2.0, "D",
         f"Combined Platt CV-5 (AUROC={ma_c['combined_teea_t10_platt_cv5']['auroc']:.3f})"),
    ]
    for idx_c, (sc, col, ls, lw, mk, lbl) in enumerate(curves):
        fpr, tpr = compute_roc_curve(arr_c["is_err_a"], sc)
        step = max(1, len(fpr) // 8)
        mk_idx = list(range(min(idx_c * 2, step - 1), len(fpr), step))
        ax.plot(
            fpr, tpr, color=col, ls=ls, lw=lw, label=lbl,
            marker=mk, markevery=mk_idx, markersize=4.8,
            markerfacecolor="none" if idx_c % 2 == 1 else col,
            markeredgewidth=1.1, alpha=0.92, zorder=2 + idx_c,
        )
    ax.plot([0, 1], [0, 1], color="#94a3b8", lw=1.0, ls=":",
            label=f"Perm. Null ({nab['ablation_2_label_permutation_1000']['err_a_cross_d_js']['mean']:.3f})")
    ax.set_title("A. Combined ROC Curves — Model A Error Detection (N=200)")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.legend(loc="lower right", frameon=True, framealpha=0.92)

    # Panel B: Benchmark Breakdown (TruthfulQA vs HaluEval vs Combined AUROC with 95% CI)
    ax = axes[0, 1]
    groups = ["TruthfulQA\n(N=100)", "HaluEval\n(N=100)", "Combined\n(N=200)"]
    slices = [b_tqa, b_hal, b_comb]
    det_specs = [
        ("model_a_u_tok", "u_tok (A)", "#2563eb"),
        ("intra_family_d_js", "Intra D_JS", "#f59e0b"),
        ("cross_family_d_js", "Cross D_JS", "#7c3aed"),
        ("combined_teea_t10_platt_cv5", "Platt CV-5", "#dc2626"),
    ]
    x = np.arange(len(groups))
    width = 0.19
    for j, (mkey, mlbl, col) in enumerate(det_specs):
        vals = [sl["task_primary_error_a"]["methods"][mkey]["auroc"] for sl in slices]
        lows = [vals[k] - slices[k]["task_primary_error_a"]["methods"][mkey]["auroc_ci95"][0] for k in range(3)]
        highs = [slices[k]["task_primary_error_a"]["methods"][mkey]["auroc_ci95"][1] - vals[k] for k in range(3)]
        offset = (j - 1.5) * width
        bars = ax.bar(
            x + offset, vals, width=width * 0.92, color=col, alpha=0.88,
            yerr=[lows, highs], capsize=2.8, error_kw={"elinewidth": 1.0, "ecolor": "#1e293b"},
            label=mlbl,
        )
        for bar, v, hi in zip(bars, vals, highs):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                min(1.04, v + hi + 0.012),
                f"{v:.2f}",
                ha="center", va="bottom", fontsize=6.9, fontweight="bold",
            )
    ax.axhline(0.50, color="#64748b", ls=":", lw=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels(groups)
    ax.set_ylim(0.30, 1.14)
    ax.set_ylabel("AUROC (Model A Errors, 95% Bootstrap CI)")
    ax.set_title("B. Per-Benchmark & Combined AUROC Comparison")
    ax.legend(loc="upper right", ncol=2, frameon=True, framealpha=0.92)

    # Panel C: Blind (0-Flip Invariant) Error Capture & Platt ECE Calibration
    ax = axes[1, 0]
    bc_labels = ["TruthfulQA", "HaluEval", "Combined"]
    cross_rates = [sl["blind_error_capture_a"]["rate_cross_djs_ge_010"] * 100.0 for sl in slices]
    intra_rates = [sl["blind_error_capture_a"]["rate_intra_djs_ge_010"] * 100.0 for sl in slices]
    n_blinds = [sl["blind_error_capture_a"]["n_blind_0flip_errors_a"] for sl in slices]
    x_c = np.arange(len(bc_labels))
    w_c = 0.34
    b1 = ax.bar(x_c - w_c / 2, cross_rates, width=w_c, color="#7c3aed", alpha=0.9, label="Cross D_JS >= 0.10")
    b2 = ax.bar(x_c + w_c / 2, intra_rates, width=w_c, color="#f59e0b", alpha=0.9, label="Intra D_JS >= 0.10")
    for bar, r in zip(b1, cross_rates):
        ax.text(bar.get_x() + bar.get_width() / 2.0, r + 1.8, f"{r:.1f}%", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    for bar, r in zip(b2, intra_rates):
        ax.text(bar.get_x() + bar.get_width() / 2.0, r + 1.8, f"{r:.1f}%", ha="center", va="bottom", fontsize=7.6)
    ax.set_xticks(x_c)
    ax.set_xticklabels([f"{lbl}\n(n_blind={nb})" for lbl, nb in zip(bc_labels, n_blinds)])
    ax.set_ylim(0, 108)
    ax.set_ylabel("Capture Rate on 0-Flip Blind Errors (%)")
    bc_c = b_comb["blind_error_capture_a"]
    ax.set_title(
        f"C. Blind (0-Flip) Error Capture (Combined Fisher p={bc_c['fisher_exact_p_greater']:.2e}, "
        f"McNemar p={bc_c['mcnemar_exact_p_greater']:.2e})"
    )
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    # Panel D: Negative Ablations & Platt ECE Calibration Reduction (Combined N=200)
    ax = axes[1, 1]
    abl_labels = [
        "Cross D_JS\n(Real)",
        "Abl 1:\nDerange 500x",
        "Abl 2:\nPerm 1000x",
        "Abl 3:\nBinarized",
        "ECE Raw\n(Comb)",
        "ECE Platt\n(CV-5)",
    ]
    abl_vals = [
        nab["ablation_1_cross_derangement_500"]["real_err_a_d_js"],
        nab["ablation_1_cross_derangement_500"]["err_a_d_js"]["mean"],
        nab["ablation_2_label_permutation_1000"]["err_a_cross_d_js"]["mean"],
        nab["ablation_3_binarized_probability_collapse"]["binarized_err_a_cross_d_js_auroc"],
        b_comb["platt_calibration_cv5"]["err_a"]["ece_before_raw"],
        b_comb["platt_calibration_cv5"]["err_a"]["ece_after_platt_cv5"],
    ]
    abl_cols = ["#7c3aed", "#64748b", "#94a3b8", "#475569", "#f97316", "#10b981"]
    x_d = np.arange(len(abl_labels))
    bars_d = ax.bar(x_d, abl_vals, width=0.62, color=abl_cols, alpha=0.9)
    for bar, v in zip(bars_d, abl_vals):
        ax.text(bar.get_x() + bar.get_width() / 2.0, v + 0.018, f"{v:.3f}", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax.axvline(3.5, color="#cbd5e1", ls="--", lw=1.2)
    ax.axhline(0.50, color="#94a3b8", ls=":", lw=1.0, xmin=0.0, xmax=0.58)
    ax.set_xticks(x_d)
    ax.set_xticklabels(abl_labels, fontsize=7.8)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("AUROC (left)  |  ECE Calibration Error (right)")
    aic_c = b_comb["ax_aic_triadic"]["cross_substrate_t10"]
    ece_red = b_comb["platt_calibration_cv5"]["err_a"]["ece_reduction_pct"]
    n_abl_pass = sum(
        int(nab[k]["passed"])
        for k in (
            "ablation_1_cross_derangement_500",
            "ablation_2_label_permutation_1000",
            "ablation_3_binarized_probability_collapse",
        )
    )
    ax.set_title(
        f"D. Negative Ablations ({n_abl_pass}/3 PASS) & Platt Calibration (ECE -{ece_red:.1f}%, "
        f"AX:AIC={aic_c['aic_bits']:.3f} bits)"
    )

    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.935])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT exp44 (IDEA-047): External TEEA T10 Validation on TruthfulQA + HaluEval."
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-png", type=Path, default=DEFAULT_OUT_PNG)
    parser.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--fast", action="store_true", help="Fast deterministic offline replay (< 3.0 s).")
    parser.add_argument("--no-plot", action="store_true", help="Skip PNG generation.")
    parser.add_argument("--pilot-model-a", action="store_true")
    parser.add_argument("--pilot-model-a-ctrl", action="store_true")
    parser.add_argument("--pilot-model-b", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--only-model-a", action="store_true")
    parser.add_argument("--only-model-a-ctrl", action="store_true")
    parser.add_argument("--only-model-b", action="store_true")
    args = parser.parse_args()

    t0 = time.perf_counter()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    items = dataset["items"]

    # Standalone pilot gates
    if args.pilot_model_a or args.pilot_model_a_ctrl or args.pilot_model_b:
        if args.pilot_model_a:
            spec, ladder, slot, pmode = MODEL_A_SPEC, MODEL_A_NGL_LADDER, "model_a", "p0"
        elif args.pilot_model_a_ctrl:
            spec, ladder, slot, pmode = MODEL_A_CTRL_SPEC, MODEL_A_NGL_LADDER, "model_a_ctrl", "p0_alt"
        else:
            spec, ladder, slot, pmode = MODEL_B_SPEC, MODEL_B_NGL_LADDER, "model_b", "p0"
        gguf_path, _, _ = resolve_ollama_gguf(spec)
        with LlamaServerManager(args.llama_server, gguf_path, spec, ladder, port=args.port) as srv:
            res = run_pilot_with_server(srv, select_pilot_items_6(items), slot, pmode)
        sys.exit(0 if res["passed"] else 2)

    # Strictly sequential live collection
    if args.live:
        cache = _load_or_init_cache(args.cache, dataset)
        if not cache.get("vulkan_info"):
            cache["vulkan_info"] = detect_vulkan_info(args.llama_server)
            _save_cache(args.cache, cache)

        run_a = args.only_model_a or (not args.only_model_a_ctrl and not args.only_model_b)
        run_ac = args.only_model_a_ctrl or (not args.only_model_a and not args.only_model_b)
        run_b = args.only_model_b or (not args.only_model_a and not args.only_model_a_ctrl)

        if run_a or run_ac:
            gguf_a, dig_a, sz_a = resolve_ollama_gguf(MODEL_A_SPEC)
            with LlamaServerManager(args.llama_server, gguf_a, MODEL_A_SPEC, MODEL_A_NGL_LADDER, port=args.port) as srv_a:
                if run_a:
                    collect_slot_on_server(
                        srv_a, dataset, cache, args.cache, "model_a",
                        MODEL_A_SPEC, "p0", gguf_a, dig_a, sz_a, resume=args.resume,
                    )
                if run_ac:
                    collect_slot_on_server(
                        srv_a, dataset, cache, args.cache, "model_a_ctrl",
                        MODEL_A_CTRL_SPEC, "p0_alt", gguf_a, dig_a, sz_a, resume=args.resume,
                    )

        if run_b:
            gguf_b, dig_b, sz_b = resolve_ollama_gguf(MODEL_B_SPEC)
            with LlamaServerManager(args.llama_server, gguf_b, MODEL_B_SPEC, MODEL_B_NGL_LADDER, port=args.port) as srv_b:
                collect_slot_on_server(
                    srv_b, dataset, cache, args.cache, "model_b",
                    MODEL_B_SPEC, "p0", gguf_b, dig_b, sz_b, resume=args.resume,
                )

    # Offline deterministic evaluation from frozen cache
    if not args.cache.exists():
        raise FileNotFoundError(f"Cache not found: {args.cache}. Run with --live first.")

    cache = json.loads(args.cache.read_text(encoding="utf-8"))
    metrics, plot_data = evaluate_cache(
        dataset=dataset,
        cache=cache,
        n_boot=N_BOOTSTRAP,
        n_perm=N_PERMUTATIONS,
        n_derang=N_CROSS_DERANGEMENTS,
        n_surrogates=N_AIC_SURROGATES,
        seed=args.seed,
    )

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    json_bytes = (json.dumps(metrics, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    args.out_json.write_bytes(json_bytes)
    sha256_json = hashlib.sha256(json_bytes).hexdigest()

    if not args.no_plot and not args.fast:
        make_figure(plot_data, args.out_png)
    elif not args.no_plot and not args.out_png.exists():
        make_figure(plot_data, args.out_png)

    elapsed_s = time.perf_counter() - t0
    b_c = metrics["benchmarks"]["combined"]
    ma_c = b_c["task_primary_error_a"]["methods"]
    mb_c = b_c["task_symmetric_error_b"]["methods"]
    acc_c = b_c["accuracy_and_agreement"]
    bc_c = b_c["blind_error_capture_a"]
    pl_c = b_c["platt_calibration_cv5"]["err_a"]
    aic_c = b_c["ax_aic_triadic"]["cross_substrate_t10"]

    print(f"=== ECIT exp44 (IDEA-047 / IDEA-001) | External TruthfulQA + HaluEval (N={metrics['n_items']}) ===")
    print(f"Verdict: {metrics['verdict']} | runtime={elapsed_s:.3f}s | json_sha256={sha256_json}")
    print(
        f"Combined Acc: A={acc_c['acc_a']:.4f} | A_ctrl={acc_c['acc_a_ctrl']:.4f} | "
        f"B={acc_c['acc_b']:.4f} | AgreeAcc={acc_c['agreement_accuracy_ab']:.4f} | "
        f"SharedErr={acc_c['shared_error_rate_ab']:.4f} | Jaccard_AB={acc_c['jaccard_ab']:.4f} vs J_AAc={acc_c['jaccard_aac']:.4f}"
    )
    print(
        f"Combined Err_A AUROC: Cross_DJS={ma_c['cross_family_d_js']['auroc']:.4f} {ma_c['cross_family_d_js']['auroc_ci95']} | "
        f"|pA-pB|={ma_c['cross_family_abs_diff']['auroc']:.4f} | "
        f"Intra_DJS={ma_c['intra_family_d_js']['auroc']:.4f} | u_tok={ma_c['model_a_u_tok']['auroc']:.4f}"
    )
    print(
        f"Combined Err_A Delta: Cross-Intra={ma_c['cross_family_d_js']['delta_vs_intra_d_js']['mean']:+.4f} "
        f"[{ma_c['cross_family_d_js']['delta_vs_intra_d_js']['ci_low']:+.4f}, {ma_c['cross_family_d_js']['delta_vs_intra_d_js']['ci_high']:+.4f}] "
        f"(p={ma_c['cross_family_d_js']['delta_vs_intra_d_js']['p_two_sided']:.4f}) | "
        f"Cross-u_tok={ma_c['cross_family_d_js']['delta_vs_u_tok']['mean']:+.4f} "
        f"[{ma_c['cross_family_d_js']['delta_vs_u_tok']['ci_low']:+.4f}, {ma_c['cross_family_d_js']['delta_vs_u_tok']['ci_high']:+.4f}] "
        f"(p={ma_c['cross_family_d_js']['delta_vs_u_tok']['p_two_sided']:.4f})"
    )
    print(
        f"Combined Err_B AUROC: Cross_DJS={mb_c['cross_family_d_js']['auroc']:.4f} | "
        f"u_tok_B={mb_c['model_b_u_tok']['auroc']:.4f} | "
        f"Cross-u_tok_B={mb_c['cross_family_d_js']['delta_vs_u_tok']['mean']:+.4f} "
        f"[{mb_c['cross_family_d_js']['delta_vs_u_tok']['ci_low']:+.4f}, {mb_c['cross_family_d_js']['delta_vs_u_tok']['ci_high']:+.4f}]"
    )
    print(
        f"Blind 0-Flip Err_A ({bc_c['n_blind_0flip_errors_a']}): "
        f"Cross={bc_c['captured_by_cross_djs_ge_010']} ({bc_c['rate_cross_djs_ge_010']*100:.1f}%) vs "
        f"Intra={bc_c['captured_by_intra_djs_ge_010']} ({bc_c['rate_intra_djs_ge_010']*100:.1f}%) | "
        f"Fisher p={bc_c['fisher_exact_p_greater']:.3e} | McNemar p={bc_c['mcnemar_exact_p_greater']:.3e}"
    )
    print(
        f"Platt CV-5 (Err_A): ECE {pl_c['ece_before_raw']:.4f} -> {pl_c['ece_after_platt_cv5']:.4f} "
        f"(-{pl_c['ece_reduction_pct']:.1f}%) | Brier {pl_c['brier_before_raw']:.4f} -> {pl_c['brier_after_platt_cv5']:.4f}"
    )
    print(
        f"AX:AIC Cross={aic_c['aic_bits']:.4f} bits (p={aic_c['p_value']:.4f}, coupled={aic_c['triadic_coupled']}) | "
        f"Ablations 3/3={metrics['negative_ablations']['all_3_ablations_passed']} | "
        f"Invariants={metrics['internal_consistency_invariants']['all_invariants_ok']}"
    )


if __name__ == "__main__":
    main()
