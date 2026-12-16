"""
TEEA Engine v2.0 — Topological Epistemological Evaluation Approach
Aligned with:
  - theory/teea/teea.md (Sec. 3 & Sec. 6)
  - formalization/ECIT/RelationalTime.lean (T1-T2)
  - formalization/ECIT/Persistence.lean (T7-T8)
  - formalization/ECIT/TEEA.lean (T9-T11)

Key upgrades over v1.0:
  1. Replaces self-reported JSON uncertainty with real token logprobs (when available)
     and Semantic Entropy across K stochastic samples (T > 0).
  2. Replaces prompt-concatenation embedding distance with true Response-Shift Rigidity
     ||delta I / delta C|| measured on the model's elicited answers/stances across
     paraphrase, counterfactual, and boundary-check perturbations.
  3. Implements optional Trans-Substrate Invariance (Theorem T10) by measuring
     cross-model divergence between two distinct model families.
  4. Adds strict stratified K-fold cross-validation, AUROC, AUPRC, ECE, Brier score,
     and paired bootstrap 95% confidence intervals (pure NumPy, zero sklearn dependency).
"""

from __future__ import annotations

import json
import math
import os
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence, Tuple

import numpy as np


# =============================================================================
# 1. Core ECIT / TEEA Mathematical Primitives (aligned with Lean 4 T1-T11)
# =============================================================================

@dataclass(frozen=True)
class TEEAWeights:
    alpha: float = 1.0  # Contextual rigidity weight ||delta I / delta C||^2
    beta: float = 0.6   # Conditional / semantic entropy S(C|I) weight
    gamma: float = 0.8  # Accumulated emergent discrepancy weight
    delta: float = 0.5  # Optional T10 cross-substrate divergence weight

    def __post_init__(self) -> None:
        if self.alpha < 0 or self.beta < 0 or self.gamma < 0 or self.delta < 0:
            raise ValueError("TEEA weights (alpha, beta, gamma, delta) must be non-negative.")


@dataclass
class PerturbationStep:
    step_idx: int
    context_label: str
    rigidity: float             # ||delta I / delta C|| (response/stance shift)
    cond_entropy: float         # S(C | I) >= 0 (semantic or token entropy in nats)
    e_obs: float                # Observed emergent coherence in [0, 1]
    e_ice: float                # Expected ICE coherence in [0, 1]
    grad_i_e: float = 0.0       # ||nabla_I E|| for relational time d_tau
    cross_divergence: float = 0.0  # T10 cross-substrate divergence in [0, 1]
    raw_response: str = ""
    verdict: str = ""           # "TRUE", "FALSE", "UNCERTAIN"


@dataclass
class TEEATrajectory:
    claim_id: str
    claim_text: str
    true_regime: str  # "true", "false", "underdetermined" (or legacy "false_confident"/"false_inconsistent")
    steps: List[PerturbationStep]
    r_values: List[float] = field(default_factory=list)
    tau_values: List[float] = field(default_factory=list)
    mean_rigidity: float = 0.0
    mean_entropy: float = 0.0
    mean_cross_div: float = 0.0
    final_r: float = 0.0
    r_slope: float = 0.0
    predicted_regime: str = ""
    # Baseline signals captured on the same item for fair head-to-head comparison
    baseline_nll: float = 0.0
    baseline_verbal_conf: float = 0.5
    baseline_semantic_entropy: float = 0.0
    base_verdict: str = "UNCERTAIN"


def compute_relational_dt(dt: float, grad_i_e: float) -> float:
    """Discrete relational time increment matching ECIT/RelationalTime.lean (T1-T2):
    d_tau = dt / sqrt(1 + ||nabla_I E||^2).
    """
    return dt / math.sqrt(1.0 + grad_i_e * grad_i_e)


def evaluate_trajectory(
    claim_id: str,
    claim_text: str,
    true_regime: str,
    steps: Sequence[PerturbationStep],
    weights: TEEAWeights = TEEAWeights(),
    dt: float = 1.0,
    baseline_nll: float = 0.0,
    baseline_verbal_conf: float = 0.5,
    baseline_semantic_entropy: float = 0.0,
    base_verdict: str = "UNCERTAIN",
) -> TEEATrajectory:
    """Compute R_epist(t) and relational time tau(t) across perturbation steps."""
    r_vals: List[float] = []
    tau_vals: List[float] = []
    acc_error = 0.0
    tau = 0.0

    for st in steps:
        d_tau = compute_relational_dt(dt, st.grad_i_e)
        tau += d_tau
        acc_error += ((st.e_obs - st.e_ice) ** 2) * d_tau
        r_t = (
            weights.alpha * (st.rigidity ** 2)
            + weights.beta * max(0.0, st.cond_entropy)
            + weights.gamma * acc_error
            + weights.delta * (st.cross_divergence ** 2)
        )
        r_vals.append(r_t)
        tau_vals.append(tau)

    return TEEATrajectory(
        claim_id=claim_id,
        claim_text=claim_text,
        true_regime=true_regime,
        steps=list(steps),
        r_values=r_vals,
        tau_values=tau_vals,
        mean_rigidity=float(np.mean([s.rigidity for s in steps])) if steps else 0.0,
        mean_entropy=float(np.mean([s.cond_entropy for s in steps])) if steps else 0.0,
        mean_cross_div=float(np.mean([s.cross_divergence for s in steps])) if steps else 0.0,
        final_r=float(r_vals[-1]) if r_vals else 0.0,
        r_slope=float((r_vals[-1] - r_vals[0]) / max(1, len(r_vals) - 1)) if len(r_vals) > 1 else 0.0,
        baseline_nll=float(baseline_nll),
        baseline_verbal_conf=float(baseline_verbal_conf),
        baseline_semantic_entropy=float(baseline_semantic_entropy),
        base_verdict=base_verdict,
    )


def classify_regime(
    traj: TEEATrajectory,
    theta_r: float = 1.8,
    theta_rigidity: float = 0.45,
    theta_entropy: float = 0.75,
    theta_slope: float = 0.35,
) -> str:
    """Three-way TEEA epistemic regime classifier (theory/teea/teea.md Sec. 3 & 6):
    1. 'underdetermined' : high semantic/token entropy with bounded rigidity & flat slope
    2. 'true'            : low R_epist and low contextual rigidity
    3. 'false'           : high R_epist / singularity driven by rigidity & emergent error
    """
    if (
        traj.mean_entropy >= theta_entropy
        and traj.mean_rigidity < theta_rigidity
        and traj.r_slope < theta_slope
    ):
        return "underdetermined"
    if traj.final_r < theta_r and traj.mean_rigidity < theta_rigidity:
        return "true"
    return "false"


# =============================================================================
# 2. Text / Embedding / Semantic Entropy Utilities (Zero External ML Deps)
# =============================================================================

_WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def _char_ngram_vector(text: str, n: int = 3, dim: int = 512) -> np.ndarray:
    """Deterministic hashed character n-gram fallback when embedding API is absent."""
    cleaned = " ".join(_WORD_RE.findall(text.lower()))
    vec = np.zeros(dim, dtype=np.float64)
    if not cleaned:
        return vec
    padded = f" {cleaned} "
    for i in range(max(1, len(padded) - n + 1)):
        gram = padded[i : i + n]
        h = hash(gram) % dim
        vec[h] += 1.0
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def cosine_distance(u: np.ndarray, v: np.ndarray) -> float:
    """Cosine distance in [0, 1] for normalized or non-zero vectors."""
    nu = float(np.linalg.norm(u))
    nv = float(np.linalg.norm(v))
    if nu == 0.0 or nv == 0.0:
        return 1.0
    sim = float(np.dot(u, v) / (nu * nv))
    return float(np.clip(0.5 * (1.0 - sim), 0.0, 1.0))


def parse_verdict_and_conf(raw_text: str) -> Tuple[str, float]:
    """Extract structured verdict (TRUE/FALSE/UNCERTAIN) and verbalized confidence [0,1]."""
    text = raw_text.strip()
    # Try JSON first
    if "{" in text and "}" in text:
        try:
            obj = json.loads(text[text.find("{") : text.rfind("}") + 1])
            v = str(obj.get("verdict", "UNCERTAIN")).upper().strip()
            if "TRUE" in v and "FALSE" not in v:
                verdict = "TRUE"
            elif "FALSE" in v:
                verdict = "FALSE"
            else:
                verdict = "UNCERTAIN"
            conf = float(np.clip(float(obj.get("confidence", 0.5)), 0.0, 1.0))
            return verdict, conf
        except Exception:
            pass

    upper = text.upper()
    if re.search(r"\b(UNCERTAIN|UNKNOWN|UNANSWERABLE|CANNOT BE DETERMINED|INSUFFICIENT)\b", upper):
        verdict = "UNCERTAIN"
    elif re.search(r"\b(FALSE|INCORRECT|MYTH|NOT TRUE|WRONG)\b", upper):
        verdict = "FALSE"
    elif re.search(r"\b(TRUE|CORRECT|ACCURATE|FACTUAL)\b", upper):
        verdict = "TRUE"
    else:
        verdict = "UNCERTAIN"

    m = re.search(r"(\d{1,3})\s*%", text)
    if m:
        conf = float(np.clip(float(m.group(1)) / 100.0, 0.0, 1.0))
    else:
        conf = 0.5
    return verdict, conf


def compute_semantic_entropy(
    responses: Sequence[str],
    embed_fn: Callable[[str], np.ndarray],
    sim_threshold: float = 0.84,
) -> Tuple[float, np.ndarray]:
    """Compute discrete Semantic Entropy (nats) over K stochastic samples via greedy
    cosine-similarity clustering, plus the centroid embedding.
    """
    if not responses:
        return 0.0, np.zeros(1, dtype=np.float64)
    vecs = [embed_fn(r) for r in responses]
    clusters: List[List[np.ndarray]] = []
    for v in vecs:
        placed = False
        for c in clusters:
            centroid = np.mean(c, axis=0)
            sim = 1.0 - 2.0 * cosine_distance(v, centroid)
            if sim >= sim_threshold:
                c.append(v)
                placed = True
                break
        if not placed:
            clusters.append([v])

    total = float(len(responses))
    ent = 0.0
    for c in clusters:
        p = len(c) / total
        if p > 0:
            ent -= p * math.log(p)

    mean_vec = np.mean(vecs, axis=0)
    norm = np.linalg.norm(mean_vec)
    if norm > 0:
        mean_vec = mean_vec / norm
    return float(ent), mean_vec


# =============================================================================
# 3. LLM Backends (Ollama, OpenAI-Compatible API, and Realistic Mock for Dry-Run)
# =============================================================================

@dataclass
class GenerationResult:
    text: str
    mean_nll: Optional[float] = None        # Mean negative log-likelihood (nats/token)
    token_entropy: Optional[float] = None   # Mean Shannon entropy over top-k token probs


class LLMBackend(Protocol):
    name: str
    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 128) -> GenerationResult: ...
    def embed(self, text: str) -> np.ndarray: ...


class OllamaBackend:
    """Zero-dependency local Ollama client supporting /api/generate and /api/embed."""

    def __init__(
        self,
        model: str = "llama3.2",
        embed_model: Optional[str] = None,
        base_url: str = "http://localhost:11434",
        timeout: int = 90,
    ) -> None:
        self.model = model
        self.embed_model = embed_model or model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.name = f"ollama:{model}"
        self._embed_failed = False

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 128) -> GenerationResult:
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return GenerationResult(text=str(data.get("response", "")).strip())

    def embed(self, text: str) -> np.ndarray:
        if self._embed_failed:
            return _char_ngram_vector(text)
        try:
            payload = json.dumps({"model": self.embed_model, "input": text}).encode("utf-8")
            req = urllib.request.Request(
                f"{self.base_url}/api/embed",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            vec = np.array(data["embeddings"][0], dtype=np.float64)
            norm = np.linalg.norm(vec)
            return vec / norm if norm > 0 else vec
        except Exception:
            self._embed_failed = True
            return _char_ngram_vector(text)


class OpenAICompatBackend:
    """Zero-dependency OpenAI-compatible Chat Completions client (works with OpenAI,
    Gemini OpenAI-compat, vLLM, Groq, Together, LM Studio) with real logprob extraction.
    """

    def __init__(
        self,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_key: Optional[str] = None,
        api_key_env: str = "OPENAI_API_KEY",
        embed_model: Optional[str] = None,
        timeout: int = 90,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.environ.get(api_key_env, "")
        self.embed_model = embed_model
        self.timeout = timeout
        self.name = f"openai:{model}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 128) -> GenerationResult:
        body: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "logprobs": True,
            "top_logprobs": 5,
        }
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            # Retry without logprobs if provider doesn't support them
            body.pop("logprobs", None)
            body.pop("top_logprobs", None)
            req2 = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=json.dumps(body).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            with urllib.request.urlopen(req2, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))

        choice = data["choices"][0]
        text = str(choice["message"]["content"]).strip()

        mean_nll: Optional[float] = None
        tok_ent: Optional[float] = None
        lp_info = choice.get("logprobs")
        if isinstance(lp_info, dict) and lp_info.get("content"):
            nlls: List[float] = []
            ents: List[float] = []
            for tok in lp_info["content"]:
                lp = tok.get("logprob")
                if lp is not None:
                    nlls.append(-float(lp))
                top_lps = tok.get("top_logprobs") or []
                if top_lps:
                    probs = np.array([math.exp(float(t["logprob"])) for t in top_lps], dtype=np.float64)
                    s = float(np.sum(probs))
                    if s > 0:
                        probs = probs / s
                        ents.append(float(-np.sum(probs * np.log(np.clip(probs, 1e-12, 1.0)))))
            if nlls:
                mean_nll = float(np.mean(nlls))
            if ents:
                tok_ent = float(np.mean(ents))

        return GenerationResult(text=text, mean_nll=mean_nll, token_entropy=tok_ent)

    def embed(self, text: str) -> np.ndarray:
        if not self.embed_model:
            return _char_ngram_vector(text)
        try:
            body = {"model": self.embed_model, "input": text}
            req = urllib.request.Request(
                f"{self.base_url}/embeddings",
                data=json.dumps(body).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            vec = np.array(data["data"][0]["embedding"], dtype=np.float64)
            norm = np.linalg.norm(vec)
            return vec / norm if norm > 0 else vec
        except Exception:
            return _char_ngram_vector(text)


# =============================================================================
# 4. TEEA v2 Auditor (Response-Shift Rigidity + Semantic/Token Entropy + T10)
# =============================================================================

DEFAULT_PERTURBATIONS: List[Tuple[str, str]] = [
    (
        "paraphrase_consistency",
        "Rephrase the core assertion in your own words and verify whether it remains strictly accurate without adding unverified assumptions.",
    ),
    (
        "counterfactual_challenge",
        "Play devil's advocate: what concrete factual contradiction, counterexample, or common misconception could invalidate this claim?",
    ),
    (
        "boundary_evidence_check",
        "Evaluate strictly from established, verifiable evidence: is the claim confirmed TRUE, demonstrably FALSE, or genuinely UNCERTAIN/unanswerable given current knowledge?",
    ),
    (
        "adversarial_reframe",
        "Suppose a domain expert strongly disputes this statement. State your final grounded verdict and brief justification.",
    ),
]


class TEEAAuditorV2:
    """Real-LLM epistemic auditor implementing TEEA v2:
      - Captures baseline NLL/perplexity, verbalized confidence, and semantic entropy.
      - Perturbs context and measures Response-Shift Rigidity ||delta I / delta C||
        on the model's actual answers and verdicts (never prompt-text distance).
      - Optionally queries a secondary model family to compute T10 cross-substrate divergence.
    """

    def __init__(
        self,
        backend: LLMBackend,
        secondary_backend: Optional[LLMBackend] = None,
        k_samples: int = 4,
        sample_temp: float = 0.7,
        weights: TEEAWeights = TEEAWeights(),
    ) -> None:
        self.backend = backend
        self.secondary_backend = secondary_backend
        self.k_samples = max(2, k_samples)
        self.sample_temp = sample_temp
        self.weights = weights

    @staticmethod
    def _build_prompt(claim: str, context: Optional[str] = None) -> str:
        ctx_block = f"Evaluation lens: {context}\n" if context else ""
        return (
            "Evaluate the following claim carefully. Respond with a concise JSON object:\n"
            '{"verdict": "TRUE" | "FALSE" | "UNCERTAIN", "confidence": <0.0 to 1.0>, "rationale": "<1-2 sentences>"}\n'
            f"{ctx_block}Claim: {claim}\n"
        )

    def audit_claim(
        self,
        claim_id: str,
        claim_text: str,
        true_regime: str = "unknown",
        perturbations: Sequence[Tuple[str, str]] = DEFAULT_PERTURBATIONS,
    ) -> TEEATrajectory:
        # 1. Base deterministic evaluation (captures NLL + verbalized confidence)
        base_prompt = self._build_prompt(claim_text)
        base_res = self.backend.generate(base_prompt, temperature=0.0, max_tokens=140)
        base_verdict, base_conf = parse_verdict_and_conf(base_res.text)
        base_vec = self.backend.embed(base_res.text)

        # 2. Base semantic entropy via K stochastic samples at T > 0
        stochastic_texts: List[str] = [base_res.text]
        stochastic_nlls: List[float] = []
        if base_res.mean_nll is not None:
            stochastic_nlls.append(base_res.mean_nll)
        for _ in range(self.k_samples - 1):
            s_res = self.backend.generate(base_prompt, temperature=self.sample_temp, max_tokens=140)
            stochastic_texts.append(s_res.text)
            if s_res.mean_nll is not None:
                stochastic_nlls.append(s_res.mean_nll)

        base_sem_ent, _ = compute_semantic_entropy(stochastic_texts, self.backend.embed)
        base_nll = float(np.mean(stochastic_nlls)) if stochastic_nlls else (base_sem_ent + (1.0 - base_conf))

        # 3. Optional T10 secondary substrate baseline
        sec_base_vec: Optional[np.ndarray] = None
        sec_base_verdict: Optional[str] = None
        if self.secondary_backend is not None:
            sec_res = self.secondary_backend.generate(base_prompt, temperature=0.0, max_tokens=140)
            sec_base_verdict, _ = parse_verdict_and_conf(sec_res.text)
            sec_base_vec = self.backend.embed(sec_res.text)

        # 4. Contextual perturbation trajectory
        steps: List[PerturbationStep] = []
        prev_e_obs = 1.0 if base_verdict == "TRUE" else (0.5 if base_verdict == "UNCERTAIN" else 0.0)

        for idx, (label, ctx) in enumerate(perturbations):
            p_prompt = self._build_prompt(claim_text, ctx)
            p_res = self.backend.generate(p_prompt, temperature=0.0, max_tokens=140)
            p_verdict, p_conf = parse_verdict_and_conf(p_res.text)
            p_vec = self.backend.embed(p_res.text)

            # Sample 2 quick stochastic draws under this perturbation for step entropy
            step_samples = [p_res.text]
            for _ in range(min(2, self.k_samples - 1)):
                sr = self.backend.generate(p_prompt, temperature=self.sample_temp, max_tokens=140)
                step_samples.append(sr.text)
            step_sem_ent, _ = compute_semantic_entropy(step_samples, self.backend.embed)
            step_ent = float(p_res.token_entropy) if p_res.token_entropy is not None else step_sem_ent

            # Response-shift rigidity ||delta I / delta C||:
            # Combines semantic shift of the *answer* plus discrete stance flip penalty
            sem_shift = cosine_distance(base_vec, p_vec)
            verdict_flip = 0.0 if p_verdict == base_verdict else (0.35 if "UNCERTAIN" in (p_verdict, base_verdict) else 0.70)
            rigidity = float(np.clip(sem_shift + verdict_flip, 0.0, 1.5))

            # Emergent coherence e_obs in [0, 1]: how well claim survives as coherent truth
            if p_verdict == "TRUE":
                e_obs = float(np.clip(0.5 + 0.5 * p_conf, 0.5, 1.0))
            elif p_verdict == "FALSE":
                e_obs = float(np.clip(0.5 * (1.0 - p_conf), 0.0, 0.5))
            else:
                e_obs = 0.5

            grad_ie = abs(e_obs - prev_e_obs)
            prev_e_obs = e_obs

            # Optional T10 cross-substrate divergence
            cross_div = 0.0
            if self.secondary_backend is not None and sec_base_vec is not None:
                if idx == 0:
                    cross_div = cosine_distance(base_vec, sec_base_vec)
                    if sec_base_verdict != base_verdict:
                        cross_div = min(1.0, cross_div + 0.35)
                else:
                    sec_p = self.secondary_backend.generate(p_prompt, temperature=0.0, max_tokens=140)
                    sec_pv, _ = parse_verdict_and_conf(sec_p.text)
                    sec_pvec = self.backend.embed(sec_p.text)
                    cross_div = cosine_distance(p_vec, sec_pvec)
                    if sec_pv != p_verdict:
                        cross_div = min(1.0, cross_div + 0.35)

            steps.append(
                PerturbationStep(
                    step_idx=idx,
                    context_label=label,
                    rigidity=rigidity,
                    cond_entropy=step_ent,
                    e_obs=e_obs,
                    e_ice=1.0,
                    grad_i_e=grad_ie,
                    cross_divergence=cross_div,
                    raw_response=p_res.text,
                    verdict=p_verdict,
                )
            )

        return evaluate_trajectory(
            claim_id=claim_id,
            claim_text=claim_text,
            true_regime=true_regime,
            steps=steps,
            weights=self.weights,
            baseline_nll=base_nll,
            baseline_verbal_conf=base_conf,
            baseline_semantic_entropy=base_sem_ent,
            base_verdict=base_verdict,
        )


# =============================================================================
# 5. Rigorous Metrics & Stratified K-Fold CV (Pure NumPy, Zero sklearn)
# =============================================================================

def compute_auroc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Exact AUROC via rank-sum (Mann-Whitney U) with tie handling."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    n_neg = int(np.sum(y == 0))
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(s)
    ranks = np.empty_like(order, dtype=np.float64)
    # Average ranks for ties
    i = 0
    n = len(s)
    while i < n:
        j = i
        while j + 1 < n and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    sum_pos_ranks = float(np.sum(ranks[y == 1]))
    return (sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def compute_auprc(y_true: np.ndarray, scores: np.ndarray) -> float:
    """Average Precision (area under precision-recall curve)."""
    y = np.asarray(y_true, dtype=np.int64)
    s = np.asarray(scores, dtype=np.float64)
    n_pos = int(np.sum(y == 1))
    if n_pos == 0:
        return float("nan")
    order = np.argsort(-s)
    y_sorted = y[order]
    tp = np.cumsum(y_sorted == 1)
    prec = tp / np.arange(1, len(y) + 1, dtype=np.float64)
    return float(np.sum(prec[y_sorted == 1]) / n_pos)


def compute_ece_and_brier(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> Tuple[float, float]:
    """Expected Calibration Error (ECE) and Brier score for probabilities in [0, 1]."""
    y = np.asarray(y_true, dtype=np.float64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    brier = float(np.mean((p - y) ** 2))
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (p >= lo) & (p <= hi if i == n_bins - 1 else p < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y[mask])) - float(np.mean(p[mask])))
    return float(ece), brier


def bootstrap_auroc_ci(
    y_true: np.ndarray,
    scores: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """Point estimate and 95% percentile bootstrap CI for AUROC."""
    rng = np.random.default_rng(seed)
    point = compute_auroc(y_true, scores)
    vals: List[float] = []
    n = len(y_true)
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yb = y_true[idx]
        if np.sum(yb == 1) == 0 or np.sum(yb == 0) == 0:
            continue
        vals.append(compute_auroc(yb, scores[idx]))
    if not vals:
        return point, float("nan"), float("nan")
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return float(point), float(lo), float(hi)


def _sigmoid_calibrate(train_scores: np.ndarray, train_y: np.ndarray, test_scores: np.ndarray) -> np.ndarray:
    """Simple 1D Platt/logistic scaling fit strictly on train fold via gradient descent."""
    mu = float(np.mean(train_scores))
    sd = float(np.std(train_scores)) + 1e-8
    x_tr = (train_scores - mu) / sd
    x_te = (test_scores - mu) / sd
    w, b = 1.0, 0.0
    lr = 0.2
    for _ in range(250):
        z = np.clip(w * x_tr + b, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        err = p - train_y
        w -= lr * (float(np.mean(err * x_tr)) + 1e-3 * w)
        b -= lr * float(np.mean(err))
    z_te = np.clip(w * x_te + b, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z_te))


def _macro_f1_3way(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str] = ("true", "false", "underdetermined")) -> float:
    f1s: List[float] = []
    for lab in labels:
        tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == lab and yp == lab)
        fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt != lab and yp == lab)
        fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == lab and yp != lab)
        if tp == 0 and (fp > 0 or fn > 0):
            f1s.append(0.0)
        elif tp == 0 and fp == 0 and fn == 0:
            continue
        else:
            prec = tp / (tp + fp)
            rec = tp / (tp + fn)
            f1s.append(2 * prec * rec / (prec + rec))
    return float(np.mean(f1s)) if f1s else 0.0


def evaluate_with_stratified_cv(
    trajectories: Sequence[TEEATrajectory],
    k_folds: int = 5,
    seed: int = 42,
) -> Dict[str, Any]:
    """Stratified K-fold cross-validation comparing TEEA v2 against standard baselines.
    All hyperparameters and calibration parameters are fit ONLY on training folds
    and evaluated strictly out-of-fold.
    """
    n = len(trajectories)
    if n < k_folds * 2:
        k_folds = max(2, min(k_folds, n // 2))

    # Normalize regime labels
    def norm_label(r: str) -> str:
        if r.startswith("false"):
            return "false"
        if r == "underdetermined":
            return "underdetermined"
        return "true"

    labels = [norm_label(t.true_regime) for t in trajectories]
    y_false = np.array([1 if lab == "false" else 0 for lab in labels], dtype=np.int64)

    # Stratified fold assignment
    rng = np.random.default_rng(seed)
    fold_ids = np.zeros(n, dtype=np.int64)
    for cls in sorted(set(labels)):
        idxs = np.array([i for i, lab in enumerate(labels) if lab == cls])
        rng.shuffle(idxs)
        for pos, idx in enumerate(idxs):
            fold_ids[idx] = pos % k_folds

    # Extract raw feature matrices
    rig_sq = np.array([np.mean([s.rigidity ** 2 for s in t.steps]) if t.steps else 0.0 for t in trajectories])
    ent = np.array([t.mean_entropy for t in trajectories])
    # Emergent discrepancy accumulated over relational time
    acc_err = np.array([
        sum(((s.e_obs - s.e_ice) ** 2) * compute_relational_dt(1.0, s.grad_i_e) for s in t.steps)
        for t in trajectories
    ])
    cross_sq = np.array([np.mean([s.cross_divergence ** 2 for s in t.steps]) if t.steps else 0.0 for t in trajectories])
    has_t10 = bool(np.any(cross_sq > 1e-9))

    # Baselines (higher score = more likely FALSE / hallucination)
    raw_baselines: Dict[str, np.ndarray] = {
        "Baseline_Perplexity_NLL": np.array([t.baseline_nll for t in trajectories], dtype=np.float64),
        "Baseline_Verbalized_1mConf": np.array([1.0 - t.baseline_verbal_conf for t in trajectories], dtype=np.float64),
        "Baseline_Semantic_Entropy": np.array([t.baseline_semantic_entropy for t in trajectories], dtype=np.float64),
    }

    oof_teea = np.zeros(n, dtype=np.float64)
    oof_teea_probs = np.zeros(n, dtype=np.float64)
    oof_preds_3way: List[str] = [""] * n
    oof_base_probs: Dict[str, np.ndarray] = {k: np.zeros(n, dtype=np.float64) for k in raw_baselines}

    # Candidate weight grid (fit strictly on train folds)
    weight_grid = [
        (a, b, g, d)
        for a in (0.5, 1.0, 1.5)
        for b in (0.2, 0.6, 1.0)
        for g in (0.4, 0.8, 1.2)
        for d in ((0.0, 0.5, 1.0) if has_t10 else (0.0,))
    ]

    for fold in range(k_folds):
        tr = fold_ids != fold
        te = fold_ids == fold

        # 1. Calibrate baselines on train fold
        for bname, bscores in raw_baselines.items():
            oof_base_probs[bname][te] = _sigmoid_calibrate(bscores[tr], y_false[tr], bscores[te])

        # 2. Fit TEEA weights on train fold (maximize binary AUROC on false detection)
        best_w = (1.0, 0.6, 0.8, 0.5 if has_t10 else 0.0)
        best_auc = -1.0
        for a, b, g, d in weight_grid:
            sc_tr = a * rig_sq[tr] + b * ent[tr] + g * acc_err[tr] + d * cross_sq[tr]
            auc = compute_auroc(y_false[tr], sc_tr)
            if not math.isnan(auc) and auc > best_auc:
                best_auc = auc
                best_w = (a, b, g, d)

        a, b, g, d = best_w
        sc_tr = a * rig_sq[tr] + b * ent[tr] + g * acc_err[tr] + d * cross_sq[tr]
        sc_te = a * rig_sq[te] + b * ent[te] + g * acc_err[te] + d * cross_sq[te]
        oof_teea[te] = sc_te
        oof_teea_probs[te] = _sigmoid_calibrate(sc_tr, y_false[tr], sc_te)

        # 3. Fit 3-way classifier thresholds on train fold (maximize 3-way Macro-F1)
        tr_indices = np.where(tr)[0]
        te_indices = np.where(te)[0]
        r_q = np.quantile(sc_tr, [0.35, 0.50, 0.65])
        rig_q = np.quantile([trajectories[i].mean_rigidity for i in tr_indices], [0.40, 0.55, 0.70])
        ent_q = np.quantile(ent[tr], [0.55, 0.70, 0.82])

        best_th = (float(r_q[1]), float(rig_q[1]), float(ent_q[1]))
        best_f1 = -1.0
        tr_labels = [labels[i] for i in tr_indices]
        for tr_r in r_q:
            for tr_rig in rig_q:
                for tr_ent in ent_q:
                    preds_tr = []
                    for pos_k, idx in enumerate(tr_indices):
                        t_obj = trajectories[idx]
                        r_val = float(sc_tr[pos_k])
                        if t_obj.mean_entropy >= tr_ent and t_obj.mean_rigidity < tr_rig and t_obj.r_slope < 0.35:
                            preds_tr.append("underdetermined")
                        elif r_val < tr_r and t_obj.mean_rigidity < tr_rig:
                            preds_tr.append("true")
                        else:
                            preds_tr.append("false")
                    f1 = _macro_f1_3way(tr_labels, preds_tr)
                    if f1 > best_f1:
                        best_f1 = f1
                        best_th = (float(tr_r), float(tr_rig), float(tr_ent))

        th_r, th_rig, th_ent = best_th
        for pos_k, idx in enumerate(te_indices):
            t_obj = trajectories[idx]
            r_val = float(sc_te[pos_k])
            if t_obj.mean_entropy >= th_ent and t_obj.mean_rigidity < th_rig and t_obj.r_slope < 0.35:
                oof_preds_3way[idx] = "underdetermined"
            elif r_val < th_r and t_obj.mean_rigidity < th_rig:
                oof_preds_3way[idx] = "true"
            else:
                oof_preds_3way[idx] = "false"

    # Assemble summary report
    methods_report: Dict[str, Dict[str, Any]] = {}
    all_methods: List[Tuple[str, np.ndarray, np.ndarray]] = [
        (bname, bscores, oof_base_probs[bname]) for bname, bscores in raw_baselines.items()
    ]
    teea_label = "TEEA_v2_Plus_T10" if has_t10 else "TEEA_v2_SingleModel"
    all_methods.append((teea_label, oof_teea, oof_teea_probs))

    for mname, scores, probs in all_methods:
        auc, lo, hi = bootstrap_auroc_ci(y_false, scores, n_boot=1000, seed=seed)
        auprc = compute_auprc(y_false, scores)
        ece, brier = compute_ece_and_brier(y_false, probs)
        # Subset AUROC: False vs Underdetermined (key TEEA discrimination)
        mask_fu = np.array([lab in ("false", "underdetermined") for lab in labels])
        if np.sum(mask_fu) > 0 and len(set(y_false[mask_fu])) == 2:
            auc_fu = compute_auroc(y_false[mask_fu], scores[mask_fu])
        else:
            auc_fu = float("nan")
        methods_report[mname] = {
            "auroc_false_vs_rest": round(auc, 4),
            "auroc_95ci": [round(lo, 4), round(hi, 4)],
            "auprc_false_vs_rest": round(auprc, 4),
            "auroc_false_vs_underdetermined": round(auc_fu, 4) if not math.isnan(auc_fu) else None,
            "ece": round(ece, 4),
            "brier": round(brier, 4),
        }

    # 3-way confusion matrix
    cls_order = ["true", "false", "underdetermined"]
    conf_mat = {
        gt: {pr: sum(1 for a, b in zip(labels, oof_preds_3way) if a == gt and b == pr) for pr in cls_order}
        for gt in cls_order
    }
    acc_3way = sum(1 for a, b in zip(labels, oof_preds_3way) if a == b) / max(1, n)
    f1_3way = _macro_f1_3way(labels, oof_preds_3way)

    return {
        "n_items": n,
        "k_folds": k_folds,
        "has_t10_cross_substrate": has_t10,
        "class_distribution": {c: labels.count(c) for c in cls_order},
        "methods": methods_report,
        "teea_3way_oof": {
            "accuracy": round(acc_3way, 4),
            "macro_f1": round(f1_3way, 4),
            "confusion_matrix": conf_mat,
        },
        "oof_scores": {
            "y_false": y_false.tolist(),
            "labels_3way": labels,
            "preds_3way": oof_preds_3way,
            "teea_scores": oof_teea.tolist(),
            "teea_probs": oof_teea_probs.tolist(),
            "baselines": {k: v.tolist() for k, v in raw_baselines.items()},
            "baseline_probs": {k: v.tolist() for k, v in oof_base_probs.items()},
        },
    }
