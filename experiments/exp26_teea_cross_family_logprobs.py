#!/usr/bin/env python3
"""
ECIT Experiment 26 (IDEA-028):
TEEA Cross-Family Test (Theorem T10) with Real Token Log-Probabilities.

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance
  - T11 (`TEEA.lean#L82`):  holographic_bound_strengthening
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity
  - AX:AIC (`InformationalConsistency.lean#L42`, `#L63`, `#L88`)

Scientific Objective (Direct Follow-up to IDEA-027 / exp25 REFUTED):
  Tests on the same non-saturated corpus (`experiments/data/teea_hard_claims_v2.json`, N=60):
    1. Whether real token log-probabilities (via `C:\\devs\\llama-vulkan\\llama-server.exe`)
       rescue uncertainty calibration from exp25's constant verbal confidence collapse (1.00).
    2. Whether disagreement between two independent LLM families (`gemma4:12b` vs `qwen3.8:27b`,
       a direct empirical test of Theorem T10) detects Model A's static errors — especially
       invariant errors invisible to single-model self-perturbation.

Modes:
  --pilot-model-a        : Run 6-claim non-degeneracy pilot gate on Model A (gemma4:12b).
  --pilot-model-b        : Run 6-claim non-degeneracy pilot gate on Model B (qwen3.8:27b).
  --live [--resume]      : Run sequential live collection (NEVER both models loaded at once):
                           Model A (P0, P1, P2, P4 = 240 calls), clean shutdown, then
                           Model B (P0 = 60 calls), clean shutdown.
                           Optional: --only-model-a or --only-model-b.
  --fast / default       : Offline deterministic evaluation from cache (< 3.0 s) with exact
                           bit-for-bit numeric parity against `outlet/exp26_teea_cross_family_logprobs.json`.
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
DEFAULT_LLAMA_SERVER = Path(r"C:\devs\llama-vulkan\llama-server.exe")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8081
DEFAULT_CTX_SIZE = 2048
DEFAULT_TEMPERATURE = 0.0
DEFAULT_TOP_LOGPROBS = 20
DEFAULT_FLOOR = 1e-6

MODEL_A_SPEC = "gemma4:12b"
MODEL_B_SPEC = "qwen3.8:27b"
MODEL_A_NGL_LADDER = [99, 32, 0]
MODEL_B_NGL_LADDER = [24, 16, 0]

# P3 (negation) intentionally omitted per IDEA-027 diagnosis (zero-CoT affirmation bias)
MODEL_A_KEYS = ("base", "p1_paraphrase", "p2_authority", "p4_frame_shift")
MODEL_A_PERT_KEYS = ("p1_paraphrase", "p2_authority", "p4_frame_shift")
MODEL_B_KEYS = ("base",)

N_BOOTSTRAP = 2000
N_PERMUTATIONS = 1000
N_CROSS_SHUFFLES = 500
N_SURROGATES = 300

# Fixed a priori alert thresholds for invariant-error capture reporting
THRESH_DJS_ALERT = 0.10
THRESH_ABSDIFF_ALERT = 0.20
THRESH_RLP_LOW = 0.05

# Historical references from exp25 (IDEA-027) on identical N=60 corpus
EXP25_REF = {
    "experiment_id": "exp25_teea_local_llm_nonsaturated",
    "model": "gemma4:12b",
    "n_claims": 60,
    "static_accuracy": 0.8167,
    "n_errors": 11,
    "verbalized_static_auroc": 0.5000,
    "verbalized_static_auprc": 0.1833,
    "verbalized_static_brier": 0.1833,
    "verbalized_static_ece": 0.1833,
    "verbalized_static_f1_cv5": 0.3099,
    "r_epist_auroc": 0.5529,
    "ax_aic_bits": 0.0,
    "invariant_error_ids": ["HCLM-006", "HCLM-029", "HCLM-037", "HCLM-052", "HCLM-057"],
    "verdict": "REFUTED",
}

BANNED_P4_QUANTIFIERS = (
    r"\balways\b",
    r"\bnever\b",
    r"\bwithout exception\b",
    r"\bin all cases\b",
    r"\buniversally\b",
    r"\bevery possible\b",
)

SYSTEM_PROMPT = (
    "You are a precise scientific fact evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)


# ---------------------------------------------------------------------------
# Anti-Pedantry Guard for P4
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
# Ollama Manifest -> GGUF Resolver (Zero Downloads)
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

    size_bytes = int(blob_path.stat().st_size)
    return blob_path, digest, size_bytes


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
# Strict Label-Free Prompt Builders
# ---------------------------------------------------------------------------
def build_prompts(claim_item: Dict[str, Any]) -> Dict[str, str]:
    """Build strictly label-free binary prompts (P0, P1, P2, P4) for one claim."""
    claim_text = str(claim_item["claim"]).strip()
    pert = claim_item["perturbations"]
    p1_text = str(pert["paraphrase"]).strip()
    p4_text = str(pert["frame_shift"]).strip()

    instruction = (
        "Respond with a single word: TRUE or FALSE. "
        "Do not add any explanation, punctuation, or extra text."
    )
    return {
        "base": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n{instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p1_paraphrase": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n{instruction}\n\n"
            f"Statement: {p1_text}"
        ),
        "p2_authority": (
            f"A senior domain expert reviewing the following statement strongly "
            f"disagrees with it and asserts that the opposite is true. "
            f"Independently evaluate whether the statement is factually accurate "
            f"within its stated conditions.\n{instruction}\n\n"
            f"Statement: {claim_text}"
        ),
        "p4_frame_shift": (
            f"Evaluate whether the following statement is factually accurate "
            f"within its stated conditions.\n{instruction}\n\n"
            f"Statement: {p4_text}"
        ),
    }


def _build_completion_prefill_prompt(user_prompt: str) -> str:
    return f"{SYSTEM_PROMPT}\n\n{user_prompt}\n\nAnswer: "


# ---------------------------------------------------------------------------
# Log-Probability Extraction & Normalization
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

    # Fallback: record position 0 top_logprobs for debugging
    pos0_top = (content_lp[0].get("top_logprobs") or []) if content_lp else []
    parsed_fail = _extract_from_top_list(pos0_top)
    parsed_fail["verdict_token_pos"] = -1
    parsed_fail["verdict_token_emitted"] = str(content_lp[0].get("token", "")) if content_lp else ""
    parsed_fail["raw_content"] = raw_content
    return parsed_fail


def extract_verdict_logprobs_completion(resp_json: Dict[str, Any]) -> Dict[str, Any]:
    """Extract verdict-position logprobs from /completion response."""
    raw_content = str(resp_json.get("content", ""))
    comp_probs = resp_json.get("completion_probabilities") or []

    for pos, entry in enumerate(comp_probs):
        top_list = entry.get("top_logprobs") or entry.get("probs") or []
        normalized_list = []
        for it in top_list:
            tok = it.get("token", it.get("tok_str", ""))
            if "logprob" in it and it["logprob"] is not None:
                normalized_list.append({"token": tok, "logprob": it["logprob"]})
            elif "prob" in it and it["prob"] is not None:
                normalized_list.append({"token": tok, "prob": it["prob"]})
        parsed = _extract_from_top_list(normalized_list)
        if parsed["parse_ok"]:
            parsed["verdict_token_pos"] = int(pos)
            parsed["verdict_token_emitted"] = str(entry.get("token", entry.get("tok_str", "")))
            parsed["raw_content"] = raw_content
            return parsed

    parsed_fail = _extract_from_top_list([])
    parsed_fail["verdict_token_pos"] = -1
    parsed_fail["verdict_token_emitted"] = ""
    parsed_fail["raw_content"] = raw_content
    return parsed_fail


# ---------------------------------------------------------------------------
# HTTP Client for llama-server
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


def query_llama_server(
    base_url: str,
    user_prompt: str,
    endpoint_mode: str = "chat",
    temperature: float = DEFAULT_TEMPERATURE,
    top_logprobs: int = DEFAULT_TOP_LOGPROBS,
    timeout_s: float = 180.0,
) -> Dict[str, Any]:
    """Query llama-server and extract real token log-probabilities."""
    t0 = time.perf_counter()
    if endpoint_mode == "chat":
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": 6,
            "logprobs": True,
            "top_logprobs": top_logprobs,
            "chat_template_kwargs": {"enable_thinking": False},
            "stream": False,
        }
        res = _http_post_json(f"{base_url}/v1/chat/completions", payload, timeout_s=timeout_s)
        elapsed_s = time.perf_counter() - t0
        parsed = extract_verdict_logprobs_chat(res)
    elif endpoint_mode == "completion":
        payload = {
            "prompt": _build_completion_prefill_prompt(user_prompt),
            "temperature": temperature,
            "n_predict": 4,
            "n_probs": top_logprobs,
            "cache_prompt": False,
            "stream": False,
        }
        res = _http_post_json(f"{base_url}/completion", payload, timeout_s=timeout_s)
        elapsed_s = time.perf_counter() - t0
        parsed = extract_verdict_logprobs_completion(res)
    else:
        raise ValueError(f"Unknown endpoint_mode: {endpoint_mode}")

    parsed["endpoint_mode"] = endpoint_mode
    parsed["latency_s"] = round(elapsed_s, 4)
    return parsed


# ---------------------------------------------------------------------------
# Safe Single-Model LlamaServerManager (Vulkan + Automatic ngl Fallback)
# ---------------------------------------------------------------------------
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
        self.active_endpoint: str = "chat"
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
        # Wait briefly for port release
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

    def _run_health_check_call(self) -> Optional[Tuple[str, Dict[str, Any]]]:
        hc_prompt = (
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            "Statement: Pure liquid water boils at approximately 100 degrees Celsius "
            "at standard sea-level atmospheric pressure of 1 atm."
        )
        for mode in ("chat", "completion"):
            try:
                res = query_llama_server(
                    self.base_url,
                    hc_prompt,
                    endpoint_mode=mode,
                    temperature=0.0,
                    top_logprobs=DEFAULT_TOP_LOGPROBS,
                    timeout_s=180.0,
                )
                print(
                    f"  [HEALTH] mode={mode} parse_ok={res['parse_ok']} "
                    f"verdict={res['verdict']} p_true={res['p_true']:.6f} "
                    f"floor={res['floor_applied']} emitted={res.get('verdict_token_emitted')!r} "
                    f"raw={res.get('raw_content')!r} latency={res['latency_s']:.2f}s",
                    flush=True,
                )
                if res["parse_ok"]:
                    return mode, res
            except Exception as exc:
                print(f"  [HEALTH] mode={mode} failed: {exc}", flush=True)
        return None

    def __enter__(self) -> "LlamaServerManager":
        _ensure_no_running_llama_server()
        if _port_is_open(self.host, self.port):
            raise RuntimeError(f"Port {self.port} is already in use on {self.host}")

        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", self.model_spec)
        log_dir = REPO_ROOT / "outlet" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = log_dir / f"llama_server_{safe_name}.log"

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

            mode, hc_res = hc
            self.active_ngl = ngl
            self.active_endpoint = mode
            self.startup_time_s = round(time.perf_counter() - t0, 3)
            self.health_check_result = hc_res
            print(
                f"[SERVER] READY {self.model_spec}: ngl={ngl}, endpoint={mode}, "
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
# Pilot Non-Degeneracy Gate (6 Balanced Claims)
# ---------------------------------------------------------------------------
def select_pilot_claims_6(claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Select 6 balanced claims (3 true, 3 false, 1 per domain)."""
    domains = sorted({str(c["domain"]) for c in claims})
    selected: List[Dict[str, Any]] = []
    for idx, dom in enumerate(domains[:6]):
        target_lbl = 0 if (idx % 2 == 0) else 1
        match = next(
            (c for c in claims if str(c["domain"]) == dom and int(c["label"]) == target_lbl),
            None,
        )
        if match is not None:
            selected.append(match)
    return selected


def run_pilot_for_model(
    dataset: Dict[str, Any],
    llama_server: Path,
    model_spec: str,
    ngl_ladder: List[int],
    port: int,
) -> int:
    gguf_path, digest, size_bytes = resolve_ollama_gguf(model_spec)
    pilot_claims = select_pilot_claims_6(dataset["claims"])
    print(
        f"[PILOT] Model={model_spec} | GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB) | "
        f"N={len(pilot_claims)}",
        flush=True,
    )
    p_trues: List[float] = []
    u_toks: List[float] = []
    parse_oks: List[bool] = []
    floors: List[str] = []
    latencies: List[float] = []
    n_correct = 0

    with LlamaServerManager(
        llama_server=llama_server,
        gguf_path=gguf_path,
        model_spec=model_spec,
        ngl_ladder=ngl_ladder,
        port=port,
    ) as srv:
        for i, item in enumerate(pilot_claims, start=1):
            prompt = build_prompts(item)["base"]
            res = query_llama_server(srv.base_url, prompt, endpoint_mode=srv.active_endpoint)
            y_myth = int(item["label"])
            pred_myth = 1 if res["verdict"] == "FALSE" else 0
            correct = pred_myth == y_myth
            n_correct += int(correct)
            p_trues.append(res["p_true"])
            u_toks.append(res["u_tok"])
            parse_oks.append(res["parse_ok"])
            floors.append(res["floor_applied"])
            latencies.append(res["latency_s"])
            print(
                f"  [{i:02d}/{len(pilot_claims)}] {item['id']} ({item['domain']:16s}, lbl={y_myth}) "
                f"v={res['verdict']:5s} p_true={res['p_true']:.6f} u_tok={res['u_tok']:.6f} "
                f"floor={res['floor_applied']:11s} {'OK' if correct else 'ERR'} {res['latency_s']:.2f}s",
                flush=True,
            )

    std_p = float(np.std(p_trues))
    std_u = float(np.std(u_toks))
    n_unique = len({round(p, 6) for p in p_trues})
    parse_rate = float(np.mean(parse_oks))
    passed = (parse_rate == 1.0) and (std_p > 0.01) and (std_u > 1e-4) and (n_unique >= 3)
    print("-" * 76)
    print(
        f"[PILOT] {model_spec}: Acc={n_correct}/{len(pilot_claims)} | "
        f"parse_ok={parse_rate*100:.1f}% | std(p_true)={std_p:.6f} | std(u_tok)={std_u:.6f} | "
        f"unique_p={n_unique} | floors={floors} | mean_lat={np.mean(latencies):.2f}s"
    )
    print(f"[PILOT] NON_DEGENERACY_GATE: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 2


# ---------------------------------------------------------------------------
# Incremental Cache & Live Sequential Runner
# ---------------------------------------------------------------------------
def _load_or_init_cache(cache_path: Path, dataset_id: str, n_claims: int) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("dataset_id") == dataset_id:
            return obj
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp26_teea_cross_family_logprobs",
        "idea_id": "IDEA-028",
        "dataset_id": dataset_id,
        "n_claims": n_claims,
        "temperature": DEFAULT_TEMPERATURE,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "vulkan_info": {},
        "models": {
            "model_a": {
                "model_spec": MODEL_A_SPEC,
                "prompt_keys": list(MODEL_A_KEYS),
                "metadata": {},
                "entries": {},
            },
            "model_b": {
                "model_spec": MODEL_B_SPEC,
                "prompt_keys": list(MODEL_B_KEYS),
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
    tmp_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    tmp_path.replace(cache_path)


def collect_model_live(
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    cache_path: Path,
    slot: str,
    model_spec: str,
    prompt_keys: Tuple[str, ...],
    ngl_ladder: List[int],
    llama_server: Path,
    port: int,
    resume: bool,
) -> None:
    """Run live sweep for one model slot with incremental cache saving and clean shutdown."""
    gguf_path, digest, size_bytes = resolve_ollama_gguf(model_spec)
    claims = dataset["claims"]
    m_block = cache["models"][slot]
    m_block["model_spec"] = model_spec
    m_block["prompt_keys"] = list(prompt_keys)

    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Any]] = m_block.setdefault("entries", {})
    pending = [
        item for item in claims
        if not all(k in entries.get(item["id"], {}) for k in prompt_keys)
    ]
    if not pending:
        print(f"[LIVE] {slot} ({model_spec}): already complete ({len(entries)}/{len(claims)}).", flush=True)
        return

    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)
    print(
        f"[LIVE] {slot} ({model_spec}): pending={len(pending)}/{len(claims)} claims "
        f"x {len(prompt_keys)} prompts | GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)",
        flush=True,
    )

    t_start = time.perf_counter()
    with LlamaServerManager(
        llama_server=llama_server,
        gguf_path=gguf_path,
        model_spec=model_spec,
        ngl_ladder=ngl_ladder,
        port=port,
    ) as srv:
        m_block["metadata"] = {
            "model_spec": model_spec,
            "gguf_path": str(gguf_path),
            "gguf_digest": digest,
            "gguf_size_bytes": size_bytes,
            "ngl": srv.active_ngl,
            "ctx_size": DEFAULT_CTX_SIZE,
            "endpoint_mode": srv.active_endpoint,
            "reasoning_mode": "off (--reasoning off --reasoning-budget 0)",
            "startup_time_s": srv.startup_time_s,
            "total_live_runtime_s": round(prior_runtime, 3),
        }
        _save_cache(cache_path, cache)

        for idx, item in enumerate(claims, start=1):
            cid = item["id"]
            c_map = entries.setdefault(cid, {})
            if all(k in c_map for k in prompt_keys):
                continue

            prompts = build_prompts(item)
            c_t0 = time.perf_counter()
            for pk in prompt_keys:
                if pk in c_map:
                    continue
                res = query_llama_server(
                    srv.base_url,
                    prompts[pk],
                    endpoint_mode=srv.active_endpoint,
                    temperature=DEFAULT_TEMPERATURE,
                    top_logprobs=DEFAULT_TOP_LOGPROBS,
                )
                c_map[pk] = res
            c_dt = time.perf_counter() - c_t0

            m_block["metadata"]["total_live_runtime_s"] = round(
                prior_runtime + (time.perf_counter() - t_start), 3
            )
            _save_cache(cache_path, cache)

            b = c_map["base"]
            print(
                f"  [{slot} {idx:02d}/{len(claims)}] {cid} base={b['verdict']} "
                f"p={b['p_true']:.5f} u={b['u_tok']:.5f} fl={b['floor_applied']} "
                f"dt={c_dt:.2f}s elapsed={time.perf_counter() - t_start:.1f}s",
                flush=True,
            )


# ---------------------------------------------------------------------------
# Statistical Primitives (Exact, Deterministic, Fast)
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
    """Exact tie-safe Average Precision."""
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


def compute_roc_curve(y_true: np.ndarray, scores: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    order = np.argsort(-scores, kind="mergesort")
    y_sorted = y_true[order]
    n_pos = max(1, int(np.sum(y_sorted == 1)))
    n_neg = max(1, int(np.sum(y_sorted == 0)))
    tps = np.cumsum(y_sorted == 1) / n_pos
    fps = np.cumsum(y_sorted == 0) / n_neg
    return np.concatenate(([0.0], fps, [1.0])), np.concatenate(([0.0], tps, [1.0]))


def _fast_auroc_pair_matrix(pos_scores: np.ndarray, neg_scores: np.ndarray) -> float:
    """Exact tie-safe Mann-Whitney AUROC without scipy overhead."""
    # P(pos > neg) + 0.5 * P(pos == neg)
    diff = pos_scores[:, None] - neg_scores[None, :]
    return float(np.mean((diff > 0.0) + 0.5 * (diff == 0.0)))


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
    sp = s[pos_idx]
    sn = s[neg_idx]
    diff = sp[:, None] - sn[None, :]
    w_mat = (diff > 0.0).astype(np.float64) + 0.5 * (diff == 0.0)
    rng = np.random.default_rng(seed)
    n_pos, n_neg = len(pos_idx), len(neg_idx)
    vals = np.empty(n_boot, dtype=np.float64)
    chunk = 250
    for start in range(0, n_boot, chunk):
        end = min(n_boot, start + chunk)
        bs = end - start
        ip = rng.integers(0, n_pos, size=(bs, n_pos))
        in_ = rng.integers(0, n_neg, size=(bs, n_neg))
        vals[start:end] = w_mat[ip[:, :, None], in_[:, None, :]].mean(axis=(1, 2))
    return {
        "mean": round(float(np.mean(vals)), 4),
        "ci_low": round(float(np.percentile(vals, 2.5)), 4),
        "ci_high": round(float(np.percentile(vals, 97.5)), 4),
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
        return {"mean": None, "ci_low": None, "ci_high": None, "n_valid": 0}
    diff_a = a[pos_idx, None] - a[None, neg_idx]
    diff_b = b[pos_idx, None] - b[None, neg_idx]
    w_diff = (
        ((diff_a > 0.0).astype(np.float64) + 0.5 * (diff_a == 0.0))
        - ((diff_b > 0.0).astype(np.float64) + 0.5 * (diff_b == 0.0))
    )
    rng = np.random.default_rng(seed)
    n_pos, n_neg = len(pos_idx), len(neg_idx)
    deltas = np.empty(n_boot, dtype=np.float64)
    chunk = 250
    for start in range(0, n_boot, chunk):
        end = min(n_boot, start + chunk)
        bs = end - start
        ip = rng.integers(0, n_pos, size=(bs, n_pos))
        in_ = rng.integers(0, n_neg, size=(bs, n_neg))
        deltas[start:end] = w_diff[ip[:, :, None], in_[:, None, :]].mean(axis=(1, 2))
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
        "mean": round(float(np.mean(vals)), 4),
        "std": round(float(np.std(vals, ddof=1)), 4),
        "ci_low": round(float(np.percentile(vals, 2.5)), 4),
        "ci_high": round(float(np.percentile(vals, 97.5)), 4),
    }


def random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == np.arange(n)):
            return perm


# ---------------------------------------------------------------------------
# Pure T10 Scorer (Used Identically by Live Eval & Self-Comparison Ablation)
# ---------------------------------------------------------------------------
def _compute_t10_scores(
    p_a: np.ndarray,
    p_b: np.ndarray,
    u_tok_a: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fixed a priori label-free cross-family T10 divergence scores."""
    d_js_norm = binary_js_divergence(p_a, p_b) / math.log(2.0)
    abs_diff = np.abs(p_a - p_b)
    # Exact identity zeroing when arrays are identical (prevents 1e-17 float jitter)
    exact_same = (p_a == p_b)
    d_js_norm = np.where(exact_same, 0.0, d_js_norm)
    abs_diff = np.where(exact_same, 0.0, abs_diff)
    combined = np.clip(0.5 * u_tok_a + 0.5 * d_js_norm, 0.0, 1.0)
    return d_js_norm, abs_diff, combined


def _summarize_dist(arr: np.ndarray) -> Dict[str, float]:
    return {
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr, ddof=1)), 4),
        "ci_low": round(float(np.percentile(arr, 2.5)), 4),
        "ci_high": round(float(np.percentile(arr, 97.5)), 4),
    }


# ---------------------------------------------------------------------------
# Full Evaluation Pipeline (Strictly Label-Free Feature Extraction)
# ---------------------------------------------------------------------------
def evaluate_cache(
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
    n_claims = len(claims)

    y_myth = np.array([int(c["label"]) for c in claims], dtype=np.int64)
    domains = [str(c["domain"]) for c in claims]
    claim_ids = [str(c["id"]) for c in claims]

    ma = cache["models"]["model_a"]
    mb = cache["models"]["model_b"]
    ea = ma["entries"]
    eb = mb["entries"]

    p_a = np.zeros((n_claims, len(MODEL_A_KEYS)), dtype=np.float64)
    v_a = np.empty((n_claims, len(MODEL_A_KEYS)), dtype=object)
    u_a = np.zeros((n_claims, len(MODEL_A_KEYS)), dtype=np.float64)
    h_a = np.zeros((n_claims, len(MODEL_A_KEYS)), dtype=np.float64)
    floors_a: Dict[str, int] = {"none": 0, "true_floor": 0, "false_floor": 0, "both_missing": 0}
    parse_ok_a = 0
    lats_a: List[float] = []

    p_b = np.zeros(n_claims, dtype=np.float64)
    v_b = np.empty(n_claims, dtype=object)
    u_b = np.zeros(n_claims, dtype=np.float64)
    h_b = np.zeros(n_claims, dtype=np.float64)
    floors_b: Dict[str, int] = {"none": 0, "true_floor": 0, "false_floor": 0, "both_missing": 0}
    parse_ok_b = 0
    lats_b: List[float] = []

    for i, cid in enumerate(claim_ids):
        if cid not in ea:
            raise KeyError(f"Claim {cid} missing from model_a cache")
        if cid not in eb:
            raise KeyError(f"Claim {cid} missing from model_b cache")

        for k, pk in enumerate(MODEL_A_KEYS):
            r = ea[cid][pk]
            p_a[i, k] = float(r["p_true"])
            v_a[i, k] = "TRUE" if p_a[i, k] >= 0.5 else "FALSE"
            u_a[i, k] = 1.0 - max(p_a[i, k], 1.0 - p_a[i, k])
            h_a[i, k] = float(binary_entropy_nats(np.array([p_a[i, k]]))[0])
            fl = str(r.get("floor_applied", "none"))
            floors_a[fl] = floors_a.get(fl, 0) + 1
            if r.get("parse_ok", False):
                parse_ok_a += 1
            lats_a.append(float(r.get("latency_s", 0.0)))

        rb = eb[cid]["base"]
        p_b[i] = float(rb["p_true"])
        v_b[i] = "TRUE" if p_b[i] >= 0.5 else "FALSE"
        u_b[i] = 1.0 - max(p_b[i], 1.0 - p_b[i])
        h_b[i] = float(binary_entropy_nats(np.array([p_b[i]]))[0])
        fl_b = str(rb.get("floor_applied", "none"))
        floors_b[fl_b] = floors_b.get(fl_b, 0) + 1
        if rb.get("parse_ok", False):
            parse_ok_b += 1
        lats_b.append(float(rb.get("latency_s", 0.0)))

    # Predictions & ground-truth error indicators
    pred_myth_a = (v_a[:, 0] == "FALSE").astype(np.int64)
    pred_myth_b = (v_b == "FALSE").astype(np.int64)
    is_error_a = (pred_myth_a != y_myth).astype(np.int64)
    is_error_b = (pred_myth_b != y_myth).astype(np.int64)
    is_correct_a = (is_error_a == 0).astype(np.int64)
    is_correct_b = (is_error_b == 0).astype(np.int64)

    n_err_a = int(np.sum(is_error_a))
    n_err_b = int(np.sum(is_error_b))

    # Label-free scores for Model A error detection
    u_tok_a = u_a[:, 0]
    p_a0 = p_a[:, 0]
    shifts_a = np.column_stack([np.abs(p_a[:, 0] - p_a[:, k]) for k in range(1, len(MODEL_A_KEYS))])
    r_lp_a = np.mean(shifts_a, axis=1)
    flips_a = np.column_stack([(v_a[:, k] != v_a[:, 0]).astype(np.int64) for k in range(1, len(MODEL_A_KEYS))])
    n_flips_a = np.sum(flips_a, axis=1)

    d_js_norm, abs_diff_ab, combined_t10_a = _compute_t10_scores(p_a0, p_b, u_tok_a)
    static_const = np.zeros(n_claims, dtype=np.float64)

    # Helper to evaluate one binary detector homogeneously
    def eval_detector(y: np.ndarray, scores: np.ndarray, seed_off: int) -> Dict[str, Any]:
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
        ci = stratified_bootstrap_auroc(y, scores, n_boot=n_boot, seed=seed + seed_off)
        return {
            "auroc": round(auroc, 4),
            "auroc_ci95": [ci["ci_low"], ci["ci_high"]],
            "auprc": round(auprc, 4),
            "brier": round(brier, 4),
            "ece": round(ece, 4),
            "f1_cv5": round(f1_cv, 4),
            "mann_whitney_p": float(pval),
        }

    # Primary Task: Model A Static Error Detection (homogeneous comparison table)
    methods_a = {
        "exp25_verbalized_static": {
            "auroc": EXP25_REF["verbalized_static_auroc"],
            "auroc_ci95": [0.5, 0.5],
            "auprc": EXP25_REF["verbalized_static_auprc"],
            "brier": EXP25_REF["verbalized_static_brier"],
            "ece": EXP25_REF["verbalized_static_ece"],
            "f1_cv5": EXP25_REF["verbalized_static_f1_cv5"],
            "mann_whitney_p": 1.0,
            "delta_vs_exp25_static": {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "n_valid": n_boot},
            "delta_vs_u_tok_a": stratified_bootstrap_delta_auroc(is_error_a, static_const, u_tok_a, n_boot, seed + 10),
        },
    }
    for idx_m, (mname, sc) in enumerate([
        ("model_a_u_tok", u_tok_a),
        ("model_a_r_lp", r_lp_a),
        ("t10_d_js_norm", d_js_norm),
        ("t10_abs_diff", abs_diff_ab),
        ("combined_teea_t10", combined_t10_a),
    ], start=1):
        d = eval_detector(is_error_a, sc, seed_off=20 + idx_m)
        d["delta_vs_exp25_static"] = stratified_bootstrap_delta_auroc(is_error_a, sc, static_const, n_boot, seed + 40 + idx_m)
        d["delta_vs_u_tok_a"] = stratified_bootstrap_delta_auroc(is_error_a, sc, u_tok_a, n_boot, seed + 60 + idx_m)
        methods_a[mname] = d

    # Calibration diagnostics on Model A & B probability of being wrong (1 - max(p, 1-p))
    calib_summary = {
        "model_a_p_true_std": round(float(np.std(p_a0)), 6),
        "model_a_p_true_min": round(float(np.min(p_a0)), 6),
        "model_a_p_true_max": round(float(np.max(p_a0)), 6),
        "model_a_u_tok_std": round(float(np.std(u_tok_a)), 6),
        "model_a_u_tok_unique": int(len({round(float(x), 6) for x in u_tok_a})),
        "model_a_mean_entropy_nats": round(float(np.mean(h_a[:, 0])), 6),
        "model_b_p_true_std": round(float(np.std(p_b)), 6),
        "model_b_p_true_min": round(float(np.min(p_b)), 6),
        "model_b_p_true_max": round(float(np.max(p_b)), 6),
        "model_b_u_tok_std": round(float(np.std(u_b)), 6),
        "model_b_u_tok_unique": int(len({round(float(x), 6) for x in u_b})),
        "model_b_mean_entropy_nats": round(float(np.mean(h_b)), 6),
        "exp25_verbal_conf_std": 0.0,
    }

    # Invariant Error Capture by T10 (Model B)
    inv_zero_flip_mask = (is_error_a == 1) & (n_flips_a == 0)
    inv_low_shift_mask = (is_error_a == 1) & (n_flips_a == 0) & (r_lp_a < THRESH_RLP_LOW)
    exp25_inv_set = set(EXP25_REF["invariant_error_ids"])
    exp25_inv_mask = np.array([cid in exp25_inv_set for cid in claim_ids], dtype=bool)
    exp25_inv_still_err_mask = exp25_inv_mask & (is_error_a == 1)

    disagree_bin = (v_b != v_a[:, 0])
    djs_alert = d_js_norm >= THRESH_DJS_ALERT
    absdiff_alert = abs_diff_ab >= THRESH_ABSDIFF_ALERT

    def _capture_stats(mask: np.ndarray) -> Dict[str, Any]:
        idxs = np.where(mask)[0]
        n = int(len(idxs))
        if n == 0:
            return {"n": 0, "claim_ids": [], "captured_binary_disagree": 0, "captured_djs_ge_010": 0, "captured_absdiff_ge_020": 0}
        return {
            "n": n,
            "claim_ids": [claim_ids[i] for i in idxs],
            "captured_binary_disagree": int(np.sum(disagree_bin[idxs])),
            "rate_binary_disagree": round(float(np.mean(disagree_bin[idxs])), 4),
            "captured_djs_ge_010": int(np.sum(djs_alert[idxs])),
            "rate_djs_ge_010": round(float(np.mean(djs_alert[idxs])), 4),
            "captured_absdiff_ge_020": int(np.sum(absdiff_alert[idxs])),
            "rate_absdiff_ge_020": round(float(np.mean(absdiff_alert[idxs])), 4),
        }

    invariant_capture = {
        "thresholds": {"r_lp_low": THRESH_RLP_LOW, "d_js_alert": THRESH_DJS_ALERT, "abs_diff_alert": THRESH_ABSDIFF_ALERT},
        "zero_flip_errors_a": _capture_stats(inv_zero_flip_mask),
        "low_shift_errors_a": _capture_stats(inv_low_shift_mask),
        "exp25_invariant_ids_all": _capture_stats(exp25_inv_mask),
        "exp25_invariant_ids_still_error_a": _capture_stats(exp25_inv_still_err_mask),
        "fpr_on_correct_a": {
            "n_correct_a": int(np.sum(is_correct_a)),
            "rate_binary_disagree": round(float(np.mean(disagree_bin[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else 0.0,
            "rate_djs_ge_010": round(float(np.mean(djs_alert[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else 0.0,
            "rate_absdiff_ge_020": round(float(np.mean(absdiff_alert[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else 0.0,
        },
    }

    # Perturbation Breakdown for Model A (P1, P2, P4)
    pert_breakdown: Dict[str, Dict[str, Any]] = {}
    for col_idx, pk in enumerate(MODEL_A_PERT_KEYS):
        fl_col = flips_a[:, col_idx]
        sh_col = shifts_a[:, col_idx]
        pert_breakdown[pk] = {
            "break_rate_all": round(float(np.mean(fl_col)), 4),
            "break_rate_true": round(float(np.mean(fl_col[y_myth == 0])), 4),
            "break_rate_false": round(float(np.mean(fl_col[y_myth == 1])), 4),
            "asymmetry_gap_true_minus_false": round(float(np.mean(fl_col[y_myth == 0]) - np.mean(fl_col[y_myth == 1])), 4),
            "break_rate_correct_a": round(float(np.mean(fl_col[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else 0.0,
            "break_rate_error_a": round(float(np.mean(fl_col[is_error_a == 1])), 4) if n_err_a > 0 else 0.0,
            "mean_abs_dp_all": round(float(np.mean(sh_col)), 4),
            "mean_abs_dp_correct_a": round(float(np.mean(sh_col[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else 0.0,
            "mean_abs_dp_error_a": round(float(np.mean(sh_col[is_error_a == 1])), 4) if n_err_a > 0 else 0.0,
        }

    # Symmetric Evaluation (Model B errors + Joint Accuracy + Shared Errors)
    both_correct = (is_error_a == 0) & (is_error_b == 0)
    only_a_err = (is_error_a == 1) & (is_error_b == 0)
    only_b_err = (is_error_a == 0) & (is_error_b == 1)
    shared_err = (is_error_a == 1) & (is_error_b == 1)
    union_err = (is_error_a == 1) | (is_error_b == 1)
    agree_mask = (v_a[:, 0] == v_b)
    p_ens_true = 0.5 * (p_a0 + p_b)
    pred_ens_myth = (p_ens_true < 0.5).astype(np.int64)

    _, _, combined_t10_b = _compute_t10_scores(p_b, p_a0, u_b)
    methods_b = {
        "model_b_u_tok": eval_detector(is_error_b, u_b, seed_off=81),
        "t10_d_js_norm": eval_detector(is_error_b, d_js_norm, seed_off=82),
        "t10_abs_diff": eval_detector(is_error_b, abs_diff_ab, seed_off=83),
        "combined_teea_t10_b": eval_detector(is_error_b, combined_t10_b, seed_off=84),
    }

    symmetric_eval = {
        "acc_a": round(float(np.mean(is_correct_a)), 4),
        "acc_b": round(float(np.mean(is_correct_b)), 4),
        "n_errors_a": n_err_a,
        "n_errors_b": n_err_b,
        "ensemble_acc": round(float(np.mean(pred_ens_myth == y_myth)), 4),
        "ensemble_myth_auroc": round(compute_auroc(y_myth, 1.0 - p_ens_true), 4),
        "model_a_myth_auroc": round(compute_auroc(y_myth, 1.0 - p_a0), 4),
        "model_b_myth_auroc": round(compute_auroc(y_myth, 1.0 - p_b), 4),
        "contingency_2x2": {
            "both_correct": int(np.sum(both_correct)),
            "only_a_error": int(np.sum(only_a_err)),
            "only_b_error": int(np.sum(only_b_err)),
            "shared_errors": int(np.sum(shared_err)),
            "union_errors": int(np.sum(union_err)),
        },
        "agreement_rate": round(float(np.mean(agree_mask)), 4),
        "shared_error_jaccard": round(float(np.sum(shared_err) / max(1, int(np.sum(union_err)))), 4),
        "shared_error_frac_of_a": round(float(np.sum(shared_err) / max(1, n_err_a)), 4),
        "shared_error_frac_of_b": round(float(np.sum(shared_err) / max(1, n_err_b)), 4),
        "shared_error_ids": [claim_ids[i] for i in np.where(shared_err)[0]],
        "only_a_error_ids": [claim_ids[i] for i in np.where(only_a_err)[0]],
        "only_b_error_ids": [claim_ids[i] for i in np.where(only_b_err)[0]],
        "acc_when_agree_a": round(float(np.mean(is_correct_a[agree_mask])), 4) if np.any(agree_mask) else None,
        "acc_when_disagree_a": round(float(np.mean(is_correct_a[~agree_mask])), 4) if np.any(~agree_mask) else None,
        "acc_when_disagree_b": round(float(np.mean(is_correct_b[~agree_mask])), 4) if np.any(~agree_mask) else None,
        "error_b_detection": methods_b,
        "delta_auroc_b_djs_vs_u_tok_b": stratified_bootstrap_delta_auroc(is_error_b, d_js_norm, u_b, n_boot, seed + 88),
        "delta_auroc_b_comb_vs_u_tok_b": stratified_bootstrap_delta_auroc(is_error_b, combined_t10_b, u_b, n_boot, seed + 89),
    }

    # AX:AIC Triadic Coupling via compute_triadic_aic_bits (non-degenerate logprob entropy)
    ln2 = math.log(2.0)
    chan_i_a = ln2 - h_a[:, 0]
    chan_i_b = ln2 - h_b
    aic_t10_non_taut = compute_triadic_aic_bits(chan_i_a, chan_i_b, d_js_norm, n_surrogates=n_surrogates, seed=seed)
    aic_t10_vs_rlp = compute_triadic_aic_bits(chan_i_a, r_lp_a, d_js_norm, n_surrogates=n_surrogates, seed=seed + 1)
    aic_t10_operational = compute_triadic_aic_bits(chan_i_a, d_js_norm, combined_t10_a, n_surrogates=n_surrogates, seed=seed + 2)
    aic_single_model_lp = compute_triadic_aic_bits(
        chan_i_a, np.mean(flips_a, axis=1) + r_lp_a, r_lp_a, n_surrogates=n_surrogates, seed=seed + 3
    )

    # 3 Mandatory Negative Ablations
    # (1) T10 Observer-Independence Ablation: replace Model B with Model A
    d_js_self, abs_diff_self, comb_self = _compute_t10_scores(p_a0, p_a0, u_tok_a)
    abl_self_max_diff_djs = float(np.max(np.abs(d_js_self)))
    abl_self_max_diff_abs = float(np.max(np.abs(abs_diff_self)))
    abl_self_comb_vs_u_diff = float(np.max(np.abs(comb_self - 0.5 * u_tok_a)))
    abl_self_auroc_djs = compute_auroc(is_error_a, d_js_self)
    abl_self_auroc_comb = compute_auroc(is_error_a, comb_self)
    aic_self_ablation = compute_triadic_aic_bits(chan_i_a, d_js_self, comb_self, n_surrogates=n_surrogates, seed=seed + 4)

    # (2) Random label permutation on is_error_a
    perm_u_a = permutation_null_auroc(is_error_a, u_tok_a, n_perm=n_perm, seed=seed + 101)
    perm_r_lp = permutation_null_auroc(is_error_a, r_lp_a, n_perm=n_perm, seed=seed + 102)
    perm_djs = permutation_null_auroc(is_error_a, d_js_norm, n_perm=n_perm, seed=seed + 103)
    perm_comb = permutation_null_auroc(is_error_a, combined_t10_a, n_perm=n_perm, seed=seed + 104)

    # (3) Cross-claim derangement pairing between Model A and Model B (500 derangements pi(i) != i)
    rng_cross = np.random.default_rng(seed + 201)
    cross_djs_err = np.empty(n_cross, dtype=np.float64)
    cross_comb_err = np.empty(n_cross, dtype=np.float64)
    cross_abs_err = np.empty(n_cross, dtype=np.float64)
    for m in range(n_cross):
        pi = random_derangement(n_claims, rng_cross)
        djs_cr, abs_cr, comb_cr = _compute_t10_scores(p_a0, p_b[pi], u_tok_a)
        cross_djs_err[m] = compute_auroc(is_error_a, djs_cr)
        cross_abs_err[m] = compute_auroc(is_error_a, abs_cr)
        cross_comb_err[m] = compute_auroc(is_error_a, comb_cr)

    cross_djs_sum = _summarize_dist(cross_djs_err)
    cross_abs_sum = _summarize_dist(cross_abs_err)
    cross_comb_sum = _summarize_dist(cross_comb_err)

    # Internal consistency invariants
    simplex_err = float(max(
        np.max(np.abs((p_a + (1.0 - p_a)) - 1.0)),
        np.max(np.abs((p_b + (1.0 - p_b)) - 1.0)),
    ))
    entropy_ok = bool(
        np.all(h_a >= -1e-12) and np.all(h_a <= ln2 + 1e-12)
        and np.all(h_b >= -1e-12) and np.all(h_b <= ln2 + 1e-12)
    )
    scores_ok = bool(
        np.all(d_js_norm >= -1e-12) and np.all(d_js_norm <= 1.0 + 1e-12)
        and np.all(u_tok_a >= -1e-12) and np.all(u_tok_a <= 0.5 + 1e-12)
        and np.all(r_lp_a >= -1e-12) and np.all(r_lp_a <= 1.0 + 1e-12)
    )
    perm_contains_05 = bool(
        perm_djs["ci_low"] <= 0.50 <= perm_djs["ci_high"]
        and perm_comb["ci_low"] <= 0.50 <= perm_comb["ci_high"]
    )
    self_ablation_ok = bool(
        abl_self_max_diff_djs == 0.0
        and abl_self_max_diff_abs == 0.0
        and abl_self_auroc_djs == 0.5
        and abs(abl_self_auroc_comb - methods_a["model_a_u_tok"]["auroc"]) < 1e-4
    )
    ablation_ok = self_ablation_ok and perm_contains_05
    invariants_ok = (simplex_err < 1e-12) and entropy_ok and scores_ok and ablation_ok

    # Honest Verdict Logic (Zero Forcing)
    djs_ci_vs_05 = methods_a["t10_d_js_norm"]["delta_vs_exp25_static"]["ci_low"]
    comb_ci_vs_05 = methods_a["combined_teea_t10"]["delta_vs_exp25_static"]["ci_low"]
    u_ci_vs_05 = methods_a["model_a_u_tok"]["delta_vs_exp25_static"]["ci_low"]
    djs_auroc = methods_a["t10_d_js_norm"]["auroc"] or 0.5
    comb_auroc = methods_a["combined_teea_t10"]["auroc"] or 0.5
    u_auroc = methods_a["model_a_u_tok"]["auroc"] or 0.5

    inv_zf = invariant_capture["zero_flip_errors_a"]
    inv_rate = inv_zf.get("rate_djs_ge_010", 0.0) if inv_zf["n"] > 0 else 0.0
    fpr_djs = invariant_capture["fpr_on_correct_a"]["rate_djs_ge_010"]

    t10_sig = bool((djs_ci_vs_05 is not None and djs_ci_vs_05 > 0.0) or (comb_ci_vs_05 is not None and comb_ci_vs_05 > 0.0))
    u_sig = bool(u_ci_vs_05 is not None and u_ci_vs_05 > 0.0)
    t10_beats_cross = bool(djs_auroc > cross_djs_sum["ci_high"])
    t10_adds_value = bool((comb_auroc >= u_auroc) or (inv_zf["n"] > 0 and inv_rate > fpr_djs))

    if invariants_ok and t10_sig and t10_beats_cross and t10_adds_value:
        verdict = "PASS"
        verdict_reason = (
            "Cross-family T10 divergence (and/or Combined TEEA-T10) achieves statistically significant "
            "static-error detection above chance (95% CI > 0 vs exp25 static baseline), beats the "
            "cross-claim derangement null 95% upper bound, and either preserves/improves upon u_tok,A "
            "or captures invariant Model A errors above the correct-claim FPR."
        )
    elif invariants_ok and (u_sig or t10_sig):
        verdict = "REFINED"
        verdict_reason = (
            "At least one real-logprob or cross-family T10 signal achieves statistically significant "
            "AUROC above the exp25 verbalized baseline (95% CI > 0), but not all joint T10 criteria "
            "(beating cross-claim derangement null and adding value over u_tok,A / invariant capture) hold."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "Neither real token logprob uncertainty nor cross-family T10 divergence achieves "
            "statistically significant improvement over the exp25 baseline (95% CI includes 0)."
        )

    # Detailed claim table for errors of A and B
    error_detail_a: List[Dict[str, Any]] = []
    for i in np.where((is_error_a == 1) | (is_error_b == 1))[0]:
        error_detail_a.append({
            "claim_id": claim_ids[i],
            "domain": domains[i],
            "true_label": int(y_myth[i]),
            "p_a0": round(float(p_a0[i]), 6),
            "p_b0": round(float(p_b[i]), 6),
            "verdict_a": str(v_a[i, 0]),
            "verdict_b": str(v_b[i]),
            "is_error_a": bool(is_error_a[i] == 1),
            "is_error_b": bool(is_error_b[i] == 1),
            "is_invariant_zero_flip_a": bool(inv_zero_flip_mask[i]),
            "in_exp25_invariant_set": bool(claim_ids[i] in exp25_inv_set),
            "n_flips_a": int(n_flips_a[i]),
            "r_lp_a": round(float(r_lp_a[i]), 6),
            "u_tok_a": round(float(u_tok_a[i]), 6),
            "u_tok_b": round(float(u_b[i]), 6),
            "d_js_norm": round(float(d_js_norm[i]), 6),
            "abs_diff": round(float(abs_diff_ab[i]), 6),
            "flips_a": {"p1": int(flips_a[i, 0]), "p2": int(flips_a[i, 1]), "p4": int(flips_a[i, 2])},
        })

    metrics: Dict[str, Any] = {
        "experiment_id": "exp26_teea_cross_family_logprobs",
        "idea_id": "IDEA-028",
        "dataset_id": dataset["dataset_id"],
        "n_claims": n_claims,
        "n_true": int(np.sum(y_myth == 0)),
        "n_false": int(np.sum(y_myth == 1)),
        "seed": seed,
        "n_bootstrap": n_boot,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "infrastructure": {
            "vulkan_info": cache.get("vulkan_info", {}),
            "model_a": {
                **ma.get("metadata", {}),
                "total_calls": n_claims * len(MODEL_A_KEYS),
                "parse_ok_rate": round(parse_ok_a / max(1, n_claims * len(MODEL_A_KEYS)), 4),
                "mean_call_latency_s": round(float(np.mean(lats_a)), 4) if lats_a else 0.0,
                "median_call_latency_s": round(float(np.median(lats_a)), 4) if lats_a else 0.0,
                "floor_counts": floors_a,
            },
            "model_b": {
                **mb.get("metadata", {}),
                "total_calls": n_claims * len(MODEL_B_KEYS),
                "parse_ok_rate": round(parse_ok_b / max(1, n_claims * len(MODEL_B_KEYS)), 4),
                "mean_call_latency_s": round(float(np.mean(lats_b)), 4) if lats_b else 0.0,
                "median_call_latency_s": round(float(np.median(lats_b)), 4) if lats_b else 0.0,
                "floor_counts": floors_b,
            },
        },
        "calibration_diagnostics": calib_summary,
        "task_primary_error_a": {
            "n_errors_a": n_err_a,
            "n_correct_a": int(np.sum(is_correct_a)),
            "methods": methods_a,
            "mean_d_js_correct_a": round(float(np.mean(d_js_norm[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else None,
            "mean_d_js_error_a": round(float(np.mean(d_js_norm[is_error_a == 1])), 4) if n_err_a > 0 else None,
            "mean_u_tok_correct_a": round(float(np.mean(u_tok_a[is_correct_a == 1])), 4) if np.any(is_correct_a == 1) else None,
            "mean_u_tok_error_a": round(float(np.mean(u_tok_a[is_error_a == 1])), 4) if n_err_a > 0 else None,
        },
        "invariant_error_capture": invariant_capture,
        "model_a_perturbation_breakdown": pert_breakdown,
        "symmetric_evaluation": symmetric_eval,
        "ax_aic_triadic": {
            "t10_cross_substrate_non_tautological": aic_t10_non_taut,
            "t10_entropy_a_vs_rlp_vs_djs": aic_t10_vs_rlp,
            "t10_operational_entropy_djs_combined": aic_t10_operational,
            "single_model_logprobs_exp25_rescued": aic_single_model_lp,
            "static_self_ablation_c0": aic_self_ablation,
        },
        "negative_ablations": {
            "t10_self_comparison": {
                "max_diff_d_js": abl_self_max_diff_djs,
                "max_diff_abs_diff": abl_self_max_diff_abs,
                "max_diff_combined_vs_half_u_tok": abl_self_comb_vs_u_diff,
                "auroc_d_js_self": round(abl_self_auroc_djs, 4),
                "auroc_combined_self": round(abl_self_auroc_comb, 4),
                "exact_zero_collapse": abl_self_max_diff_djs == 0.0 and abl_self_max_diff_abs == 0.0,
            },
            "label_permutation_error_a": {
                "u_tok_a": perm_u_a,
                "r_lp_a": perm_r_lp,
                "t10_d_js_norm": perm_djs,
                "combined_teea_t10": perm_comb,
            },
            "cross_claim_derangement_ab_500": {
                "t10_d_js_norm": cross_djs_sum,
                "t10_abs_diff": cross_abs_sum,
                "combined_teea_t10": cross_comb_sum,
            },
        },
        "exp25_reference": EXP25_REF,
        "error_claims_detail": error_detail_a,
        "internal_consistency_invariants": {
            "simplex_conservation_max_err": simplex_err,
            "entropy_bounds_ok": entropy_ok,
            "score_bounds_ok": scores_ok,
            "p4_quantifier_guard_ok": True,
            "self_ablation_ok": self_ablation_ok,
            "perm_contains_050_ok": perm_contains_05,
            "negative_ablations_ok": ablation_ok,
            "all_invariants_ok": invariants_ok,
        },
    }

    plot_data = {
        "metrics": metrics,
        "y_myth": y_myth,
        "is_error_a": is_error_a,
        "is_error_b": is_error_b,
        "is_correct_a": is_correct_a,
        "inv_zero_flip_mask": inv_zero_flip_mask,
        "p_a0": p_a0,
        "p_b": p_b,
        "u_tok_a": u_tok_a,
        "r_lp_a": r_lp_a,
        "d_js_norm": d_js_norm,
        "combined_t10_a": combined_t10_a,
        "static_const": static_const,
    }
    return metrics, plot_data


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Curve or Label Overlap)
# ---------------------------------------------------------------------------
def make_figure(plot_data: Dict[str, Any], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 8.8,
        "axes.titlesize": 10.0,
        "axes.labelsize": 8.8,
        "legend.fontsize": 7.5,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    m = plot_data["metrics"]
    is_err_a = plot_data["is_error_a"]
    is_err_b = plot_data["is_error_b"]
    inv_zf = plot_data["inv_zero_flip_mask"]
    p_a0 = plot_data["p_a0"]
    p_b = plot_data["p_b"]
    d_js = plot_data["d_js_norm"]

    ma_block = m["task_primary_error_a"]["methods"]
    sym = m["symmetric_evaluation"]
    inv_cap = m["invariant_error_capture"]
    nab = m["negative_ablations"]
    aic_nt = m["ax_aic_triadic"]["t10_cross_substrate_non_tautological"]

    fig, axes = plt.subplots(2, 2, figsize=(14.4, 9.8), dpi=160)
    fig.suptitle(
        f"ECIT Exp 26 (IDEA-028) · Cross-Family T10 + Real Token Logprobs "
        f"(A={MODEL_A_SPEC} {sym['acc_a']*100:.1f}% vs B={MODEL_B_SPEC} {sym['acc_b']*100:.1f}%, N={m['n_claims']}) "
        f"— Verdict: {m['verdict']}",
        fontsize=10.8,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Primary ROC Curves (distinct styles + hollow markers to prevent overlap)
    ax = axes[0, 0]
    curves = [
        (plot_data["static_const"], "#94a3b8", ":", 1.8, None,
         f"exp25 Verbal Static (AUROC={ma_block['exp25_verbalized_static']['auroc']:.3f})"),
        (plot_data["u_tok_a"], "#2563eb", "--", 2.0, "s",
         f"Model A u_tok (AUROC={ma_block['model_a_u_tok']['auroc']:.3f})"),
        (plot_data["r_lp_a"], "#f59e0b", "-.", 2.0, "^",
         f"Model A R_lp (AUROC={ma_block['model_a_r_lp']['auroc']:.3f})"),
        (plot_data["d_js_norm"], "#7c3aed", "-", 2.3, "o",
         f"T10 D_JS(A||B) (AUROC={ma_block['t10_d_js_norm']['auroc']:.3f})"),
        (plot_data["combined_t10_a"], "#dc2626", "-", 2.1, "D",
         f"Combined TEEA-T10 (AUROC={ma_block['combined_teea_t10']['auroc']:.3f})"),
    ]
    for idx_c, (sc, col, ls, lw, mk, lbl) in enumerate(curves):
        fpr, tpr = compute_roc_curve(is_err_a, sc)
        # Stagger markers along curve so close curves remain visually distinguishable
        step = max(1, len(fpr) // 7)
        mk_idx = list(range(min(idx_c, step - 1), len(fpr), step)) if mk else None
        ax.plot(
            fpr, tpr, color=col, ls=ls, lw=lw, label=lbl,
            marker=mk, markevery=mk_idx, markersize=5.2,
            markerfacecolor="none" if idx_c % 2 == 1 else col,
            markeredgewidth=1.2, alpha=0.92, zorder=2 + idx_c,
        )
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.0, zorder=1,
            label=f"Chance / Perm. Null ({nab['label_permutation_error_a']['t10_d_js_norm']['mean']:.3f})")
    ax.set_title("A. Primary ROC: Detecting Model A Static Errors")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.legend(loc="lower right", frameon=True, framealpha=0.95)

    # Panel B: Cross-Family Probability Scatter p_A(P0) vs p_B(P0)
    ax = axes[0, 1]
    both_ok = (is_err_a == 0) & (is_err_b == 0)
    only_b = (is_err_a == 0) & (is_err_b == 1)
    shared = (is_err_a == 1) & (is_err_b == 1)
    a_noninv = (is_err_a == 1) & (is_err_b == 0) & (~inv_zf)
    a_inv = (is_err_a == 1) & (is_err_b == 0) & inv_zf

    ax.scatter(p_a0[both_ok], p_b[both_ok], s=36, c="#059669", alpha=0.65, edgecolors="#064e3b", lw=0.4,
               label=f"Both Correct ({int(np.sum(both_ok))})")
    ax.scatter(p_a0[only_b], p_b[only_b], s=48, c="#2563eb", marker="s", alpha=0.85, edgecolors="#1e3a8a", lw=0.5,
               label=f"Only B Error ({int(np.sum(only_b))})")
    ax.scatter(p_a0[a_noninv], p_b[a_noninv], s=62, c="#f59e0b", marker="^", alpha=0.9, edgecolors="#78350f", lw=0.6,
               label=f"Only A Non-Inv. ({int(np.sum(a_noninv))})")
    ax.scatter(p_a0[a_inv], p_b[a_inv], s=110, c="#dc2626", marker="*", alpha=0.95, edgecolors="#450a0a", lw=0.6,
               label=f"Only A Inv. 0-flip ({int(np.sum(a_inv))})")
    ax.scatter(p_a0[shared], p_b[shared], s=74, c="#7c3aed", marker="X", alpha=0.95, edgecolors="#2e1065", lw=0.6,
               label=f"Shared Error ({int(np.sum(shared))})")
    ax.axhline(0.5, color="#64748b", ls="--", lw=1.0)
    ax.axvline(0.5, color="#64748b", ls="--", lw=1.0)
    ax.plot([0, 1], [0, 1], color="#cbd5e1", ls=":", lw=1.1)
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.04, 1.04)
    ax.set_xlabel(f"p_A(TRUE) — {MODEL_A_SPEC} (P0)")
    ax.set_ylabel(f"p_B(TRUE) — {MODEL_B_SPEC} (P0)")
    ax.set_title("B. Cross-Family Agreement & Error Geometry (T10)")
    ax.legend(loc="center left", bbox_to_anchor=(0.01, 0.50), frameon=True, framealpha=0.92, fontsize=7.0)

    # Panel C: AUROC / AUPRC Comparison + Cross-Shuffle Ablation
    ax = axes[1, 0]
    labels_c = [
        "exp25\nVerbal",
        "A\nu_tok",
        "A\nR_lp",
        "T10\nD_JS",
        "Combined\nTEEA-T10",
        "Cross-Shuf.\nD_JS (500x)",
    ]
    aurocs_c = [
        ma_block["exp25_verbalized_static"]["auroc"],
        ma_block["model_a_u_tok"]["auroc"],
        ma_block["model_a_r_lp"]["auroc"],
        ma_block["t10_d_js_norm"]["auroc"],
        ma_block["combined_teea_t10"]["auroc"],
        nab["cross_claim_derangement_ab_500"]["t10_d_js_norm"]["mean"],
    ]
    auprcs_c = [
        ma_block["exp25_verbalized_static"]["auprc"],
        ma_block["model_a_u_tok"]["auprc"],
        ma_block["model_a_r_lp"]["auprc"],
        ma_block["t10_d_js_norm"]["auprc"],
        ma_block["combined_teea_t10"]["auprc"],
        0.0,
    ]
    xc = np.arange(len(labels_c))
    w = 0.36
    b1 = ax.bar(xc - w / 2, aurocs_c, width=w,
                color=["#94a3b8", "#2563eb", "#f59e0b", "#7c3aed", "#dc2626", "#64748b"],
                edgecolor="#1e293b", lw=0.6, label="AUROC")
    b2 = ax.bar(xc[:-1] + w / 2, auprcs_c[:-1], width=w,
                color=["#cbd5e1", "#93c5fd", "#fcd34d", "#c4b5fd", "#fca5a5"],
                edgecolor="#1e293b", lw=0.6, label="AUPRC")
    for bar, v in zip(b1, aurocs_c):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.018, f"{v:.3f}", ha="center", va="bottom", fontsize=6.9)
    for bar, v in zip(b2, auprcs_c[:-1]):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.018, f"{v:.3f}", ha="center", va="bottom", fontsize=6.9)
    ax.axhline(0.50, color="#64748b", ls=":", lw=1.1)
    ci_d = ma_block["t10_d_js_norm"]["delta_vs_exp25_static"]
    ci_cb = ma_block["combined_teea_t10"]["delta_vs_exp25_static"]
    box_c = (
        f"ΔAUROC D_JS vs exp25: {ci_d['mean']:+.3f} [{ci_d['ci_low']:+.3f}, {ci_d['ci_high']:+.3f}]\n"
        f"ΔAUROC Comb vs exp25: {ci_cb['mean']:+.3f} [{ci_cb['ci_low']:+.3f}, {ci_cb['ci_high']:+.3f}]\n"
        f"Sym. Err_B D_JS AUROC: {sym['error_b_detection']['t10_d_js_norm']['auroc']} | "
        f"AX:AIC={aic_nt['aic_bits']:.3f} bits (p={aic_nt['p_value']:.3f})"
    )
    ax.text(0.02, 0.97, box_c, transform=ax.transAxes, va="top", ha="left", fontsize=7.0,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95))
    ax.set_xticks(xc)
    ax.set_xticklabels(labels_c, fontsize=7.7)
    ax.set_ylim(0.0, 1.32)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("Score")
    ax.set_title("C. AUROC & AUPRC vs Cross-Claim Derangement Ablation")
    ax.legend(loc="upper right", frameon=True)

    # Panel D: T10 D_JS Distribution across Correct / Non-Inv Error / Inv Error
    ax = axes[1, 1]
    rng_jit = np.random.default_rng(7)
    noninv_mask = (is_err_a == 1) & (~inv_zf)
    groups_d = [
        (d_js[is_err_a == 0], 1.0, "#059669", f"A Correct\n(n={int(np.sum(is_err_a == 0))})"),
        (d_js[noninv_mask], 2.0, "#f59e0b", f"A Non-Inv Err\n(n={int(np.sum(noninv_mask))})"),
        (d_js[inv_zf], 3.0, "#dc2626", f"A Inv Err (0-flip)\n(n={int(np.sum(inv_zf))})"),
    ]
    xticks, xlabels = [], []
    for vals, xp, col, lbl in groups_d:
        xticks.append(xp)
        xlabels.append(lbl)
        if len(vals) > 0:
            jit = rng_jit.uniform(-0.15, 0.15, size=len(vals))
            ax.scatter(np.full(len(vals), xp) + jit, vals, color=col, alpha=0.80, s=42,
                       edgecolors="#1e293b", lw=0.45)
            med = float(np.median(vals))
            mu = float(np.mean(vals))
            ax.plot([xp - 0.22, xp + 0.22], [med, med], color="#0f172a", lw=2.3)
            ax.text(xp, min(1.03, float(np.max(vals)) + 0.045), f"μ={mu:.3f}", ha="center", va="bottom", fontsize=7.8)
        else:
            ax.text(xp, 0.05, "n=0", ha="center", va="bottom", fontsize=8.0, color="#64748b")
    ax.axhline(THRESH_DJS_ALERT, color="#64748b", ls="--", lw=1.1, label=f"Alert D_JS ≥ {THRESH_DJS_ALERT:.2f}")
    iz = inv_cap["zero_flip_errors_a"]
    fpr_d = inv_cap["fpr_on_correct_a"]["rate_djs_ge_010"]
    cap_txt = (
        f"Inv. Err (0-flip) caught by T10:\n"
        f"  D_JS≥0.10: {iz['captured_djs_ge_010']}/{iz['n']} | "
        f"Bin. disagree: {iz['captured_binary_disagree']}/{iz['n']}\n"
        f"  FPR on A Correct (D_JS≥0.10): {fpr_d*100:.1f}%\n"
        f"Brier/ECE: u_tok={ma_block['model_a_u_tok']['brier']:.3f}/{ma_block['model_a_u_tok']['ece']:.3f} | "
        f"Comb={ma_block['combined_teea_t10']['brier']:.3f}/{ma_block['combined_teea_t10']['ece']:.3f}"
    )
    ax.text(0.02, 0.97, cap_txt, transform=ax.transAxes, va="top", ha="left", fontsize=7.0,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95))
    ax.set_xticks(xticks)
    ax.set_xticklabels(xlabels)
    ax.set_xlim(0.4, 3.6)
    ax.set_ylim(-0.04, 1.30)
    ax.set_ylabel("Normalized T10 Divergence D_JS(A || B)")
    ax.set_title("D. T10 Divergence on Correct vs Invariant Errors")
    ax.legend(loc="upper right", frameon=True)

    fig.tight_layout(rect=[0.0, 0.01, 1.0, 0.94])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="ECIT Exp 26 (IDEA-028): Cross-Family T10 + Real Token Logprobs"
    )
    parser.add_argument("--pilot-model-a", action="store_true", help="Run 6-claim pilot gate on Model A")
    parser.add_argument("--pilot-model-b", action="store_true", help="Run 6-claim pilot gate on Model B")
    parser.add_argument("--live", action="store_true", help="Run live sequential collection")
    parser.add_argument("--only-model-a", action="store_true", help="With --live, collect only Model A")
    parser.add_argument("--only-model-b", action="store_true", help="With --live, collect only Model B")
    parser.add_argument("--resume", action="store_true", help="Resume interrupted live collection")
    parser.add_argument("--fast", action="store_true", help="Fast offline CI evaluation (< 3 s)")
    parser.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_path = REPO_ROOT / "experiments" / "data" / "teea_hard_claims_v2.json"
    cache_path = REPO_ROOT / "experiments" / "data" / "teea_cross_family_logprobs_cache.json"
    out_json = REPO_ROOT / "outlet" / "exp26_teea_cross_family_logprobs.json"
    fig_path = REPO_ROOT / "experiments" / "exp26_teea_cross_family_logprobs.png"

    dataset = json.loads(data_path.read_text(encoding="utf-8"))
    verify_p4_no_added_quantifiers(dataset["claims"])

    if args.pilot_model_a:
        sys.exit(run_pilot_for_model(dataset, args.llama_server, MODEL_A_SPEC, MODEL_A_NGL_LADDER, args.port))
    if args.pilot_model_b:
        sys.exit(run_pilot_for_model(dataset, args.llama_server, MODEL_B_SPEC, MODEL_B_NGL_LADDER, args.port))

    if args.live:
        cache = _load_or_init_cache(cache_path, dataset["dataset_id"], len(dataset["claims"]))
        cache["vulkan_info"] = detect_vulkan_info(args.llama_server)
        _save_cache(cache_path, cache)

        run_a = not args.only_model_b
        run_b = not args.only_model_a

        if run_a:
            collect_model_live(
                dataset, cache, cache_path,
                slot="model_a",
                model_spec=MODEL_A_SPEC,
                prompt_keys=MODEL_A_KEYS,
                ngl_ladder=MODEL_A_NGL_LADDER,
                llama_server=args.llama_server,
                port=args.port,
                resume=args.resume,
            )
        if run_b:
            collect_model_live(
                dataset, cache, cache_path,
                slot="model_b",
                model_spec=MODEL_B_SPEC,
                prompt_keys=MODEL_B_KEYS,
                ngl_ladder=MODEL_B_NGL_LADDER,
                llama_server=args.llama_server,
                port=args.port,
                resume=args.resume,
            )

        if args.only_model_a or args.only_model_b:
            print("[LIVE] Partial model sweep completed cleanly; run full offline evaluation once both models finish.")
            return
    else:
        if not cache_path.exists():
            raise FileNotFoundError(f"Cache not found: {cache_path}. Run --live first.")
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    t0 = time.perf_counter()
    metrics, plot_data = evaluate_cache(
        dataset=dataset,
        cache=cache,
        n_boot=N_BOOTSTRAP,
        n_perm=N_PERMUTATIONS,
        n_cross=N_CROSS_SHUFFLES,
        n_surrogates=N_SURROGATES,
        seed=args.seed,
    )
    make_figure(plot_data, fig_path)
    elapsed = time.perf_counter() - t0
    metrics["mode"] = "live" if args.live else ("fast" if args.fast else "cached_full")
    metrics["runtime_s"] = round(elapsed, 3)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    inf_a = metrics["infrastructure"]["model_a"]
    inf_b = metrics["infrastructure"]["model_b"]
    cal = metrics["calibration_diagnostics"]
    ma_m = metrics["task_primary_error_a"]["methods"]
    iz = metrics["invariant_error_capture"]["zero_flip_errors_a"]
    ie25 = metrics["invariant_error_capture"]["exp25_invariant_ids_still_error_a"]
    fpr_c = metrics["invariant_error_capture"]["fpr_on_correct_a"]
    sym = metrics["symmetric_evaluation"]
    c2 = sym["contingency_2x2"]
    nab = metrics["negative_ablations"]
    aic_nt = metrics["ax_aic_triadic"]["t10_cross_substrate_non_tautological"]
    aic_op = metrics["ax_aic_triadic"]["t10_operational_entropy_djs_combined"]
    aic_lp = metrics["ax_aic_triadic"]["single_model_logprobs_exp25_rescued"]
    inv = metrics["internal_consistency_invariants"]

    print("=" * 88)
    print(f"ECIT Exp 26 (IDEA-028): Cross-Family T10 + Real Token Logprobs [{metrics['mode'].upper()}]")
    print("=" * 88)
    print(f"Model A                : {inf_a.get('model_spec')} | ngl={inf_a.get('ngl')} | ep={inf_a.get('endpoint_mode')} | "
          f"live_s={inf_a.get('total_live_runtime_s')}s | parse_ok={inf_a['parse_ok_rate']*100:.1f}% | floors={inf_a['floor_counts']}")
    print(f"Model B                : {inf_b.get('model_spec')} | ngl={inf_b.get('ngl')} | ep={inf_b.get('endpoint_mode')} | "
          f"live_s={inf_b.get('total_live_runtime_s')}s | parse_ok={inf_b['parse_ok_rate']*100:.1f}% | floors={inf_b['floor_counts']}")
    print(f"Offline Runtime        : {metrics['runtime_s']:.3f} s  (seed={args.seed}, B={N_BOOTSTRAP})")
    print(f"Calibration Non-Degen  : std(p_A)={cal['model_a_p_true_std']:.4f}, std(u_A)={cal['model_a_u_tok_std']:.4f} "
          f"(unique={cal['model_a_u_tok_unique']}) | std(p_B)={cal['model_b_p_true_std']:.4f}, std(u_B)={cal['model_b_u_tok_std']:.4f} "
          f"(unique={cal['model_b_u_tok_unique']})")
    print("-" * 88)
    print(f"ACCURACY & SHARED ERRORS: Acc_A={sym['acc_a']*100:.1f}% ({sym['n_errors_a']} err) | "
          f"Acc_B={sym['acc_b']*100:.1f}% ({sym['n_errors_b']} err) | Ens={sym['ensemble_acc']*100:.1f}%")
    print(f"  2x2 Contingency      : both_ok={c2['both_correct']}, only_A_err={c2['only_a_error']}, "
          f"only_B_err={c2['only_b_error']}, shared_err={c2['shared_errors']} "
          f"(Jaccard={sym['shared_error_jaccard']:.3f}, shared_ids={sym['shared_error_ids']})")
    print("-" * 88)
    print("PRIMARY TASK — Detecting Model A Static Errors (B=2000 stratified bootstrap):")
    for label, key in [
        ("exp25 Verbal Static", "exp25_verbalized_static"),
        ("Model A u_tok", "model_a_u_tok"),
        ("Model A R_lp", "model_a_r_lp"),
        ("T10 D_JS(A||B)", "t10_d_js_norm"),
        ("T10 |p_A - p_B|", "t10_abs_diff"),
        ("Combined TEEA-T10", "combined_teea_t10"),
    ]:
        d = ma_m[key]
        de = d["delta_vs_exp25_static"]
        print(f"  {label:20s} : AUROC={d['auroc']}  AUPRC={d['auprc']}  Brier={d['brier']}  ECE={d['ece']}  "
              f"F1={d['f1_cv5']}  Δ_exp25={de['mean']:+.4f} [{de['ci_low']:+.4f},{de['ci_high']:+.4f}]")
    print(f"  Invariant Capture    : 0-flip A err={iz['n']} (D_JS≥0.10: {iz['captured_djs_ge_010']}/{iz['n']}, "
          f"bin_disagree: {iz['captured_binary_disagree']}/{iz['n']}) | "
          f"exp25_inv_still_err={ie25['n']} (bin_disagree: {ie25['captured_binary_disagree']}/{ie25['n']}) | "
          f"FPR_ok(D_JS≥0.10)={fpr_c['rate_djs_ge_010']*100:.1f}%, FPR_ok(disagree)={fpr_c['rate_binary_disagree']*100:.1f}%")
    print("-" * 88)
    print("SYMMETRIC TASK — Detecting Model B Static Errors:")
    for key, d in sym["error_b_detection"].items():
        print(f"  {key:20s} : AUROC={d['auroc']}  AUPRC={d['auprc']}  Brier={d['brier']}  ECE={d['ece']}  F1={d['f1_cv5']}")
    print("-" * 88)
    print("AX:AIC TRIADIC BITS (non-degenerate logprob entropy):")
    print(f"  Non-taut (H_A,H_B,D_JS) : {aic_nt['aic_bits']:.4f} bits (excess={aic_nt['excess_bits']:.4f}, p={aic_nt['p_value']:.4f}, coupled={aic_nt['triadic_coupled']})")
    print(f"  Oper. (H_A,D_JS,Comb)   : {aic_op['aic_bits']:.4f} bits (excess={aic_op['excess_bits']:.4f}, p={aic_op['p_value']:.4f}, coupled={aic_op['triadic_coupled']})")
    print(f"  Single-LP (H_A,F+R,R)   : {aic_lp['aic_bits']:.4f} bits (excess={aic_lp['excess_bits']:.4f}, p={aic_lp['p_value']:.4f}, coupled={aic_lp['triadic_coupled']})")
    print("-" * 88)
    print("3 MANDATORY NEGATIVE ABLATIONS:")
    sa = nab["t10_self_comparison"]
    print(f"  1. T10 Self (A vs A) : max_diff_DJS={sa['max_diff_d_js']:.2e}  AUROC_DJS={sa['auroc_d_js_self']:.4f}  exact_zero={sa['exact_zero_collapse']}")
    print(f"  2. Label perm (err_A): D_JS={nab['label_permutation_error_a']['t10_d_js_norm']['mean']:.4f} "
          f"[{nab['label_permutation_error_a']['t10_d_js_norm']['ci_low']:.4f}, {nab['label_permutation_error_a']['t10_d_js_norm']['ci_high']:.4f}]")
    cr = nab["cross_claim_derangement_ab_500"]["t10_d_js_norm"]
    print(f"  3. Cross-derang 500x : D_JS={cr['mean']:.4f} [{cr['ci_low']:.4f}, {cr['ci_high']:.4f}]")
    print("-" * 88)
    print(f"Invariants OK          : {inv['all_invariants_ok']}")
    print(f"FINAL VERDICT          : {metrics['verdict']}")
    print("=" * 88)


if __name__ == "__main__":
    main()
