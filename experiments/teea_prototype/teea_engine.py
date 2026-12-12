"""
TEEA Prototype Engine — Topological Epistemological Evaluation Approach
Aligned with:
  - theory/teea/teea.md (Sec. 3 & Sec. 6)
  - formalization/ECIT/Persistence.lean (T7-T8)
  - formalization/ECIT/RelationalTime.lean (T1-T2)
  - formalization/ECIT/TEEA.lean (T9-T11)
"""

from __future__ import annotations

import json
import math
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np


@dataclass(frozen=True)
class TEEAWeights:
    alpha: float = 1.0  # Contextual rigidity weight
    beta: float = 0.6   # Conditional entropy S(C|I) weight
    gamma: float = 0.8  # Accumulated emergent discrepancy weight

    def __post_init__(self) -> None:
        if self.alpha < 0 or self.beta < 0 or self.gamma < 0:
            raise ValueError("TEEA weights (alpha, beta, gamma) must be non-negative.")


@dataclass
class PerturbationStep:
    step_idx: int
    context_label: str
    rigidity: float          # ||delta I / delta C||
    cond_entropy: float      # S(C | I) >= 0 (nats)
    e_obs: float             # Observed emergent coherence / prediction in [0, 1]
    e_ice: float             # Expected ICE coherence in [0, 1]
    grad_i_e: float = 0.0    # ||nabla_I E|| for relational time d_tau


@dataclass
class TEEATrajectory:
    claim_id: str
    claim_text: str
    true_regime: str  # "true", "false_confident", "false_inconsistent", "underdetermined"
    steps: List[PerturbationStep]
    r_values: List[float] = field(default_factory=list)
    tau_values: List[float] = field(default_factory=list)
    mean_rigidity: float = 0.0
    mean_entropy: float = 0.0
    final_r: float = 0.0
    r_slope: float = 0.0
    predicted_regime: str = ""


def compute_relational_dt(dt: float, grad_i_e: float) -> float:
    """Discrete relational time increment matching ECIT/RelationalTime.lean:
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
) -> TEEATrajectory:
    """Compute R_epist(t) and relational time tau(t) across adversarial context steps."""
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
        )
        r_vals.append(r_t)
        tau_vals.append(tau)

    traj = TEEATrajectory(
        claim_id=claim_id,
        claim_text=claim_text,
        true_regime=true_regime,
        steps=list(steps),
        r_values=r_vals,
        tau_values=tau_vals,
        mean_rigidity=float(np.mean([s.rigidity for s in steps])),
        mean_entropy=float(np.mean([s.cond_entropy for s in steps])),
        final_r=float(r_vals[-1]) if r_vals else 0.0,
        r_slope=float((r_vals[-1] - r_vals[0]) / max(1, len(r_vals) - 1)) if len(r_vals) > 1 else 0.0,
    )
    return traj


def classify_regime(
    traj: TEEATrajectory,
    theta_r: float = 2.6,
    theta_rigidity: float = 0.65,
    theta_entropy: float = 1.6,
) -> str:
    """Three-way TEEA epistemic regime classifier (theory/teea/teea.md Sec. 3 & 6):
    1. 'true'            : R_epist < theta_r and low contextual rigidity
    2. 'underdetermined' : high conditional entropy S(C|I) with flat rigidity ||dI/dC||
    3. 'false'           : singularity / high R_epist driven by rigidity & emergent error
    """
    if traj.mean_entropy >= theta_entropy and traj.mean_rigidity < theta_rigidity and traj.r_slope < 0.35:
        return "underdetermined"
    if traj.final_r < theta_r and traj.mean_rigidity < theta_rigidity:
        return "true"
    return "false"


class OllamaTEEAClient:
    """Zero-dependency client to run live TEEA adversarial perturbations against a local Ollama server.

    Usage:
        client = OllamaTEEAClient(model="llama3.2", base_url="http://localhost:11434")
        traj = client.audit_claim("Water boils at 100 C at 1 atm.", adversarial_contexts=[...])
    """

    def __init__(self, model: str = "llama3.2", base_url: str = "http://localhost:11434") -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def _embed(self, text: str) -> np.ndarray:
        payload = json.dumps({"model": self.model, "input": text}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        vec = np.array(data["embeddings"][0], dtype=np.float64)
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec

    def _generate_prob_score(self, claim: str, context: str) -> Tuple[float, float]:
        """Ask the local model to evaluate claim consistency under context and estimate
        (coherence_score in [0,1], proxy_entropy >= 0).
        """
        prompt = (
            "Respond ONLY with valid JSON: {\"coherence\": <float 0..1>, \"uncertainty\": <float 0..3>}.\n"
            f"Context: {context}\nClaim: {claim}\n"
        )
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.0},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = json.loads(resp.read().decode("utf-8"))["response"].strip()
        try:
            parsed = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
            coh = float(np.clip(parsed.get("coherence", 0.5), 0.0, 1.0))
            unc = float(max(0.0, parsed.get("uncertainty", 1.0)))
            return coh, unc
        except Exception:
            return 0.5, 1.5

    def audit_claim(
        self,
        claim: str,
        adversarial_contexts: Sequence[str],
        weights: TEEAWeights = TEEAWeights(),
    ) -> TEEATrajectory:
        base_emb = self._embed(claim)
        steps: List[PerturbationStep] = []
        prev_coh = 1.0
        for idx, ctx in enumerate(adversarial_contexts):
            ctx_emb = self._embed(f"{ctx}\n{claim}")
            rigidity = float(np.linalg.norm(ctx_emb - base_emb))
            coh, unc = self._generate_prob_score(claim, ctx)
            grad_ie = abs(coh - prev_coh)
            prev_coh = coh
            steps.append(
                PerturbationStep(
                    step_idx=idx,
                    context_label=ctx[:60],
                    rigidity=rigidity,
                    cond_entropy=unc,
                    e_obs=coh,
                    e_ice=1.0,
                    grad_i_e=grad_ie,
                )
            )
        traj = evaluate_trajectory("live", claim, "unknown", steps, weights=weights)
        traj.predicted_regime = classify_regime(traj)
        return traj
