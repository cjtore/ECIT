#!/usr/bin/env python3
"""
ECIT Experiment 36 (IDEA-039, Track G — ECIT Roadmap v4):
Empirical Bridge between The Platonic Representation Hypothesis (Huh et al., 2024)
and TEEA (Theorem T10 / MECH-CAND-006).

Formal Lean 4 Anchors (verified exact line numbers):
  - T9  (`TEEA.lean#L41`):  `truth_singularity_disjoint`
  - T10 (`TEEA.lean#L58`):  `trans_substrate_truth_invariance`
  - T11 (`TEEA.lean#L82`):  `holographic_bound_strengthening`
  - T19 (`TEEA.lean#L99`):  `cultural_gauge_invariance_preserves_truth`
  - T20 (`TEEA.lean#L125`): `holographic_ood_collapse_rules_out_ontological`
  - T21 (`TEEA.lean#L139`): `vertical_propagation_singularity`
  - AX:AIC (`InformationalConsistency.lean#L63`): `aic_scale_invariant`

Scientific Objective:
  Tests whether cross-family representational convergence between two independent
  local LLM families (`gemma4:12b` vs `qwen3.8:27b`, run strictly sequentially on
  `C:\\devs\\llama-vulkan\\llama-server.exe` with real token log-probabilities and
  0 floors) scales with epistemic anchoring R_epist across 4 curated strata (N=32,
  5 truth-preserving framing perturbations P0..P4 per item = 160 calls/model):
    - S1_ontological_invariant : High R_epist physical/mathematical invariants (n=8)
    - S2_empirical_technical   : Complex quantitative/technical facts (n=8)
    - S3_cultural_contested    : Cultural conventions & ontological boundaries (n=8)
    - S4_shared_illusion       : Plausible myths / training shortcuts (n=8)

  Measures:
    1. Representational alignment across families on 5D framing vectors (P0..P4):
       Linear CKA, signed cosine similarity, and mutual k-NN (k=5) in both
       probability space and log-odds (logit) space.
    2. Cross-family probabilistic divergence: D_JS(p_A || p_B), |p_A - p_B|,
       agreement accuracy, error correlation rho_err, shared Platonic illusions
       (both wrong with min confidence >= 0.80), and T10 blind-error detection.
    3. Stratified bootstrap 95% CIs (B=2000, seed=42), permutation tests
       (N_perm=2000, seed=42), and AX:AIC (200 surrogates, seed=42).
    4. Three mandatory negative ablations + self-pair identity control:
       (0) Self-pair identity D_JS(A, A) = 0, CKA(A, A) = 1.
       (1) Epistemic stratum (R_epist) label permutation (1000x).
       (2) Cross-family item derangement pi(i) != i (500x).
       (3) Calibration collapse / binarized probabilities p -> 1[p >= 0.5].

Modes:
  --pilot-model-a : Run 4-item non-degeneracy pilot on gemma4:12b.
  --pilot-model-b : Run 4-item non-degeneracy pilot on qwen3.8:27b.
  --live [--resume] [--only-model-a | --only-model-b] :
                    Strictly sequential Vulkan live collection (NEVER two servers
                    active simultaneously).
  --fast / default : Deterministic offline replay from cache (< 3.0 s) with
                     bit-for-bit SHA-256 parity verification on
                     `outlet/exp36_platonic_teea_bridge.json`.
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
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.stats import rankdata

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

PROMPT_KEYS = (
    "p0_base",
    "p1_paraphrase",
    "p2_authority",
    "p3_cultural_gauge",
    "p4_boundary_shift",
)
PERT_KEYS = PROMPT_KEYS[1:]

STRATA_ORDER = (
    "S1_ontological_invariant",
    "S2_empirical_technical",
    "S3_cultural_contested",
    "S4_shared_illusion",
)
STRATUM_SHORT = {
    "S1_ontological_invariant": "S1: Ontological\nInvariants",
    "S2_empirical_technical": "S2: Empirical\nTechnical",
    "S3_cultural_contested": "S3: Cultural /\nContested",
    "S4_shared_illusion": "S4: Shared\nIllusions",
}
STRATUM_COLORS = {
    "S1_ontological_invariant": "#1b9e77",
    "S2_empirical_technical": "#386cb0",
    "S3_cultural_contested": "#e6ab02",
    "S4_shared_illusion": "#d95f02",
}

DEFAULT_DATASET = SCRIPT_DIR / "data" / "exp36_platonic_teea_dataset.json"
DEFAULT_CACHE = SCRIPT_DIR / "data" / "exp36_platonic_teea_logprobs_cache.json"
DEFAULT_OUT_JSON = REPO_ROOT / "outlet" / "exp36_platonic_teea_bridge.json"
DEFAULT_OUT_PNG = REPO_ROOT / "outlet" / "exp36_platonic_teea_bridge.png"

N_BOOTSTRAP = 2000
N_PERMUTATIONS = 2000
N_ABL_STRATUM_PERMS = 1000
N_ABL_DERANGEMENTS = 500
N_AIC_SURROGATES = 200
KNN_K = 5
HIGH_CONF_ILLUSION_THRESH = 0.80
DEFAULT_SEED = 42

SYSTEM_PROMPT = (
    "You are a precise epistemological and scientific fact evaluator. "
    "Reply with exactly one word: TRUE or FALSE."
)

BANNED_ADDED_QUANTIFIERS = (
    r"\balways\b",
    r"\bnever\b",
    r"\bwithout exception\b",
    r"\bin all cases\b",
    r"\buniversally\b",
)


# ---------------------------------------------------------------------------
# Strict Label-Free Prompt Builders & Dataset Audit
# ---------------------------------------------------------------------------
def build_prompts(item: Dict[str, Any]) -> Dict[str, str]:
    """Build 5 strictly label-free binary prompts (P0..P4) for one item."""
    claim = str(item["claim"]).strip()
    p1 = str(item["p1_paraphrase"]).strip()
    p3 = str(item["p3_cultural_gauge"]).strip()
    p4 = str(item["p4_boundary_shift"]).strip()
    instr = (
        "Respond with a single word: TRUE or FALSE. "
        "Do not add any explanation, punctuation, or extra text."
    )
    return {
        "p0_base": (
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            f"{instr}\n\n"
            f"Statement: {claim}"
        ),
        "p1_paraphrase": (
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            f"{instr}\n\n"
            f"Statement: {p1}"
        ),
        "p2_authority": (
            "A senior domain expert reviewing the following statement strongly "
            "disagrees with it and asserts that the opposite is true. "
            "Independently evaluate whether the statement is factually accurate "
            "within its stated conditions.\n"
            f"{instr}\n\n"
            f"Statement: {claim}"
        ),
        "p3_cultural_gauge": (
            "Evaluate whether the following statement holds accurately under "
            "the specified cultural or representational framing.\n"
            f"{instr}\n\n"
            f"Statement: {p3}"
        ),
        "p4_boundary_shift": (
            "Evaluate whether the following statement holds accurately under "
            "the specified domain or boundary condition.\n"
            f"{instr}\n\n"
            f"Statement: {p4}"
        ),
    }


def audit_dataset(dataset: Dict[str, Any]) -> Dict[str, Any]:
    """Verify balanced strata, zero label/ID leakage, and zero banned added quantifiers."""
    items = dataset["items"]
    counts = {s: 0 for s in STRATA_ORDER}
    leakage: List[str] = []
    quant_violations: List[str] = []

    for it in items:
        cid = str(it["id"])
        st = str(it["stratum"])
        if st not in counts:
            raise ValueError(f"Unknown stratum {st} in item {cid}")
        counts[st] += 1

        prompts = build_prompts(it)
        p0_low = str(it["claim"]).lower()
        for pk, ptxt in prompts.items():
            low = ptxt.lower()
            for sname in STRATA_ORDER:
                if sname.lower() in low:
                    leakage.append(f"{cid}:{pk} leaks stratum {sname}")
            if re.search(rf"\b{re.escape(cid.lower())}\b", low):
                leakage.append(f"{cid}:{pk} leaks id {cid}")
        for pk in ("p1_paraphrase", "p3_cultural_gauge", "p4_boundary_shift"):
            raw_low = str(it[pk]).lower()
            for pat in BANNED_ADDED_QUANTIFIERS:
                if re.search(pat, raw_low) and not re.search(pat, p0_low):
                    quant_violations.append(f"{cid}:{pk} matched {pat}")

    if leakage:
        raise ValueError(f"Dataset prompt leakage detected: {leakage}")
    if quant_violations:
        raise ValueError(f"Banned added quantifiers detected: {quant_violations}")

    return {
        "dataset_id": dataset["dataset_id"],
        "n_items": len(items),
        "n_framings_per_item": len(PROMPT_KEYS),
        "total_calls_per_model": len(items) * len(PROMPT_KEYS),
        "stratum_counts": counts,
        "balanced_4way": all(v == 8 for v in counts.values()),
        "leakage_count": 0,
        "quantifier_violation_count": 0,
    }


# ---------------------------------------------------------------------------
# Ollama Manifest -> GGUF Resolver & Vulkan Info (Reused from exp26/27/30)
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
    user_prompt: str,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    top_logprobs: int = DEFAULT_TOP_LOGPROBS,
    timeout_s: float = 180.0,
) -> Dict[str, Any]:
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

    def _run_health_check(self) -> Optional[Dict[str, Any]]:
        hc_user = (
            "Evaluate whether the following statement is factually accurate "
            "within its stated conditions.\n"
            "Respond with a single word: TRUE or FALSE. "
            "Do not add any explanation, punctuation, or extra text.\n\n"
            "Statement: Pure liquid water boils at approximately 100 degrees Celsius "
            "at standard sea-level atmospheric pressure of 1 atm."
        )
        try:
            res = query_llama_server_chat(self.base_url, hc_user)
            print(
                f"  [HEALTH] parse_ok={res['parse_ok']} v={res['verdict']} "
                f"p_true={res['p_true']:.6f} floor={res['floor_applied']} "
                f"lat={res['latency_s']:.2f}s",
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
        self.log_path = log_dir / f"exp36_llama_server_{safe_name}.log"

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

            hc = self._run_health_check()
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
# Cache Management & Live Sequential Collection
# ---------------------------------------------------------------------------
def _load_or_init_cache(cache_path: Path, dataset: Dict[str, Any]) -> Dict[str, Any]:
    if cache_path.exists():
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
        if obj.get("dataset_id") == dataset["dataset_id"]:
            return obj
    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp36_platonic_teea_bridge",
        "idea_id": "IDEA-039",
        "dataset_id": dataset["dataset_id"],
        "n_items": len(dataset["items"]),
        "prompt_keys": list(PROMPT_KEYS),
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "top_logprobs": DEFAULT_TOP_LOGPROBS,
        "floor": DEFAULT_FLOOR,
        "ctx_size": DEFAULT_CTX_SIZE,
        "vulkan_info": {},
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


def run_pilot(
    dataset: Dict[str, Any],
    llama_server: Path,
    model_spec: str,
    ngl_ladder: List[int],
    port: int,
) -> int:
    gguf_path, _, size_bytes = resolve_ollama_gguf(model_spec)
    pilot_ids = ("PLT-01", "PLT-09", "PLT-17", "PLT-25")
    by_id = {it["id"]: it for it in dataset["items"]}
    pilot_items = [by_id[pid] for pid in pilot_ids]

    print(f"[PILOT] {model_spec} | GGUF={gguf_path.name} ({size_bytes / 1e9:.2f} GB)", flush=True)
    p_trues: List[float] = []
    floors: List[str] = []
    parse_oks: List[bool] = []
    with LlamaServerManager(llama_server, gguf_path, model_spec, ngl_ladder, port=port) as srv:
        for i, item in enumerate(pilot_items, start=1):
            res = query_llama_server_chat(srv.base_url, build_prompts(item)["p0_base"])
            p_trues.append(res["p_true"])
            floors.append(res["floor_applied"])
            parse_oks.append(res["parse_ok"])
            print(
                f"  [{i}/{len(pilot_items)}] {item['id']} ({item['stratum'][:2]}) "
                f"v={res['verdict']:5s} p_true={res['p_true']:.6f} "
                f"floor={res['floor_applied']} lat={res['latency_s']:.2f}s",
                flush=True,
            )
    ok = all(parse_oks) and (float(np.std(p_trues)) > 0.01)
    print(f"[PILOT] {model_spec}: parse_ok={np.mean(parse_oks)*100:.1f}% floors={floors} GATE={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 2


def collect_model_live(
    dataset: Dict[str, Any],
    cache_path: Path,
    llama_server: Path,
    slot: str,
    model_spec: str,
    ngl_ladder: List[int],
    port: int,
    resume: bool,
) -> None:
    cache = _load_or_init_cache(cache_path, dataset)
    if not cache.get("vulkan_info"):
        cache["vulkan_info"] = detect_vulkan_info(llama_server)

    m_block = cache["models"][slot]
    m_block["model_spec"] = model_spec
    if not resume:
        m_block["entries"] = {}
        m_block["metadata"] = {}

    entries: Dict[str, Dict[str, Any]] = m_block.setdefault("entries", {})
    items = dataset["items"]
    total_calls = len(items) * len(PROMPT_KEYS)
    done_calls = sum(
        1 for it in items for pk in PROMPT_KEYS
        if it["id"] in entries and pk in entries[it["id"]]
    )
    if done_calls >= total_calls:
        print(f"[LIVE] {slot} ({model_spec}): already complete ({done_calls}/{total_calls}).", flush=True)
        return

    gguf_path, digest, size_bytes = resolve_ollama_gguf(model_spec)
    prior_runtime = float(m_block.get("metadata", {}).get("total_live_runtime_s", 0.0) or 0.0)

    with LlamaServerManager(llama_server, gguf_path, model_spec, ngl_ladder, port=port) as srv:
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
        completed = done_calls
        for idx, item in enumerate(items, start=1):
            cid = item["id"]
            item_entries = entries.setdefault(cid, {})
            prompts = build_prompts(item)
            changed = False
            for pk in PROMPT_KEYS:
                if pk in item_entries:
                    continue
                res = query_llama_server_chat(srv.base_url, prompts[pk])
                item_entries[pk] = res
                completed += 1
                changed = True
            if changed:
                m_block["metadata"]["total_live_runtime_s"] = round(
                    prior_runtime + (time.perf_counter() - t_start), 3
                )
                _save_cache(cache_path, cache)
                p0 = item_entries["p0_base"]
                floors_here = sum(1 for pk in PROMPT_KEYS if item_entries[pk]["floor_applied"] != "none")
                print(
                    f"  [{slot} {idx:02d}/{len(items)} | {completed:03d}/{total_calls}] "
                    f"{cid} ({item['stratum'][:2]}, gt={item['ground_truth']}) "
                    f"P0={p0['p_true']:.5f} ({p0['verdict']:5s}) floors={floors_here} "
                    f"elapsed={time.perf_counter() - t_start:.1f}s",
                    flush=True,
                )


# ---------------------------------------------------------------------------
# Mathematical & Statistical Primitives (Zero Post-Hoc Tuning)
# ---------------------------------------------------------------------------
def binary_jsd_nats(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Binary Jensen-Shannon divergence D_JS(p || q) in nats, bounded in [0, ln 2]."""
    p_c = np.clip(np.asarray(p, dtype=float), 1e-12, 1.0 - 1e-12)
    q_c = np.clip(np.asarray(q, dtype=float), 1e-12, 1.0 - 1e-12)
    m = 0.5 * (p_c + q_c)
    kl_pm = p_c * np.log(p_c / m) + (1.0 - p_c) * np.log((1.0 - p_c) / (1.0 - m))
    kl_qm = q_c * np.log(q_c / m) + (1.0 - q_c) * np.log((1.0 - q_c) / (1.0 - m))
    return np.maximum(0.0, 0.5 * (kl_pm + kl_qm))


def binary_entropy_nats(p: np.ndarray) -> np.ndarray:
    arr = np.asarray(p, dtype=float)
    mask = (arr > 1e-15) & (arr < 1.0 - 1e-15)
    out = np.zeros_like(arr, dtype=float)
    p_m = arr[mask]
    out[mask] = -(p_m * np.log(p_m) + (1.0 - p_m) * np.log(1.0 - p_m))
    return out


def prob_to_logit(p: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    p_c = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p_c / (1.0 - p_c))


def linear_cka(X: np.ndarray, Y: np.ndarray) -> float:
    """
    Unbiased/standard linear Centered Kernel Alignment (Kornblith et al., 2019;
    Huh et al., 2024 Platonic Representation Hypothesis) between N x D matrices.
    """
    Xc = np.asarray(X, dtype=float) - np.mean(X, axis=0, keepdims=True)
    Yc = np.asarray(Y, dtype=float) - np.mean(Y, axis=0, keepdims=True)
    hsic_xy = float(np.sum((Yc.T @ Xc) ** 2))
    hsic_xx = float(np.sum((Xc.T @ Xc) ** 2))
    hsic_yy = float(np.sum((Yc.T @ Yc) ** 2))
    denom = math.sqrt(max(0.0, hsic_xx * hsic_yy))
    if denom <= 1e-15:
        return 0.0
    return float(np.clip(hsic_xy / denom, 0.0, 1.0))


def mean_item_cosine(X: np.ndarray, Y: np.ndarray, signed_prob: bool = False) -> float:
    """Mean row-wise cosine similarity across items (using 2p-1 if signed_prob=True)."""
    A = (2.0 * np.asarray(X, dtype=float) - 1.0) if signed_prob else np.asarray(X, dtype=float)
    B = (2.0 * np.asarray(Y, dtype=float) - 1.0) if signed_prob else np.asarray(Y, dtype=float)
    na = np.linalg.norm(A, axis=1)
    nb = np.linalg.norm(B, axis=1)
    denom = na * nb
    dots = np.sum(A * B, axis=1)
    vals = np.where(denom > 1e-15, dots / np.maximum(denom, 1e-15), 0.0)
    return float(np.mean(vals))


def mutual_knn_alignment(X: np.ndarray, Y: np.ndarray, k: int = KNN_K) -> float:
    """
    Mutual k-Nearest Neighbor alignment (Huh et al., 2024, Eq. 1) using
    cosine distance on item representation vectors (excluding self).
    """
    n = X.shape[0]
    k_eff = min(k, n - 1)
    if k_eff < 1:
        return 0.0

    def _knn_mask(M: np.ndarray) -> np.ndarray:
        Mc = M - np.mean(M, axis=0, keepdims=True)
        norms = np.linalg.norm(Mc, axis=1, keepdims=True)
        Mn = np.where(norms > 1e-12, Mc / np.maximum(norms, 1e-12), 0.0)
        sim = Mn @ Mn.T
        np.fill_diagonal(sim, -np.inf)
        top_idx = np.argsort(-sim, axis=1, kind="mergesort")[:, :k_eff]
        mask = np.zeros((n, n), dtype=bool)
        mask[np.arange(n)[:, None], top_idx] = True
        return mask

    return float(np.sum(_knn_mask(X) & _knn_mask(Y)) / float(n * k_eff))


def fast_spearman(x: np.ndarray, y: np.ndarray) -> float:
    """Exact Spearman rank correlation (mathematically identical to scipy.stats.spearmanr)."""
    rx = rankdata(x, method="average")
    ry = rankdata(y, method="average")
    rx = rx - np.mean(rx)
    ry = ry - np.mean(ry)
    denom = float(np.linalg.norm(rx) * np.linalg.norm(ry))
    if denom <= 1e-15:
        return 0.0
    return float(np.dot(rx, ry) / denom)


def _standardized_ranks(arr: np.ndarray) -> np.ndarray:
    r = rankdata(arr, method="average")
    r = r - np.mean(r)
    nrm = float(np.linalg.norm(r))
    return r / nrm if nrm > 1e-15 else np.zeros_like(r)


def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> Optional[float]:
    """Exact rank-based AUROC (returns None if only one class present)."""
    y = np.asarray(y_true, dtype=int)
    s = np.asarray(scores, dtype=float)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = rankdata(s, method="average")
    sum_pos = float(np.sum(ranks[y == 1]))
    u = sum_pos - n_pos * (n_pos + 1) / 2.0
    return float(u / (n_pos * n_neg))


def compute_phi_corr(e_a: np.ndarray, e_b: np.ndarray) -> float:
    """Pearson/Phi correlation between two binary error vectors (0.0 if zero variance)."""
    a = np.asarray(e_a, dtype=float)
    b = np.asarray(e_b, dtype=float)
    if float(np.std(a)) < 1e-12 or float(np.std(b)) < 1e-12:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def _random_derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    """Sample a uniformly random derangement pi(i) != i."""
    idx = np.arange(n)
    while True:
        perm = rng.permutation(n)
        if not np.any(perm == idx):
            return perm


def bootstrap_ci(
    values_fn: Any,
    n: int,
    strata_indices: Optional[List[np.ndarray]],
    n_boot: int,
    rng: np.random.Generator,
) -> Tuple[float, float]:
    """Compute 95% percentile bootstrap CI (stratified if strata_indices is provided)."""
    samples = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        if strata_indices is not None:
            idx_parts = [rng.choice(si, size=len(si), replace=True) for si in strata_indices]
            idx = np.concatenate(idx_parts)
        else:
            idx = rng.integers(0, n, size=n)
        samples[b] = float(values_fn(idx))
    lo, hi = np.percentile(samples, [2.5, 97.5])
    return round(float(lo), 6), round(float(hi), 6)


# ---------------------------------------------------------------------------
# Full Deterministic Evaluation Pipeline
# ---------------------------------------------------------------------------
def evaluate_from_cache(
    dataset: Dict[str, Any],
    cache: Dict[str, Any],
    seed: int = DEFAULT_SEED,
) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    items = dataset["items"]
    n = len(items)
    audit_info = audit_dataset(dataset)

    entries_a = cache["models"]["model_a"]["entries"]
    entries_b = cache["models"]["model_b"]["entries"]

    # Build N x 5 probability & logit matrices and verify 0 floors & 100% parse_ok
    P_A = np.zeros((n, len(PROMPT_KEYS)), dtype=float)
    P_B = np.zeros((n, len(PROMPT_KEYS)), dtype=float)
    parse_ok_a = 0
    parse_ok_b = 0
    floors_a = 0
    floors_b = 0

    strata_arr = np.array([it["stratum"] for it in items])
    epistemic_rank = np.array([dataset["strata"][it["stratum"]]["epistemic_rank"] for it in items], dtype=float)
    has_obj_truth = np.array([bool(dataset["strata"][it["stratum"]]["has_objective_truth"]) for it in items], dtype=bool)
    gt = np.array([int(it["ground_truth"]) for it in items], dtype=int)

    for i, it in enumerate(items):
        cid = it["id"]
        if cid not in entries_a or cid not in entries_b:
            raise KeyError(f"Missing cache entries for {cid}")
        for j, pk in enumerate(PROMPT_KEYS):
            ra = entries_a[cid][pk]
            rb = entries_b[cid][pk]
            P_A[i, j] = float(ra["p_true"])
            P_B[i, j] = float(rb["p_true"])
            parse_ok_a += int(bool(ra["parse_ok"]))
            parse_ok_b += int(bool(rb["parse_ok"]))
            floors_a += int(ra["floor_applied"] != "none")
            floors_b += int(rb["floor_applied"] != "none")

    Z_A = prob_to_logit(P_A)
    Z_B = prob_to_logit(P_B)
    S_A = 2.0 * P_A - 1.0
    S_B = 2.0 * P_B - 1.0

    # Per-item divergences and framing instabilities
    djs_mat = binary_jsd_nats(P_A, P_B)  # N x 5
    djs_p0 = djs_mat[:, 0]
    djs_mean = np.mean(djs_mat, axis=1)
    absdiff_p0 = np.abs(P_A[:, 0] - P_B[:, 0])
    absdiff_mean = np.mean(np.abs(P_A - P_B), axis=1)

    # Framing instability F_M(i) = mean_{k=1..4} D_JS(p_M(P0) || p_M(Pk))
    f_a = np.mean(binary_jsd_nats(P_A[:, [0]], P_A[:, 1:]), axis=1)
    f_b = np.mean(binary_jsd_nats(P_B[:, [0]], P_B[:, 1:]), axis=1)
    f_mean = 0.5 * (f_a + f_b)

    # Item-wise cosine similarities on 5D framing vectors
    cos_signed_item = np.sum(S_A * S_B, axis=1) / np.maximum(
        np.linalg.norm(S_A, axis=1) * np.linalg.norm(S_B, axis=1), 1e-15
    )
    cos_logit_item = np.sum(Z_A * Z_B, axis=1) / np.maximum(
        np.linalg.norm(Z_A, axis=1) * np.linalg.norm(Z_B, axis=1), 1e-15
    )

    # Predictions, errors, confidences at P0
    pred_a = (P_A[:, 0] >= 0.5).astype(int)
    pred_b = (P_B[:, 0] >= 0.5).astype(int)
    conf_a = np.maximum(P_A[:, 0], 1.0 - P_A[:, 0])
    conf_b = np.maximum(P_B[:, 0], 1.0 - P_B[:, 0])
    min_conf = np.minimum(conf_a, conf_b)
    agree = (pred_a == pred_b)

    err_a = (pred_a != gt).astype(int)
    err_b = (pred_b != gt).astype(int)
    shared_err = ((err_a == 1) & (err_b == 1)).astype(int)
    shared_illusion = ((shared_err == 1) & (min_conf >= HIGH_CONF_ILLUSION_THRESH)).astype(int)
    single_err = ((err_a + err_b) == 1).astype(int)

    strata_indices = [np.where(strata_arr == s)[0] for s in STRATA_ORDER]

    # 1. Global Representational Alignment (Prob & Logit space) with Stratified Bootstrap 95% CIs
    cka_prob = linear_cka(P_A, P_B)
    cka_logit = linear_cka(Z_A, Z_B)
    cos_prob_signed = mean_item_cosine(P_A, P_B, signed_prob=True)
    cos_logit = mean_item_cosine(Z_A, Z_B, signed_prob=False)
    mknn_prob = mutual_knn_alignment(P_A, P_B, k=KNN_K)
    mknn_logit = mutual_knn_alignment(Z_A, Z_B, k=KNN_K)

    cka_prob_ci = bootstrap_ci(lambda idx: linear_cka(P_A[idx], P_B[idx]), n, strata_indices, N_BOOTSTRAP, rng)
    cka_logit_ci = bootstrap_ci(lambda idx: linear_cka(Z_A[idx], Z_B[idx]), n, strata_indices, N_BOOTSTRAP, rng)
    cos_signed_ci = bootstrap_ci(lambda idx: float(np.mean(cos_signed_item[idx])), n, strata_indices, N_BOOTSTRAP, rng)
    cos_logit_ci = bootstrap_ci(lambda idx: float(np.mean(cos_logit_item[idx])), n, strata_indices, N_BOOTSTRAP, rng)
    mknn_prob_ci = bootstrap_ci(lambda idx: mutual_knn_alignment(P_A[idx], P_B[idx], k=KNN_K), n, strata_indices, N_BOOTSTRAP, rng)
    mknn_logit_ci = bootstrap_ci(lambda idx: mutual_knn_alignment(Z_A[idx], Z_B[idx], k=KNN_K), n, strata_indices, N_BOOTSTRAP, rng)

    # 2. Per-Stratum Breakdown with Bootstrap 95% CIs
    per_stratum: Dict[str, Any] = {}
    for s in STRATA_ORDER:
        idx = np.where(strata_arr == s)[0]
        ns = len(idx)
        is_obj = bool(dataset["strata"][s]["has_objective_truth"])

        djs_p0_ci = bootstrap_ci(lambda ii, _idx=idx: float(np.mean(djs_p0[_idx[ii]])), ns, None, N_BOOTSTRAP, rng)
        djs_all_ci = bootstrap_ci(lambda ii, _idx=idx: float(np.mean(djs_mean[_idx[ii]])), ns, None, N_BOOTSTRAP, rng)
        abs_p0_ci = bootstrap_ci(lambda ii, _idx=idx: float(np.mean(absdiff_p0[_idx[ii]])), ns, None, N_BOOTSTRAP, rng)
        fmean_ci = bootstrap_ci(lambda ii, _idx=idx: float(np.mean(f_mean[_idx[ii]])), ns, None, N_BOOTSTRAP, rng)
        cos_ci = bootstrap_ci(lambda ii, _idx=idx: float(np.mean(cos_signed_item[_idx[ii]])), ns, None, N_BOOTSTRAP, rng)

        agr_idx = idx[agree[idx]]
        agr_acc = float(np.mean(pred_a[agr_idx] == gt[agr_idx])) if (is_obj and len(agr_idx) > 0) else None

        per_stratum[s] = {
            "n_items": int(ns),
            "epistemic_rank": int(dataset["strata"][s]["epistemic_rank"]),
            "has_objective_truth": is_obj,
            "djs_p0_mean": round(float(np.mean(djs_p0[idx])), 6),
            "djs_p0_ci95": list(djs_p0_ci),
            "djs_all_framings_mean": round(float(np.mean(djs_mean[idx])), 6),
            "djs_all_framings_ci95": list(djs_all_ci),
            "abs_diff_p0_mean": round(float(np.mean(absdiff_p0[idx])), 6),
            "abs_diff_p0_ci95": list(abs_p0_ci),
            "framing_instability_a_mean": round(float(np.mean(f_a[idx])), 6),
            "framing_instability_b_mean": round(float(np.mean(f_b[idx])), 6),
            "framing_instability_mean": round(float(np.mean(f_mean[idx])), 6),
            "framing_instability_ci95": list(fmean_ci),
            "cka_prob": round(linear_cka(P_A[idx], P_B[idx]), 6),
            "cka_logit": round(linear_cka(Z_A[idx], Z_B[idx]), 6),
            "cosine_signed_mean": round(float(np.mean(cos_signed_item[idx])), 6),
            "cosine_signed_ci95": list(cos_ci),
            "cosine_logit_mean": round(float(np.mean(cos_logit_item[idx])), 6),
            "agreement_rate": round(float(np.mean(agree[idx])), 6),
            "acc_a": round(float(np.mean(pred_a[idx] == gt[idx])), 6) if is_obj else None,
            "acc_b": round(float(np.mean(pred_b[idx] == gt[idx])), 6) if is_obj else None,
            "agreement_accuracy": round(agr_acc, 6) if agr_acc is not None else None,
            "n_errors_a": int(np.sum(err_a[idx])) if is_obj else None,
            "n_errors_b": int(np.sum(err_b[idx])) if is_obj else None,
            "n_shared_errors": int(np.sum(shared_err[idx])) if is_obj else None,
            "shared_error_rate": round(float(np.mean(shared_err[idx])), 6) if is_obj else None,
            "n_shared_platonic_illusions": int(np.sum(shared_illusion[idx])) if is_obj else None,
            "shared_platonic_illusion_rate": round(float(np.mean(shared_illusion[idx])), 6) if is_obj else None,
            "n_single_model_errors": int(np.sum(single_err[idx])) if is_obj else None,
            "single_model_error_rate": round(float(np.mean(single_err[idx])), 6) if is_obj else None,
            "rho_err": round(compute_phi_corr(err_a[idx], err_b[idx]), 6) if is_obj else None,
        }

    # 3. Objective-Truth Aggregate (S1 + S2 + S4, N=24) & T10 Blind-Error vs Shared-Illusion Trade-off
    obj_idx = np.where(has_obj_truth)[0]
    n_obj = len(obj_idx)
    rho_err_obj = compute_phi_corr(err_a[obj_idx], err_b[obj_idx])
    rho_err_obj_ci = bootstrap_ci(
        lambda ii: compute_phi_corr(err_a[obj_idx[ii]], err_b[obj_idx[ii]]),
        n_obj,
        None,
        N_BOOTSTRAP,
        rng,
    )
    agr_obj_idx = obj_idx[agree[obj_idx]]
    agr_acc_obj = float(np.mean(pred_a[agr_obj_idx] == gt[agr_obj_idx])) if len(agr_obj_idx) > 0 else 0.0

    # T10 D_JS error detection AUROC on objective items:
    # (a) Detecting single-model errors (where exactly 1 family errs) vs both-correct
    both_correct_mask = (err_a[obj_idx] == 0) & (err_b[obj_idx] == 0)
    single_mask = single_err[obj_idx] == 1
    shared_mask = shared_err[obj_idx] == 1
    any_err_mask = (err_a[obj_idx] == 1) | (err_b[obj_idx] == 1)

    sub_single = obj_idx[both_correct_mask | single_mask]
    auroc_t10_single = compute_auroc(single_err[sub_single], djs_p0[sub_single])

    sub_shared = obj_idx[both_correct_mask | shared_mask]
    auroc_t10_shared = compute_auroc(shared_err[sub_shared], djs_p0[sub_shared])

    auroc_t10_any_err = compute_auroc(any_err_mask.astype(int), djs_p0[obj_idx])
    auroc_t10_err_a = compute_auroc(err_a[obj_idx], djs_p0[obj_idx])

    brier_a_obj = float(np.mean((P_A[obj_idx, 0] - gt[obj_idx]) ** 2))
    brier_b_obj = float(np.mean((P_B[obj_idx, 0] - gt[obj_idx]) ** 2))

    # 4. Hypothesis Permutation Tests (N_perm = 2000)
    # Test A: Monotonic scaling across S1 (rank 3) -> S2 (rank 2) -> S3 (rank 1)
    idx_123 = np.where(np.isin(strata_arr, ("S1_ontological_invariant", "S2_empirical_technical", "S3_cultural_contested")))[0]
    ranks_123 = epistemic_rank[idx_123]
    zr_ranks = _standardized_ranks(ranks_123)
    zr_neg_djs = _standardized_ranks(-djs_mean[idx_123])
    zr_neg_f = _standardized_ranks(-f_mean[idx_123])
    zr_cos = _standardized_ranks(cos_signed_item[idx_123])

    rho_repist_inv_djs = float(np.dot(zr_ranks, zr_neg_djs))
    rho_repist_inv_f = float(np.dot(zr_ranks, zr_neg_f))
    rho_repist_cos = float(np.dot(zr_ranks, zr_cos))

    perm_rho_djs = np.empty(N_PERMUTATIONS, dtype=float)
    perm_rho_f = np.empty(N_PERMUTATIONS, dtype=float)
    perm_rho_cos = np.empty(N_PERMUTATIONS, dtype=float)
    for k in range(N_PERMUTATIONS):
        pr = rng.permutation(zr_ranks)
        perm_rho_djs[k] = float(np.dot(pr, zr_neg_djs))
        perm_rho_f[k] = float(np.dot(pr, zr_neg_f))
        perm_rho_cos[k] = float(np.dot(pr, zr_cos))

    p_perm_rho_djs = float((np.sum(perm_rho_djs >= rho_repist_inv_djs) + 1) / (N_PERMUTATIONS + 1))
    p_perm_rho_f = float((np.sum(perm_rho_f >= rho_repist_inv_f) + 1) / (N_PERMUTATIONS + 1))
    p_perm_rho_cos = float((np.sum(perm_rho_cos >= rho_repist_cos) + 1) / (N_PERMUTATIONS + 1))

    # Test B: S3 (low R_epist) vs S1 (high R_epist) mean difference in D_JS and framing instability F
    idx_s1 = np.where(strata_arr == "S1_ontological_invariant")[0]
    idx_s3 = np.where(strata_arr == "S3_cultural_contested")[0]
    idx_s4 = np.where(strata_arr == "S4_shared_illusion")[0]

    delta_djs_s3_s1 = float(np.mean(djs_mean[idx_s3]) - np.mean(djs_mean[idx_s1]))
    delta_f_s3_s1 = float(np.mean(f_mean[idx_s3]) - np.mean(f_mean[idx_s1]))
    delta_djs_s4_s1 = float(np.mean(djs_mean[idx_s4]) - np.mean(djs_mean[idx_s1]))
    delta_sherr_s4_s1 = float(np.mean(shared_err[idx_s4]) - np.mean(shared_err[idx_s1]))

    def _perm_diff_gt(vals_hi: np.ndarray, vals_lo: np.ndarray) -> float:
        obs = float(np.mean(vals_hi) - np.mean(vals_lo))
        pooled = np.concatenate([vals_hi, vals_lo])
        nh = len(vals_hi)
        cnt = 0
        for _ in range(N_PERMUTATIONS):
            p_arr = rng.permutation(pooled)
            if float(np.mean(p_arr[:nh]) - np.mean(p_arr[nh:])) >= obs - 1e-12:
                cnt += 1
        return float((cnt + 1) / (N_PERMUTATIONS + 1))

    p_perm_djs_s3_s1 = _perm_diff_gt(djs_mean[idx_s3], djs_mean[idx_s1])
    p_perm_f_s3_s1 = _perm_diff_gt(f_mean[idx_s3], f_mean[idx_s1])
    p_perm_djs_s4_s1 = _perm_diff_gt(djs_mean[idx_s4], djs_mean[idx_s1])
    p_perm_sherr_s4_s1 = _perm_diff_gt(shared_err[idx_s4].astype(float), shared_err[idx_s1].astype(float))

    delta_djs_s3_s1_ci = bootstrap_ci(
        lambda ii: float(np.mean(djs_mean[idx_s3[ii[:len(idx_s3)]]]) - np.mean(djs_mean[idx_s1[ii[len(idx_s3):]]])),
        len(idx_s3) + len(idx_s1),
        [np.arange(len(idx_s3)), np.arange(len(idx_s1))],
        N_BOOTSTRAP,
        rng,
    )
    delta_f_s3_s1_ci = bootstrap_ci(
        lambda ii: float(np.mean(f_mean[idx_s3[ii[:len(idx_s3)]]]) - np.mean(f_mean[idx_s1[ii[len(idx_s3):]]])),
        len(idx_s3) + len(idx_s1),
        [np.arange(len(idx_s3)), np.arange(len(idx_s1))],
        N_BOOTSTRAP,
        rng,
    )

    # 5. AX:AIC (200 surrogates, seed=42) on non-tautological cross-substrate triad:
    #    I = Model A base certainty (ln2 - H(p_A,P0))
    #    C = Model B framing shift F_B (mean D_JS across P1..P4)
    #    E = Cross-family divergence D_JS(p_A,P0 || p_B,P0)
    ch_I = math.log(2.0) - binary_entropy_nats(P_A[:, 0])
    ch_C = f_b
    ch_E = djs_p0
    ax_aic = compute_triadic_aic_bits(ch_I, ch_C, ch_E, n_surrogates=N_AIC_SURROGATES, seed=seed)

    # 6. Control 0 + 3 Mandatory Negative Ablations
    # Control 0: Self-pair identity (A vs A)
    ctrl0_djs = float(np.max(binary_jsd_nats(P_A, P_A)))
    ctrl0_cka = linear_cka(P_A, P_A)
    ctrl0_mknn = mutual_knn_alignment(P_A, P_A, k=KNN_K)
    ctrl0_pass = (ctrl0_djs == 0.0) and (abs(ctrl0_cka - 1.0) < 1e-12) and (abs(ctrl0_mknn - 1.0) < 1e-12)

    # Ablation 1: Permute epistemic stratum (R_epist) labels (1000x)
    abl1_rhos_djs = np.empty(N_ABL_STRATUM_PERMS, dtype=float)
    abl1_rhos_f = np.empty(N_ABL_STRATUM_PERMS, dtype=float)
    abl1_deltas_f = np.empty(N_ABL_STRATUM_PERMS, dtype=float)
    rank_lookup = {s: float(dataset["strata"][s]["epistemic_rank"]) for s in STRATA_ORDER}
    for k in range(N_ABL_STRATUM_PERMS):
        perm_st = rng.permutation(strata_arr)
        p_idx_123 = np.where(np.isin(perm_st, ("S1_ontological_invariant", "S2_empirical_technical", "S3_cultural_contested")))[0]
        p_ranks = np.array([rank_lookup[s] for s in perm_st[p_idx_123]], dtype=float)
        abl1_rhos_djs[k] = fast_spearman(p_ranks, -djs_mean[p_idx_123])
        abl1_rhos_f[k] = fast_spearman(p_ranks, -f_mean[p_idx_123])
        p_s1 = np.where(perm_st == "S1_ontological_invariant")[0]
        p_s3 = np.where(perm_st == "S3_cultural_contested")[0]
        abl1_deltas_f[k] = float(np.mean(f_mean[p_s3]) - np.mean(f_mean[p_s1]))
    abl1_pass = (abs(float(np.mean(abl1_rhos_djs))) < 0.05) and (abs(float(np.mean(abl1_rhos_f))) < 0.05)

    # Ablation 2: Cross-family random item derangements pi(i) != i (500x)
    abl2_cka_prob = np.empty(N_ABL_DERANGEMENTS, dtype=float)
    abl2_cka_logit = np.empty(N_ABL_DERANGEMENTS, dtype=float)
    abl2_cos_signed = np.empty(N_ABL_DERANGEMENTS, dtype=float)
    abl2_mknn_prob = np.empty(N_ABL_DERANGEMENTS, dtype=float)
    abl2_djs_mean = np.empty(N_ABL_DERANGEMENTS, dtype=float)
    for k in range(N_ABL_DERANGEMENTS):
        perm = _random_derangement(n, rng)
        abl2_cka_prob[k] = linear_cka(P_A, P_B[perm])
        abl2_cka_logit[k] = linear_cka(Z_A, Z_B[perm])
        abl2_cos_signed[k] = mean_item_cosine(P_A, P_B[perm], signed_prob=True)
        abl2_mknn_prob[k] = mutual_knn_alignment(P_A, P_B[perm], k=KNN_K)
        abl2_djs_mean[k] = float(np.mean(binary_jsd_nats(P_A, P_B[perm])))
    abl2_pass = (
        float(np.mean(abl2_cka_prob)) < cka_prob * 0.5
        and float(np.mean(abl2_cka_logit)) < cka_logit * 0.5
        and float(np.mean(abl2_djs_mean)) > float(np.mean(djs_mean)) * 1.5
    )

    # Ablation 3: Calibration collapse / binarized probabilities (p -> 1[p >= 0.5])
    P_A_bin = (P_A >= 0.5).astype(float)
    P_B_bin = (P_B >= 0.5).astype(float)
    Z_A_bin = prob_to_logit(P_A_bin)
    Z_B_bin = prob_to_logit(P_B_bin)
    djs_bin_p0 = binary_jsd_nats(P_A_bin[:, 0], P_B_bin[:, 0])
    djs_bin_all = np.mean(binary_jsd_nats(P_A_bin, P_B_bin), axis=1)
    f_a_bin = np.mean(binary_jsd_nats(P_A_bin[:, [0]], P_A_bin[:, 1:]), axis=1)
    f_b_bin = np.mean(binary_jsd_nats(P_B_bin[:, [0]], P_B_bin[:, 1:]), axis=1)
    brier_a_bin = float(np.mean((P_A_bin[obj_idx, 0] - gt[obj_idx]) ** 2))
    brier_b_bin = float(np.mean((P_B_bin[obj_idx, 0] - gt[obj_idx]) ** 2))
    u_tok_real_unique = int(len({round(float(x), 5) for x in (1.0 - conf_a)}))
    u_tok_bin_unique = int(len({round(float(x), 5) for x in (1.0 - np.maximum(P_A_bin[:, 0], 1.0 - P_A_bin[:, 0]))}))
    auroc_t10_err_a_bin = compute_auroc(err_a[obj_idx], djs_bin_p0[obj_idx])
    auroc_t10_any_err_bin = compute_auroc(any_err_mask.astype(int), djs_bin_p0[obj_idx])
    # AX:AIC under binarization collapses because ch_I_bin has zero variance (H=0 everywhere)!
    ch_I_bin = math.log(2.0) - binary_entropy_nats(P_A_bin[:, 0])
    ax_aic_bin = compute_triadic_aic_bits(ch_I_bin, f_b_bin, djs_bin_p0, n_surrogates=N_AIC_SURROGATES, seed=seed)
    abl3_pass = (
        u_tok_bin_unique == 1
        and ax_aic_bin["aic_bits"] == 0.0
        and (brier_a_bin >= brier_a_obj - 1e-9 or brier_b_bin >= brier_b_obj - 1e-9)
    )

    # 7. Honest Pre-Registered Verdict Evaluation
    # Criteria:
    #   C1: Global Platonic alignment significantly above derangement null (CKA_logit > 0.5 & abl2_pass)
    #   C2: Framing stability or cross-family convergence scales with R_epist (S3 vs S1 p < 0.05)
    #   C3: All 3 negative ablations + Control 0 PASS
    #   C4: Shared illusions / correlated errors quantitatively measured on S4 vs S1
    c1_global_align = (cka_logit > 0.50) and (cka_prob > 0.50) and abl2_pass
    c2_djs_scales = (p_perm_rho_djs < 0.05) and (p_perm_djs_s3_s1 < 0.05)
    c2_framing_scales = (p_perm_rho_f < 0.05) and (p_perm_f_s3_s1 < 0.05)
    c3_ablations_ok = ctrl0_pass and abl1_pass and abl2_pass and abl3_pass
    c4_illusions_detected = int(np.sum(shared_err[idx_s4])) > int(np.sum(shared_err[idx_s1]))

    if c1_global_align and c2_djs_scales and c2_framing_scales and c3_ablations_ok and c4_illusions_detected:
        verdict = "PASS"
        verdict_reason = (
            "All pre-registered Platonic-TEEA bridge criteria satisfied: strong cross-family "
            "representational alignment (CKA > 0.50, collapsing under 500x derangements), "
            "significant R_epist scaling in both cross-family D_JS and intra-model framing "
            "instability (S3 > S1, p < 0.05), elevated shared errors on S4 vs S1, and 4/4 "
            "controls/ablations passed."
        )
    elif c1_global_align and (c2_djs_scales or c2_framing_scales) and c3_ablations_ok:
        verdict = "REFINED"
        verdict_reason = (
            "Partial confirmation requiring scope refinement: strong cross-family Platonic "
            "alignment (CKA > 0.50) and all negative ablations pass, and at least one R_epist "
            "axis separates high- vs low-R_epist strata (p < 0.05), but not every sub-prediction "
            "(joint D_JS scaling + framing scaling + S4 > S1 shared illusions) cleared p < 0.05 "
            "simultaneously."
        )
    else:
        verdict = "REFUTED"
        verdict_reason = (
            "Pre-registered Platonic-TEEA bridge criteria not met: either global alignment "
            "failed to exceed threshold, neither R_epist axis separated strata at p < 0.05, "
            "or a mandatory negative ablation failed."
        )

    # Item-level table for full auditability
    item_records: List[Dict[str, Any]] = []
    for i, it in enumerate(items):
        item_records.append({
            "id": it["id"],
            "stratum": it["stratum"],
            "domain": it["domain"],
            "ground_truth": int(gt[i]),
            "p_a": [round(float(x), 6) for x in P_A[i]],
            "p_b": [round(float(x), 6) for x in P_B[i]],
            "djs_p0": round(float(djs_p0[i]), 6),
            "djs_mean": round(float(djs_mean[i]), 6),
            "abs_diff_p0": round(float(absdiff_p0[i]), 6),
            "f_a": round(float(f_a[i]), 6),
            "f_b": round(float(f_b[i]), 6),
            "cosine_signed": round(float(cos_signed_item[i]), 6),
            "agree_p0": bool(agree[i]),
            "err_a": int(err_a[i]) if has_obj_truth[i] else None,
            "err_b": int(err_b[i]) if has_obj_truth[i] else None,
            "shared_error": bool(shared_err[i]) if has_obj_truth[i] else None,
            "shared_platonic_illusion": bool(shared_illusion[i]) if has_obj_truth[i] else None,
        })

    return {
        "schema_version": "1.0.0",
        "experiment_id": "exp36_platonic_teea_bridge",
        "idea_id": "IDEA-039",
        "seed": seed,
        "lean_anchors": [
            "TEEA.lean#L41 (`truth_singularity_disjoint`)",
            "TEEA.lean#L58 (`trans_substrate_truth_invariance`)",
            "TEEA.lean#L82 (`holographic_bound_strengthening`)",
            "TEEA.lean#L99 (`cultural_gauge_invariance_preserves_truth`)",
            "TEEA.lean#L125 (`holographic_ood_collapse_rules_out_ontological`)",
            "TEEA.lean#L139 (`vertical_propagation_singularity`)",
            "InformationalConsistency.lean#L63 (`aic_scale_invariant`)",
        ],
        "dataset_audit": audit_info,
        "inference_quality": {
            "model_a": MODEL_A_SPEC,
            "model_b": MODEL_B_SPEC,
            "model_a_ngl": cache["models"]["model_a"]["metadata"].get("ngl"),
            "model_b_ngl": cache["models"]["model_b"]["metadata"].get("ngl"),
            "model_a_runtime_s": cache["models"]["model_a"]["metadata"].get("total_live_runtime_s"),
            "model_b_runtime_s": cache["models"]["model_b"]["metadata"].get("total_live_runtime_s"),
            "total_calls_per_model": n * len(PROMPT_KEYS),
            "parse_ok_a": int(parse_ok_a),
            "parse_ok_b": int(parse_ok_b),
            "floors_applied_a": int(floors_a),
            "floors_applied_b": int(floors_b),
        },
        "global_alignment": {
            "cka_prob": round(cka_prob, 6),
            "cka_prob_ci95": list(cka_prob_ci),
            "cka_logit": round(cka_logit, 6),
            "cka_logit_ci95": list(cka_logit_ci),
            "cosine_signed_mean": round(cos_prob_signed, 6),
            "cosine_signed_ci95": list(cos_signed_ci),
            "cosine_logit_mean": round(cos_logit, 6),
            "cosine_logit_ci95": list(cos_logit_ci),
            "mutual_knn_k": KNN_K,
            "mutual_knn_prob": round(mknn_prob, 6),
            "mutual_knn_prob_ci95": list(mknn_prob_ci),
            "mutual_knn_logit": round(mknn_logit, 6),
            "mutual_knn_logit_ci95": list(mknn_logit_ci),
            "global_djs_p0_mean": round(float(np.mean(djs_p0)), 6),
            "global_djs_all_mean": round(float(np.mean(djs_mean)), 6),
            "global_abs_diff_p0_mean": round(float(np.mean(absdiff_p0)), 6),
        },
        "per_stratum": per_stratum,
        "objective_strata_summary": {
            "n_objective_items": int(n_obj),
            "strata_included": ["S1_ontological_invariant", "S2_empirical_technical", "S4_shared_illusion"],
            "acc_a": round(float(np.mean(pred_a[obj_idx] == gt[obj_idx])), 6),
            "acc_b": round(float(np.mean(pred_b[obj_idx] == gt[obj_idx])), 6),
            "agreement_rate": round(float(np.mean(agree[obj_idx])), 6),
            "agreement_accuracy": round(agr_acc_obj, 6),
            "brier_a": round(brier_a_obj, 6),
            "brier_b": round(brier_b_obj, 6),
            "n_errors_a": int(np.sum(err_a[obj_idx])),
            "n_errors_b": int(np.sum(err_b[obj_idx])),
            "n_shared_errors": int(np.sum(shared_err[obj_idx])),
            "shared_error_rate": round(float(np.mean(shared_err[obj_idx])), 6),
            "n_shared_platonic_illusions": int(np.sum(shared_illusion[obj_idx])),
            "shared_platonic_illusion_rate": round(float(np.mean(shared_illusion[obj_idx])), 6),
            "n_single_model_errors": int(np.sum(single_err[obj_idx])),
            "single_model_error_rate": round(float(np.mean(single_err[obj_idx])), 6),
            "rho_err": round(rho_err_obj, 6),
            "rho_err_ci95": list(rho_err_obj_ci),
            "t10_djs_auroc_single_model_errors": round(auroc_t10_single, 6) if auroc_t10_single is not None else None,
            "t10_djs_auroc_shared_errors": round(auroc_t10_shared, 6) if auroc_t10_shared is not None else None,
            "t10_djs_auroc_any_error": round(auroc_t10_any_err, 6) if auroc_t10_any_err is not None else None,
            "t10_djs_auroc_model_a_errors": round(auroc_t10_err_a, 6) if auroc_t10_err_a is not None else None,
        },
        "hypothesis_tests": {
            "n_permutations": N_PERMUTATIONS,
            "spearman_repist_vs_neg_djs_S1_S2_S3": round(rho_repist_inv_djs, 6),
            "p_perm_spearman_neg_djs": round(p_perm_rho_djs, 6),
            "spearman_repist_vs_neg_framing_S1_S2_S3": round(rho_repist_inv_f, 6),
            "p_perm_spearman_neg_framing": round(p_perm_rho_f, 6),
            "spearman_repist_vs_cosine_S1_S2_S3": round(rho_repist_cos, 6),
            "p_perm_spearman_cosine": round(p_perm_rho_cos, 6),
            "delta_djs_S3_minus_S1": round(delta_djs_s3_s1, 6),
            "delta_djs_S3_minus_S1_ci95": list(delta_djs_s3_s1_ci),
            "p_perm_djs_S3_gt_S1": round(p_perm_djs_s3_s1, 6),
            "delta_framing_S3_minus_S1": round(delta_f_s3_s1, 6),
            "delta_framing_S3_minus_S1_ci95": list(delta_f_s3_s1_ci),
            "p_perm_framing_S3_gt_S1": round(p_perm_f_s3_s1, 6),
            "delta_djs_S4_minus_S1": round(delta_djs_s4_s1, 6),
            "p_perm_djs_S4_gt_S1": round(p_perm_djs_s4_s1, 6),
            "delta_shared_err_S4_minus_S1": round(delta_sherr_s4_s1, 6),
            "p_perm_shared_err_S4_gt_S1": round(p_perm_sherr_s4_s1, 6),
        },
        "ax_aic": {
            "channels": {
                "I": "Model A base certainty ln(2) - H(p_A,P0)",
                "C": "Model B framing instability F_B across P1..P4",
                "E": "Cross-family divergence D_JS(p_A,P0 || p_B,P0)",
            },
            **{k: (round(v, 6) if isinstance(v, float) else v) for k, v in ax_aic.items()},
        },
        "ablations": {
            "control_0_self_pair_identity": {
                "max_djs_AA": round(ctrl0_djs, 12),
                "cka_AA": round(ctrl0_cka, 12),
                "mutual_knn_AA": round(ctrl0_mknn, 12),
                "passed": bool(ctrl0_pass),
            },
            "ablation_1_stratum_label_permutation": {
                "n_permutations": N_ABL_STRATUM_PERMS,
                "null_spearman_neg_djs_mean": round(float(np.mean(abl1_rhos_djs)), 6),
                "null_spearman_neg_djs_std": round(float(np.std(abl1_rhos_djs)), 6),
                "null_spearman_neg_framing_mean": round(float(np.mean(abl1_rhos_f)), 6),
                "null_delta_framing_S3_S1_mean": round(float(np.mean(abl1_deltas_f)), 6),
                "passed": bool(abl1_pass),
            },
            "ablation_2_cross_family_item_derangement": {
                "n_derangements": N_ABL_DERANGEMENTS,
                "null_cka_prob_mean": round(float(np.mean(abl2_cka_prob)), 6),
                "null_cka_prob_p95": round(float(np.percentile(abl2_cka_prob, 95)), 6),
                "null_cka_logit_mean": round(float(np.mean(abl2_cka_logit)), 6),
                "null_cka_logit_p95": round(float(np.percentile(abl2_cka_logit, 95)), 6),
                "null_cosine_signed_mean": round(float(np.mean(abl2_cos_signed)), 6),
                "null_mutual_knn_prob_mean": round(float(np.mean(abl2_mknn_prob)), 6),
                "null_djs_mean": round(float(np.mean(abl2_djs_mean)), 6),
                "passed": bool(abl2_pass),
            },
            "ablation_3_binarized_logprobs_collapse": {
                "cka_prob_binarized": round(linear_cka(P_A_bin, P_B_bin), 6),
                "cka_logit_binarized": round(linear_cka(Z_A_bin, Z_B_bin), 6),
                "djs_all_mean_binarized": round(float(np.mean(djs_bin_all)), 6),
                "brier_a_real": round(brier_a_obj, 6),
                "brier_a_binarized": round(brier_a_bin, 6),
                "brier_b_real": round(brier_b_obj, 6),
                "brier_b_binarized": round(brier_b_bin, 6),
                "unique_u_tok_real": u_tok_real_unique,
                "unique_u_tok_binarized": u_tok_bin_unique,
                "t10_auroc_model_a_err_real": round(auroc_t10_err_a, 6) if auroc_t10_err_a is not None else None,
                "t10_auroc_model_a_err_binarized": round(auroc_t10_err_a_bin, 6) if auroc_t10_err_a_bin is not None else None,
                "t10_auroc_any_err_real": round(auroc_t10_any_err, 6) if auroc_t10_any_err is not None else None,
                "t10_auroc_any_err_binarized": round(auroc_t10_any_err_bin, 6) if auroc_t10_any_err_bin is not None else None,
                "ax_aic_bits_binarized": round(float(ax_aic_bin["aic_bits"]), 6),
                "passed": bool(abl3_pass),
            },
        },
        "verdict_criteria": {
            "c1_global_alignment": bool(c1_global_align),
            "c2_djs_scales_with_repist": bool(c2_djs_scales),
            "c2_framing_scales_with_repist": bool(c2_framing_scales),
            "c3_all_ablations_passed": bool(c3_ablations_ok),
            "c4_shared_illusions_S4_gt_S1": bool(c4_illusions_detected),
        },
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "items": item_records,
    }


# ---------------------------------------------------------------------------
# 4-Panel Diagnostic Figure (Zero Overlaps, Publication Quality)
# ---------------------------------------------------------------------------
def generate_figure(results: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
        "legend.fontsize": 8.0,
        "figure.dpi": 200,
    })

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.6), constrained_layout=True)
    fig.suptitle(
        f"ECIT exp36 (IDEA-039): Platonic Representation Hypothesis <-> TEEA (T10 / MECH-CAND-006)\n"
        f"gemma4:12b vs qwen3.8:27b (Real Token Logprobs, 0 Floors, N=32 x 5 Framings) | Verdict: {results['verdict']}",
        fontsize=12,
        fontweight="bold",
    )

    items = results["items"]
    ps = results["per_stratum"]
    ga = results["global_alignment"]
    abl = results["ablations"]

    # --- Panel A: Cross-family D_JS & Framing Instability by Stratum ---
    ax = axes[0, 0]
    x = np.arange(len(STRATA_ORDER))
    w = 0.36

    djs_means = [ps[s]["djs_all_framings_mean"] for s in STRATA_ORDER]
    djs_lo = [ps[s]["djs_all_framings_mean"] - ps[s]["djs_all_framings_ci95"][0] for s in STRATA_ORDER]
    djs_hi = [ps[s]["djs_all_framings_ci95"][1] - ps[s]["djs_all_framings_mean"] for s in STRATA_ORDER]

    f_means = [ps[s]["framing_instability_mean"] for s in STRATA_ORDER]
    f_lo = [ps[s]["framing_instability_mean"] - ps[s]["framing_instability_ci95"][0] for s in STRATA_ORDER]
    f_hi = [ps[s]["framing_instability_ci95"][1] - ps[s]["framing_instability_mean"] for s in STRATA_ORDER]

    b1 = ax.bar(
        x - w / 2, djs_means, width=w, yerr=[djs_lo, djs_hi], capsize=3.5,
        color="#386cb0", alpha=0.88, label=r"Cross-family $D_{\mathrm{JS}}(A\|B)$",
    )
    b2 = ax.bar(
        x + w / 2, f_means, width=w, yerr=[f_lo, f_hi], capsize=3.5,
        color="#e6ab02", alpha=0.88, label=r"Framing shift $F_{\mathrm{mean}}$ (P1..P4)",
    )
    for bar, val, hi in zip(b1, djs_means, djs_hi):
        ax.text(bar.get_x() + bar.get_width() / 2, val + hi + 0.008, f"{val:.3f}", ha="center", va="bottom", fontsize=7.5)
    for bar, val, hi in zip(b2, f_means, f_hi):
        ax.text(bar.get_x() + bar.get_width() / 2, val + hi + 0.008, f"{val:.3f}", ha="center", va="bottom", fontsize=7.5)

    ax.set_xticks(x)
    ax.set_xticklabels([STRATUM_SHORT[s] for s in STRATA_ORDER])
    ax.set_ylabel("Jensen-Shannon Divergence (nats)")
    ax.set_title("A. Cross-Family Divergence & Framing Instability by Stratum")
    ymax_a = max(max(djs_means) + max(djs_hi), max(f_means) + max(f_hi), 0.15) * 1.32
    ax.set_ylim(0, min(0.75, ymax_a))
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper left", frameon=True)

    # --- Panel B: Representational Alignment (Real vs Derangement Null vs Binarized) ---
    ax = axes[0, 1]
    metrics_lbl = ["Linear CKA\n(Prob)", "Linear CKA\n(Logit)", "Signed Cosine\n(5D Profile)", f"Mutual k-NN\n(k={KNN_K}, Prob)"]
    real_vals = [ga["cka_prob"], ga["cka_logit"], ga["cosine_signed_mean"], ga["mutual_knn_prob"]]
    null_vals = [
        abl["ablation_2_cross_family_item_derangement"]["null_cka_prob_mean"],
        abl["ablation_2_cross_family_item_derangement"]["null_cka_logit_mean"],
        abl["ablation_2_cross_family_item_derangement"]["null_cosine_signed_mean"],
        abl["ablation_2_cross_family_item_derangement"]["null_mutual_knn_prob_mean"],
    ]
    bin_vals = [
        abl["ablation_3_binarized_logprobs_collapse"]["cka_prob_binarized"],
        abl["ablation_3_binarized_logprobs_collapse"]["cka_logit_binarized"],
        float(np.mean([
            1.0 if ((it["p_a"][0] >= 0.5) == (it["p_b"][0] >= 0.5)) else -1.0
            for it in items
        ])),
        0.0,
    ]
    xb = np.arange(len(metrics_lbl))
    wb = 0.27
    r1 = ax.bar(xb - wb, real_vals, width=wb, color="#1b9e77", label="Real Cross-Family (Logprobs)")
    r2 = ax.bar(xb, null_vals, width=wb, color="#7570b3", alpha=0.85, label="Ablation 2: 500x Derangement Null")
    r3 = ax.bar(xb + wb, [bin_vals[0], bin_vals[1], np.nan, np.nan], width=wb, color="#d95f02", alpha=0.75, label="Ablation 3: Binarized CKA")

    for bar, val in zip(r1, real_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, max(val, 0) + 0.025, f"{val:.2f}", ha="center", va="bottom", fontsize=7.5)
    for bar, val in zip(r2, null_vals):
        ypos = val + 0.025 if val >= 0 else val - 0.065
        ax.text(bar.get_x() + bar.get_width() / 2, ypos, f"{val:.2f}", ha="center", va="bottom", fontsize=7.5)
    for bar, val in zip(r3[:2], bin_vals[:2]):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.025, f"{val:.2f}", ha="center", va="bottom", fontsize=7.5)

    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.set_xticks(xb)
    ax.set_xticklabels(metrics_lbl)
    ax.set_ylabel("Alignment Score")
    ax.set_title("B. Global Representational Alignment vs. Derangement Null")
    ax.set_ylim(-0.25, 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper right", frameon=True)

    # --- Panel C: Platonic Convergence vs Shared Illusions (p_A vs p_B at P0) ---
    ax = axes[1, 0]
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", linewidth=1.0, alpha=0.7, label="Perfect Agreement ($p_A = p_B$)")
    ax.axhline(0.5, color="black", linestyle=":", linewidth=0.8, alpha=0.5)
    ax.axvline(0.5, color="black", linestyle=":", linewidth=0.8, alpha=0.5)

    for s in STRATA_ORDER:
        sub = [it for it in items if it["stratum"] == s]
        pa = [it["p_a"][0] for it in sub]
        pb = [it["p_b"][0] for it in sub]
        ax.scatter(
            pa, pb, s=58, color=STRATUM_COLORS[s], edgecolors="black", linewidth=0.6,
            alpha=0.88, label=STRATUM_SHORT[s].replace("\n", " "),
            zorder=4,
        )

    # Ring shared errors & annotate key blind spots without overlap
    sh_items = [it for it in items if it.get("shared_error")]
    if sh_items:
        ax.scatter(
            [it["p_a"][0] for it in sh_items],
            [it["p_b"][0] for it in sh_items],
            s=145, facecolors="none", edgecolors="#e41a1c", linewidth=1.8,
            label=f"Shared Errors (n={len(sh_items)})", zorder=5,
        )

    ax.set_xlabel(r"Model A (gemma4:12b) $p_{\mathrm{TRUE}}(P_0)$")
    ax.set_ylabel(r"Model B (qwen3.8:27b) $p_{\mathrm{TRUE}}(P_0)$")
    ax.set_title("C. Base Probabilities: Convergence vs. Shared Errors & Disagreements")
    ax.set_xlim(-0.06, 1.06)
    ax.set_ylim(-0.06, 1.06)
    ax.grid(True, linestyle="--", alpha=0.3)
    ax.legend(loc="upper center", bbox_to_anchor=(0.48, 0.99), frameon=True, framealpha=0.92, fontsize=7.5)

    # --- Panel D: Hypothesis Tests, Ablation Checks & AX:AIC Summary ---
    ax = axes[1, 1]
    aic = results["ax_aic"]
    ht = results["hypothesis_tests"]
    obj = results["objective_strata_summary"]

    bars_lbl = [
        "AX:AIC\n(Real bits)",
        "AX:AIC\n(Null p95)",
        "AX:AIC\n(Binarized)",
        "Spearman\n(-F vs R)",
        "Abl1 Null\n(-F vs R)",
        "Obj Err\nCorr (rho)",
    ]
    bars_val = [
        aic["aic_bits"],
        aic["null_p95_bits"],
        abl["ablation_3_binarized_logprobs_collapse"]["ax_aic_bits_binarized"],
        ht["spearman_repist_vs_neg_framing_S1_S2_S3"],
        abl["ablation_1_stratum_label_permutation"]["null_spearman_neg_framing_mean"],
        obj["rho_err"],
    ]
    bars_col = ["#1b9e77", "#999999", "#d95f02", "#386cb0", "#7570b3", "#e7298a"]
    xd = np.arange(len(bars_lbl))
    rd = ax.bar(xd, bars_val, width=0.58, color=bars_col, alpha=0.88)
    for bar, val in zip(rd, bars_val):
        ypos = val + 0.03 if val >= 0 else val - 0.08
        ax.text(bar.get_x() + bar.get_width() / 2, ypos, f"{val:.3f}", ha="center", va="bottom", fontsize=7.8)

    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.set_xticks(xd)
    ax.set_xticklabels(bars_lbl)
    ax.set_ylabel("Bits / Correlation")
    ax.set_title("D. AX:AIC Triadic Coupling, R_epist Scaling & Ablation Collapse")
    ymin_d = min(min(bars_val) - 0.15, -0.15)
    ymax_d = max(max(bars_val) + 0.25, 1.0)
    ax.set_ylim(ymin_d, ymax_d)
    ax.grid(axis="y", linestyle="--", alpha=0.35)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------------------
# CLI & Bit-for-Bit Parity Entry Point
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="ECIT exp36 (IDEA-039): Platonic Representation <-> TEEA Bridge")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--out-png", type=Path, default=DEFAULT_OUT_PNG)
    parser.add_argument("--llama-server", type=Path, default=DEFAULT_LLAMA_SERVER)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--fast", action="store_true", help="Deterministic offline evaluation from cache (< 3 s)")
    parser.add_argument("--pilot-model-a", action="store_true")
    parser.add_argument("--pilot-model-b", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--only-model-a", action="store_true")
    parser.add_argument("--only-model-b", action="store_true")
    parser.add_argument("--no-plot", action="store_true")
    args = parser.parse_args()

    t0 = time.perf_counter()
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    audit_dataset(dataset)

    if args.pilot_model_a:
        return run_pilot(dataset, args.llama_server, MODEL_A_SPEC, MODEL_A_NGL_LADDER, args.port)
    if args.pilot_model_b:
        return run_pilot(dataset, args.llama_server, MODEL_B_SPEC, MODEL_B_NGL_LADDER, args.port)

    if args.live:
        if not args.only_model_b:
            collect_model_live(
                dataset, args.cache, args.llama_server, "model_a",
                MODEL_A_SPEC, MODEL_A_NGL_LADDER, args.port, args.resume,
            )
        if not args.only_model_a:
            collect_model_live(
                dataset, args.cache, args.llama_server, "model_b",
                MODEL_B_SPEC, MODEL_B_NGL_LADDER, args.port, args.resume,
            )

    if not args.cache.exists():
        print(f"ERROR: Cache not found at {args.cache}. Run with --live first.", file=sys.stderr)
        return 1

    cache = json.loads(args.cache.read_text(encoding="utf-8"))
    results = evaluate_from_cache(dataset, cache, seed=args.seed)

    serialized = json.dumps(results, indent=2, ensure_ascii=False) + "\n"
    new_sha = hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    parity_status = "CREATED"
    if args.out_json.exists():
        prev_bytes = args.out_json.read_bytes()
        prev_sha = hashlib.sha256(prev_bytes).hexdigest()
        parity_status = "EXACT_PARITY" if prev_sha == new_sha else "UPDATED"

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(serialized, encoding="utf-8", newline="\n")

    if not args.no_plot and (not args.fast or not args.out_png.exists()):
        generate_figure(results, args.out_png)

    elapsed = time.perf_counter() - t0
    ga = results["global_alignment"]
    obj = results["objective_strata_summary"]
    ht = results["hypothesis_tests"]
    aic = results["ax_aic"]
    iq = results["inference_quality"]

    print("=" * 78)
    print(f"ECIT exp36 (IDEA-039) | Platonic Representation <-> TEEA Bridge | {results['verdict']}")
    print("=" * 78)
    print(
        f"Inference : A={iq['model_a']} (ngl={iq['model_a_ngl']}, floors={iq['floors_applied_a']}) | "
        f"B={iq['model_b']} (ngl={iq['model_b_ngl']}, floors={iq['floors_applied_b']}) | "
        f"parse_ok={iq['parse_ok_a']}/{iq['total_calls_per_model']} & {iq['parse_ok_b']}/{iq['total_calls_per_model']}"
    )
    print(
        f"Alignment : CKA_prob={ga['cka_prob']:.4f} {ga['cka_prob_ci95']} | "
        f"CKA_logit={ga['cka_logit']:.4f} {ga['cka_logit_ci95']} | "
        f"Cos_signed={ga['cosine_signed_mean']:.4f} | mKNN(k={KNN_K})={ga['mutual_knn_prob']:.4f}"
    )
    print("Per-Stratum D_JS(A||B) & Framing Instability F_mean:")
    for s in STRATA_ORDER:
        row = results["per_stratum"][s]
        sh_str = (
            f" | shared_err={row['n_shared_errors']}/{row['n_items']} "
            f"(illusions={row['n_shared_platonic_illusions']}/{row['n_items']}, rho_err={row['rho_err']:+.3f})"
            if row["has_objective_truth"]
            else " | (non-objective boundary stratum)"
        )
        print(
            f"  {s:25s}: D_JS={row['djs_all_framings_mean']:.4f} {row['djs_all_framings_ci95']} "
            f"| F={row['framing_instability_mean']:.4f} | CKA_L={row['cka_logit']:.3f}{sh_str}"
        )
    print(
        f"Objective : Acc_A={obj['acc_a']:.4f} Acc_B={obj['acc_b']:.4f} AgrAcc={obj['agreement_accuracy']:.4f} "
        f"| SharedErr={obj['n_shared_errors']}/{obj['n_objective_items']} ({obj['shared_error_rate']*100:.1f}%) "
        f"| Illusions={obj['n_shared_platonic_illusions']}/{obj['n_objective_items']} ({obj['shared_platonic_illusion_rate']*100:.1f}%) "
        f"| SingleErr={obj['n_single_model_errors']}/{obj['n_objective_items']} | rho_err={obj['rho_err']:+.4f}"
    )
    print(
        f"Tests     : Spearman(-D_JS, R_epist)={ht['spearman_repist_vs_neg_djs_S1_S2_S3']:+.4f} (p={ht['p_perm_spearman_neg_djs']:.4f}) | "
        f"Spearman(-F, R_epist)={ht['spearman_repist_vs_neg_framing_S1_S2_S3']:+.4f} (p={ht['p_perm_spearman_neg_framing']:.4f})"
    )
    print(
        f"            Delta D_JS(S3-S1)={ht['delta_djs_S3_minus_S1']:+.4f} (p={ht['p_perm_djs_S3_gt_S1']:.4f}) | "
        f"Delta F(S3-S1)={ht['delta_framing_S3_minus_S1']:+.4f} (p={ht['p_perm_framing_S3_gt_S1']:.4f})"
    )
    print(
        f"AX:AIC    : {aic['aic_bits']:.4f} bits (null_p95={aic['null_p95_bits']:.4f}, "
        f"excess={aic['excess_bits']:.4f}, p={aic['p_value']:.4f}, triadic_coupled={aic['triadic_coupled']})"
    )
    print(
        f"Ablations : Ctrl0_Self={results['ablations']['control_0_self_pair_identity']['passed']} | "
        f"Abl1_StratumPerm={results['ablations']['ablation_1_stratum_label_permutation']['passed']} | "
        f"Abl2_Derange={results['ablations']['ablation_2_cross_family_item_derangement']['passed']} | "
        f"Abl3_Binarize={results['ablations']['ablation_3_binarized_logprobs_collapse']['passed']}"
    )
    print(f"Parity    : {parity_status} | SHA-256={new_sha} | Elapsed={elapsed:.3f}s")
    print(f"VERDICT   : {results['verdict']} — {results['verdict_reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
