#!/usr/bin/env python3
"""
ECIT Experiment 27 (IDEA-029):
TEEA T10 Scale & Same-Family Control (N=200, gemma4:12b vs gemma4:12b-P0_alt vs qwen3.8:27b).

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  truth_singularity_disjoint
  - T10 (`TEEA.lean#L58`):  trans_substrate_truth_invariance
  - T11 (`TEEA.lean#L82`):  holographic_bound_strengthening
  - T19 (`TEEA.lean#L99`):  cultural_gauge_invariance_preserves_truth
  - T20 (`TEEA.lean#L125`): holographic_ood_collapse_rules_out_ontological
                            (with IsHolographicallyStable at `TEEA.lean#L110`)
  - T21 (`TEEA.lean#L139`): vertical_propagation_singularity
  - AX:AIC (`InformationalConsistency.lean#L42`, `#L63`, `#L88`)

Scientific Objective (Direct Follow-up to IDEA-028 / exp26 PASS, N=60):
  1. Scale the non-saturated hard scientific corpus from N=60 to N=200
     (`experiments/data/teea_hard_claims_v3.json`, 100 true / 100 false) to test whether
     the paired advantage Delta_AUROC(D_JS,cross - u_tok) excludes 0 at 95% CI.
  2. Add an explicit same-family control (`A_ctrl`: independent orthogonal framing P0_alt
     on gemma4:12b, since only gemma4:12b and qwen3.8:27b are installed) to test whether
     the error-detection gain arises specifically from cross-family substrate independence
     (Theorem T10) rather than prompt/sampling noise: Delta_AUROC(D_JS,cross - D_JS,intra).

Modes:
  --pilot-model-a        : Run 6-claim non-degeneracy pilot gate on Model A (gemma4:12b, P0).
  --pilot-model-a-ctrl   : Run 6-claim non-degeneracy pilot gate on A_ctrl (gemma4:12b, P0_alt).
  --pilot-model-b        : Run 6-claim non-degeneracy pilot gate on Model B (qwen3.8:27b, P0).
  --live [--resume]      : Run strictly sequential live collection (NEVER two models loaded at once):
                           Model A (P0, 200 calls) -> A_ctrl (P0_alt, 200 calls) -> shutdown gemma4:12b
                           -> Model B (P0, 200 calls) -> shutdown qwen3.8:27b.
                           Optional: --only-model-a, --only-model-a-ctrl, --only-model-b.
  --fast / default       : Offline deterministic evaluation from cache (< 3.0 s) with exact
                           bit-for-bit parity against `outlet/exp27_teea_t10_scale_control.json`.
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
from scipy.optimize import minimize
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
MODEL_A_CTRL_SPEC = "gemma4:12b"
MODEL_B_SPEC = "qwen3.8:27b"
MODEL_A_NGL_LADDER = [99, 32, 0]
MODEL_B_NGL_LADDER = [24, 16, 0]

N_BOOTSTRAP = 2000
N_PERMUTATIONS = 1000
N_CROSS_SHUFFLES = 500
N_SURROGATES = 300

THRESH_DJS_ALERT = 0.10
THRESH_ABSDIFF_ALERT = 0.20

SYSTEM_PROMPT_P0 = (
    "You are a precise scientific fact evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)

SYSTEM_PROMPT_P0_ALT = (
    "You are a skeptical scientific peer reviewer auditing technical claims for "
    "subtle numerical errors, formulaic mistakes, constant swaps, or domain-boundary "
    "violations. Output exactly one word: TRUE or FALSE."
)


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
# Strict Label-Free Prompt Builders (P0 and Orthogonal P0_alt)
# ---------------------------------------------------------------------------
def build_prompt_for_mode(claim_item: Dict[str, Any], prompt_mode: str) -> Tuple[str, str]:
    """Return (system_prompt, user_prompt) for 'p0' or 'p0_alt' (strictly label-free)."""
    claim_text = str(claim_item["claim"]).strip()
    if prompt_mode == "p0":
        user_prompt = (
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            f"Statement: {claim_text}"
        )
        return SYSTEM_PROMPT_P0, user_prompt
    if prompt_mode == "p0_alt":
        user_prompt = (
            "Audit the following technical proposition for any subtle numerical, "
            "formulaic, unit, constant-swap, or domain-condition error. "
            "If completely accurate within its stated conditions, output TRUE; "
            "if it contains any error, output FALSE.\n"
            "Reply with a single word only: TRUE or FALSE.\n\n"
            f"Proposition: {claim_text}"
        )
        return SYSTEM_PROMPT_P0_ALT, user_prompt
    raise ValueError(f"Unknown prompt_mode: {prompt_mode}")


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

    pos0_top = (content_lp[0].get("top_logprobs") or []) if content_lp else []
    parsed_fail = _extract_from_top_list(pos0_top)
    parsed_fail["verdict_token_pos"] = -1
    parsed_fail["verdict_token_emitted"] = str(content_lp[0].get("token", "")) if content_lp else ""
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


def query_llama_server_chat(
    base_url: str,
    system_prompt: str,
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
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            "Statement: Pure liquid water boils at approximately 100 degrees Celsius "
            "at standard sea-level atmospheric pressure of 1 atm."
        )
        try:
            res = query_llama_server_chat(
                self.base_url,
                SYSTEM_PROMPT_P0,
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
        self.log_path = log_dir / f"exp27_llama_server_{safe_name}.log"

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
# Pilot Non-Degeneracy Gate (6 Balanced Claims Across 6 Domains)
# ---------------------------------------------------------------------------
def select_pilot_claims_6(claims: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Select 6 balanced claims (3 true, 3 false, 1 per domain) from the new v3 slice."""
    domains = sorted({str(c["domain"]) for c in claims})
    # Pick from HCLM-061..200 so pilot tests newly added claims as well
    new_claims = [c for c in claims if int(c["id"].split("-")[1]) >= 61]
    pool = new_claims if len(new_claims) >= 6 else claims
    selected: List[Dict[str, Any]] = []
    for idx, dom in enumerate(domains[:6]):
        target_lbl = 0 if (idx % 2 == 0) else 1
        match = next(
            (c for c in pool if str(c["domain"]) == dom and int(c["label"]) == target_lbl),
            None,
        )
        if match is not None:
            selected.append(match)
    return selected


def run_pilot_with_server(
    srv: LlamaServerManager,
    pilot_claims: List[Dict[str, Any]],
    slot_label: str,
    prompt_mode: str,
) -> Dict[str, Any]:
    """Run non-degeneracy pilot on an active server instance."""
    p_trues: List[float] = []
    u_toks: List[float] = []
    parse_oks: List[bool] = []
    floors: List[str] = []
    latencies: List[float] = []
    n_correct = 0

    print(f"[PILOT] Slot={slot_label} | prompt_mode={prompt_mode} | N={len(pilot_claims)}", flush=True)
    for i, item in enumerate(pilot_claims, start=1):
        sys_p, usr_p = build_prompt_for_mode(item, prompt_mode)
        res = query_llama_server_chat(srv.base_url, sys_p, usr_p)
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
    floor_rate = float(np.mean([f != "none" for f in floors]))
    passed = (parse_rate == 1.0) and (std_p > 0.01) and (n_unique >= 3)
    summary = {
        "slot": slot_label,
        "prompt_mode": prompt_mode,
        "n_pilot": len(pilot_claims),
        "n_correct": n_correct,
        "parse_ok_rate": round(parse_rate, 4),
        "floor_rate": round(floor_rate, 4),
        "floors": floors,
        "std_p_true": round(std_p, 6),
        "std_u_tok": round(std_u, 6),
        "unique_p_true": n_unique,
        "mean_latency_s": round(float(np.mean(latencies)), 4),
        "passed": passed,
    }
    print(
        f"[PILOT] {slot_label}: Acc={n_correct}/{len(pilot_claims)} | parse_ok={parse_rate*100:.1f}% | "
        f"floor_rate={floor_rate*100:.1f}% | std(p_true)={std_p:.6f} | std(u_tok)={std_u:.6f} | "
        f"unique_p={n_unique} | GATE={'PASS' if passed else 'FAIL'}",
        flush=True,
    )
    return summary


# ---------------------------------------------------------------------------
# Incremental Cache & Strictly Sequential Live Runner
# ---------------------------------------------------------------------------
def _load_or_init_cache(cache_path: Path, dataset_id: str, n_claims: int) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("dataset_id") == dataset_id:
            return obj
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp27_teea_t10_scale_control",
        "idea_id": "IDEA-029",
        "dataset_id": dataset_id,
        "n_claims": n_claims,
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "same_family_control_note": (
            "ollama list contains only gemma4:12b and qwen3.8:27b; therefore A_ctrl is "
            "an independent orthogonal framing (P0_alt skeptical peer-reviewer system+user prompt) "
            "evaluated on gemma4:12b."
        ),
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
    tmp_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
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
    """Collect 200 P0/P0_alt calls for one slot on an already-started server, saving incrementally."""
    claims = dataset["claims"]
    m_block = cache["models"][slot]
    m_block["model_spec"] = model_spec
    m_block["prompt_mode"] = prompt_mode

    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Any]] = m_block.setdefault("entries", {})
    pending = [item for item in claims if item["id"] not in entries]
    if not pending:
        print(f"[LIVE] {slot} ({model_spec}, {prompt_mode}): already complete ({len(entries)}/{len(claims)}).", flush=True)
        return

    # Run non-degeneracy pilot before starting sweep if not already recorded
    if slot not in cache.get("pilots", {}) or not resume:
        pilot_res = run_pilot_with_server(srv, select_pilot_claims_6(claims), slot, prompt_mode)
        cache.setdefault("pilots", {})[slot] = pilot_res
        _save_cache(cache_path, cache)
        if not pilot_res["passed"]:
            raise RuntimeError(f"Non-degeneracy pilot FAILED for {slot}: {pilot_res}")

    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)
    print(
        f"[LIVE] {slot} ({model_spec}, {prompt_mode}): pending={len(pending)}/{len(claims)} claims "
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
    for idx, item in enumerate(claims, start=1):
        cid = item["id"]
        if cid in entries:
            continue
        sys_p, usr_p = build_prompt_for_mode(item, prompt_mode)
        res = query_llama_server_chat(srv.base_url, sys_p, usr_p)
        entries[cid] = res
        m_block["metadata"]["total_live_runtime_s"] = round(
            prior_runtime + (time.perf_counter() - t_start), 3
        )
        # Incremental save every claim so crashes never lose work
        _save_cache(cache_path, cache)

        if idx % 10 == 0 or idx == len(claims) or idx <= 3:
            print(
                f"  [{slot} {idx:03d}/{len(claims)}] {cid} v={res['verdict']:5s} "
                f"p={res['p_true']:.5f} u={res['u_tok']:.5f} fl={res['floor_applied']} "
                f"lat={res['latency_s']:.2f}s elapsed={time.perf_counter() - t_start:.1f}s",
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


def compute_djs_and_absdiff(p: np.ndarray, q: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Pure label-free divergence scores with exact zeroing for identical arrays."""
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
    """
    Out-of-fold stratified 5-fold Platt (logistic) calibration with weak L2 regularization.
    Prevents any in-sample label leakage while calibrating probabilities for Brier/ECE.
    """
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

        X_tr = X[tr_mask]
        y_tr = y[tr_mask]
        X_va = X[val_mask]

        # Standardize strictly using training-fold statistics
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
            # Binary cross-entropy + L2 on weights only
            nll = -np.mean(y_tr * np.log(np.clip(p, 1e-12, 1.0)) + (1.0 - y_tr) * np.log(np.clip(1.0 - p, 1e-12, 1.0)))
            reg = 0.5 * l2_reg * float(np.sum(w * w))
            err = (p - y_tr) / float(len(y_tr))
            gw = Z_tr.T @ err + l2_reg * w
            gb = float(np.sum(err))
            return float(nll + reg), np.concatenate([gw, [gb]])

        p_base = float(np.clip(np.mean(y_tr), 1e-4, 1.0 - 1e-4))
        init = np.zeros(d + 1, dtype=np.float64)
        init[d] = math.log(p_base / (1.0 - p_base))
        res = minimize(loss_and_grad, init, jac=True, method="L-BFGS-B")
        w_hat = res.x[:d]
        b_hat = res.x[d]
        logits_va = np.clip(Z_va @ w_hat + b_hat, -30.0, 30.0)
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
    """Convert (B, n_items) bootstrap index draws into (B, n_items) multiplicity counts."""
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
    sp = s[pos_idx]
    sn = s[neg_idx]
    diff = sp[:, None] - sn[None, :]
    w_mat = (diff > 0.0).astype(np.float64) + 0.5 * (diff == 0.0)
    rng = np.random.default_rng(seed)
    n_pos, n_neg = len(pos_idx), len(neg_idx)
    ip = rng.integers(0, n_pos, size=(n_boot, n_pos))
    in_ = rng.integers(0, n_neg, size=(n_boot, n_neg))
    cp = _bootstrap_counts(ip, n_pos)
    cn = _bootstrap_counts(in_, n_neg)
    vals = np.einsum("ij,ij->i", cp @ w_mat, cn) / float(n_pos * n_neg)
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
    ip = rng.integers(0, n_pos, size=(n_boot, n_pos))
    in_ = rng.integers(0, n_neg, size=(n_boot, n_neg))
    cp = _bootstrap_counts(ip, n_pos)
    cn = _bootstrap_counts(in_, n_neg)
    deltas = np.einsum("ij,ij->i", cp @ w_diff, cn) / float(n_pos * n_neg)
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


def _summarize_dist(arr: np.ndarray) -> Dict[str, float]:
    return {
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr, ddof=1)), 4),
        "ci_low": round(float(np.percentile(arr, 2.5)), 4),
        "ci_high": round(float(np.percentile(arr, 97.5)), 4),
    }


# ---------------------------------------------------------------------------
# Full Evaluation Pipeline (Strictly Label-Free Features + OOF CV-5 Platt)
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
    n_claims = len(claims)
    y_myth = np.array([int(c["label"]) for c in claims], dtype=np.int64)
    domains = [str(c["domain"]) for c in claims]
    claim_ids = [str(c["id"]) for c in claims]

    def _extract_slot(slot: str) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, Dict[str, int], int, List[float]]:
        blk = cache["models"][slot]
        entries = blk["entries"]
        p_arr = np.zeros(n_claims, dtype=np.float64)
        v_arr = np.empty(n_claims, dtype=object)
        u_arr = np.zeros(n_claims, dtype=np.float64)
        h_arr = np.zeros(n_claims, dtype=np.float64)
        floors: Dict[str, int] = {"none": 0, "true_floor": 0, "false_floor": 0, "both_missing": 0}
        parse_ok = 0
        lats: List[float] = []
        for i, cid in enumerate(claim_ids):
            if cid not in entries:
                raise KeyError(f"Claim {cid} missing from {slot} cache")
            r = entries[cid]
            p_arr[i] = float(r["p_true"])
            v_arr[i] = "TRUE" if p_arr[i] >= 0.5 else "FALSE"
            u_arr[i] = 1.0 - max(p_arr[i], 1.0 - p_arr[i])
            h_arr[i] = float(binary_entropy_nats(np.array([p_arr[i]]))[0])
            fl = str(r.get("floor_applied", "none"))
            floors[fl] = floors.get(fl, 0) + 1
            if r.get("parse_ok", False):
                parse_ok += 1
            lats.append(float(r.get("latency_s", 0.0)))
        return p_arr, v_arr, u_arr, h_arr, floors, parse_ok, lats

    p_a, v_a, u_a, h_a, floors_a, parse_ok_a, lats_a = _extract_slot("model_a")
    p_ac, v_ac, u_ac, h_ac, floors_ac, parse_ok_ac, lats_ac = _extract_slot("model_a_ctrl")
    p_b, v_b, u_b, h_b, floors_b, parse_ok_b, lats_b = _extract_slot("model_b")

    # Predictions & ground-truth error indicators
    pred_myth_a = (v_a == "FALSE").astype(np.int64)
    pred_myth_ac = (v_ac == "FALSE").astype(np.int64)
    pred_myth_b = (v_b == "FALSE").astype(np.int64)

    is_error_a = (pred_myth_a != y_myth).astype(np.int64)
    is_error_ac = (pred_myth_ac != y_myth).astype(np.int64)
    is_error_b = (pred_myth_b != y_myth).astype(np.int64)
    is_correct_a = (is_error_a == 0).astype(np.int64)
    is_correct_b = (is_error_b == 0).astype(np.int64)

    n_err_a = int(np.sum(is_error_a))
    n_err_ac = int(np.sum(is_error_ac))
    n_err_b = int(np.sum(is_error_b))

    # Core label-free divergence scores
    d_js_intra, abs_diff_intra = compute_djs_and_absdiff(p_a, p_ac)
    d_js_cross, abs_diff_cross = compute_djs_and_absdiff(p_a, p_b)
    comb_raw_a = np.clip(0.5 * u_a + 0.5 * d_js_cross, 0.0, 1.0)
    comb_raw_b = np.clip(0.5 * u_b + 0.5 * d_js_cross, 0.0, 1.0)

    # Out-of-fold CV-5 Platt calibration for Combined TEEA-T10 (and single-score Platt)
    comb_platt_a = oof_platt_calibrate_cv5(is_error_a, np.column_stack([u_a, d_js_cross]), n_folds=5)
    comb_platt_b = oof_platt_calibrate_cv5(is_error_b, np.column_stack([u_b, d_js_cross]), n_folds=5)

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

    # Primary Task: Detecting Model A Static Errors
    methods_a: Dict[str, Dict[str, Any]] = {}
    for idx_m, (mname, sc) in enumerate([
        ("model_a_u_tok", u_a),
        ("intra_family_d_js", d_js_intra),
        ("intra_family_abs_diff", abs_diff_intra),
        ("cross_family_d_js", d_js_cross),
        ("cross_family_abs_diff", abs_diff_cross),
        ("combined_teea_t10_raw", comb_raw_a),
        ("combined_teea_t10_platt_cv5", comb_platt_a),
    ], start=1):
        d = eval_detector(is_error_a, sc, seed_off=10 + idx_m)
        d["delta_vs_u_tok"] = stratified_bootstrap_delta_auroc(is_error_a, sc, u_a, n_boot, seed + 30 + idx_m)
        d["delta_vs_intra_d_js"] = stratified_bootstrap_delta_auroc(is_error_a, sc, d_js_intra, n_boot, seed + 50 + idx_m)
        methods_a[mname] = d

    # Symmetric Task: Detecting Model B Static Errors
    methods_b: Dict[str, Dict[str, Any]] = {}
    for idx_m, (mname, sc) in enumerate([
        ("model_b_u_tok", u_b),
        ("intra_family_d_js", d_js_intra),
        ("cross_family_d_js", d_js_cross),
        ("cross_family_abs_diff", abs_diff_cross),
        ("combined_teea_t10_raw", comb_raw_b),
        ("combined_teea_t10_platt_cv5", comb_platt_b),
    ], start=1):
        d = eval_detector(is_error_b, sc, seed_off=70 + idx_m)
        d["delta_vs_u_tok"] = stratified_bootstrap_delta_auroc(is_error_b, sc, u_b, n_boot, seed + 90 + idx_m)
        d["delta_vs_intra_d_js"] = stratified_bootstrap_delta_auroc(is_error_b, sc, d_js_intra, n_boot, seed + 110 + idx_m)
        methods_b[mname] = d

    # Contingency & Shared Errors (A vs B and A vs A_ctrl)
    both_ok_ab = (is_error_a == 0) & (is_error_b == 0)
    only_a_err = (is_error_a == 1) & (is_error_b == 0)
    only_b_err = (is_error_a == 0) & (is_error_b == 1)
    shared_err_ab = (is_error_a == 1) & (is_error_b == 1)
    union_err_ab = (is_error_a == 1) | (is_error_b == 1)
    agree_ab = (v_a == v_b)

    shared_err_aac = (is_error_a == 1) & (is_error_ac == 1)
    union_err_aac = (is_error_a == 1) | (is_error_ac == 1)
    agree_aac = (v_a == v_ac)

    p_ens_ab = 0.5 * (p_a + p_b)
    pred_ens_ab = (p_ens_ab < 0.5).astype(np.int64)
    p_ens_aac = 0.5 * (p_a + p_ac)
    pred_ens_aac = (p_ens_aac < 0.5).astype(np.int64)

    # Invariant/Same-Family-Blind Errors of A (where A and A_ctrl BOTH make the same error)
    intra_blind_err_a = (is_error_a == 1) & (is_error_ac == 1)
    n_intra_blind = int(np.sum(intra_blind_err_a))
    djs_cross_alert = d_js_cross >= THRESH_DJS_ALERT
    djs_intra_alert = d_js_intra >= THRESH_DJS_ALERT
    disagree_ab_bin = (v_a != v_b)

    intra_blind_capture = {
        "n_intra_blind_errors_a": n_intra_blind,
        "captured_by_cross_djs_ge_010": int(np.sum(djs_cross_alert[intra_blind_err_a])) if n_intra_blind > 0 else 0,
        "rate_cross_djs_ge_010": round(float(np.mean(djs_cross_alert[intra_blind_err_a])), 4) if n_intra_blind > 0 else 0.0,
        "captured_by_cross_binary_disagree": int(np.sum(disagree_ab_bin[intra_blind_err_a])) if n_intra_blind > 0 else 0,
        "rate_cross_binary_disagree": round(float(np.mean(disagree_ab_bin[intra_blind_err_a])), 4) if n_intra_blind > 0 else 0.0,
        "captured_by_intra_djs_ge_010": int(np.sum(djs_intra_alert[intra_blind_err_a])) if n_intra_blind > 0 else 0,
        "rate_intra_djs_ge_010": round(float(np.mean(djs_intra_alert[intra_blind_err_a])), 4) if n_intra_blind > 0 else 0.0,
        "fpr_correct_a_cross_djs_ge_010": round(float(np.mean(djs_cross_alert[is_correct_a == 1])), 4),
        "fpr_correct_a_cross_binary_disagree": round(float(np.mean(disagree_ab_bin[is_correct_a == 1])), 4),
        "fpr_correct_a_intra_djs_ge_010": round(float(np.mean(djs_intra_alert[is_correct_a == 1])), 4),
    }

    # Domain-level accuracy breakdown
    domain_breakdown: Dict[str, Dict[str, Any]] = {}
    for dom in sorted(set(domains)):
        m_d = np.array([d == dom for d in domains], dtype=bool)
        domain_breakdown[dom] = {
            "n": int(np.sum(m_d)),
            "acc_a": round(float(np.mean(is_correct_a[m_d])), 4),
            "acc_a_ctrl": round(float(np.mean((is_error_ac == 0)[m_d])), 4),
            "acc_b": round(float(np.mean(is_correct_b[m_d])), 4),
            "shared_errors_ab": int(np.sum(shared_err_ab[m_d])),
        }

    # AX:AIC Triadic Coupling via compute_triadic_aic_bits
    ln2 = math.log(2.0)
    chan_i_a = ln2 - h_a
    chan_i_ac = ln2 - h_ac
    chan_i_b = ln2 - h_b

    aic_cross_t10 = compute_triadic_aic_bits(chan_i_a, chan_i_b, d_js_cross, n_surrogates=n_surrogates, seed=seed)
    aic_intra_ctrl = compute_triadic_aic_bits(chan_i_a, chan_i_ac, d_js_intra, n_surrogates=n_surrogates, seed=seed + 1)

    # 3 Mandatory Negative Ablations
    # (1) T10 Self-Comparison: D_JS(A, A) = 0
    d_js_self, abs_diff_self = compute_djs_and_absdiff(p_a, p_a)
    abl_self_max_djs = float(np.max(np.abs(d_js_self)))
    abl_self_max_abs = float(np.max(np.abs(abs_diff_self)))
    abl_self_auroc = compute_auroc(is_error_a, d_js_self)
    aic_self_abl = compute_triadic_aic_bits(chan_i_a, d_js_self, 0.5 * u_a, n_surrogates=n_surrogates, seed=seed + 2)

    # (2) Label permutation on is_error_a (N=1000)
    perm_u_a = permutation_null_auroc(is_error_a, u_a, n_perm=n_perm, seed=seed + 201)
    perm_intra = permutation_null_auroc(is_error_a, d_js_intra, n_perm=n_perm, seed=seed + 202)
    perm_cross = permutation_null_auroc(is_error_a, d_js_cross, n_perm=n_perm, seed=seed + 203)
    perm_comb = permutation_null_auroc(is_error_a, comb_platt_a, n_perm=n_perm, seed=seed + 204)

    # (3) 500 cross-claim derangements pi(i) != i between Model A and Model B
    rng_cross = np.random.default_rng(seed + 301)
    cross_djs_err_a = np.empty(n_cross, dtype=np.float64)
    cross_abs_err_a = np.empty(n_cross, dtype=np.float64)
    cross_djs_err_b = np.empty(n_cross, dtype=np.float64)
    for m in range(n_cross):
        pi = random_derangement(n_claims, rng_cross)
        djs_cr, abs_cr = compute_djs_and_absdiff(p_a, p_b[pi])
        cross_djs_err_a[m] = compute_auroc(is_error_a, djs_cr)
        cross_abs_err_a[m] = compute_auroc(is_error_a, abs_cr)
        cross_djs_err_b[m] = compute_auroc(is_error_b, djs_cr)

    cross_derang_djs_a = _summarize_dist(cross_djs_err_a)
    cross_derang_abs_a = _summarize_dist(cross_abs_err_a)
    cross_derang_djs_b = _summarize_dist(cross_djs_err_b)

    # Internal consistency invariants
    simplex_err = float(max(
        np.max(np.abs((p_a + (1.0 - p_a)) - 1.0)),
        np.max(np.abs((p_ac + (1.0 - p_ac)) - 1.0)),
        np.max(np.abs((p_b + (1.0 - p_b)) - 1.0)),
    ))
    entropy_ok = bool(
        np.all(h_a >= -1e-12) and np.all(h_a <= ln2 + 1e-12)
        and np.all(h_ac >= -1e-12) and np.all(h_ac <= ln2 + 1e-12)
        and np.all(h_b >= -1e-12) and np.all(h_b <= ln2 + 1e-12)
    )
    scores_ok = bool(
        np.all(d_js_cross >= -1e-12) and np.all(d_js_cross <= 1.0 + 1e-12)
        and np.all(d_js_intra >= -1e-12) and np.all(d_js_intra <= 1.0 + 1e-12)
        and np.all(u_a >= -1e-12) and np.all(u_a <= 0.5 + 1e-12)
        and np.all(comb_platt_a >= 0.0) and np.all(comb_platt_a <= 1.0)
    )
    self_abl_ok = bool(abl_self_max_djs == 0.0 and abl_self_max_abs == 0.0 and abl_self_auroc == 0.5 and aic_self_abl["aic_bits"] == 0.0)
    perm_ok = bool(perm_cross["ci_low"] <= 0.50 <= perm_cross["ci_high"] and perm_comb["ci_low"] <= 0.50 <= perm_comb["ci_high"])
    invariants_ok = (simplex_err < 1e-12) and entropy_ok and scores_ok and self_abl_ok and perm_ok

    # Honest Verdict Logic (Zero Forcing)
    djs_cross_a = methods_a["cross_family_d_js"]
    comb_a = methods_a["combined_teea_t10_platt_cv5"]
    djs_cross_b = methods_b["cross_family_d_js"]

    cross_beats_u_a = bool(djs_cross_a["delta_vs_u_tok"]["ci_low"] > 0.0)
    comb_beats_u_a = bool(comb_a["delta_vs_u_tok"]["ci_low"] > 0.0)
    cross_beats_intra_a = bool(djs_cross_a["delta_vs_intra_d_js"]["ci_low"] > 0.0)
    cross_beats_derang_a = bool(djs_cross_a["auroc"] > cross_derang_djs_a["ci_high"])
    cross_beats_chance_a = bool(djs_cross_a["auroc_ci95"][0] > 0.50)
    cross_beats_u_b = bool(djs_cross_b["delta_vs_u_tok"]["ci_low"] > 0.0)

    if invariants_ok and cross_beats_derang_a and cross_beats_intra_a and (cross_beats_u_a or comb_beats_u_a):
        verdict = "PASS"
        verdict_reason = (
            "At N=200, cross-family T10 divergence D_JS(A||B) (and/or Combined TEEA-T10 Platt CV-5) "
            "statistically outperforms BOTH single-model token uncertainty u_tok,A (95% CI > 0) AND "
            "the same-family control D_JS(A||A_ctrl) (95% CI > 0), while exceeding the 500x cross-claim "
            "derangement null 95% upper bound."
        )
    elif invariants_ok and cross_beats_chance_a and cross_beats_derang_a and (cross_beats_intra_a or cross_beats_u_a or cross_beats_u_b):
        verdict = "REFINED"
        verdict_reason = (
            "At N=200, cross-family T10 divergence significantly exceeds chance and the 500x cross-claim "
            "derangement null, and achieves strict 95% CI > 0 superiority on at least one primary contrast "
            "(cross vs intra, cross vs u_tok,A, or symmetric cross vs u_tok,B), but not all joint strict "
            "contrasts simultaneously exclude 0."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "At N=200, cross-family T10 divergence fails to demonstrate statistically significant "
            "superiority over single-model u_tok and the same-family control D_JS(A||A_ctrl)."
        )

    calib_diag = {
        "model_a_p_true_std": round(float(np.std(p_a)), 6),
        "model_a_u_tok_std": round(float(np.std(u_a)), 6),
        "model_a_mean_entropy_nats": round(float(np.mean(h_a)), 6),
        "model_a_ctrl_p_true_std": round(float(np.std(p_ac)), 6),
        "model_a_ctrl_u_tok_std": round(float(np.std(u_ac)), 6),
        "model_a_ctrl_mean_entropy_nats": round(float(np.mean(h_ac)), 6),
        "model_b_p_true_std": round(float(np.std(p_b)), 6),
        "model_b_u_tok_std": round(float(np.std(u_b)), 6),
        "model_b_mean_entropy_nats": round(float(np.mean(h_b)), 6),
    }

    metrics: Dict[str, Any] = {
        "experiment_id": "exp27_teea_t10_scale_control",
        "idea_id": "IDEA-029",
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
            "same_family_control_note": cache.get("same_family_control_note", ""),
            "pilots": cache.get("pilots", {}),
            "model_a": {
                **cache["models"]["model_a"].get("metadata", {}),
                "total_calls": n_claims,
                "parse_ok_rate": round(parse_ok_a / n_claims, 4),
                "mean_call_latency_s": round(float(np.mean(lats_a)), 4) if lats_a else 0.0,
                "floor_counts": floors_a,
            },
            "model_a_ctrl": {
                **cache["models"]["model_a_ctrl"].get("metadata", {}),
                "total_calls": n_claims,
                "parse_ok_rate": round(parse_ok_ac / n_claims, 4),
                "mean_call_latency_s": round(float(np.mean(lats_ac)), 4) if lats_ac else 0.0,
                "floor_counts": floors_ac,
            },
            "model_b": {
                **cache["models"]["model_b"].get("metadata", {}),
                "total_calls": n_claims,
                "parse_ok_rate": round(parse_ok_b / n_claims, 4),
                "mean_call_latency_s": round(float(np.mean(lats_b)), 4) if lats_b else 0.0,
                "floor_counts": floors_b,
            },
        },
        "calibration_diagnostics": calib_diag,
        "accuracy_and_agreement": {
            "acc_a": round(float(np.mean(is_correct_a)), 4),
            "acc_a_ctrl": round(float(np.mean(is_error_ac == 0)), 4),
            "acc_b": round(float(np.mean(is_correct_b)), 4),
            "n_errors_a": n_err_a,
            "n_errors_a_ctrl": n_err_ac,
            "n_errors_b": n_err_b,
            "ensemble_ab_acc": round(float(np.mean(pred_ens_ab == y_myth)), 4),
            "ensemble_aac_acc": round(float(np.mean(pred_ens_aac == y_myth)), 4),
            "contingency_ab": {
                "both_correct": int(np.sum(both_ok_ab)),
                "only_a_error": int(np.sum(only_a_err)),
                "only_b_error": int(np.sum(only_b_err)),
                "shared_errors": int(np.sum(shared_err_ab)),
                "union_errors": int(np.sum(union_err_ab)),
            },
            "agreement_rate_ab": round(float(np.mean(agree_ab)), 4),
            "shared_error_jaccard_ab": round(float(np.sum(shared_err_ab) / max(1, int(np.sum(union_err_ab)))), 4),
            "agreement_rate_a_ac": round(float(np.mean(agree_aac)), 4),
            "shared_error_jaccard_a_ac": round(float(np.sum(shared_err_aac) / max(1, int(np.sum(union_err_aac)))), 4),
            "acc_when_agree_ab": round(float(np.mean(is_correct_a[agree_ab])), 4) if np.any(agree_ab) else None,
            "acc_when_disagree_a": round(float(np.mean(is_correct_a[~agree_ab])), 4) if np.any(~agree_ab) else None,
            "acc_when_disagree_b": round(float(np.mean(is_correct_b[~agree_ab])), 4) if np.any(~agree_ab) else None,
            "shared_error_ids_ab": [claim_ids[i] for i in np.where(shared_err_ab)[0]],
            "domain_breakdown": domain_breakdown,
        },
        "task_primary_error_a": {
            "n_errors_a": n_err_a,
            "n_correct_a": int(np.sum(is_correct_a)),
            "methods": methods_a,
            "mean_d_js_cross_correct_a": round(float(np.mean(d_js_cross[is_correct_a == 1])), 4),
            "mean_d_js_cross_error_a": round(float(np.mean(d_js_cross[is_error_a == 1])), 4) if n_err_a > 0 else None,
            "mean_d_js_intra_correct_a": round(float(np.mean(d_js_intra[is_correct_a == 1])), 4),
            "mean_d_js_intra_error_a": round(float(np.mean(d_js_intra[is_error_a == 1])), 4) if n_err_a > 0 else None,
        },
        "task_symmetric_error_b": {
            "n_errors_b": n_err_b,
            "n_correct_b": int(np.sum(is_correct_b)),
            "methods": methods_b,
        },
        "intra_family_blind_capture": intra_blind_capture,
        "ax_aic_triadic": {
            "cross_substrate_t10": aic_cross_t10,
            "intra_family_control": aic_intra_ctrl,
            "self_ablation_zero": aic_self_abl,
        },
        "negative_ablations": {
            "t10_self_comparison": {
                "max_diff_d_js": abl_self_max_djs,
                "max_diff_abs_diff": abl_self_max_abs,
                "auroc_d_js_self": round(abl_self_auroc, 4),
                "aic_bits_self": aic_self_abl["aic_bits"],
                "exact_zero_collapse": self_abl_ok,
            },
            "label_permutation_error_a": {
                "u_tok_a": perm_u_a,
                "intra_family_d_js": perm_intra,
                "cross_family_d_js": perm_cross,
                "combined_teea_t10_platt_cv5": perm_comb,
            },
            "cross_claim_derangement_ab_500": {
                "err_a_d_js": cross_derang_djs_a,
                "err_a_abs_diff": cross_derang_abs_a,
                "err_b_d_js": cross_derang_djs_b,
            },
        },
        "internal_consistency_invariants": {
            "simplex_conservation_max_err": simplex_err,
            "entropy_bounds_ok": entropy_ok,
            "score_bounds_ok": scores_ok,
            "self_ablation_ok": self_abl_ok,
            "perm_contains_050_ok": perm_ok,
            "all_invariants_ok": invariants_ok,
        },
    }

    plot_data = {
        "metrics": metrics,
        "is_error_a": is_error_a,
        "is_error_b": is_error_b,
        "p_a": p_a,
        "p_b": p_b,
        "u_a": u_a,
        "d_js_intra": d_js_intra,
        "d_js_cross": d_js_cross,
        "comb_platt_a": comb_platt_a,
    }
    return metrics, plot_data


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Overlap)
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
    p_a = plot_data["p_a"]
    p_b = plot_data["p_b"]
    d_intra = plot_data["d_js_intra"]
    d_cross = plot_data["d_js_cross"]

    ma = m["task_primary_error_a"]["methods"]
    mb = m["task_symmetric_error_b"]["methods"]
    acc = m["accuracy_and_agreement"]
    nab = m["negative_ablations"]
    aic_x = m["ax_aic_triadic"]["cross_substrate_t10"]
    aic_i = m["ax_aic_triadic"]["intra_family_control"]

    fig, axes = plt.subplots(2, 2, figsize=(14.6, 9.8), dpi=160)
    fig.suptitle(
        f"ECIT Exp 27 (IDEA-029) · T10 Scale & Same-Family Control "
        f"(A={MODEL_A_SPEC} {acc['acc_a']*100:.1f}%, A_ctrl={acc['acc_a_ctrl']*100:.1f}%, "
        f"B={MODEL_B_SPEC} {acc['acc_b']*100:.1f}%, N={m['n_claims']}) — Verdict: {m['verdict']}",
        fontsize=10.5,
        fontweight="bold",
        y=0.98,
    )

    # Panel A: Primary ROC Curves (Err_A)
    ax = axes[0, 0]
    curves = [
        (plot_data["u_a"], "#2563eb", "--", 2.0, "s",
         f"Model A u_tok (AUROC={ma['model_a_u_tok']['auroc']:.3f})"),
        (d_intra, "#f59e0b", "-.", 2.0, "^",
         f"Intra-Family D_JS(A||A_ctrl) (AUROC={ma['intra_family_d_js']['auroc']:.3f})"),
        (d_cross, "#7c3aed", "-", 2.3, "o",
         f"Cross-Family T10 D_JS(A||B) (AUROC={ma['cross_family_d_js']['auroc']:.3f})"),
        (plot_data["comb_platt_a"], "#dc2626", "-", 2.1, "D",
         f"Combined TEEA-T10 Platt CV5 (AUROC={ma['combined_teea_t10_platt_cv5']['auroc']:.3f})"),
    ]
    for idx_c, (sc, col, ls, lw, mk, lbl) in enumerate(curves):
        fpr, tpr = compute_roc_curve(is_err_a, sc)
        step = max(1, len(fpr) // 8)
        mk_idx = list(range(min(idx_c * 2, step - 1), len(fpr), step))
        ax.plot(
            fpr, tpr, color=col, ls=ls, lw=lw, label=lbl,
            marker=mk, markevery=mk_idx, markersize=5.0,
            markerfacecolor="none" if idx_c % 2 == 1 else col,
            markeredgewidth=1.2, alpha=0.92, zorder=2 + idx_c,
        )
    ax.plot([0, 1], [0, 1], color="#cbd5e1", lw=1.0, zorder=1,
            label=f"Chance / Perm. Null ({nab['label_permutation_error_a']['cross_family_d_js']['mean']:.3f})")
    ax.set_title("A. Primary ROC: Detecting Model A Static Errors (N=200)")
    ax.set_xlabel("False Positive Rate (FPR)")
    ax.set_ylabel("True Positive Rate (TPR)")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.04)
    ax.legend(loc="lower right", frameon=True, framealpha=0.95)

    # Panel B: Cross-Family Probability Scatter p_A vs p_B
    ax = axes[0, 1]
    both_ok = (is_err_a == 0) & (is_err_b == 0)
    only_b = (is_err_a == 0) & (is_err_b == 1)
    only_a = (is_err_a == 1) & (is_err_b == 0)
    shared = (is_err_a == 1) & (is_err_b == 1)
    ax.scatter(p_a[both_ok], p_b[both_ok], s=26, c="#059669", alpha=0.55, edgecolors="#064e3b", lw=0.35,
               label=f"Both Correct ({int(np.sum(both_ok))})")
    ax.scatter(p_a[only_b], p_b[only_b], s=40, c="#2563eb", marker="s", alpha=0.85, edgecolors="#1e3a8a", lw=0.45,
               label=f"Only B Error ({int(np.sum(only_b))})")
    ax.scatter(p_a[only_a], p_b[only_a], s=56, c="#dc2626", marker="^", alpha=0.90, edgecolors="#7f1d1d", lw=0.5,
               label=f"Only A Error ({int(np.sum(only_a))})")
    ax.scatter(p_a[shared], p_b[shared], s=66, c="#7c3aed", marker="X", alpha=0.95, edgecolors="#2e1065", lw=0.55,
               label=f"Shared Error ({int(np.sum(shared))})")
    ax.axhline(0.5, color="#64748b", ls="--", lw=1.0)
    ax.axvline(0.5, color="#64748b", ls="--", lw=1.0)
    ax.plot([0, 1], [0, 1], color="#cbd5e1", ls=":", lw=1.1)
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.04, 1.04)
    ax.set_xlabel(f"p_A(TRUE) — {MODEL_A_SPEC} (P0)")
    ax.set_ylabel(f"p_B(TRUE) — {MODEL_B_SPEC} (P0)")
    ax.set_title(f"B. Cross-Family Error Geometry (Jaccard={acc['shared_error_jaccard_ab']:.3f})")
    ax.legend(loc="center left", bbox_to_anchor=(0.01, 0.50), frameon=True, framealpha=0.92, fontsize=7.2)

    # Panel C: Paired Delta-AUROC Forest Plot (95% Stratified Bootstrap CI, B=2000)
    ax = axes[1, 0]
    contrasts = [
        ("Err_A: Cross D_JS − u_tok,A", ma["cross_family_d_js"]["delta_vs_u_tok"], "#7c3aed"),
        ("Err_A: Cross D_JS − Intra D_JS", ma["cross_family_d_js"]["delta_vs_intra_d_js"], "#6d28d9"),
        ("Err_A: Comb(Platt) − u_tok,A", ma["combined_teea_t10_platt_cv5"]["delta_vs_u_tok"], "#dc2626"),
        ("Err_A: Comb(Platt) − Intra D_JS", ma["combined_teea_t10_platt_cv5"]["delta_vs_intra_d_js"], "#b91c1c"),
        ("Err_B: Cross D_JS − u_tok,B", mb["cross_family_d_js"]["delta_vs_u_tok"], "#059669"),
        ("Err_B: Comb(Platt) − u_tok,B", mb["combined_teea_t10_platt_cv5"]["delta_vs_u_tok"], "#047857"),
    ]
    y_pos = np.arange(len(contrasts))[::-1]
    for yp, (lbl, dci, col) in zip(y_pos, contrasts):
        mu, lo, hi = dci["mean"], dci["ci_low"], dci["ci_high"]
        ax.errorbar(
            mu, yp, xerr=[[mu - lo], [hi - mu]], fmt="o", color=col,
            ecolor=col, elinewidth=2.0, capsize=4.5, markersize=6.5, zorder=3
        )
        ax.text(hi + 0.012, yp, f"{mu:+.3f} [{lo:+.3f}, {hi:+.3f}]", va="center", ha="left", fontsize=7.4)
    ax.axvline(0.0, color="#0f172a", ls="--", lw=1.2, zorder=2)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([c[0] for c in contrasts], fontsize=7.8)
    all_lo = min(c[1]["ci_low"] for c in contrasts)
    all_hi = max(c[1]["ci_high"] for c in contrasts)
    ax.set_xlim(min(-0.10, all_lo - 0.05), max(0.45, all_hi + 0.24))
    ax.set_ylim(-0.7, len(contrasts) - 0.2)
    ax.set_xlabel("Paired ΔAUROC (95% Stratified Bootstrap CI, B=2000)")
    ax.set_title("C. Paired ΔAUROC: Cross-Family T10 vs u_tok & Same-Family Control")

    # Panel D: Intra-Family vs Cross-Family D_JS Distributions on A Correct vs A Error
    ax = axes[1, 1]
    rng_jit = np.random.default_rng(7)
    groups_d = [
        (d_intra[is_err_a == 0], 1.0, "#94a3b8", f"Intra D_JS\nA Correct (n={int(np.sum(is_err_a==0))})"),
        (d_intra[is_err_a == 1], 2.0, "#f59e0b", f"Intra D_JS\nA Error (n={int(np.sum(is_err_a==1))})"),
        (d_cross[is_err_a == 0], 3.2, "#059669", f"Cross D_JS\nA Correct (n={int(np.sum(is_err_a==0))})"),
        (d_cross[is_err_a == 1], 4.2, "#7c3aed", f"Cross D_JS\nA Error (n={int(np.sum(is_err_a==1))})"),
    ]
    xticks, xlabels = [], []
    for vals, xp, col, lbl in groups_d:
        xticks.append(xp)
        xlabels.append(lbl)
        if len(vals) > 0:
            jit = rng_jit.uniform(-0.16, 0.16, size=len(vals))
            ax.scatter(np.full(len(vals), xp) + jit, vals, color=col, alpha=0.65, s=24, edgecolors="#1e293b", lw=0.3)
            mu = float(np.mean(vals))
            med = float(np.median(vals))
            ax.plot([xp - 0.24, xp + 0.24], [med, med], color="#0f172a", lw=2.2)
            ax.text(xp, min(1.03, float(np.max(vals)) + 0.035), f"μ={mu:.3f}", ha="center", va="bottom", fontsize=7.6)
    ax.axhline(THRESH_DJS_ALERT, color="#64748b", ls="--", lw=1.0, label=f"Alert D_JS ≥ {THRESH_DJS_ALERT:.2f}")
    cr_null = nab["cross_claim_derangement_ab_500"]["err_a_d_js"]
    box_d = (
        f"AX:AIC Cross (H_A, H_B, D_JS): {aic_x['aic_bits']:.3f} bits (p={aic_x['p_value']:.4f}, coupled={aic_x['triadic_coupled']})\n"
        f"AX:AIC Intra (H_A, H_Ac, D_JS): {aic_i['aic_bits']:.3f} bits (p={aic_i['p_value']:.4f}, coupled={aic_i['triadic_coupled']})\n"
        f"Cross-Derang 500x Null: {cr_null['mean']:.3f} [{cr_null['ci_low']:.3f}, {cr_null['ci_high']:.3f}]\n"
        f"Platt CV-5 Brier/ECE (A): {ma['combined_teea_t10_platt_cv5']['brier']:.3f} / {ma['combined_teea_t10_platt_cv5']['ece']:.3f}"
    )
    ax.text(0.02, 0.97, box_d, transform=ax.transAxes, va="top", ha="left", fontsize=6.9,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1", alpha=0.95))
    ax.set_xticks(xticks)
    ax.set_xticklabels(xlabels, fontsize=7.4)
    ax.set_xlim(0.35, 4.85)
    ax.set_ylim(-0.04, 1.34)
    ax.set_ylabel("Normalized Jensen-Shannon Divergence D_JS")
    ax.set_title("D. Intra-Family Control vs Cross-Family T10 Divergence")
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
        description="ECIT Exp 27 (IDEA-029): T10 Scale (N=200) & Same-Family Control"
    )
    parser.add_argument("--pilot-model-a", action="store_true", help="Run 6-claim pilot on Model A (P0)")
    parser.add_argument("--pilot-model-a-ctrl", action="store_true", help="Run 6-claim pilot on A_ctrl (P0_alt)")
    parser.add_argument("--pilot-model-b", action="store_true", help="Run 6-claim pilot on Model B (P0)")
    parser.add_argument("--live", action="store_true", help="Run strictly sequential live Vulkan collection")
    parser.add_argument("--only-model-a", action="store_true", help="With --live, collect only Model A")
    parser.add_argument("--only-model-a-ctrl", action="store_true", help="With --live, collect only A_ctrl")
    parser.add_argument("--only-model-b", action="store_true", help="With --live, collect only Model B")
    parser.add_argument("--resume", action="store_true", help="Resume interrupted live collection")
    parser.add_argument("--fast", action="store_true", help="Fast offline CI evaluation (< 3.0 s)")
    parser.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_path = REPO_ROOT / "experiments" / "data" / "teea_hard_claims_v3.json"
    cache_path = REPO_ROOT / "experiments" / "data" / "teea_t10_scale_cache.json"
    out_json = REPO_ROOT / "outlet" / "exp27_teea_t10_scale_control.json"
    fig_path = REPO_ROOT / "experiments" / "exp27_teea_t10_scale_control.png"

    dataset = json.loads(data_path.read_text(encoding="utf-8"))

    # Standalone pilot modes
    if args.pilot_model_a or args.pilot_model_a_ctrl:
        gguf, _, _ = resolve_ollama_gguf(MODEL_A_SPEC)
        pilot_claims = select_pilot_claims_6(dataset["claims"])
        ok = True
        with LlamaServerManager(args.llama_server, gguf, MODEL_A_SPEC, MODEL_A_NGL_LADDER, port=args.port) as srv:
            if args.pilot_model_a:
                ok = ok and run_pilot_with_server(srv, pilot_claims, "model_a", "p0")["passed"]
            if args.pilot_model_a_ctrl:
                ok = ok and run_pilot_with_server(srv, pilot_claims, "model_a_ctrl", "p0_alt")["passed"]
        sys.exit(0 if ok else 2)

    if args.pilot_model_b:
        gguf, _, _ = resolve_ollama_gguf(MODEL_B_SPEC)
        pilot_claims = select_pilot_claims_6(dataset["claims"])
        with LlamaServerManager(args.llama_server, gguf, MODEL_B_SPEC, MODEL_B_NGL_LADDER, port=args.port) as srv:
            ok = run_pilot_with_server(srv, pilot_claims, "model_b", "p0")["passed"]
        sys.exit(0 if ok else 2)

    if args.live:
        cache = _load_or_init_cache(cache_path, dataset["dataset_id"], len(dataset["claims"]))
        cache["vulkan_info"] = detect_vulkan_info(args.llama_server)
        _save_cache(cache_path, cache)

        any_only = args.only_model_a or args.only_model_a_ctrl or args.only_model_b
        run_a = args.only_model_a or (not any_only)
        run_ac = args.only_model_a_ctrl or (not any_only)
        run_b = args.only_model_b or (not any_only)

        # Phase 1: gemma4:12b (Model A + A_ctrl sequentially on the same single-model server)
        if run_a or run_ac:
            gguf_a, dig_a, sz_a = resolve_ollama_gguf(MODEL_A_SPEC)
            need_a = run_a and (not args.resume or len(cache["models"]["model_a"]["entries"]) < len(dataset["claims"]))
            need_ac = run_ac and (not args.resume or len(cache["models"]["model_a_ctrl"]["entries"]) < len(dataset["claims"]))
            if need_a or need_ac:
                with LlamaServerManager(
                    args.llama_server, gguf_a, MODEL_A_SPEC, MODEL_A_NGL_LADDER, port=args.port
                ) as srv_a:
                    if run_a:
                        collect_slot_on_server(
                            srv_a, dataset, cache, cache_path,
                            "model_a", MODEL_A_SPEC, "p0", gguf_a, dig_a, sz_a, args.resume
                        )
                    if run_ac:
                        collect_slot_on_server(
                            srv_a, dataset, cache, cache_path,
                            "model_a_ctrl", MODEL_A_CTRL_SPEC, "p0_alt", gguf_a, dig_a, sz_a, args.resume
                        )
            else:
                print("[LIVE] model_a and model_a_ctrl already complete in cache.", flush=True)

        # Phase 2: qwen3.8:27b (Model B — strictly after gemma4:12b has shut down)
        if run_b:
            gguf_b, dig_b, sz_b = resolve_ollama_gguf(MODEL_B_SPEC)
            need_b = not args.resume or len(cache["models"]["model_b"]["entries"]) < len(dataset["claims"])
            if need_b:
                with LlamaServerManager(
                    args.llama_server, gguf_b, MODEL_B_SPEC, MODEL_B_NGL_LADDER, port=args.port
                ) as srv_b:
                    collect_slot_on_server(
                        srv_b, dataset, cache, cache_path,
                        "model_b", MODEL_B_SPEC, "p0", gguf_b, dig_b, sz_b, args.resume
                    )
            else:
                print("[LIVE] model_b already complete in cache.", flush=True)

        if any_only:
            print("[LIVE] Partial sweep finished cleanly; run full offline evaluation once all 3 slots finish.")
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
    out_json.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    # Concise stdout summary
    inf = metrics["infrastructure"]
    acc = metrics["accuracy_and_agreement"]
    c2 = acc["contingency_ab"]
    ma = metrics["task_primary_error_a"]["methods"]
    mb = metrics["task_symmetric_error_b"]["methods"]
    aic_x = metrics["ax_aic_triadic"]["cross_substrate_t10"]
    aic_i = metrics["ax_aic_triadic"]["intra_family_control"]
    nab = metrics["negative_ablations"]
    inv = metrics["internal_consistency_invariants"]

    print("=" * 96)
    print(f"ECIT Exp 27 (IDEA-029): T10 Scale & Same-Family Control (N={metrics['n_claims']}) [{metrics['mode'].upper()}]")
    print("=" * 96)
    for tag, slot in [("Model A (P0)", "model_a"), ("A_ctrl (P0_alt)", "model_a_ctrl"), ("Model B (P0)", "model_b")]:
        s = inf[slot]
        print(
            f"{tag:16s}: {s.get('model_spec'):12s} | ngl={s.get('ngl')} | "
            f"live_s={s.get('total_live_runtime_s')}s | parse_ok={s['parse_ok_rate']*100:.1f}% | floors={s['floor_counts']}"
        )
    print(f"Offline Runtime : {metrics['runtime_s']:.3f} s (seed={args.seed}, B={N_BOOTSTRAP})")
    print("-" * 96)
    print(
        f"ACCURACY        : Acc_A={acc['acc_a']*100:.1f}% ({acc['n_errors_a']} err) | "
        f"Acc_A_ctrl={acc['acc_a_ctrl']*100:.1f}% ({acc['n_errors_a_ctrl']} err) | "
        f"Acc_B={acc['acc_b']*100:.1f}% ({acc['n_errors_b']} err) | Ens_AB={acc['ensemble_ab_acc']*100:.1f}%"
    )
    print(
        f"CONTINGENCY A/B : both_ok={c2['both_correct']}, only_A_err={c2['only_a_error']}, "
        f"only_B_err={c2['only_b_error']}, shared_err={c2['shared_errors']} "
        f"(Jaccard_AB={acc['shared_error_jaccard_ab']:.3f} vs Jaccard_AAc={acc['shared_error_jaccard_a_ac']:.3f})"
    )
    print("-" * 96)
    print("PRIMARY TASK — Detecting Model A Static Errors (B=2000 stratified bootstrap):")
    for lbl, key in [
        ("Model A u_tok", "model_a_u_tok"),
        ("Intra D_JS(A||Ac)", "intra_family_d_js"),
        ("Cross D_JS(A||B)", "cross_family_d_js"),
        ("Cross |p_A - p_B|", "cross_family_abs_diff"),
        ("Comb TEEA-T10 raw", "combined_teea_t10_raw"),
        ("Comb Platt CV-5", "combined_teea_t10_platt_cv5"),
    ]:
        d = ma[key]
        du = d["delta_vs_u_tok"]
        di = d["delta_vs_intra_d_js"]
        print(
            f"  {lbl:18s}: AUROC={d['auroc']:.4f} AUPRC={d['auprc']:.4f} Brier={d['brier']:.4f} "
            f"ECE={d['ece']:.4f} F1={d['f1_cv5']:.4f} | "
            f"Δu={du['mean']:+.4f}[{du['ci_low']:+.4f},{du['ci_high']:+.4f}] "
            f"Δin={di['mean']:+.4f}[{di['ci_low']:+.4f},{di['ci_high']:+.4f}]"
        )
    print("-" * 96)
    print("SYMMETRIC TASK — Detecting Model B Static Errors:")
    for lbl, key in [
        ("Model B u_tok", "model_b_u_tok"),
        ("Intra D_JS(A||Ac)", "intra_family_d_js"),
        ("Cross D_JS(A||B)", "cross_family_d_js"),
        ("Comb Platt CV-5", "combined_teea_t10_platt_cv5"),
    ]:
        d = mb[key]
        du = d["delta_vs_u_tok"]
        di = d["delta_vs_intra_d_js"]
        print(
            f"  {lbl:18s}: AUROC={d['auroc']:.4f} AUPRC={d['auprc']:.4f} Brier={d['brier']:.4f} "
            f"ECE={d['ece']:.4f} F1={d['f1_cv5']:.4f} | "
            f"Δu={du['mean']:+.4f}[{du['ci_low']:+.4f},{du['ci_high']:+.4f}] "
            f"Δin={di['mean']:+.4f}[{di['ci_low']:+.4f},{di['ci_high']:+.4f}]"
        )
    print("-" * 96)
    print(
        f"AX:AIC Cross    : {aic_x['aic_bits']:.4f} bits (excess={aic_x['excess_bits']:.4f}, "
        f"p={aic_x['p_value']:.4f}, coupled={aic_x['triadic_coupled']})"
    )
    print(
        f"AX:AIC Intra    : {aic_i['aic_bits']:.4f} bits (excess={aic_i['excess_bits']:.4f}, "
        f"p={aic_i['p_value']:.4f}, coupled={aic_i['triadic_coupled']})"
    )
    sa = nab["t10_self_comparison"]
    pm = nab["label_permutation_error_a"]["cross_family_d_js"]
    cr = nab["cross_claim_derangement_ab_500"]["err_a_d_js"]
    print(
        f"ABLATIONS       : Self max_diff={sa['max_diff_d_js']:.2e} AUROC={sa['auroc_d_js_self']:.4f} | "
        f"Perm={pm['mean']:.4f}[{pm['ci_low']:.4f},{pm['ci_high']:.4f}] | "
        f"Derang500={cr['mean']:.4f}[{cr['ci_low']:.4f},{cr['ci_high']:.4f}]"
    )
    print(f"Invariants OK   : {inv['all_invariants_ok']}")
    print(f"FINAL VERDICT   : {metrics['verdict']}")
    print("=" * 96)


if __name__ == "__main__":
    main()
